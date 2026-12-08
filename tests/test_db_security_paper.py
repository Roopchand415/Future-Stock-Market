import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../backend')))

import numpy as np
import pandas as pd
import pytest

# Use isolated temporary SQLite database for tests
_TMP_DB = os.path.join(tempfile.gettempdir(), f"test_futurestocks_{os.getpid()}.db")
os.environ["DATABASE_PATH"] = _TMP_DB

import services.database as db_mod
from services.security import hash_password, verify_password, create_auth_token, verify_auth_token
from services.prediction import _train_sequence_fallback, predict_future_gru
from app import app


@pytest.fixture(autouse=True)
def clean_db():
    if os.path.exists(db_mod.DB_PATH):
        try:
            os.remove(db_mod.DB_PATH)
        except OSError:
            pass
    db_mod.init_db()
    yield


def _make_ohlcv(n=90):
    np.random.seed(7)
    dates = pd.date_range("2025-01-01", periods=n, freq="D").strftime("%Y-%m-%d")
    base = 100.0 + np.cumsum(np.random.randn(n) * 1.2)
    return pd.DataFrame({
        "Date": dates,
        "Open": base,
        "High": base + 1.5,
        "Low": base - 1.5,
        "Close": base + 0.2,
        "Volume": np.full(n, 2500.0),
    })


def test_password_hashing_and_token_verification():
    pw_hash = hash_password("SecurePass123")
    assert pw_hash.startswith("pbkdf2_sha256$")
    assert verify_password("SecurePass123", pw_hash) is True
    assert verify_password("WrongPass", pw_hash) is False

    token = create_auth_token(42, "roop", "analyst", ttl_seconds=300)
    claims = verify_auth_token(token)
    assert claims is not None
    assert claims["sub"] == 42
    assert claims["username"] == "roop"
    assert verify_auth_token(token + "tamper") is None


