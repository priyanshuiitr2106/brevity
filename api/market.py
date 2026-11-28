"""Yahoo Finance chart adapter. Quotes and drawer math share one payload."""

from __future__ import annotations

import json
import urllib.parse
from datetime import datetime, timezone

from brevity_analyzer.product import rsi_band, trend_regime

from .http_client import fetch_bytes

# Display symbols used across the feed, the watchlist, and the drawer.
INSTRUMENTS: dict[str, dict[str, str]] = {
    "HDFCBANK": {"yahoo": "HDFCBANK.NS", "venue": "NSE", "currency": "INR", "name": "HDFC Bank"},
    "INFY": {"yahoo": "INFY.NS", "venue": "NSE", "currency": "INR", "name": "Infosys"},
    "RELIANCE": {"yahoo": "RELIANCE.NS", "venue": "NSE", "currency": "INR", "name": "Reliance"},
    "NIFTY": {"yahoo": "^NSEI", "venue": "NSE", "currency": "INR", "name": "Nifty 50"},
    "WTI": {"yahoo": "CL=F", "venue": "NYMEX", "currency": "USD", "name": "WTI crude"},
    "GOLD": {"yahoo": "GC=F", "venue": "COMEX", "currency": "USD", "name": "Gold"},
    "BTC": {"yahoo": "BTC-USD", "venue": "Crypto", "currency": "USD", "name": "Bitcoin"},
    "ETH": {"yahoo": "ETH-USD", "venue": "Crypto", "currency": "USD", "name": "Ethereum"},
}

WATCHLIST_ORDER = ("HDFCBANK", "INFY", "RELIANCE", "NIFTY", "WTI", "GOLD", "BTC")


def _bars_from_chart(payload: dict) -> list[dict]:
    result = (payload.get("chart") or {}).get("result") or []
    if not result:
        return []
    block = result[0]
    stamps = block.get("timestamp") or []
    quote = ((block.get("indicators") or {}).get("quote") or [{}])[0]
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    volumes = quote.get("volume") or []
    bars: list[dict] = []
    for index, stamp in enumerate(stamps):
        close = closes[index] if index < len(closes) else None
        high = highs[index] if index < len(highs) else None
        low = lows[index] if index < len(lows) else None
        if close is None or high is None or low is None:
            continue
        bars.append(
            {
                "t": datetime.fromtimestamp(stamp, tz=timezone.utc).isoformat(),
                "o": opens[index] if index < len(opens) and opens[index] is not None else close,
                "h": float(high),
                "l": float(low),
                "c": float(close),
                "v": float(volumes[index] or 0) if index < len(volumes) else 0.0,
            }
        )
    return bars


def fetch_chart(yahoo: str, interval: str, range_: str) -> tuple[dict, list[dict]]:
    query = urllib.parse.urlencode({"interval": interval, "range": range_})
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(yahoo)}?{query}"
    payload = json.loads(fetch_bytes(url))
    result = (payload.get("chart") or {}).get("result") or []
    meta = result[0].get("meta") if result else {}
    return meta or {}, _bars_from_chart(payload)


