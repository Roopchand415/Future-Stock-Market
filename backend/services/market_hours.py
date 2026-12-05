"""
market_hours.py - Asset Class & Live Market Trading Hours Helper
Determines whether Crypto (24/7), Gold Futures (24/5), or US Equities (Mon-Fri 9:30-16:00 ET)
are currently open for live trading.
"""

from datetime import datetime, time as dt_time
from zoneinfo import ZoneInfo

_NY_TZ = ZoneInfo("America/New_York")


def get_market_status(symbol: str, is_crypto: bool = False) -> dict:
    """
    Return market open/closed status for the given symbol.
    """
    sym = (symbol or "").upper()
    now_et = datetime.now(_NY_TZ)
    et_str = now_et.strftime("%a %I:%M %p ET")

    if is_crypto:
        return {
            "is_open": True,
            "status": "OPEN",
            "asset_class": "crypto",
            "session": "24/7 Spot Market",
            "et_time": et_str,
            "detail": "Crypto markets trade 24/7."
        }

    if sym in ("XAUUSD", "GOLD", "GC=F"):
        wd = now_et.weekday()  # 0=Mon .. 6=Sun
        t = now_et.time()
        # CME Gold futures: closed Saturday all day, Friday after 17:00 ET, Sunday before 18:00 ET,
        # and daily maintenance 17:00-18:00 ET.
        is_closed = (
            wd == 5
            or (wd == 4 and t >= dt_time(17, 0))
            or (wd == 6 and t < dt_time(18, 0))
            or (dt_time(17, 0) <= t < dt_time(18, 0))
        )
        return {
            "is_open": not is_closed,
            "status": "CLOSED" if is_closed else "OPEN",
            "asset_class": "commodity",
            "session": "24/5 Futures Session" if not is_closed else "Maintenance / Weekend",
            "et_time": et_str,
            "detail": "Gold futures trade Sun 6:00 PM – Fri 5:00 PM ET."
        }

    # US Equities (Stocks)
    wd = now_et.weekday()
    t = now_et.time()
    is_weekday = wd <= 4
    in_regular_hours = dt_time(9, 30) <= t < dt_time(16, 0)
    is_open = is_weekday and in_regular_hours

    if is_open:
        session = "Regular Market Hours"
    elif not is_weekday:
        session = "Weekend (Closed)"
    elif t < dt_time(9, 30):
        session = "Pre-Market (Closed)"
    else:
        session = "After-Hours (Closed)"

    return {
        "is_open": is_open,
        "status": "OPEN" if is_open else "CLOSED",
        "asset_class": "stock",
        "session": session,
        "et_time": et_str,
        "detail": "US Equities trade Mon–Fri 9:30 AM – 4:00 PM ET."
    }
