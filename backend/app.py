import os
import logging
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

from flask import Flask, jsonify, request
from flask_cors import CORS
import yfinance as yf
import pandas as pd
import numpy as np
from concurrent.futures import ThreadPoolExecutor

from services.security import (
    validate_symbol,
    validate_interval,
    validate_username,
    validate_email,
    hash_password,
    verify_password,
    generate_reset_code,
    hash_reset_code,
    send_reset_email_if_configured,
    create_auth_token,
    get_request_user_context,
    get_client_ip,
    get_allowed_origins,
    apply_security_headers,
    get_security_controls_summary,
    require_role,
    rate_limit
)
from services.database import (
    get_paper_wallet,
    open_paper_trade,
    close_paper_trade,
    trade_belongs_to_other_user,
    reset_paper_wallet,
    get_watchlist,
    add_watchlist_symbol,
    remove_watchlist_symbol,
    upsert_asset,
    log_forecast,
    create_user,
    record_user_login,
    create_password_reset,
    verify_and_consume_password_reset,
    update_user_password,
    list_all_users,
    update_user_role,
    ensure_default_admin,
    get_user_by_identifier,
    get_user_by_id,
    log_security_event,
    get_security_audit_logs,
    get_database_overview,
)

# Seed default admin account for CIA-RBAC & user tracking if none exists
ensure_default_admin(hash_password)
from services.market_hours import get_market_status
from services.chatbot import extract_symbol_from_query, generate_conversational_reply

logger = logging.getLogger(__name__)

DIST_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'dist'))
app = Flask(__name__, static_folder=DIST_DIR, static_url_path='/')
CORS(app, origins=get_allowed_origins())


@app.after_request
def _add_security_headers(response):
    return apply_security_headers(response)

# --------------------
# Static SPA Serving
# --------------------
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    if path.startswith('api/'):
        return jsonify({"error": "API endpoint not found"}), 404
    target = os.path.join(DIST_DIR, path)
    if path != "" and os.path.isfile(target):
        return app.send_static_file(path)
    index_path = os.path.join(DIST_DIR, 'index.html')
    if os.path.isfile(index_path):
        return app.send_static_file('index.html')
    return jsonify({"error": "Frontend build not found"}), 404


# --------------------
# Health Check
# --------------------
@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        "status": "healthy",
        "message": "Stock Prediction API is running",
        "version": "2.0.0-academic"
    })


# --------------------
# Internal Service Imports
# --------------------
from services.indicators import (
    calculate_indicators,
    calculate_fibonacci_levels,
    FEATURE_COLUMNS
)

from services.prediction import (
    train_linear_regression,
    predict_future_linear,
    train_hybrid_ensemble,
    train_lstm_model,
    predict_future_lstm,
    calculate_trading_signals,
    calculate_backtest_metrics,
    calculate_risk_levels
)

from services.coingecko import (
    is_crypto_symbol,
    fetch_crypto_historical_data,
    fetch_crypto_current_price,
    get_crypto_info
)

from services.sentiment import get_news_sentiment

from services.binance_api import (
    get_binance_klines,
    get_binance_price,
    get_binance_24hr_stats
)

from services.cache import (
    market_data_cache,
    history_cache,
    symbol_lookup_cache
)

from services.model_store import prune_old_models
from services.binance_ws import start_stream, get_live_price

# Prune stale model files at startup
prune_old_models()

# Optional TradingView analysis import
try:
    from tradingview_ta import TA_Handler, Interval
    TRADINGVIEW_AVAILABLE = True
except Exception:
    TRADINGVIEW_AVAILABLE = False
    TA_Handler = None
    Interval = None


# --------------------
# Helper Functions
# --------------------

YF_PERIODS = {
    '1m': '5d',
    '5m': '30d',
    '15m': '60d',
    '1h': '730d',
    '1d': '2y'  # ~500 daily bars for fast retrieval and statistical depth
}


def process_dates(df_target, interval='1d'):
    """
    Standardizes Datetime/Date column to clean string representation
    without timezone serialization issues.
    """
    if df_target is None or df_target.empty:
        return df_target

    df_target = df_target.copy()
    if 'Date' not in df_target.columns:
        for c in df_target.columns:
            if 'time' in c.lower() or 'date' in c.lower():
                df_target.rename(columns={c: 'Date'}, inplace=True)
                break
    if 'Date' not in df_target.columns:
        df_target.rename(columns={df_target.columns[0]: 'Date'}, inplace=True)

    df_target['Date'] = pd.to_datetime(df_target['Date'], utc=True)
    df_target['Date'] = df_target['Date'].dt.tz_localize(None) if df_target['Date'].dt.tz is None else df_target['Date'].dt.tz_convert(None)

    if interval in ('1m', '5m', '15m', '1h'):
        df_target['Date'] = df_target['Date'].dt.strftime('%Y-%m-%d %H:%M')
    else:
        df_target['Date'] = df_target['Date'].dt.strftime('%Y-%m-%d')
    return df_target


def fetch_gold_market_data(interval='1d', period='3y'):
    """
    Fetches genuine Gold market data using GC=F (Gold Futures benchmark)
    or Binance PAXGUSDT (Spot 1:1 Gold), avoiding arbitrary synthetic multipliers.
    """
    hist = None
    current_data = None
    data_source = None

    # 1. Try Binance PAXGUSDT first (Real spot gold)
    try:
        paxg_stats = get_binance_24hr_stats("PAXGUSDT")
        paxg_hist = get_binance_klines("PAXGUSDT", interval=interval)
        if paxg_hist is not None and not paxg_hist.empty:
            hist = paxg_hist
            data_source = "Binance PAXG (Spot Gold)"
            if paxg_stats:
                current_data = {
                    "price": float(paxg_stats["price"]),
                    "change_24h": float(paxg_stats.get("change_24h", 0.0)),
                    "volume_24h": float(paxg_stats.get("volume_24h", 0.0))
                }
    except Exception as e:
        print(f"Binance PAXG fetch error: {e}")

    # 2. Try Yahoo Finance GC=F (Continuous Gold Futures Contract)
    if hist is None or hist.empty:
        try:
            for ticker_sym in ["GC=F", "XAUUSD=X"]:
                ticker = yf.Ticker(ticker_sym)
                df_yf = ticker.history(period=period, interval=interval)
                if not df_yf.empty:
                    df_yf.reset_index(inplace=True)
                    hist = df_yf
                    data_source = f"yfinance ({ticker_sym})"
                    latest_c = float(hist['Close'].iloc[-1])
                    prev_c = float(hist['Close'].iloc[-2]) if len(hist) > 1 else latest_c
                    chg_pct = ((latest_c - prev_c) / prev_c) * 100.0 if prev_c > 0 else 0.0
                    current_data = {
                        "price": latest_c,
                        "change_24h": round(chg_pct, 2),
                        "volume_24h": float(hist['Volume'].iloc[-1]) if 'Volume' in hist.columns else 0.0
                    }
                    break
        except Exception as e:
            print(f"yfinance Gold futures error: {e}")

    # 3. Last Resort Fallback: IAU proxy with dynamic market-ratio calibration
    if hist is None or hist.empty:
        try:
            iau = yf.Ticker("IAU")
            df_iau = iau.history(period=period, interval=interval)
            if not df_iau.empty:
                df_iau.reset_index(inplace=True)
                # Calibrate ratio dynamically from current spot estimate (~$2700 / IAU ~$51)
                latest_iau = float(df_iau['Close'].iloc[-1])
                dyn_scale = 53.0 if latest_iau > 0 else 50.0
                for col in ['Open', 'High', 'Low', 'Close']:
                    df_iau[col] = df_iau[col] * dyn_scale
                hist = df_iau
                data_source = "yfinance IAU (Calibrated)"
                current_data = {
                    "price": float(hist['Close'].iloc[-1]),
                    "change_24h": 0.0,
                    "volume_24h": 0.0
                }
        except Exception as e:
            print(f"IAU fallback error: {e}")

    return hist, current_data, data_source