def test_auth_paper_trading_and_watchlist_db_persistence(monkeypatch):
    import app as app_module
    monkeypatch.setattr(
        app_module,
        "_fetch_single_live_price",
        lambda sym: {"BTC": 92500.0, "AAPL": 225.0}.get(sym, 100.0),
    )

    app.config["TESTING"] = True
    with app.test_client() as client:
        # 0. Unauthenticated visitors cannot access DB paper trading, watchlist, or DB counts (strict isolation)
        assert client.get("/api/paper/wallet").status_code == 401
        assert client.post("/api/paper/trade", json={"symbol": "BTC", "direction": "LONG", "amountUsd": 100}).status_code == 401
        assert client.get("/api/watchlist").status_code == 401
        guest_db = client.get("/api/database/overview").get_json()
        assert guest_db["rbac_restricted"] is True
        assert guest_db["table_counts"] is None

        # 1. Register User A (roopchand) and User B (rajesh)
        reg = client.post("/api/auth/register", json={
            "username": "roopchand",
            "email": "roop@example.com",
            "password": "Password123!"
        })
        assert reg.status_code == 201
        token = reg.get_json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        reg_b = client.post("/api/auth/register", json={
            "username": "rajesh",
            "email": "rajesh@example.com",
            "password": "Password123!"
        })
        assert reg_b.status_code == 201
        headers_b = {"Authorization": f"Bearer {reg_b.get_json()['token']}"}

        # 2. Price spoof attempt on Paper Trading is blocked (client sends $10 vs $92,500 live)
        spoof = client.post("/api/paper/trade", headers=headers, json={
            "symbol": "BTC", "direction": "LONG", "amountUsd": 1000, "entryPrice": 10.0
        })
        assert spoof.status_code == 400

        # 3. Open two paper trades for User A (BTC and AAPL) using authoritative prices
        r1 = client.post("/api/paper/trade", headers=headers, json={
            "symbol": "BTC", "direction": "LONG", "amountUsd": 2000, "entryPrice": 92500
        })
        assert r1.status_code == 201
        r2 = client.post("/api/paper/trade", headers=headers, json={
            "symbol": "AAPL", "direction": "LONG", "amountUsd": 1000, "entryPrice": 225
        })
        assert r2.status_code == 201

        # 4. Strict Cross-User Isolation: User B sees 0 trades & CANNOT close User A's trade (403 IDOR block)
        wallet_b = client.get("/api/paper/wallet", headers=headers_b).get_json()
        assert len(wallet_b["openTrades"]) == 0
        assert wallet_b["balance"] == 10000.0

        wallet_a = client.get("/api/paper/wallet", headers=headers).get_json()
        assert wallet_a["balance"] == 7000.0
        assert len(wallet_a["openTrades"]) == 2
        btc_trade_id = next(t["id"] for t in wallet_a["openTrades"] if t["symbol"] == "BTC")

        idor_res = client.post(f"/api/paper/trade/{btc_trade_id}/close", headers=headers_b, json={})
        assert idor_res.status_code == 403

        # 5. Multi-coin batch live prices endpoint & User A closing own trade
        prices_res = client.get("/api/prices?symbols=BTC,AAPL")
        assert prices_res.status_code == 200
        prices = prices_res.get_json()["prices"]
        assert prices["BTC"] == 92500.0
        assert prices["AAPL"] == 225.0

        close_res = client.post(f"/api/paper/trade/{btc_trade_id}/close", headers=headers, json={})
        assert close_res.status_code == 200
        closed_trade = close_res.get_json()["trade"]
        assert closed_trade["status"] == "CLOSED"

        # 6. Watchlist persistence (User A vs User B isolated)
        wl_add = client.post("/api/watchlist", headers=headers, json={"symbol": "MSFT"})
        assert wl_add.status_code == 200
        assert "MSFT" in wl_add.get_json()["watchlist"]
        assert "MSFT" not in client.get("/api/watchlist", headers=headers_b).get_json()["watchlist"]

        # 7. Database overview strictly scoped for analyst (no 'users' table count leaked!)
        db_res = client.get("/api/database/overview", headers=headers)
        assert db_res.status_code == 200
        db_json = db_res.get_json()
        assert db_json["rbac_restricted"] is True
        assert "users" not in db_json["table_counts"]
        assert db_json["table_counts"]["my_paper_trades"] == 2

        sec_res = client.get("/api/security/status", headers=headers)
        assert sec_res.status_code == 200
        sec_json = sec_res.get_json()
        assert len(sec_json["cia_controls"]) >= 6
        assert sec_json["rbac_restricted"] is True

        # Guest -> 401 on admin endpoint; Analyst -> 403 on admin endpoint
        assert client.get("/api/admin/users").status_code == 401
        assert client.get("/api/admin/users", headers=headers).status_code == 403

        # 8. Forgot Password -> Reset Password -> Login with New Password
        fp_res = client.post("/api/auth/forgot-password", json={"identifier": "roop@example.com"})
        assert fp_res.status_code == 200
        reset_code = fp_res.get_json()["demo_reset_code"]
        assert len(reset_code) == 6

        # Wrong reset code rejected
        bad_reset = client.post("/api/auth/reset-password", json={
            "identifier": "roopchand", "reset_code": "000000", "new_password": "NewPassword99!"
        })
        assert bad_reset.status_code == 400

        # Valid reset code updates password & old password stops working
        ok_reset = client.post("/api/auth/reset-password", json={
            "identifier": "roopchand", "reset_code": reset_code, "new_password": "NewPassword99!"
        })
        assert ok_reset.status_code == 200
        assert client.post("/api/auth/login", json={"identifier": "roopchand", "password": "Password123!"}).status_code == 401
        assert client.post("/api/auth/login", json={"identifier": "roopchand", "password": "NewPassword99!"}).status_code == 200

        # 9. Seed default admin, sign in as admin, verify user tracking & IDOR audit event
        db_mod.ensure_default_admin(hash_password)
        adm_login = client.post("/api/auth/login", json={"identifier": "admin", "password": "Admin@123"})
        assert adm_login.status_code == 200
        adm_headers = {"Authorization": f"Bearer {adm_login.get_json()['token']}"}

        users_res = client.get("/api/admin/users", headers=adm_headers)
        assert users_res.status_code == 200
        users_list = users_res.get_json()["users"]
        roop_rec = next(u for u in users_list if u["username"] == "roopchand")
        assert roop_rec["login_count"] >= 2
        assert roop_rec["last_login_at"] is not None

        adm_sec = client.get("/api/security/status", headers=adm_headers).get_json()
        assert adm_sec["rbac_restricted"] is False
        events = {l["event_type"] for l in adm_sec["audit_logs"]}
        assert "RBAC_ACCESS_DENIED" in events
        assert "IDOR_ATTEMPT_BLOCKED" in events
        assert "AUTH_PASSWORD_RESET_SUCCESS" in events


def test_gru_sequence_fallback_and_endpoint(monkeypatch):
    df = _make_ohlcv(90)
    # Verify non-PyTorch fallback produces valid dict & predictions (never a tuple)
    fb = _train_sequence_fallback(df, seq_len=15, horizon=7)
    assert isinstance(fb, dict)
    assert fb["is_fallback"] is False
    preds = predict_future_gru(fb, days=7)
    assert preds is not None and len(preds) == 7

    # Verify /api/predict/gru endpoint end-to-end with mocked market history
    import app as app_module
    monkeypatch.setattr(
        app_module,
        "get_market_history",
        lambda sym, interval="1d": (df.copy(), {"price": float(df["Close"].iloc[-1])}, {"name": sym}, "mock", False),
    )
    monkeypatch.setattr(
        app_module,
        "get_news_sentiment",
        lambda sym, is_crypto=False: {"score": 0.1, "label": "Bullish", "impact_direction": "Positive"},
    )

    app.config["TESTING"] = True
    with app.test_client() as client:
        res = client.get("/api/predict/gru?symbol=AAPL&interval=1d")
        assert res.status_code == 200
        data = res.get_json()
        assert len(data["predictions"]) == 7
        assert "date" in data["predictions"][0]
        assert "upper_95" in data["predictions"][0]
