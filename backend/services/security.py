"""
security.py - Input Validation, Password Hashing, Signed Token Auth, Rate Limiting & HTTP Security Headers
Implements defense-in-depth CIA Triad security controls for the Flask API:
- Confidentiality: PBKDF2-HMAC-SHA256 password hashing, HMAC-SHA256 signed bearer tokens, strict CORS
- Integrity: Regex ticker validation, interval whitelisting, username/email validation, SQL parameterization
- Availability: Thread-safe sliding-window rate limiting per IP & endpoint bucket
"""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from collections import defaultdict, deque
from functools import wraps
from threading import Lock
from flask import request, jsonify

# Strict ticker/symbol pattern: 1-15 chars, uppercase letters, digits, ., -, =
_SYMBOL_RE = re.compile(r'^[A-Z0-9.\-=]{1,15}$')
_USERNAME_RE = re.compile(r'^[a-zA-Z0-9_.-]{3,30}$')
_EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
VALID_INTERVALS = frozenset({'1m', '5m', '15m', '1h', '1d'})

def _load_or_create_persistent_secret() -> str:
    """
    Resolve a stable signing secret so tokens survive server restarts and work
    across multiple serverless instances even when SECRET_KEY env var is unset.
    """
    env_secret = os.environ.get('SECRET_KEY', '').strip()
    if env_secret:
        return env_secret

    # Serverless fallback: deterministic across all containers of the same deployment
    if os.environ.get('VERCEL') or os.environ.get('AWS_LAMBDA_FUNCTION_NAME'):
        anchor = (
            os.environ.get('VERCEL_PROJECT_PRODUCTION_URL')
            or os.environ.get('VERCEL_URL')
            or 'futurestocks-serverless'
        )
        return hashlib.sha256(f"futurestocks-signing-key::{anchor}".encode('utf-8')).hexdigest()

    # Local/Railway persistent secret file inside backend/data/.secret_key
    data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))
    key_path = os.path.join(data_dir, '.secret_key')
    try:
        os.makedirs(data_dir, exist_ok=True)
        if os.path.exists(key_path):
            with open(key_path, 'r', encoding='utf-8') as f:
                saved = f.read().strip()
                if saved:
                    return saved
        generated = secrets.token_hex(32)
        with open(key_path, 'w', encoding='utf-8') as f:
            f.write(generated)
        return generated
    except OSError:
        return hashlib.sha256(os.path.abspath(__file__).encode('utf-8')).hexdigest()


_FALLBACK_SECRET = _load_or_create_persistent_secret()


def _get_signing_secret() -> bytes:
    secret = os.environ.get('SECRET_KEY', '').strip() or _FALLBACK_SECRET
    return secret.encode('utf-8')


def get_client_ip() -> str:
    return request.headers.get('X-Forwarded-For', request.remote_addr or '127.0.0.1').split(',')[0].strip()


def validate_symbol(raw_symbol: str) -> str:
    """
    Sanitize and validate a market ticker symbol.
    Raises ValueError if the symbol contains unexpected characters or length.
    """
    if not raw_symbol or not isinstance(raw_symbol, str):
        raise ValueError("Symbol is required.")
    cleaned = raw_symbol.strip().upper()
    if not _SYMBOL_RE.match(cleaned):
        raise ValueError("Invalid ticker symbol format.")
    return cleaned


def validate_interval(raw_interval: str) -> str:
    """Return a validated interval string, defaulting to '1d'."""
    if raw_interval in VALID_INTERVALS:
        return raw_interval
    return '1d'


def validate_username(raw_username: str) -> str:
    if not raw_username or not isinstance(raw_username, str):
        raise ValueError("Username is required.")
    cleaned = raw_username.strip()
    if not _USERNAME_RE.match(cleaned):
        raise ValueError("Username must be 3-30 characters (letters, digits, _, ., -).")
    return cleaned


def validate_email(raw_email: str) -> str:
    if not raw_email or not isinstance(raw_email, str):
        raise ValueError("Email is required.")
    cleaned = raw_email.strip().lower()
    if len(cleaned) > 120 or not _EMAIL_RE.match(cleaned):
        raise ValueError("Invalid email address.")
    return cleaned