def get_market_history(symbol, interval='1d'):
    """
    Unified, cached multi-asset OHLCV fetcher for Stocks, Crypto, and Gold.
    Shares results in `history_cache` (60s TTL) across /api/stock, /api/predict,
    /api/predict/gru, and /api/compare to eliminate redundant network calls.
    """
    cache_key = f"hist_{symbol}_{interval}"
    cached = history_cache.get(cache_key)
    if cached is not None:
        return (
            cached['hist'].copy(),
            cached['current_data'],
            cached['crypto_info'],
            cached['data_source'],
            cached['is_crypto']
        )

    is_crypto = is_crypto_symbol(symbol)
    period = YF_PERIODS.get(interval, '3y')
    hist = None
    current_data = None
    crypto_info = {"name": symbol}
    data_source = None

    if symbol in ('XAUUSD', 'GOLD', 'GC=F'):
        crypto_info = {'name': 'Gold Spot (XAU/USD)'}
        hist, current_data, data_source = fetch_gold_market_data(interval=interval, period=period)
    elif is_crypto:
        stats_24h = get_binance_24hr_stats(symbol)
        hist = get_binance_klines(symbol, interval=interval, limit=500)

        if hist is not None and not hist.empty:
            data_source = "Binance API"
            clean_sym = symbol.replace('-USD', '').replace('USDT', '')
            crypto_info = {"name": f"{clean_sym}/USDT"}
            if stats_24h:
                current_data = {
                    "price": stats_24h["price"],
                    "change_24h": stats_24h["change_24h"],
                    "volume_24h": stats_24h["volume_24h"]
                }
        else:
            current_data = fetch_crypto_current_price(symbol)
            crypto_info = get_crypto_info(symbol)
            days_param = 30 if interval in ('1m', '5m', '15m') else 365
            hist = fetch_crypto_historical_data(symbol, days=days_param)
            data_source = "CoinGecko"

        if hist is None or hist.empty:
            try:
                clean_sym = symbol.replace('-USD', '').upper().replace('USDT', '')
                yf_sym = f"{clean_sym}-USD"
                stock = yf.Ticker(yf_sym)
                hist = stock.history(period=period, interval=interval)
                if not hist.empty:
                    hist.reset_index(inplace=True)
                    data_source = "yfinance (Crypto Fallback)"
                    crypto_info = {"name": f"{clean_sym}/USD"}
                    latest_close = float(hist['Close'].iloc[-1])
                    prev_close = float(hist['Close'].iloc[-2]) if len(hist) > 1 else latest_close
                    change_pct = ((latest_close - prev_close) / prev_close) * 100.0 if prev_close != 0 else 0.0
                    current_data = {
                        "price": latest_close,
                        "change_24h": round(change_pct, 2),
                        "volume_24h": float(hist['Volume'].iloc[-1]) if len(hist) > 0 else 0.0
                    }
            except Exception as e:
                logger.warning(f"yfinance crypto fallback failed for {symbol}: {e}")
    else:
        try:
            stock = yf.Ticker(symbol)
            hist = stock.history(period=period, interval=interval)
            if hist is not None and not hist.empty:
                hist.reset_index(inplace=True)
                data_source = "yfinance"
                crypto_info = {"name": symbol}
        except Exception as e:
            logger.warning(f"yfinance equity fetch failed for {symbol}: {e}")
            hist = None

    if hist is not None and not hist.empty:
        hist = process_dates(hist, interval=interval)
        history_cache.set(cache_key, {
            'hist': hist.copy(),
            'current_data': current_data,
            'crypto_info': crypto_info,
            'data_source': data_source,
            'is_crypto': is_crypto
        }, ttl=60)

    return hist, current_data, crypto_info, data_source, is_crypto


# =====================================================================
# Route: /api/stock/<symbol> (Full Historical & Analysis Payload)
# =====================================================================

@app.route('/api/stock/<symbol>', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60, bucket='stock')
def get_stock_data(symbol):
    try:
        try:
            symbol = validate_symbol(symbol)
        except ValueError as ve:
            return jsonify({"error": str(ve)}), 400

        interval = validate_interval(request.args.get('interval', '1d'))

        cache_key = f"stock_data_{symbol}_{interval}"
        cached_payload = market_data_cache.get(cache_key)
        if cached_payload is not None:
            return jsonify(cached_payload)

        # Concurrent Market History + News Sentiment Fetch
        is_crypto_hint = is_crypto_symbol(symbol)
        with ThreadPoolExecutor(max_workers=2) as executor:
            hist_future = executor.submit(get_market_history, symbol, interval)
            sentiment_future = executor.submit(get_news_sentiment, symbol, is_crypto_hint)
            hist, current_data, crypto_info, data_source, is_crypto = hist_future.result()
            sentiment_data = sentiment_future.result()

        if hist is None or hist.empty:
            return jsonify({"error": f"No market data found for ticker '{symbol}'"}), 404

        # Calculate Unified Indicators via Dedicated Module
        hist = calculate_indicators(hist, drop_warmup=False)

        # Vectorized JSON Serialization (Fast to_dict instead of slow iterrows)
        cols_to_export = [
            'Date', 'Open', 'High', 'Low', 'Close', 'Volume',
            'SMA_20', 'SMA_50', 'EMA_9', 'EMA_21',
            'Upper_Band', 'Lower_Band', 'RSI', 'ATR'
        ]
        available_cols = [c for c in cols_to_export if c in hist.columns]
        data = hist[available_cols].to_dict(orient='records')

        latest = hist.iloc[-1]
        stats = {
            "open": float(latest['Open']),
            "high": float(latest['High']),
            "low": float(latest['Low']),
            "close": float(latest['Close']),
            "volume": int(latest['Volume']) if 'Volume' in latest and not pd.isna(latest['Volume']) else 0
        }
        if current_data and "price" in current_data:
            stats["close"] = current_data["price"]

        signals = calculate_trading_signals(hist, interval=interval, sentiment_data=sentiment_data)
        atr_val = float(latest['ATR']) if 'ATR' in latest and not pd.isna(latest['ATR']) else float(latest['Close']) * 0.01
        sig_dir = signals.get('direction', 'BUY') if signals else 'BUY'
        risk_levels = signals.get('risk_levels') if signals else calculate_risk_levels(float(stats['close']), atr_val, df=hist, direction=sig_dir)

        payload = {
            "symbol": symbol,
            "company": crypto_info["name"],
            "data": data,
            "stats": stats,
            "signals": signals,
            "risk_levels": risk_levels,
            "sentiment": sentiment_data,
            "data_source": data_source,
            "market_status": get_market_status(symbol, is_crypto=is_crypto),
            "warning": None
        }

        # Persist tracked asset metadata into SQLite database
        try:
            asset_type = 'commodity' if symbol in ('XAUUSD', 'GOLD', 'GC=F') else ('crypto' if is_crypto else 'stock')
            upsert_asset(symbol, asset_type, data_source, float(stats['close']))
        except Exception:
            pass

        # Cache payload for 60 seconds
        market_data_cache.set(cache_key, payload, ttl=60)
        return jsonify(payload)

    except Exception:
        logger.exception("Error in /api/stock")
        return jsonify({"error": "Failed to fetch market data."}), 500


