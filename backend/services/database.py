"""
database.py - Persistent SQLite Database Layer for FutureStocks Prediction

Provides ACID-compliant persistence for:
- Users (registered accounts with salted PBKDF2-SHA256 password hashes)
- Tracked Assets (symbol, asset_type, data_source, last_price)
- Paper Trading Wallets & Trades (open positions, closed history, realized PnL)
- Watchlists (user-scoped saved symbols)
- Forecast Audit Records (model predictions & walk-forward hit rates)
- Security Audit Logs (authentication, rate-limit, and input-validation events)
"""

import os
import sqlite3
import tempfile
import threading
from datetime import datetime, timezone

_DB_LOCK = threading.Lock()
_DEFAULT_WATCHLIST = ['BTC', 'ETH', 'SOL', 'AAPL', 'TSLA', 'NVDA', 'XAUUSD']


def _resolve_db_path() -> str:
    env_path = os.environ.get('DATABASE_PATH', '').strip()
    if env_path:
        parent = os.path.dirname(os.path.abspath(env_path))
        os.makedirs(parent, exist_ok=True)
        return env_path

    if os.environ.get('VERCEL') or os.environ.get('AWS_LAMBDA_FUNCTION_NAME'):
        return os.path.join(tempfile.gettempdir(), 'futurestocks.db')

    data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, 'futurestocks.db')


DB_PATH = _resolve_db_path()


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Initialize all database tables and indexes idempotently."""
    with _DB_LOCK:
        conn = _get_conn()
        try:
            cur = conn.cursor()
            cur.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'analyst',
                    created_at TEXT NOT NULL,
                    last_login_at TEXT,
                    login_count INTEGER NOT NULL DEFAULT 0,
                    last_ip TEXT
                );

                CREATE TABLE IF NOT EXISTS assets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL UNIQUE,
                    asset_type TEXT NOT NULL,
                    data_source TEXT,
                    last_price REAL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS paper_wallets (
                    user_key TEXT PRIMARY KEY,
                    balance REAL NOT NULL DEFAULT 10000.0,
                    initial_balance REAL NOT NULL DEFAULT 10000.0,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS paper_trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_key TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    amount_usd REAL NOT NULL,
                    units REAL NOT NULL,
                    entry_price REAL NOT NULL,
                    exit_price REAL,
                    stop_loss REAL,
                    take_profit REAL,
                    realized_pnl REAL,
                    realized_pct REAL,
                    status TEXT NOT NULL DEFAULT 'OPEN',
                    opened_at TEXT NOT NULL,
                    closed_at TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_paper_trades_user_status
                ON paper_trades (user_key, status);

                CREATE TABLE IF NOT EXISTS watchlist_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_key TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    added_at TEXT NOT NULL,
                    UNIQUE(user_key, symbol)
                );

                CREATE TABLE IF NOT EXISTS forecast_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    interval TEXT NOT NULL,
                    model_type TEXT NOT NULL,
                    last_close REAL NOT NULL,
                    predicted_day7 REAL NOT NULL,
                    hit_rate_pct REAL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS security_audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    ip_address TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'INFO',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS password_resets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    token_hash TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    used INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
            """)
            conn.commit()
            # Idempotent schema migration for existing DB files
            existing_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "last_login_at" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_login_at TEXT")
            if "login_count" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN login_count INTEGER NOT NULL DEFAULT 0")
            if "last_ip" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_ip TEXT")
            conn.commit()
        finally:
            conn.close()


# Initialize schema on import
init_db()


def _ensure_wallet(conn: sqlite3.Connection, user_key: str) -> None:
    row = conn.execute(
        "SELECT user_key FROM paper_wallets WHERE user_key = ?", (user_key,)
    ).fetchone()
    if row is None:
        now = _utc_now()
        conn.execute(
            "INSERT INTO paper_wallets (user_key, balance, initial_balance, updated_at) VALUES (?, 10000.0, 10000.0, ?)",
            (user_key, now),
        )
        # Seed default watchlist on first wallet creation
        existing_wl = conn.execute(
            "SELECT COUNT(*) FROM watchlist_items WHERE user_key = ?", (user_key,)
        ).fetchone()[0]
        if existing_wl == 0:
            for sym in _DEFAULT_WATCHLIST:
                conn.execute(
                    "INSERT OR IGNORE INTO watchlist_items (user_key, symbol, added_at) VALUES (?, ?, ?)",
                    (user_key, sym, now),
                )


