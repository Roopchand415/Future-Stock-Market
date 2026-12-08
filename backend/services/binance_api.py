import requests
import pandas as pd

# Binance Public API Endpoints (with vision/US fallback for cloud IPs where .com returns 451)
BINANCE_BASE_URLS = [
    "https://api.binance.com/api/v3",
    "https://data-api.binance.vision/api/v3",
    "https://api.binance.us/api/v3",
]

_session = requests.Session()


def _binance_get(path: str, params: dict, timeout: float = 3.0):
    """Try primary Binance endpoint, falling back to data-api.binance.vision / binance.us."""
    last_err = None
    for base in BINANCE_BASE_URLS:
        try:
            resp = _session.get(f"{base}{path}", params=params, timeout=timeout)
            if resp.status_code in (451, 403):
                last_err = f"HTTP {resp.status_code} from {base}"
                continue
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            last_err = e
            continue
    raise RuntimeError(f"All Binance endpoints failed: {last_err}")


def _to_binance_pair(symbol: str) -> str:
    clean = symbol.upper().replace("-", "").replace("/", "")
    if clean in ("XAUUSD", "GOLD", "GCF"):
        return "PAXGUSDT"
    if not clean.endswith("USDT"):
        clean += "USDT"
    return clean


def get_binance_klines(symbol, interval='1d', limit=500):
    """
    Fetch historical k-line (candlestick) data from Binance.
    """
    try:
        clean_symbol = _to_binance_pair(symbol)
        data = _binance_get("/klines", {'symbol': clean_symbol, 'interval': interval, 'limit': limit}, timeout=4.0)

        df = pd.DataFrame(data, columns=[
            'Timestamp', 'Open', 'High', 'Low', 'Close', 'Volume',
            'Close_time', 'Quote_asset_val', 'Num_trades', 'Taker_buy_base', 'Taker_buy_quote', 'Ignore'
        ])

        df['Date'] = pd.to_datetime(df['Timestamp'], unit='ms')
        for col in ['Open', 'High', 'Low', 'Close', 'Volume']:
            df[col] = pd.to_numeric(df[col], errors='coerce')

        return df
    except Exception as e:
        print(f"Binance Klines Error: {e}")
        return None


def get_binance_price(symbol):
    """
    Fetch current price from Binance.
    """
    try:
        clean_symbol = _to_binance_pair(symbol)
        data = _binance_get("/ticker/price", {'symbol': clean_symbol}, timeout=2.5)
        return float(data['price'])
    except Exception as e:
        print(f"Binance Price Error: {e}")
        return None


def get_binance_24hr_stats(symbol):
    """
    Fetch 24hr ticker stats.
    """
    try:
        clean_symbol = _to_binance_pair(symbol)
        data = _binance_get("/ticker/24hr", {'symbol': clean_symbol}, timeout=2.5)
        return {
            'price': float(data['lastPrice']),
            'change_24h': float(data['priceChange']),
            'change_percent_24h': float(data['priceChangePercent']),
            'high_24h': float(data['highPrice']),
            'low_24h': float(data['lowPrice']),
            'volume_24h': float(data['volume']),
            'volume_quote_24h': float(data['quoteVolume'])
        }
    except Exception as e:
        print(f"Binance 24hr Stats Error: {e}")
        return None