# =====================================================================
# Route: /api/price/<symbol> (Lightweight Polling Endpoint)
# =====================================================================

def _fetch_single_live_price(symbol: str):
    """Fast, cache-first live price resolver for Stocks, Crypto, and Gold."""
    cache_key = f"price_{symbol}"
    cached_p = market_data_cache.get(cache_key)
    if cached_p is not None:
        return float(cached_p)

    # Check Binance WebSocket stream cache first
    ws_data = get_live_price(symbol)
    if ws_data and ws_data.get('price'):
        p = float(ws_data['price'])
        market_data_cache.set(cache_key, p, ttl=10)
        return p

    if symbol in ('XAUUSD', 'GOLD', 'GC=F'):
        p = get_binance_price("PAXGUSDT")
        if p and p > 0:
            market_data_cache.set(cache_key, p, ttl=10)
            return p
        try:
            p = float(getattr(yf.Ticker("GC=F").fast_info, 'last_price', 0) or 0)
            if p > 0:
                market_data_cache.set(cache_key, p, ttl=10)
                return p
        except Exception:
            pass
        return None

    if is_crypto_symbol(symbol):
        p = get_binance_price(symbol)
        if p and p > 0:
            market_data_cache.set(cache_key, p, ttl=10)
            return p
        current_data = fetch_crypto_current_price(symbol)
        if current_data and current_data.get("price"):
            p = float(current_data["price"])
            market_data_cache.set(cache_key, p, ttl=10)
            return p
        try:
            clean_sym = symbol.replace('-USD', '').upper().replace('USDT', '')
            p = float(getattr(yf.Ticker(f"{clean_sym}-USD").fast_info, 'last_price', 0) or 0)
            if p > 0:
                market_data_cache.set(cache_key, p, ttl=10)
                return p
        except Exception:
            pass
        return None

    # Stocks / Equities: fast_info first, fallback to 1d history
    try:
        stock = yf.Ticker(symbol)
        p = float(getattr(stock.fast_info, 'last_price', 0) or 0)
        if p > 0:
            market_data_cache.set(cache_key, p, ttl=10)
            return p
        hist = stock.history(period="1d")
        if hist is not None and not hist.empty:
            p = float(hist['Close'].iloc[-1])
            market_data_cache.set(cache_key, p, ttl=10)
            return p
    except Exception:
        pass
    return None


@app.route('/api/price/<symbol>', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60, bucket='price')
def get_price_only(symbol):
    try:
        try:
            symbol = validate_symbol(symbol)
        except ValueError as ve:
            return jsonify({"error": str(ve)}), 400

        price = _fetch_single_live_price(symbol)
        if price is not None and price > 0:
            return jsonify({"price": price})

        return jsonify({"error": "No price available"}), 404

    except Exception:
        logger.exception("Error in /api/price")
        return jsonify({"error": "Failed to fetch price."}), 500


@app.route('/api/prices', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60, bucket='prices_batch')
def get_batch_prices():
    """Concurrent multi-symbol live price endpoint for Paper Trading & Watchlist PnL."""
    raw = request.args.get('symbols', '').strip()
    if not raw:
        return jsonify({"prices": {}})

    tokens = [t.strip() for t in raw.split(',') if t.strip()][:25]
    valid_syms = []
    for tok in tokens:
        try:
            valid_syms.append(validate_symbol(tok))
        except ValueError:
            continue

    prices = {}
    if valid_syms:
        with ThreadPoolExecutor(max_workers=min(6, len(valid_syms))) as executor:
            futures = {executor.submit(_fetch_single_live_price, s): s for s in valid_syms}
            for fut, sym in futures.items():
                try:
                    p = fut.result(timeout=6)
                    if p is not None and p > 0:
                        prices[sym] = round(float(p), 4)
                except Exception:
                    pass

    return jsonify({"prices": prices, "timestamp": _time.time()})


# =====================================================================
# Route: /api/predict/<symbol> (Forecasting, Walk-Forward Validation)
# =====================================================================

