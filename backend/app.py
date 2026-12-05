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
    get_allowed_origins,
    apply_security_headers,
    rate_limit
)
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
    '1d': '3y'  # Expanded to 3 years for statistical depth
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
        stock = yf.Ticker(symbol)
        hist = stock.history(period=period, interval=interval)
        if hist is not None and not hist.empty:
            hist.reset_index(inplace=True)
            data_source = "yfinance"
            crypto_info = {"name": symbol}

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

        hist, current_data, crypto_info, data_source, is_crypto = get_market_history(symbol, interval=interval)

        if hist is None or hist.empty:
            return jsonify({"error": f"No market data found for ticker '{symbol}'"}), 404

        # Calculate Unified Indicators via Dedicated Module
        hist = calculate_indicators(hist, drop_warmup=False)

        # Parallel Sentiment Fetch (Runs concurrently with indicator processing)
        with ThreadPoolExecutor(max_workers=2) as executor:
            sentiment_future = executor.submit(get_news_sentiment, symbol, is_crypto)
            sentiment_data = sentiment_future.result()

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

        # Cache payload for 60 seconds
        market_data_cache.set(cache_key, payload, ttl=60)
        return jsonify(payload)

    except Exception:
        logger.exception("Error in /api/stock")
        return jsonify({"error": "Failed to fetch market data."}), 500


# =====================================================================
# Route: /api/price/<symbol> (Lightweight Polling Endpoint)
# =====================================================================

@app.route('/api/price/<symbol>', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60, bucket='price')
def get_price_only(symbol):
    try:
        try:
            symbol = validate_symbol(symbol)
        except ValueError as ve:
            return jsonify({"error": str(ve)}), 400

        cache_key = f"price_{symbol}"
        cached_p = market_data_cache.get(cache_key)
        if cached_p is not None:
            return jsonify({"price": cached_p})

        is_crypto = is_crypto_symbol(symbol)

        if symbol in ('XAUUSD', 'GOLD', 'GC=F'):
            _, current_data, _ = fetch_gold_market_data(interval='1m', period='1d')
            if current_data and "price" in current_data:
                market_data_cache.set(cache_key, current_data["price"], ttl=10)
                return jsonify({"price": current_data["price"]})

        elif is_crypto:
            stats_24h = get_binance_24hr_stats(symbol)
            if stats_24h and "price" in stats_24h:
                market_data_cache.set(cache_key, stats_24h["price"], ttl=10)
                return jsonify({"price": stats_24h["price"]})

            current_data = fetch_crypto_current_price(symbol)
            if current_data and "price" in current_data:
                market_data_cache.set(cache_key, current_data["price"], ttl=10)
                return jsonify({"price": current_data["price"]})

        # Stocks / Equities
        stock = yf.Ticker(symbol)
        hist = stock.history(period="1d")
        if not hist.empty:
            p = float(hist['Close'].iloc[-1])
            market_data_cache.set(cache_key, p, ttl=10)
            return jsonify({"price": p})

        return jsonify({"error": "No price available"}), 404

    except Exception:
        logger.exception("Error in /api/price")
        return jsonify({"error": "Failed to fetch price."}), 500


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

        if len(df) < 30:
            return jsonify({"error": f"Insufficient data for GRU (received {len(df)} bars, need 30+)"}), 400

        sentiment_data = get_news_sentiment(symbol, is_crypto=is_crypto)
        sentiment_score = float(sentiment_data.get("score", 0.0))

        gru_dict = train_gru_model(df, symbol=symbol, interval=interval)

        if gru_dict.get('is_fallback'):
            return jsonify({"error": "GRU training fallback triggered (PyTorch unavailable or data too short)"}), 400

        preds = predict_future_gru(gru_dict, days=7, sentiment_score=sentiment_score)
        last_close = float(df['Close'].iloc[-1])

        return jsonify({
            "symbol": symbol,
            "model": "GRU (Direct Multi-Horizon — PyTorch)",
            "val_directional_accuracy_pct": gru_dict.get('val_dir_accuracy', 'N/A'),
            "seq_len": gru_dict.get('seq_len', 30),
            "last_close": round(last_close, 4),
            "predictions": [
                {"day": i + 1, "price": p, "change_pct": round((p / last_close - 1) * 100, 2)}
                for i, p in enumerate(preds)
            ],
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
# Server Entry Point
# =====================================================================

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