def _format_trade_row(r: sqlite3.Row) -> dict:
    return {
        "id": r["id"],
        "symbol": r["symbol"],
        "direction": r["direction"],
        "amountUsd": round(float(r["amount_usd"]), 2),
        "units": float(r["units"]),
        "entryPrice": float(r["entry_price"]),
        "exitPrice": float(r["exit_price"]) if r["exit_price"] is not None else None,
        "stopLoss": float(r["stop_loss"]) if r["stop_loss"] is not None else None,
        "takeProfit": float(r["take_profit"]) if r["take_profit"] is not None else None,
        "realizedPnL": float(r["realized_pnl"]) if r["realized_pnl"] is not None else None,
        "realizedPct": float(r["realized_pct"]) if r["realized_pct"] is not None else None,
        "status": r["status"],
        "openedAt": r["opened_at"],
        "closedAt": r["closed_at"],
    }


def get_paper_wallet(user_key: str = 'guest') -> dict:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            _ensure_wallet(conn, user_key)
            conn.commit()
            wallet = conn.execute(
                "SELECT balance, initial_balance, updated_at FROM paper_wallets WHERE user_key = ?",
                (user_key,),
            ).fetchone()
            open_rows = conn.execute(
                "SELECT * FROM paper_trades WHERE user_key = ? AND status = 'OPEN' ORDER BY id DESC",
                (user_key,),
            ).fetchall()
            closed_rows = conn.execute(
                "SELECT * FROM paper_trades WHERE user_key = ? AND status = 'CLOSED' ORDER BY id DESC LIMIT 50",
                (user_key,),
            ).fetchall()
            return {
                "userKey": user_key,
                "balance": round(float(wallet["balance"]), 2),
                "initialBalance": round(float(wallet["initial_balance"]), 2),
                "updatedAt": wallet["updated_at"],
                "openTrades": [_format_trade_row(r) for r in open_rows],
                "closedTrades": [_format_trade_row(r) for r in closed_rows],
            }
        finally:
            conn.close()


def open_paper_trade(
    user_key: str,
    symbol: str,
    direction: str,
    amount_usd: float,
    entry_price: float,
    stop_loss: float = None,
    take_profit: float = None,
) -> tuple[dict | None, str | None]:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            _ensure_wallet(conn, user_key)
            wallet = conn.execute(
                "SELECT balance FROM paper_wallets WHERE user_key = ?", (user_key,)
            ).fetchone()
            balance = float(wallet["balance"])

            if amount_usd <= 0 or entry_price <= 0:
                return None, "Amount and entry price must be positive."
            if amount_usd > balance:
                return None, f"Insufficient paper balance (${balance:.2f})."

            now = _utc_now()
            new_balance = round(balance - amount_usd, 2)
            units = amount_usd / entry_price

            cur = conn.execute(
                """
                INSERT INTO paper_trades
                (user_key, symbol, direction, amount_usd, units, entry_price, stop_loss, take_profit, status, opened_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)
                """,
                (user_key, symbol, direction, amount_usd, units, entry_price, stop_loss, take_profit, now),
            )
            conn.execute(
                "UPDATE paper_wallets SET balance = ?, updated_at = ? WHERE user_key = ?",
                (new_balance, now, user_key),
            )
            conn.commit()
            trade_row = conn.execute(
                "SELECT * FROM paper_trades WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return _format_trade_row(trade_row), None
        finally:
            conn.close()


def trade_belongs_to_other_user(trade_id: int, user_key: str) -> bool:
    """Detect cross-user IDOR attempts on paper trades."""
    with _DB_LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT user_key FROM paper_trades WHERE id = ?", (trade_id,)
            ).fetchone()
            return row is not None and row["user_key"] != user_key
        finally:
            conn.close()