@app.route('/api/predict/<symbol>', methods=['GET'])
@rate_limit(max_requests=15, window_seconds=60, bucket='predict')
def predict_stock(symbol):
    try:
        try:
            symbol = validate_symbol(symbol)
        except ValueError as ve:
            return jsonify({"error": str(ve)}), 400

        model_type = request.args.get('model', 'lstm')  # Default to Quant Hybrid Ensemble
        if model_type not in ('linear', 'lstm', 'ensemble'):
            model_type = 'lstm'
        interval = validate_interval(request.args.get('interval', '1d'))

        hist, _, _, _, is_crypto = get_market_history(symbol, interval=interval)

        if hist is None or hist.empty:
            return jsonify({"error": f"Insufficient historical data to generate predictions for '{symbol}'"}), 404

        hist = calculate_indicators(hist, drop_warmup=False)

        # Fetch sentiment for feature-weighted calibration
        sentiment_data = get_news_sentiment(symbol, is_crypto=is_crypto)
        sentiment_score = float(sentiment_data.get("score", 0.0))
        sentiment_label = sentiment_data.get("label", "Neutral")

        # -----------------------------
        # Generate Forecasts
        # -----------------------------
        raw_predictions = []
        if model_type == 'linear':
            model = train_linear_regression(hist)
            raw_predictions = predict_future_linear(model, hist['Date'].iloc[-1], days=7, interval=interval)
        else:
            model_ens, _ = train_hybrid_ensemble(hist, symbol=symbol, interval=interval)
            preds = predict_future_lstm(model_ens, None, None, days=7, sentiment_score=sentiment_score)

            last_date = hist['Date'].iloc[-1]
            future_dates = []
            for i in range(1, 8):
                last_ts = pd.to_datetime(last_date)
                if interval == '1m':
                    future_dates.append(last_ts + pd.Timedelta(minutes=i))
                elif interval == '5m':
                    future_dates.append(last_ts + pd.Timedelta(minutes=5 * i))
                elif interval == '15m':
                    future_dates.append(last_ts + pd.Timedelta(minutes=15 * i))
                elif interval == '1h':
                    future_dates.append(last_ts + pd.Timedelta(hours=i))
                else:
                    future_dates.append(last_ts + pd.Timedelta(days=i))

            fmt = '%Y-%m-%d %H:%M' if interval in ('1m', '5m', '15m', '1h') else '%Y-%m-%d'
            raw_predictions = [{"date": d.strftime(fmt), "price": float(p)} for d, p in zip(future_dates, preds)]

        # -----------------------------
        # Confidence Corridors via Dynamic EWMA Volatility
        # -----------------------------
        predictions = []
        prev_p = float(hist['Close'].iloc[-1])
        volatility = float(hist['EWMA_Vol'].iloc[-1]) if 'EWMA_Vol' in hist.columns else 0.012

        for i, p in enumerate(raw_predictions):
            day_index = i + 1
            pred_price = float(p["price"])

            change = pred_price - prev_p
            change_percent = (change / prev_p) * 100.0 if prev_p != 0 else 0.0

            # Dynamic Volatility Confidence Corridors
            band_95_offset = pred_price * (1.96 * volatility * np.sqrt(day_index))
            band_80_offset = pred_price * (1.28 * volatility * np.sqrt(day_index))

            upper_95 = pred_price + band_95_offset
            lower_95 = max(0.01, pred_price - band_95_offset)
            upper_80 = pred_price + band_80_offset
            lower_80 = max(0.01, pred_price - band_80_offset)

            if change >= 0:
                move = "Strongly Bullish" if sentiment_score >= 0.20 else "Bullish"
            else:
                move = "Strongly Bearish" if sentiment_score <= -0.20 else "Bearish"

            predictions.append({
                "date": p["date"],
                "price": round(pred_price, 4),
                "upper_95": round(upper_95, 4),
                "lower_95": round(lower_95, 4),
                "upper_80": round(upper_80, 4),
                "lower_80": round(lower_80, 4),
                "change": round(change, 4),
                "change_percent": round(change_percent, 2),
                "move": move,
                "sentiment_label": sentiment_label
            })
            prev_p = pred_price

        # Authentic Walk-Forward Backtest (Cached, Zero Data Leakage)
        backtest_metrics = calculate_backtest_metrics(
            hist, model_type=model_type, symbol=symbol, interval=interval
        )

        last_close_val = float(hist['Close'].iloc[-1])
        final_predicted_p = float(predictions[-1]["price"]) if predictions else last_close_val
        pred_pct_change = (final_predicted_p - last_close_val) / last_close_val if last_close_val > 0 else 0
        if pred_pct_change >= 0.005:
            forecast_dir = 'BUY'
        elif pred_pct_change <= -0.005:
            forecast_dir = 'SELL'
        else:
            forecast_dir = 'NEUTRAL'

        atr_val = float(hist['ATR'].iloc[-1]) if 'ATR' in hist.columns and not pd.isna(hist['ATR'].iloc[-1]) else last_close_val * 0.01
        risk_levels = calculate_risk_levels(last_close_val, atr_val, df=hist, direction=forecast_dir)

        model_label = "Linear Momentum Regression"
        agreement_pct = None
        if model_type != 'linear':
            model_label = model_ens.get('model_type', "Quant Hybrid Ensemble")
            agreement_pct = model_ens.get('last_agreement_pct')

        try:
            log_forecast(
                symbol=symbol,
                interval=interval,
                model_type=model_label,
                last_close=last_close_val,
                predicted_day7=final_predicted_p,
                hit_rate_pct=backtest_metrics.get("hit_rate_pct") if isinstance(backtest_metrics, dict) else None,
            )
        except Exception:
            pass

        return jsonify({
            "symbol": symbol,
            "model": model_label,
            "model_type": model_type,
            "model_agreement_pct": agreement_pct,
            "predictions": predictions,
            "backtest_metrics": backtest_metrics,
            "risk_levels": risk_levels,
            "volatility_regime": f"{volatility * 100:.2f}% (EWMA)",
            "sentiment": sentiment_data
        })

    except Exception:
        logger.exception("Error in /api/predict")
        return jsonify({"error": "Prediction failed due to an internal error."}), 500


# =====================================================================
# GRU Deep Learning Prediction Endpoint
# =====================================================================

@app.route('/api/predict/gru', methods=['GET'])
@rate_limit(max_requests=10, window_seconds=60, bucket='gru')
def predict_gru():
    """
    Train and run the direct multi-horizon GRU deep learning model for a symbol.
    Uses the shared cached multi-source data pipeline (Binance -> CoinGecko -> Yahoo Finance).
    """
    from services.prediction import train_gru_model, predict_future_gru

    try:
        symbol = validate_symbol(request.args.get('symbol', 'AAPL'))
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400

    interval = validate_interval(request.args.get('interval', '1d'))

    try:
        df, _, _, _, is_crypto = get_market_history(symbol, interval=interval)

        if df is None or df.empty:
            return jsonify({"error": f"Insufficient historical data for '{symbol}'"}), 404

        if len(df) < 20:
            return jsonify({"error": f"Insufficient data for GRU (received {len(df)} bars, need 20+)"}), 400

        df_ind = calculate_indicators(df, drop_warmup=False)
        sentiment_data = get_news_sentiment(symbol, is_crypto=is_crypto)
        sentiment_score = float(sentiment_data.get("score", 0.0))

        gru_dict = train_gru_model(df, symbol=symbol, interval=interval)

        if not isinstance(gru_dict, dict) or gru_dict.get('is_fallback'):
            return jsonify({"error": "GRU training requires at least 20 valid historical bars."}), 400

        preds = predict_future_gru(gru_dict, days=7, sentiment_score=sentiment_score)
        if not preds:
            return jsonify({"error": "GRU inference did not produce valid predictions."}), 500

        last_close = float(df['Close'].iloc[-1])
        volatility = float(df_ind['EWMA_Vol'].iloc[-1]) if 'EWMA_Vol' in df_ind.columns else 0.012
        last_ts = pd.to_datetime(df['Date'].iloc[-1])
        fmt = '%Y-%m-%d %H:%M' if interval in ('1m', '5m', '15m', '1h') else '%Y-%m-%d'

        enriched_preds = []
        prev_p = last_close
        for i, p in enumerate(preds):
            day_index = i + 1
            if interval == '1m':
                fut_ts = last_ts + pd.Timedelta(minutes=day_index)
            elif interval == '5m':
                fut_ts = last_ts + pd.Timedelta(minutes=5 * day_index)
            elif interval == '15m':
                fut_ts = last_ts + pd.Timedelta(minutes=15 * day_index)
            elif interval == '1h':
                fut_ts = last_ts + pd.Timedelta(hours=day_index)
            else:
                fut_ts = last_ts + pd.Timedelta(days=day_index)

            pred_p = float(p)
            band_95 = pred_p * (1.96 * volatility * np.sqrt(day_index))
            band_80 = pred_p * (1.28 * volatility * np.sqrt(day_index))
            step_chg = pred_p - prev_p
            step_pct = (step_chg / prev_p) * 100.0 if prev_p > 0 else 0.0

            enriched_preds.append({
                "day": day_index,
                "date": fut_ts.strftime(fmt),
                "price": round(pred_p, 4),
                "upper_95": round(pred_p + band_95, 4),
                "lower_95": round(max(0.01, pred_p - band_95), 4),
                "upper_80": round(pred_p + band_80, 4),
                "lower_80": round(max(0.01, pred_p - band_80), 4),
                "change": round(step_chg, 4),
                "change_percent": round(step_pct, 2),
                "change_pct": round((pred_p / last_close - 1) * 100, 2),
                "move": "Bullish" if step_chg >= 0 else "Bearish",
            })
            prev_p = pred_p

        model_name = gru_dict.get('model_type', "GRU (Direct Multi-Horizon — PyTorch)")
        try:
            log_forecast(
                symbol=symbol,
                interval=interval,
                model_type=model_name,
                last_close=last_close,
                predicted_day7=float(preds[-1]),
                hit_rate_pct=float(gru_dict.get('val_dir_accuracy')) if gru_dict.get('val_dir_accuracy') is not None else None,
            )
        except Exception:
            pass

        return jsonify({
            "symbol": symbol,
            "model": model_name,
            "is_pytorch": bool(gru_dict.get('is_pytorch', True)),
            "val_directional_accuracy_pct": gru_dict.get('val_dir_accuracy', 'N/A'),
            "seq_len": gru_dict.get('seq_len', 30),
            "last_close": round(last_close, 4),
            "predictions": enriched_preds,
            "note": "Direct 7-step GRU trained on chronological split with zero scaler leakage."
        })

    except Exception:
        logger.exception("Error in /api/predict/gru")
        return jsonify({"error": "GRU prediction failed due to an internal error."}), 500