def hash_password(password: str) -> str:
    """Hash password with a random 16-byte salt using PBKDF2-HMAC-SHA256 (120,000 iterations)."""
    if not password or len(password) < 6:
        raise ValueError("Password must be at least 6 characters.")
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), 120_000)
    return f"pbkdf2_sha256$120000${salt}${dk.hex()}"


def generate_reset_code() -> str:
    """Generate a cryptographically random 6-digit password reset code."""
    return str(100000 + secrets.randbelow(900000))


def hash_reset_code(code: str) -> str:
    """Hash reset code with SHA-256 + server secret pepper before storing in DB."""
    return hmac.new(_get_signing_secret(), code.strip().encode('utf-8'), hashlib.sha256).hexdigest()


def send_reset_email_if_configured(to_email: str, username: str, reset_code: str) -> bool:
    """Send password reset email via SMTP if SMTP_HOST / SMTP_USER / SMTP_PASS are configured."""
    smtp_host = os.environ.get('SMTP_HOST', '').strip()
    smtp_user = os.environ.get('SMTP_USER', '').strip()
    smtp_pass = os.environ.get('SMTP_PASS', '').strip()
    if not (smtp_host and smtp_user and smtp_pass):
        return False
    try:
        import smtplib
        from email.message import EmailMessage
        smtp_port = int(os.environ.get('SMTP_PORT', '587'))
        msg = EmailMessage()
        msg['Subject'] = 'FutureStocks Password Reset Code'
        msg['From'] = os.environ.get('SMTP_FROM', smtp_user)
        msg['To'] = to_email
        msg.set_content(
            f"Hello {username},\n\n"
            f"Your FutureStocks password reset code is: {reset_code}\n"
            "This code expires in 15 minutes and can only be used once.\n\n"
            "If you did not request this reset, please ignore this message."
        )
        with smtplib.SMTP(smtp_host, smtp_port, timeout=8) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True
    except Exception:
        return False


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        scheme, iters_str, salt, expected_hex = stored_hash.split('$', 3)
        if scheme != 'pbkdf2_sha256':
            return False
        dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), int(iters_str))
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def _b64url_decode(s: str) -> bytes:
    pad = '=' * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def create_auth_token(user_id: int, username: str, role: str = 'analyst', ttl_seconds: int = 86400) -> str:
    """Create a compact HMAC-SHA256 signed bearer token (JWT-style header.payload.sig)."""
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "FST"}).encode('utf-8'))
    payload = _b64url_encode(json.dumps({
        "sub": user_id,
        "username": username,
        "role": role,
        "iat": int(time.time()),
        "exp": int(time.time()) + ttl_seconds,
    }).encode('utf-8'))
    signing_input = f"{header}.{payload}".encode('ascii')
    sig = hmac.new(_get_signing_secret(), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def verify_auth_token(token: str) -> dict | None:
    """Verify HMAC signature and expiration; returns claims dict or None."""
    try:
        parts = token.strip().split('.')
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode('ascii')
        expected_sig = hmac.new(_get_signing_secret(), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        claims = json.loads(_b64url_decode(payload_b64).decode('utf-8'))
        if int(claims.get('exp', 0)) < int(time.time()):
            return None
        return claims
    except Exception:
        return None


def get_request_user_context() -> dict:
    """
    Resolve authenticated user from Authorization Bearer header if present.
    Falls back cleanly to guest workspace ('guest') when unauthenticated.
    """
    auth_header = request.headers.get('Authorization', '').strip()
    if auth_header.lower().startswith('bearer '):
        token = auth_header[7:].strip()
        claims = verify_auth_token(token)
        if claims and claims.get('sub') is not None:
            return {
                "authenticated": True,
                "user_id": int(claims["sub"]),
                "username": claims.get("username", "user"),
                "role": claims.get("role", "analyst"),
                "user_key": f"user:{claims['sub']}",
            }
    return {
        "authenticated": False,
        "user_id": None,
        "username": "guest",
        "role": "guest",
        "user_key": "guest",
    }


ROLE_PERMISSIONS = {
    "guest": {
        "level": 0,
        "permissions": [
            "View public market charts, technical indicators, and sentiment",
            "Browser-local watchlist only (zero database exposure)",
        ],
        "restricted": [
            "Database-persisted Paper Trading & Watchlist (Sign In required)",
            "Other users' profiles, trades, or database telemetry",
            "Registered user directory & system security audit logs",
        ],
    },
    "analyst": {
        "level": 1,
        "permissions": [
            "All guest capabilities + AI forecasting (Ensemble, Linear, GRU)",
            "Isolated personal SQLite Paper Trading wallet & watchlist",
            "Password reset / change password & view own audit events only",
        ],
        "restricted": [
            "Zero access to other users' wallets, trades, or profiles",
            "Registered user directory & system-wide security logs (Admin only)",
        ],
    },
    "admin": {
        "level": 2,
        "permissions": [
            "All analyst capabilities (own isolated wallet)",
            "View registered users directory, sign-in timestamps, counts & IPs",
            "Inspect system-wide SQLite telemetry & security audit logs",
            "Promote or demote user roles (analyst ↔ admin)",
        ],
        "restricted": [],
    },
}


def require_role(*allowed_roles):
    """
    CIA-aligned Role-Based Access Control (RBAC) decorator.
    - Returns 401 Unauthorized if no valid Bearer token is provided.
    - Returns 403 Forbidden and logs RBAC_ACCESS_DENIED if caller role is insufficient.
    """
    allowed_set = frozenset(allowed_roles)

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            ctx = get_request_user_context()
            ip = get_client_ip()
            if not ctx["authenticated"]:
                try:
                    from services.database import log_security_event
                    log_security_event(
                        "RBAC_UNAUTHENTICATED",
                        actor="guest",
                        ip_address=ip,
                        detail=f"Unauthenticated access blocked on {request.path}",
                        status="WARN",
                    )
                except Exception:
                    pass
                return jsonify({
                    "error": "Authentication required. Please sign in to access this resource.",
                    "required_roles": sorted(allowed_set),
                }), 401

            if ctx["role"] not in allowed_set:
                try:
                    from services.database import log_security_event
                    log_security_event(
                        "RBAC_ACCESS_DENIED",
                        actor=ctx["username"],
                        ip_address=ip,
                        detail=f"Role '{ctx['role']}' denied on {request.path} (needs {sorted(allowed_set)})",
                        status="WARN",
                    )
                except Exception:
                    pass
                return jsonify({
                    "error": f"Access denied (CIA-RBAC). Role '{ctx['role']}' lacks permission; requires {', '.join(sorted(allowed_set))}.",
                    "your_role": ctx["role"],
                    "required_roles": sorted(allowed_set),
                }), 403

            return fn(*args, **kwargs)
        return wrapper
    return decorator


def get_allowed_origins():
    """
    Read allowed CORS origins from ALLOWED_ORIGINS env var (comma-separated).
    Defaults to local dev origins plus Vercel deployment URLs when present.
    """
    env_origins = os.environ.get('ALLOWED_ORIGINS', '').strip()
    if env_origins:
        return [o.strip() for o in env_origins.split(',') if o.strip()]
    origins = [
        'http://localhost:5173',
        'http://127.0.0.1:5173',
        'http://localhost:5000',
        'http://127.0.0.1:5000',
    ]
    for env_key in ('VERCEL_URL', 'VERCEL_BRANCH_URL', 'VERCEL_PROJECT_PRODUCTION_URL'):
        host = os.environ.get(env_key, '').strip()
        if host:
            origins.append(host if host.startswith(('http://', 'https://')) else f'https://{host}')
    return origins


def apply_security_headers(response):
    """Attach standard HTTP security headers to every response."""
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    response.headers.setdefault('Permissions-Policy', 'geolocation=(), microphone=(), camera=()')
    response.headers.setdefault('X-XSS-Protection', '1; mode=block')
    if request.path.startswith('/api/auth') or request.path.startswith('/api/paper'):
        response.headers.setdefault('Cache-Control', 'no-store')
    return response


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by client IP + bucket."""

    def __init__(self):
        self._hits = defaultdict(deque)
        self._blocked_count = 0
        self._lock = Lock()

    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_requests:
                self._blocked_count += 1
                retry_after = max(1, int(q[0] + window_seconds - now) + 1)
                return False, retry_after
            q.append(now)
            return True, 0

    def stats(self) -> dict:
        with self._lock:
            return {
                "active_buckets": len(self._hits),
                "total_blocked_requests": self._blocked_count,
            }


rate_limiter = SlidingWindowRateLimiter()


def rate_limit(max_requests: int = 30, window_seconds: int = 60, bucket: str = 'default'):
    """Flask route decorator enforcing per-IP sliding-window rate limits."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            from flask import current_app
            if current_app.config.get('TESTING'):
                return fn(*args, **kwargs)

            client_ip = get_client_ip()
            key = f"{bucket}:{client_ip}"
            allowed, retry_after = rate_limiter.is_allowed(key, max_requests, window_seconds)
            if not allowed:
                try:
                    from services.database import log_security_event
                    log_security_event(
                        "RATE_LIMIT_BLOCKED",
                        actor="anonymous",
                        ip_address=client_ip,
                        detail=f"Bucket '{bucket}' exceeded ({max_requests}/{window_seconds}s)",
                        status="WARN",
                    )
                except Exception:
                    pass
                resp = jsonify({
                    "error": "Rate limit exceeded. Please wait before retrying.",
                    "retry_after_seconds": retry_after
                })
                resp.status_code = 429
                resp.headers['Retry-After'] = str(retry_after)
                return resp
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def get_security_controls_summary() -> dict:
    """Return active CIA Triad security controls and rate-limiter telemetry."""
    return {
        "cia_controls": [
            {
                "dimension": "Confidentiality",
                "control": "PBKDF2-HMAC-SHA256 Password Hashing",
                "detail": "120,000 iterations with per-user 16-byte cryptographic salt & constant-time compare",
                "status": "ACTIVE",
            },
            {
                "dimension": "Confidentiality",
                "control": "HMAC-SHA256 Signed Bearer Tokens",
                "detail": "24h expiring signed session tokens isolating user wallets & watchlists",
                "status": "ACTIVE",
            },
            {
                "dimension": "Confidentiality",
                "control": "CIA Role-Based Access Control (RBAC)",
                "detail": "3-tier role enforcement (guest / analyst / admin) via @require_role protecting user directory, audit logs & DB admin",
                "status": "ACTIVE",
            },
            {
                "dimension": "Confidentiality",
                "control": "Strict Origin CORS & No-Store Auth Headers",
                "detail": f"Restricted to {len(get_allowed_origins())} configured origin(s)",
                "status": "ACTIVE",
            },
            {
                "dimension": "Integrity",
                "control": "Strict Input Validation & Parameterized SQL",
                "detail": "Regex ticker sanitization (^[A-Z0-9.\\-=]{1,15}$), interval allowlist, SQLite placeholders",
                "status": "ACTIVE",
            },
            {
                "dimension": "Integrity",
                "control": "HTTP Security Headers",
                "detail": "X-Content-Type-Options: nosniff, X-Frame-Options: DENY, Referrer-Policy, Permissions-Policy",
                "status": "ACTIVE",
            },
            {
                "dimension": "Availability",
                "control": "Sliding-Window Rate Limiter & Provider Fallback",
                "detail": "Per-IP bucket throttling + multi-provider data fallback (Binance/CoinGecko/yfinance)",
                "status": "ACTIVE",
            },
        ],
        "rate_limiter": rate_limiter.stats(),
        "allowed_origins": get_allowed_origins(),
        "rbac_matrix": ROLE_PERMISSIONS,
        "secret_key_configured": bool(os.environ.get('SECRET_KEY', '').strip()),
    }