def close_paper_trade(user_key: str, trade_id: int, exit_price: float) -> tuple[dict | None, str | None]:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            trade = conn.execute(
                "SELECT * FROM paper_trades WHERE id = ? AND user_key = ? AND status = 'OPEN'",
                (trade_id, user_key),
            ).fetchone()
            if trade is None:
                return None, "Open trade not found."
            if exit_price <= 0:
                return None, "Invalid exit price."

            entry_price = float(trade["entry_price"])
            amount_usd = float(trade["amount_usd"])
            direction = trade["direction"]

            pct = (
                (exit_price - entry_price) / entry_price
                if direction == 'LONG'
                else (entry_price - exit_price) / entry_price
            )
            pnl_usd = round(amount_usd * pct, 2)
            pnl_pct = round(pct * 100.0, 2)
            returned = max(0.0, amount_usd + pnl_usd)
            now = _utc_now()

            conn.execute(
                """
                UPDATE paper_trades
                SET status = 'CLOSED', exit_price = ?, realized_pnl = ?, realized_pct = ?, closed_at = ?
                WHERE id = ?
                """,
                (exit_price, pnl_usd, pnl_pct, now, trade_id),
            )
            conn.execute(
                "UPDATE paper_wallets SET balance = ROUND(balance + ?, 2), updated_at = ? WHERE user_key = ?",
                (returned, now, user_key),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM paper_trades WHERE id = ?", (trade_id,)).fetchone()
            return _format_trade_row(updated), None
        finally:
            conn.close()


def reset_paper_wallet(user_key: str) -> dict:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            now = _utc_now()
            _ensure_wallet(conn, user_key)
            conn.execute("DELETE FROM paper_trades WHERE user_key = ?", (user_key,))
            conn.execute(
                "UPDATE paper_wallets SET balance = 10000.0, initial_balance = 10000.0, updated_at = ? WHERE user_key = ?",
                (now, user_key),
            )
            conn.commit()
            # Idempotent schema migration for existing DB files
            existing_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "last_login_at" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_login_at TEXT")
            if "login_count" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN login_count INTEGER NOT NULL DEFAULT 0")
            if "last_ip" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_ip TEXT")
            conn.commit()
        finally:
            conn.close()
    return get_paper_wallet(user_key)


def get_watchlist(user_key: str = 'guest') -> list[str]:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            _ensure_wallet(conn, user_key)
            conn.commit()
            rows = conn.execute(
                "SELECT symbol FROM watchlist_items WHERE user_key = ? ORDER BY id ASC",
                (user_key,),
            ).fetchall()
            return [r["symbol"] for r in rows]
        finally:
            conn.close()


def add_watchlist_symbol(user_key: str, symbol: str) -> list[str]:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            _ensure_wallet(conn, user_key)
            conn.execute(
                "INSERT OR IGNORE INTO watchlist_items (user_key, symbol, added_at) VALUES (?, ?, ?)",
                (user_key, symbol.upper(), _utc_now()),
            )
            conn.commit()
            # Idempotent schema migration for existing DB files
            existing_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "last_login_at" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_login_at TEXT")
            if "login_count" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN login_count INTEGER NOT NULL DEFAULT 0")
            if "last_ip" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_ip TEXT")
            conn.commit()
        finally:
            conn.close()
    return get_watchlist(user_key)


def remove_watchlist_symbol(user_key: str, symbol: str) -> list[str]:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                "DELETE FROM watchlist_items WHERE user_key = ? AND symbol = ?",
                (user_key, symbol.upper()),
            )
            conn.commit()
            # Idempotent schema migration for existing DB files
            existing_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "last_login_at" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_login_at TEXT")
            if "login_count" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN login_count INTEGER NOT NULL DEFAULT 0")
            if "last_ip" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_ip TEXT")
            conn.commit()
        finally:
            conn.close()
    return get_watchlist(user_key)