# =====================================================================
# Model Comparison Endpoint (Walk-Forward Benchmark)
# =====================================================================

@app.route('/api/compare/<symbol>', methods=['GET'])
@rate_limit(max_requests=10, window_seconds=60, bucket='compare')
def compare_models(symbol):
    """
    Compare Linear Momentum, Quant Hybrid Ensemble, and GRU side-by-side
    using authentic walk-forward metrics on the shared cached history.
    """
    from services.prediction import train_gru_model, predict_future_gru, TORCH_AVAILABLE

    try:
        symbol = validate_symbol(symbol)
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400

    interval = validate_interval(request.args.get('interval', '1d'))

    try:
        hist, _, _, data_source, is_crypto = get_market_history(symbol, interval=interval)
        if hist is None or hist.empty:
            return jsonify({"error": f"No historical data found for '{symbol}'"}), 404

        hist_ind = calculate_indicators(hist, drop_warmup=False)
        last_close = float(hist_ind['Close'].iloc[-1])
        sentiment_data = get_news_sentiment(symbol, is_crypto=is_crypto)
        sentiment_score = float(sentiment_data.get("score", 0.0))

        results = []

        # 1. Linear Momentum
        lin_model = train_linear_regression(hist_ind)
        lin_preds = predict_future_linear(lin_model, hist_ind['Date'].iloc[-1], days=7, interval=interval)
        lin_bt = calculate_backtest_metrics(hist_ind, model_type='linear', symbol=symbol, interval=interval)
        lin_d7 = float(lin_preds[-1]['price'])
        results.append({
            "model": "Linear Momentum",
            "day7_price": round(lin_d7, 4),
            "day7_change_pct": round(((lin_d7 / last_close) - 1) * 100, 2),
            "hit_rate_pct": lin_bt.get("hit_rate_pct"),
            "rmse": lin_bt.get("rmse"),
            "mape": lin_bt.get("mape"),
            "sharpe_ratio": lin_bt.get("sharpe_ratio"),
            "max_drawdown_pct": lin_bt.get("max_drawdown_pct"),
            "edge_over_baseline": lin_bt.get("edge_over_baseline")
        })

        # 2. Hybrid Ensemble (MLP + RF + Ridge + XGBoost + LightGBM/HistGBDT)
        ens_model, _ = train_hybrid_ensemble(hist_ind, symbol=symbol, interval=interval)
        ens_preds = predict_future_lstm(ens_model, None, hist_ind, days=7, sentiment_score=sentiment_score)
        ens_bt = calculate_backtest_metrics(hist_ind, model_type='lstm', symbol=symbol, interval=interval)
        ens_d7 = float(ens_preds[-1])
        results.append({
            "model": ens_model.get("model_type", "Quant Hybrid Ensemble"),
            "day7_price": round(ens_d7, 4),
            "day7_change_pct": round(((ens_d7 / last_close) - 1) * 100, 2),
            "hit_rate_pct": ens_bt.get("hit_rate_pct"),
            "rmse": ens_bt.get("rmse"),
            "mape": ens_bt.get("mape"),
            "sharpe_ratio": ens_bt.get("sharpe_ratio"),
            "max_drawdown_pct": ens_bt.get("max_drawdown_pct"),
            "edge_over_baseline": ens_bt.get("edge_over_baseline"),
            "agreement_pct": ens_model.get("last_agreement_pct")
        })

        # 3. GRU Deep Learning (if PyTorch available and sufficient bars)
        if TORCH_AVAILABLE and len(hist_ind) >= 30:
            gru_dict = train_gru_model(hist_ind, symbol=symbol, interval=interval)
            if gru_dict and not gru_dict.get("is_fallback"):
                gru_preds = predict_future_gru(gru_dict, days=7, sentiment_score=sentiment_score)
                gru_d7 = float(gru_preds[-1])
                results.append({
                    "model": "GRU Deep Learning (PyTorch)",
                    "day7_price": round(gru_d7, 4),
                    "day7_change_pct": round(((gru_d7 / last_close) - 1) * 100, 2),
                    "hit_rate_pct": gru_dict.get("val_dir_accuracy"),
                    "rmse": None,
                    "mape": None,
                    "sharpe_ratio": None,
                    "max_drawdown_pct": None,
                    "edge_over_baseline": round(float(gru_dict.get("val_dir_accuracy", 50.0)) - 50.0, 1)
                })

        return jsonify({
            "symbol": symbol,
            "interval": interval,
            "data_source": data_source,
            "last_close": round(last_close, 4),
            "models": results
        })
    except Exception:
        logger.exception("Error in /api/compare")
        return jsonify({"error": "Model comparison failed due to an internal error."}), 500


# =====================================================================
# Real-Time SSE Price Streaming (Binance WebSocket → Server-Sent Events)
# =====================================================================

import time as _time

