import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../backend')))

import numpy as np
import pandas as pd
import pytest

from services.security import validate_symbol, validate_interval, SlidingWindowRateLimiter
from services.indicators import calculate_indicators, FEATURE_COLUMNS
from services.prediction import train_hybrid_ensemble, predict_future_lstm, calculate_backtest_metrics
from app import app


def _make_ohlcv(n=120):
    np.random.seed(42)
    dates = pd.date_range("2024-01-01", periods=n, freq="D").strftime("%Y-%m-%d")
    base = 100.0 + np.cumsum(np.random.randn(n) * 1.5)
    return pd.DataFrame({
        "Date": dates,
        "Open": base,
        "High": base + np.random.uniform(0.5, 2.0, n),
        "Low": base - np.random.uniform(0.5, 2.0, n),
        "Close": base + np.random.uniform(-0.5, 0.5, n),
        "Volume": np.random.uniform(1000, 5000, n)
    })


def test_symbol_validation_and_sanitization():
    assert validate_symbol(" aapl ") == "AAPL"
    assert validate_symbol("BTC-USD") == "BTC-USD"
    assert validate_symbol("GC=F") == "GC=F"
    for bad in ["", "../etc/passwd", "BTC;DROP", "<script>", "A" * 20]:
        with pytest.raises(ValueError):
            validate_symbol(bad)
    assert validate_interval("1h") == "1h"
    assert validate_interval("invalid") == "1d"


def test_rate_limiter_blocks_excess_requests():
    limiter = SlidingWindowRateLimiter()
    for _ in range(3):
        allowed, _ = limiter.is_allowed("test:127.0.0.1", max_requests=3, window_seconds=60)
        assert allowed is True
    allowed, retry_after = limiter.is_allowed("test:127.0.0.1", max_requests=3, window_seconds=60)
    assert allowed is False
    assert retry_after >= 1


def test_security_headers_and_bad_symbol_400():
    app.config["TESTING"] = True
    with app.test_client() as client:
        res = client.get("/health")
        assert res.status_code == 200
        assert res.headers.get("X-Content-Type-Options") == "nosniff"
        assert res.headers.get("X-Frame-Options") == "DENY"

        bad_res = client.get("/api/stock/INVALID$SYM")
        assert bad_res.status_code == 400


def test_lightweight_ensemble_and_new_features():
    df = _make_ohlcv(100)
    df_ind = calculate_indicators(df, drop_warmup=False)
    assert "Volume_ZScore" in df_ind.columns
    assert "Gap_Return" in df_ind.columns
    assert "Volume_ZScore" in FEATURE_COLUMNS
    assert "Gap_Return" in FEATURE_COLUMNS

    model_dict, _ = train_hybrid_ensemble(df)
    assert model_dict["is_fallback"] is False
    assert "df" not in model_dict  # Stripped for fast disk cache
    assert model_dict.get("lgbm") is not None
    assert model_dict.get("xgb") is not None

    preds = predict_future_lstm(model_dict, None, df, days=7)
    assert len(preds) == 7
    assert 0.0 <= model_dict.get("last_agreement_pct", -1) <= 100.0


def test_backtest_metrics_and_compare_endpoint(monkeypatch):
    df = _make_ohlcv(120)
    bt = calculate_backtest_metrics(df, model_type="lstm", symbol="TESTSYM", interval="1d")
    assert bt["insufficient_data"] is False
    assert bt["sharpe_ratio"] is not None
    assert bt["max_drawdown_pct"] >= 0.0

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
        res = client.get("/api/compare/AAPL?interval=1d")
        assert res.status_code == 200
        payload = res.get_json()
        assert payload["symbol"] == "AAPL"
        assert len(payload["models"]) >= 2

        chat_res = client.post("/api/chat", json={"message": "What is the RSI for BTC?", "symbol": "AAPL", "interval": "1d"})
        assert chat_res.status_code == 200
        chat_json = chat_res.get_json()
        assert chat_json["symbol"] == "BTC"
        assert "RSI" in chat_json["reply"]

        fb_res = client.post("/api/chat", json={"message": "too technical, explain simply", "symbol": "AAPL", "interval": "1d"})
        assert fb_res.status_code == 200
        assert "plain English" in fb_res.get_json()["reply"]

        edu_res = client.post("/api/chat", json={"message": "what is atr?", "symbol": "AAPL", "interval": "1d"})
        assert edu_res.status_code == 200
        assert "Average True Range" in edu_res.get_json()["reply"]


def test_market_status_crypto_vs_stock():
    from services.market_hours import get_market_status
    crypto_status = get_market_status("BTC", is_crypto=True)
    assert crypto_status["is_open"] is True
    assert crypto_status["asset_class"] == "crypto"

    stock_status = get_market_status("AAPL", is_crypto=False)
    assert stock_status["asset_class"] == "stock"
    assert stock_status["status"] in ("OPEN", "CLOSED")