def upsert_asset(symbol: str, asset_type: str, data_source: str, last_price: float | None = None) -> None:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                """
                INSERT INTO assets (symbol, asset_type, data_source, last_price, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET
                    asset_type = excluded.asset_type,
                    data_source = excluded.data_source,
                    last_price = COALESCE(excluded.last_price, assets.last_price),
                    updated_at = excluded.updated_at
                """,
                (symbol.upper(), asset_type, data_source or "Unknown", last_price, _utc_now()),
            )
            conn.commit()
            # Idempotent schema migration for existing DB files
            existing_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "last_login_at" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_login_at TEXT")
            if "login_count" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN login_count INTEGER NOT NULL DEFAULT 0")
            if "last_ip" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_ip TEXT")
            conn.commit()
        finally:
            conn.close()


def log_forecast(
    symbol: str,
    interval: str,
    model_type: str,
    last_close: float,
    predicted_day7: float,
    hit_rate_pct: float | None = None,
) -> None:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                """
                INSERT INTO forecast_records (symbol, interval, model_type, last_close, predicted_day7, hit_rate_pct, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (symbol.upper(), interval, model_type, float(last_close), float(predicted_day7), hit_rate_pct, _utc_now()),
            )
            conn.commit()
            # Idempotent schema migration for existing DB files
            existing_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "last_login_at" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_login_at TEXT")
            if "login_count" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN login_count INTEGER NOT NULL DEFAULT 0")
            if "last_ip" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_ip TEXT")
            conn.commit()
        finally:
            conn.close()


def create_user(username: str, email: str, password_hash: str, role: str = 'analyst', ip_address: str = '127.0.0.1') -> tuple[dict | None, str | None]:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            now = _utc_now()
            cur = conn.execute(
                """
                INSERT INTO users (username, email, password_hash, role, created_at, last_login_at, login_count, last_ip)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (username, email.lower(), password_hash, role, now, now, ip_address[:64]),
            )
            conn.commit()
            user = conn.execute(
                "SELECT id, username, email, role, created_at, last_login_at, login_count, last_ip FROM users WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
            return dict(user), None
        except sqlite3.IntegrityError:
            return None, "Username or email is already registered."
        finally:
            conn.close()


def record_user_login(user_id: int, ip_address: str = '127.0.0.1') -> dict | None:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            now = _utc_now()
            conn.execute(
                """
                UPDATE users
                SET last_login_at = ?, login_count = COALESCE(login_count, 0) + 1, last_ip = ?
                WHERE id = ?
                """,
                (now, ip_address[:64], user_id),
            )
            conn.commit()
            row = conn.execute(
                "SELECT id, username, email, role, created_at, last_login_at, login_count, last_ip FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def list_all_users() -> list[dict]:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute(
                """
                SELECT id, username, email, role, created_at, last_login_at, login_count, last_ip
                FROM users
                ORDER BY id DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def update_user_role(user_id: int, new_role: str) -> tuple[dict | None, str | None]:
    if new_role not in ('analyst', 'admin'):
        return None, "Role must be 'analyst' or 'admin'."
    with _DB_LOCK:
        conn = _get_conn()
        try:
            cur = conn.execute("UPDATE users SET role = ? WHERE id = ?", (new_role, user_id))
            if cur.rowcount == 0:
                return None, "User not found."
            conn.commit()
            row = conn.execute(
                "SELECT id, username, email, role, created_at, last_login_at, login_count, last_ip FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            return (dict(row) if row else None), None
        finally:
            conn.close()


def ensure_default_admin(hash_fn) -> None:
    """Seed a default administrator account if no admin exists yet."""
    with _DB_LOCK:
        conn = _get_conn()
        try:
            existing = conn.execute("SELECT id FROM users WHERE role = 'admin' LIMIT 1").fetchone()
            if existing is not None:
                return
            username = os.environ.get('ADMIN_USERNAME', 'admin').strip() or 'admin'
            email = os.environ.get('ADMIN_EMAIL', 'admin@futurestocks.local').strip().lower()
            password = os.environ.get('ADMIN_PASSWORD', 'Admin@123')
            now = _utc_now()
            conn.execute(
                """
                INSERT OR IGNORE INTO users (username, email, password_hash, role, created_at, last_login_at, login_count, last_ip)
                VALUES (?, ?, ?, 'admin', ?, NULL, 0, 'system')
                """,
                (username, email, hash_fn(password), now),
            )
            conn.commit()
        finally:
            conn.close()


def create_password_reset(user_id: int, token_hash: str, ttl_seconds: int = 900) -> None:
    """Invalidate any active reset tokens for user_id and store a new hashed reset token."""
    import time as _time
    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                "UPDATE password_resets SET used = 1 WHERE user_id = ? AND used = 0",
                (user_id,),
            )
            conn.execute(
                """
                INSERT INTO password_resets (user_id, token_hash, expires_at, attempts, used, created_at)
                VALUES (?, ?, ?, 0, 0, ?)
                """,
                (user_id, token_hash, _time.time() + ttl_seconds, _utc_now()),
            )
            conn.commit()
        finally:
            conn.close()


def verify_and_consume_password_reset(user_id: int, token_hash: str, new_password_hash: str) -> tuple[bool, str]:
    """
    Verify a password reset token hash atomically (15-min TTL, max 5 attempts, single-use).
    Updates user password hash on success.
    """
    import time as _time
    import hmac as _hmac
    with _DB_LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                """
                SELECT id, token_hash, expires_at, attempts
                FROM password_resets
                WHERE user_id = ? AND used = 0
                ORDER BY id DESC
                LIMIT 1
                """,
                (user_id,),
            ).fetchone()
            if row is None:
                return False, "No active password reset request found. Please request a new code."

            if _time.time() > float(row["expires_at"]):
                conn.execute("UPDATE password_resets SET used = 1 WHERE id = ?", (row["id"],))
                conn.commit()
                return False, "Reset code has expired. Please request a new code."

            if int(row["attempts"]) >= 5:
                conn.execute("UPDATE password_resets SET used = 1 WHERE id = ?", (row["id"],))
                conn.commit()
                return False, "Too many failed reset attempts. Please request a new code."

            if not _hmac.compare_digest(row["token_hash"], token_hash):
                new_attempts = int(row["attempts"]) + 1
                burn = 1 if new_attempts >= 5 else 0
                conn.execute(
                    "UPDATE password_resets SET attempts = ?, used = ? WHERE id = ?",
                    (new_attempts, burn, row["id"]),
                )
                conn.commit()
                return False, "Invalid reset code."

            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (new_password_hash, user_id),
            )
            conn.execute("UPDATE password_resets SET used = 1 WHERE id = ?", (row["id"],))
            conn.commit()
            return True, "Password has been reset successfully."
        finally:
            conn.close()


def update_user_password(user_id: int, new_password_hash: str) -> None:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_password_hash, user_id))
            conn.commit()
        finally:
            conn.close()


def get_user_by_identifier(identifier: str) -> dict | None:
    ident = identifier.strip()
    with _DB_LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)",
                (ident, ident),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def get_user_by_id(user_id: int) -> dict | None:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT id, username, email, role, created_at, last_login_at, login_count, last_ip FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def log_security_event(
    event_type: str,
    actor: str = 'anonymous',
    ip_address: str = '127.0.0.1',
    detail: str = '',
    status: str = 'INFO',
) -> None:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                """
                INSERT INTO security_audit_logs (event_type, actor, ip_address, detail, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (event_type, actor[:80], ip_address[:64], detail[:300], status, _utc_now()),
            )
            conn.commit()
            # Idempotent schema migration for existing DB files
            existing_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "last_login_at" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_login_at TEXT")
            if "login_count" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN login_count INTEGER NOT NULL DEFAULT 0")
            if "last_ip" not in existing_cols:
                conn.execute("ALTER TABLE users ADD COLUMN last_ip TEXT")
            conn.commit()
        finally:
            conn.close()


def get_security_audit_logs(limit: int = 25) -> list[dict]:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute(
                "SELECT id, event_type, actor, ip_address, detail, status, created_at FROM security_audit_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def get_database_overview(user_key: str = 'guest', role: str = 'guest') -> dict:
    """
    Return database telemetry strictly scoped by CIA-RBAC role:
    - guest: zero table counts or user/trade records returned
    - analyst: only counts and records belonging to user_key (no other users' data)
    - admin: full system-wide table counts and recent records
    """
    if role == 'guest':
        return {
            "engine": "SQLite 3 (Relational ACID Store)",
            "db_file": "restricted",
            "size_kb": None,
            "table_counts": None,
            "recent_trades": [],
            "recent_forecasts": [],
            "tracked_assets": [],
            "rbac_restricted": True,
        }

    with _DB_LOCK:
        conn = _get_conn()
        try:
            if role == 'admin':
                tables = [
                    'users',
                    'assets',
                    'paper_wallets',
                    'paper_trades',
                    'watchlist_items',
                    'forecast_records',
                    'security_audit_logs',
                    'password_resets',
                ]
                counts = {tbl: conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0] for tbl in tables}
                recent_trades = conn.execute(
                    "SELECT * FROM paper_trades WHERE user_key = ? ORDER BY id DESC LIMIT 10",
                    (user_key,),
                ).fetchall()
                recent_forecasts = conn.execute(
                    "SELECT * FROM forecast_records ORDER BY id DESC LIMIT 10"
                ).fetchall()
                tracked_assets = conn.execute(
                    "SELECT symbol, asset_type, data_source, last_price, updated_at FROM assets ORDER BY updated_at DESC LIMIT 12"
                ).fetchall()
                size_kb = round(os.path.getsize(DB_PATH) / 1024.0, 2) if os.path.exists(DB_PATH) else 0.0
                return {
                    "engine": "SQLite 3 (Relational ACID Store)",
                    "db_file": os.path.basename(DB_PATH),
                    "size_kb": size_kb,
                    "table_counts": counts,
                    "recent_trades": [_format_trade_row(r) for r in recent_trades],
                    "recent_forecasts": [dict(r) for r in recent_forecasts],
                    "tracked_assets": [dict(r) for r in tracked_assets],
                    "rbac_restricted": False,
                }

            # Analyst: strictly scoped to own user_key only (zero visibility into other users)
            my_trades_count = conn.execute(
                "SELECT COUNT(*) FROM paper_trades WHERE user_key = ?", (user_key,)
            ).fetchone()[0]
            my_watchlist_count = conn.execute(
                "SELECT COUNT(*) FROM watchlist_items WHERE user_key = ?", (user_key,)
            ).fetchone()[0]
            my_recent_trades = conn.execute(
                "SELECT * FROM paper_trades WHERE user_key = ? ORDER BY id DESC LIMIT 10",
                (user_key,),
            ).fetchall()
            recent_forecasts = conn.execute(
                "SELECT * FROM forecast_records ORDER BY id DESC LIMIT 6"
            ).fetchall()
            tracked_assets = conn.execute(
                "SELECT symbol, asset_type, data_source, last_price, updated_at FROM assets ORDER BY updated_at DESC LIMIT 8"
            ).fetchall()
            return {
                "engine": "SQLite 3 (Relational ACID Store)",
                "db_file": "isolated-user-scope",
                "size_kb": None,
                "table_counts": {
                    "my_paper_trades": my_trades_count,
                    "my_watchlist_items": my_watchlist_count,
                    "recent_forecasts": len(recent_forecasts),
                    "tracked_assets": len(tracked_assets),
                },
                "recent_trades": [_format_trade_row(r) for r in my_recent_trades],
                "recent_forecasts": [dict(r) for r in recent_forecasts],
                "tracked_assets": [dict(r) for r in tracked_assets],
                "rbac_restricted": True,
            }
        finally:
            conn.close()