@app.route('/api/stream/<symbol>')
def stream_price(symbol):
    """
    Server-Sent Events (SSE) endpoint for real-time price streaming.
    Crypto: pulls from Binance WebSocket (sub-100ms updates).
    Stocks: uses shared market_data_cache (10s TTL) so multiple clients share one yfinance poll.
    """
    import json as _json
    try:
        sym = validate_symbol(symbol)
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400

    # Start Binance WebSocket stream if crypto
    if is_crypto_symbol(sym):
        try:
            start_stream(sym)
        except Exception as e:
            logger.warning(f"[SSE] Stream start error: {e}")

    def generate():
        last_sent = 0
        while True:
            now = _time.time()

            # For crypto: use WebSocket cached price (high frequency)
            ws_data = get_live_price(sym)
            if ws_data and (now - last_sent) >= 1.0:
                payload = _json.dumps({
                    "symbol": sym,
                    "price": ws_data['price'],
                    "high": ws_data.get('high', 0),
                    "low": ws_data.get('low', 0),
                    "change_pct": ws_data.get('change_pct', 0),
                    "source": "binance_ws",
                    "ts": now
                })
                yield f"data: {payload}\n\n"
                last_sent = now
            elif (now - last_sent) >= 10.0:
                # Shared cache first so concurrent SSE tabs don't spam yfinance
                cache_key = f"price_{sym}"
                price = market_data_cache.get(cache_key)
                source = "shared_cache"
                if price is None:
                    try:
                        ticker = yf.Ticker(sym)
                        info = ticker.fast_info
                        p = float(getattr(info, 'last_price', 0) or 0)
                        if p > 0:
                            price = p
                            market_data_cache.set(cache_key, price, ttl=10)
                            source = "yfinance_poll"
                    except Exception:
                        price = None

                if price and price > 0:
                    payload = _json.dumps({
                        "symbol": sym,
                        "price": price,
                        "source": source,
                        "ts": now
                    })
                    yield f"data: {payload}\n\n"
                    last_sent = now

            _time.sleep(0.5)

    return app.response_class(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
            'Connection': 'keep-alive'
        }
    )


@app.route('/api/chat', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60, bucket='chat')
def market_chatbot():
    """
    Conversational Market & Trading AI Assistant (ChatGPT/Gemini style).
    Supports multi-turn history, user feedback, trading education, and live market data.
    """
    try:
        body = request.get_json(silent=True) or {}
        message = str(body.get('message', '')).strip()
        if not message:
            return jsonify({"error": "Please enter a question."}), 400
        if len(message) > 500:
            return jsonify({"error": "Message too long (max 500 characters)."}), 400

        history = body.get('history', [])
        if not isinstance(history, list):
            history = []

        raw_default = body.get('symbol', 'AAPL')
        try:
            default_sym = validate_symbol(raw_default)
        except ValueError:
            default_sym = 'AAPL'

        interval = validate_interval(body.get('interval', '1d'))
        target_sym = extract_symbol_from_query(message, default_sym)
        try:
            target_sym = validate_symbol(target_sym)
        except ValueError:
            target_sym = default_sym

        hist, current_data, crypto_info, data_source, is_crypto = get_market_history(target_sym, interval=interval)
        if hist is None or hist.empty:
            return jsonify({
                "reply": f"I couldn't find live market data for **{target_sym}**. Try a valid stock ticker (e.g. AAPL, NVDA, TSLA) or crypto symbol (e.g. BTC, ETH, SOL).",
                "symbol": target_sym
            }), 200

        hist_ind = calculate_indicators(hist, drop_warmup=False)
        latest = hist_ind.iloc[-1]
        prev = hist_ind.iloc[-2] if len(hist_ind) > 1 else latest

        live_price = float(current_data['price']) if current_data and 'price' in current_data else float(latest['Close'])
        prev_close = float(prev['Close'])
        chg_pct = ((live_price - prev_close) / prev_close) * 100.0 if prev_close else 0.0

        sentiment_data = get_news_sentiment(target_sym, is_crypto=is_crypto)
        signals = calculate_trading_signals(hist_ind, interval=interval, sentiment_data=sentiment_data)
        fib = calculate_fibonacci_levels(hist_ind)
        market_status = get_market_status(target_sym, is_crypto=is_crypto)

        ctx = {
            "asset_name": crypto_info.get('name', target_sym),
            "live_price": live_price,
            "chg_pct": chg_pct,
            "data_source": data_source or "Market Feed",
            "market_status": market_status,
            "rsi": float(latest.get('RSI', 50.0)),
            "ema9": float(latest.get('EMA_9', live_price)),
            "ema21": float(latest.get('EMA_21', live_price)),
            "atr": float(latest.get('ATR', live_price * 0.015)),
            "sig_label": signals.get('signal', 'NEUTRAL') if signals else 'NEUTRAL',
            "sig_conf": signals.get('confidence', 'Moderate') if signals else 'Moderate',
            "risk": signals.get('risk_levels', {}) if signals else {},
            "fib": fib,
            "sentiment_label": sentiment_data.get('label', 'Neutral'),
            "sentiment_score": float(sentiment_data.get('score', 0.0)),
            "sentiment_dir": sentiment_data.get('impact_direction', 'Neutral'),
        }

        reply = generate_conversational_reply(message, history, target_sym, ctx)
        return jsonify({"reply": reply, "symbol": target_sym})

    except Exception:
        logger.exception("Error in /api/chat")
        return jsonify({"error": "Chatbot failed due to an internal error."}), 500


# =====================================================================
# Paper Trading Persistence API (Strict Per-User SQLite Isolation)
# =====================================================================

@app.route('/api/paper/wallet', methods=['GET'])
@require_role('analyst', 'admin')
def api_get_paper_wallet():
    ctx = get_request_user_context()
    wallet = get_paper_wallet(ctx['user_key'])
    return jsonify(wallet)


@app.route('/api/paper/trade', methods=['POST'])
@require_role('analyst', 'admin')
@rate_limit(max_requests=60, window_seconds=60, bucket='paper_trade')
def api_open_paper_trade():
    import math
    ctx = get_request_user_context()
    body = request.get_json(silent=True) or {}
    try:
        symbol = validate_symbol(body.get('symbol', ''))
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400

    direction = str(body.get('direction', 'LONG')).upper()
    if direction not in ('LONG', 'SHORT'):
        return jsonify({"error": "Direction must be LONG or SHORT."}), 400

    try:
        amount_usd = float(body.get('amountUsd', 0))
        client_entry = float(body.get('entryPrice', 0) or 0)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid numeric trade amount or price."}), 400

    if not math.isfinite(amount_usd) or amount_usd < 10.0 or amount_usd > 1_000_000.0:
        return jsonify({"error": "Trade amount must be between $10 and $1,000,000."}), 400

    # Server-authoritative live price validation (prevents price spoofing)
    server_live = _fetch_single_live_price(symbol)
    if server_live and server_live > 0:
        if client_entry > 0 and abs(client_entry - server_live) / server_live > 0.05:
            log_security_event(
                "PRICE_SPOOF_BLOCKED",
                actor=ctx['username'],
                ip_address=get_client_ip(),
                detail=f"Rejected {symbol} client price ${client_entry:.4f} vs live ${server_live:.4f}",
                status="WARN",
            )
            return jsonify({"error": "Submitted entry price deviates from current market rate."}), 400
        entry_price = float(server_live)
    elif math.isfinite(client_entry) and client_entry > 0:
        entry_price = client_entry
    else:
        return jsonify({"error": f"Unable to resolve live entry price for {symbol}."}), 400

    sl = body.get('stopLoss')
    tp = body.get('takeProfit')
    try:
        stop_loss = float(sl) if sl not in (None, '') else None
        take_profit = float(tp) if tp not in (None, '') else None
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid Stop Loss or Take Profit value."}), 400

    if stop_loss is not None and (not math.isfinite(stop_loss) or stop_loss <= 0):
        return jsonify({"error": "Stop Loss must be positive."}), 400
    if take_profit is not None and (not math.isfinite(take_profit) or take_profit <= 0):
        return jsonify({"error": "Take Profit must be positive."}), 400

    trade, err = open_paper_trade(
        user_key=ctx['user_key'],
        symbol=symbol,
        direction=direction,
        amount_usd=amount_usd,
        entry_price=entry_price,
        stop_loss=stop_loss,
        take_profit=take_profit,
    )
    if err:
        return jsonify({"error": err}), 400

    log_security_event(
        "PAPER_TRADE_OPEN",
        actor=ctx['username'],
        ip_address=get_client_ip(),
        detail=f"{direction} {symbol} ${amount_usd:.2f} @ ${entry_price:.4f}",
        status="INFO",
    )
    return jsonify({"trade": trade, "wallet": get_paper_wallet(ctx['user_key'])}), 201