def ema(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    k = 2 / (period + 1)
    value = sum(values[:period]) / period
    for point in values[period:]:
        value = point * k + value * (1 - k)
    return value


def rsi14(values: list[float]) -> float | None:
    period = 14
    if len(values) < period + 1:
        return None
    gains: list[float] = []
    losses: list[float] = []
    for prev, curr in zip(values, values[1:]):
        delta = curr - prev
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for gain, loss in zip(gains[period:], losses[period:]):
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def floor_pivots(high: float, low: float, close: float) -> dict[str, float]:
    pivot = (high + low + close) / 3
    span = high - low
    return {
        "s2": round(pivot - span, 2),
        "s1": round(2 * pivot - high, 2),
        "pivot": round(pivot, 2),
        "r1": round(2 * pivot - low, 2),
        "r2": round(pivot + span, 2),
    }


def resample(bars: list[dict], size: int) -> list[dict]:
    grouped: list[dict] = []
    for index in range(0, len(bars) - size + 1, size):
        chunk = bars[index : index + size]
        grouped.append(
            {
                "t": chunk[-1]["t"],
                "o": chunk[0]["o"],
                "h": max(bar["h"] for bar in chunk),
                "l": min(bar["l"] for bar in chunk),
                "c": chunk[-1]["c"],
                "v": sum(bar["v"] for bar in chunk),
            }
        )
    return grouped


def _frame(bars: list[dict], chart_points: int = 36) -> dict | None:
    closes = [bar["c"] for bar in bars]
    if len(closes) < 20:
        return None
    rsi = rsi14(closes)
    ema20 = ema(closes, 20)
    ema50 = ema(closes, 50)
    last = closes[-1]
    regime, location = ("Mixed Trend", "Around the 20-period average")
    if ema20 is not None and ema50 is not None:
        regime, location = trend_regime(last, ema20, ema50)
        if "20-day" in location:
            location = location.replace("20-day", "20-period")
    tail = bars[-chart_points:]
    return {
        "rsi14": round(rsi, 1) if rsi is not None else None,
        "rsiBand": rsi_band(rsi) if rsi is not None else None,
        "ema20": round(ema20, 2) if ema20 is not None else None,
        "ema50": round(ema50, 2) if ema50 is not None else None,
        "trend": regime,
        "trendLocation": location,
        "points": [{"t": bar["t"], "v": round(bar["c"], 4)} for bar in tail],
    }


def _reading(frame: dict, change_pct: float, rvol: float | None) -> str:
    parts: list[str] = []
    if frame.get("trendLocation"):
        parts.append(frame["trendLocation"] + ".")
    if frame.get("rsi14") is not None and frame.get("rsiBand") and frame["rsiBand"] != "Mid-range":
        parts.append(f"RSI (14) is {frame['rsi14']}, {frame['rsiBand'].lower()}.")
    elif frame.get("rsi14") is not None:
        parts.append(f"RSI (14) is {frame['rsi14']}.")
    if change_pct < 0 and rvol is not None and rvol >= 1.4:
        parts.append("Volume is elevated versus the prior 20 sessions.")
    if not parts:
        return "Daily snapshot attached. Open interest is not in this quote feed."
    parts.append("Open interest is not in this quote feed, so the price-and-OI reading is withheld.")
    return " ".join(parts)


def build_quote(symbol: str, meta: dict, daily: list[dict]) -> dict:
    spec = INSTRUMENTS[symbol]
    closes = [bar["c"] for bar in daily]
    last = float(meta.get("regularMarketPrice") or closes[-1])
    change_pct = None
    if len(closes) >= 2 and closes[-2]:
        change_pct = (closes[-1] - closes[-2]) / closes[-2] * 100
    return {
        "symbol": symbol,
        "name": spec["name"],
        "venue": spec["venue"],
        "currency": spec["currency"],
        "last": round(last, 2),
        "changePct": round(change_pct, 2) if change_pct is not None else None,
        "dataMode": "live",
    }


def build_technicals(symbol: str, meta: dict, daily: list[dict], intraday_15: list[dict], hourly: list[dict]) -> dict:
    spec = INSTRUMENTS[symbol]
    quote = build_quote(symbol, meta, daily)
    frames = {
        "1D": _frame(daily, 32),
        "15m": _frame(intraday_15, 32),
        "1h": _frame(hourly, 32),
        "4h": _frame(resample(hourly, 4), 32),
    }
    pivots = None
    session_low = session_high = None
    if len(daily) >= 2:
        prior = daily[-2]
        pivots = floor_pivots(prior["h"], prior["l"], prior["c"])
        session_high = round(daily[-1]["h"], 2)
        session_low = round(daily[-1]["l"], 2)
    volumes = [bar["v"] for bar in daily if bar["v"] > 0]
    rvol = None
    if len(volumes) >= 21 and sum(volumes[-21:-1]) > 0:
        rvol = volumes[-1] / (sum(volumes[-21:-1]) / 20)
    day = frames["1D"] or {}
    change = quote["changePct"] or 0.0
    week_high = meta.get("fiftyTwoWeekHigh")
    week_low = meta.get("fiftyTwoWeekLow")
    return {
        "symbol": symbol,
        "name": spec["name"],
        "venue": spec["venue"],
        "currency": spec["currency"],
        "dataMode": "live",
        "delayLabel": "Yahoo daily and intraday bars",
        "last": quote["last"],
        "changePct": quote["changePct"],
        "biasLabel": day.get("trend") or "Mixed Trend",
        "contextLabel": "Active context",
        "sessionLow": session_low,
        "sessionHigh": session_high,
        "week52Low": round(float(week_low), 2) if week_low is not None else None,
        "week52High": round(float(week_high), 2) if week_high is not None else None,
        "rvol": round(rvol, 2) if rvol is not None else None,
        "openInterest": None,
        "openInterestChangePct": None,
        "catalyst": None,
        "pivots": pivots,
        "levelsAvailable": pivots is not None,
        "technicalReading": _reading(day, change, rvol),
        "frames": {key: value for key, value in frames.items() if value},
    }


def spark_from_daily(daily: list[dict]) -> dict:
    frame = _frame(daily, 16)
    if not frame:
        return {"rsi": None, "trend": None, "points": []}
    return {
        "rsi": frame["rsi14"],
        "trend": frame["trend"],
        "points": frame["points"][-16:],
    }


def load_instrument(symbol: str, with_intraday: bool) -> tuple[dict, dict]:
    spec = INSTRUMENTS[symbol]
    meta, daily = fetch_chart(spec["yahoo"], "1d", "1y")
    quote = build_quote(symbol, meta, daily)
    if not with_intraday:
        return quote, {"meta": meta, "daily": daily}
    _, bars_15 = fetch_chart(spec["yahoo"], "15m", "5d")
    _, bars_60 = fetch_chart(spec["yahoo"], "60m", "1mo")
    technicals = build_technicals(symbol, meta, daily, bars_15, bars_60)
    spark = (technicals.get("frames") or {}).get("1D") or {}
    quote["spark"] = {
        "rsi": spark.get("rsi14"),
        "trend": spark.get("trend"),
        "points": (spark.get("points") or [])[-16:],
    }
    return quote, technicals