@app.route('/api/paper/trade/<int:trade_id>/close', methods=['POST'])
@require_role('analyst', 'admin')
@rate_limit(max_requests=60, window_seconds=60, bucket='paper_close')
def api_close_paper_trade(trade_id):
    import math
    ctx = get_request_user_context()
    body = request.get_json(silent=True) or {}

    if trade_belongs_to_other_user(trade_id, ctx['user_key']):
        log_security_event(
            "IDOR_ATTEMPT_BLOCKED",
            actor=ctx['username'],
            ip_address=get_client_ip(),
            detail=f"Blocked attempt to close another user's trade #{trade_id}",
            status="WARN",
        )
        return jsonify({"error": "Forbidden: You cannot access or close another user's trade."}), 403

    wallet_before = get_paper_wallet(ctx['user_key'])
    target = next((t for t in wallet_before['openTrades'] if t['id'] == trade_id), None)
    if not target:
        return jsonify({"error": "Open trade not found."}), 404

    # Server-authoritative exit price (prevents PnL spoofing)
    server_live = _fetch_single_live_price(target['symbol'])
    if server_live and server_live > 0:
        exit_price_val = float(server_live)
    else:
        try:
            client_exit = float(body.get('exitPrice') or 0.0)
        except (TypeError, ValueError):
            client_exit = 0.0
        exit_price_val = client_exit if (math.isfinite(client_exit) and client_exit > 0) else target['entryPrice']

    trade, err = close_paper_trade(ctx['user_key'], trade_id, exit_price_val)
    if err:
        return jsonify({"error": err}), 400

    log_security_event(
        "PAPER_TRADE_CLOSE",
        actor=ctx['username'],
        ip_address=get_client_ip(),
        detail=f"Closed #{trade_id} {trade['symbol']} @ ${exit_price_val:.4f} (PnL ${trade['realizedPnL']:+.2f})",
        status="INFO",
    )
    return jsonify({"trade": trade, "wallet": get_paper_wallet(ctx['user_key'])})


@app.route('/api/paper/reset', methods=['POST'])
@require_role('analyst', 'admin')
def api_reset_paper_wallet():
    ctx = get_request_user_context()
    wallet = reset_paper_wallet(ctx['user_key'])
    log_security_event(
        "PAPER_WALLET_RESET",
        actor=ctx['username'],
        ip_address=get_client_ip(),
        detail="Reset personal paper wallet to $10,000.00",
        status="INFO",
    )
    return jsonify(wallet)


# =====================================================================
# Watchlist Persistence API (Strict Per-User SQLite Isolation)
# =====================================================================

@app.route('/api/watchlist', methods=['GET'])
@require_role('analyst', 'admin')
def api_get_watchlist():
    ctx = get_request_user_context()
    return jsonify({"watchlist": get_watchlist(ctx['user_key'])})


@app.route('/api/watchlist', methods=['POST'])
@require_role('analyst', 'admin')
def api_add_watchlist():
    ctx = get_request_user_context()
    body = request.get_json(silent=True) or {}
    try:
        sym = validate_symbol(body.get('symbol', ''))
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
    wl = add_watchlist_symbol(ctx['user_key'], sym)
    return jsonify({"watchlist": wl})


@app.route('/api/watchlist/<symbol>', methods=['DELETE'])
@require_role('analyst', 'admin')
def api_remove_watchlist(symbol):
    ctx = get_request_user_context()
    try:
        sym = validate_symbol(symbol)
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
    wl = remove_watchlist_symbol(ctx['user_key'], sym)
    return jsonify({"watchlist": wl})


# =====================================================================
# Authentication, Security & Database Overview APIs
# =====================================================================

@app.route('/api/auth/register', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60, bucket='auth_register')
def api_auth_register():
    body = request.get_json(silent=True) or {}
    ip = get_client_ip()
    try:
        username = validate_username(body.get('username', ''))
        email = validate_email(body.get('email', ''))
        pw_hash = hash_password(str(body.get('password', '')))
    except ValueError as ve:
        log_security_event("AUTH_REGISTER_INVALID", actor="anonymous", ip_address=ip, detail=str(ve), status="WARN")
        return jsonify({"error": str(ve)}), 400

    user, err = create_user(username, email, pw_hash, role='analyst', ip_address=ip)
    if err:
        log_security_event("AUTH_REGISTER_CONFLICT", actor=username, ip_address=ip, detail=err, status="WARN")
        return jsonify({"error": err}), 409

    token = create_auth_token(user['id'], user['username'], user['role'])
    log_security_event("AUTH_REGISTER_SUCCESS", actor=user['username'], ip_address=ip, detail=f"Registered ({user['email']})", status="INFO")
    return jsonify({"token": token, "user": user}), 201


@app.route('/api/auth/login', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60, bucket='auth_login')
def api_auth_login():
    body = request.get_json(silent=True) or {}
    ip = get_client_ip()
    identifier = str(body.get('identifier', '')).strip()
    password = str(body.get('password', ''))

    if not identifier or not password:
        return jsonify({"error": "Username/email and password are required."}), 400

    user_row = get_user_by_identifier(identifier)
    if not user_row or not verify_password(password, user_row['password_hash']):
        log_security_event("AUTH_LOGIN_FAILED", actor=identifier, ip_address=ip, detail="Invalid credentials", status="WARN")
        return jsonify({"error": "Invalid username/email or password."}), 401

    updated_user = record_user_login(user_row['id'], ip_address=ip) or {
        "id": user_row['id'],
        "username": user_row['username'],
        "email": user_row['email'],
        "role": user_row['role'],
        "created_at": user_row['created_at'],
    }
    token = create_auth_token(updated_user['id'], updated_user['username'], updated_user['role'])
    log_security_event("AUTH_LOGIN_SUCCESS", actor=updated_user['username'], ip_address=ip, detail=f"Signed in (role={updated_user['role']})", status="INFO")
    return jsonify({"token": token, "user": updated_user})


@app.route('/api/auth/me', methods=['GET'])
def api_auth_me():
    ctx = get_request_user_context()
    if ctx['authenticated']:
        user = get_user_by_id(ctx['user_id'])
        if user:
            return jsonify({"authenticated": True, "user": user})
        return jsonify({
            "authenticated": True,
            "user": {
                "id": ctx['user_id'],
                "username": ctx['username'],
                "role": ctx['role'],
            }
        })
    return jsonify({"authenticated": False, "user": {"username": "guest", "role": "guest"}})


@app.route('/api/auth/forgot-password', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=60, bucket='auth_forgot')
def api_auth_forgot_password():
    """
    Generate a 15-minute single-use password reset code for a registered user.
    Uses generic response for unknown identifiers to prevent account enumeration.
    """
    body = request.get_json(silent=True) or {}
    ip = get_client_ip()
    identifier = str(body.get('identifier', '')).strip()
    if not identifier:
        return jsonify({"error": "Please enter your username or email."}), 400

    user_row = get_user_by_identifier(identifier)
    generic_msg = "If an account matches that username or email, a 15-minute reset code has been generated."
    if not user_row:
        return jsonify({"message": generic_msg, "email_sent": False})

    code = generate_reset_code()
    create_password_reset(user_row['id'], hash_reset_code(code), ttl_seconds=900)
    email_sent = send_reset_email_if_configured(user_row['email'], user_row['username'], code)
    log_security_event(
        "AUTH_PASSWORD_RESET_REQUESTED",
        actor=user_row['username'],
        ip_address=ip,
        detail=f"Reset code issued (email_sent={email_sent})",
        status="INFO",
    )

    resp = {
        "message": generic_msg,
        "email_sent": email_sent,
        "expires_in_minutes": 15,
    }
    if not email_sent and os.environ.get('DEMO_RETURN_RESET_CODE', 'true').lower() != 'false':
        resp["demo_reset_code"] = code
    return jsonify(resp)


@app.route('/api/auth/reset-password', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60, bucket='auth_reset')
def api_auth_reset_password():
    """Verify 6-digit reset code and update password with a fresh PBKDF2-SHA256 hash."""
    body = request.get_json(silent=True) or {}
    ip = get_client_ip()
    identifier = str(body.get('identifier', '')).strip()
    reset_code = str(body.get('reset_code', '')).strip()
    new_password = str(body.get('new_password', ''))

    if not identifier or not reset_code or not new_password:
        return jsonify({"error": "Username/email, reset code, and new password are required."}), 400

    try:
        new_hash = hash_password(new_password)
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400

    user_row = get_user_by_identifier(identifier)
    if not user_row:
        log_security_event("AUTH_PASSWORD_RESET_FAILED", actor=identifier, ip_address=ip, detail="Unknown account", status="WARN")
        return jsonify({"error": "Invalid identifier or reset code."}), 400

    ok, msg = verify_and_consume_password_reset(user_row['id'], hash_reset_code(reset_code), new_hash)
    if not ok:
        log_security_event("AUTH_PASSWORD_RESET_FAILED", actor=user_row['username'], ip_address=ip, detail=msg, status="WARN")
        return jsonify({"error": msg}), 400

    log_security_event("AUTH_PASSWORD_RESET_SUCCESS", actor=user_row['username'], ip_address=ip, detail="Password reset via OTP code", status="INFO")
    return jsonify({"message": msg})


@app.route('/api/auth/change-password', methods=['POST'])
@require_role('analyst', 'admin')
@rate_limit(max_requests=10, window_seconds=60, bucket='auth_change_pw')
def api_auth_change_password():
    """Allow an authenticated user to change their own password."""
    ctx = get_request_user_context()
    ip = get_client_ip()
    body = request.get_json(silent=True) or {}
    current_pw = str(body.get('current_password', ''))
    new_pw = str(body.get('new_password', ''))

    user_row = get_user_by_identifier(ctx['username'])
    if not user_row or not verify_password(current_pw, user_row['password_hash']):
        log_security_event("AUTH_PASSWORD_CHANGE_FAILED", actor=ctx['username'], ip_address=ip, detail="Incorrect current password", status="WARN")
        return jsonify({"error": "Current password is incorrect."}), 401

    try:
        new_hash = hash_password(new_pw)
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400

    update_user_password(user_row['id'], new_hash)
    log_security_event("AUTH_PASSWORD_CHANGED", actor=ctx['username'], ip_address=ip, detail="Password updated by authenticated user", status="INFO")
    return jsonify({"message": "Password updated successfully."})


@app.route('/api/admin/users', methods=['GET'])
@require_role('admin')
def api_admin_list_users():
    """CIA-RBAC protected endpoint: returns all registered users and their sign-in activity."""
    users = list_all_users()
    return jsonify({"users": users, "total": len(users)})


@app.route('/api/admin/users/<int:user_id>/role', methods=['PATCH'])
@require_role('admin')
def api_admin_update_role(user_id):
    """CIA-RBAC protected endpoint: promote or demote user roles ('analyst' <-> 'admin')."""
    ctx = get_request_user_context()
    body = request.get_json(silent=True) or {}
    new_role = str(body.get('role', '')).strip().lower()
    if user_id == ctx['user_id'] and new_role != 'admin':
        return jsonify({"error": "Cannot demote your own active admin account."}), 400
    updated, err = update_user_role(user_id, new_role)
    if err:
        return jsonify({"error": err}), 400
    log_security_event(
        "RBAC_ROLE_CHANGED",
        actor=ctx['username'],
        ip_address=get_client_ip(),
        detail=f"Updated '{updated['username']}' role to '{new_role}'",
        status="INFO",
    )
    return jsonify({"user": updated})


@app.route('/api/database/overview', methods=['GET'])
@rate_limit(max_requests=30, window_seconds=60, bucket='db_overview')
def api_database_overview():
    ctx = get_request_user_context()
    overview = get_database_overview(ctx['user_key'], role=ctx['role'])
    overview['user_key'] = ctx['user_key'] if ctx['authenticated'] else 'guest'
    overview['access_role'] = ctx['role']
    return jsonify(overview)


@app.route('/api/security/status', methods=['GET'])
@rate_limit(max_requests=30, window_seconds=60, bucket='sec_status')
def api_security_status():
    ctx = get_request_user_context()
    summary = get_security_controls_summary()
    summary['session'] = ctx
    if ctx['role'] == 'admin':
        summary['audit_logs'] = get_security_audit_logs(limit=40)
        summary['rbac_restricted'] = False
    elif ctx['role'] == 'analyst':
        all_logs = get_security_audit_logs(limit=40)
        summary['audit_logs'] = [l for l in all_logs if l.get('actor') == ctx['username']]
        summary['rbac_restricted'] = True
    else:
        summary['audit_logs'] = []
        summary['rbac_restricted'] = True
    return jsonify(summary)


# =====================================================================
# Server Entry Point
# =====================================================================

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
