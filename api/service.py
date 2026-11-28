"""Cached assembly of the live feed and the drawer snapshot."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from .market import INSTRUMENTS, WATCHLIST_ORDER, fetch_chart, spark_from_daily, build_quote, build_technicals
from .normalize import attach_quotes, collect_raw, normalize_briefs, source_catalog
from .sample_data import sample_briefs, sample_quotes, sample_technicals

_CACHE: dict[str, object] = {"feed_at": 0.0, "feed": None, "charts": {}}
FEED_TTL = 120.0
CHART_TTL = 120.0


def _daily(symbol: str) -> tuple[str, dict, list[dict], str | None]:
    spec = INSTRUMENTS[symbol]
    try:
        meta, bars = fetch_chart(spec["yahoo"], "1d", "1y")
        return symbol, meta, bars, None
    except Exception as exc:
        return symbol, {}, [], f"{type(exc).__name__}: {exc}"


def live_feed(force: bool = False) -> dict:
    now = time.time()
    cached = _CACHE.get("feed")
    if not force and isinstance(cached, dict) and now - float(_CACHE["feed_at"]) < FEED_TTL:
        return cached

    raw_items: list[dict] = []
    statuses: list[dict] = []
    charts: dict[str, tuple[dict, list[dict]]] = {}
    quote_errors: list[dict] = []

    with ThreadPoolExecutor(max_workers=8) as pool:
        news_future = pool.submit(collect_raw)
        quote_futures = [pool.submit(_daily, symbol) for symbol in WATCHLIST_ORDER]
        raw_items, statuses = news_future.result()
        for future in as_completed(quote_futures):
            symbol, meta, bars, error = future.result()
            if error or not bars:
                quote_errors.append({"symbol": symbol, "error": error or "empty chart"})
                continue
            charts[symbol] = (meta, bars)

    quotes = []
    quotes_by_symbol: dict[str, dict] = {}
    for symbol in WATCHLIST_ORDER:
        if symbol not in charts:
            continue
        meta, bars = charts[symbol]
        quote = build_quote(symbol, meta, bars)
        quote["spark"] = spark_from_daily(bars)
        quotes.append({key: value for key, value in quote.items() if key != "spark"} | {"spark": quote["spark"]})
        quotes_by_symbol[symbol] = quote

    briefs = attach_quotes(normalize_briefs(raw_items), quotes_by_symbol)
    payload = {
        "mode": "live",
        "fetchedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
        "sources": statuses,
        "quoteErrors": quote_errors,
        "quotes": [{key: value for key, value in quote.items() if key != "spark"} for quote in quotes],
        "briefs": briefs,
    }
    _CACHE["feed"] = payload
    _CACHE["feed_at"] = now
    _CACHE["charts"] = {symbol: {"meta": meta, "daily": bars, "at": now} for symbol, (meta, bars) in charts.items()}
    return payload


def live_technicals(symbol: str) -> dict | None:
    if symbol not in INSTRUMENTS:
        return None
    now = time.time()
    charts: dict = _CACHE.setdefault("charts", {})  # type: ignore[assignment]
    entry = charts.get(symbol)
    if not entry or now - float(entry.get("at", 0)) > CHART_TTL:
        symbol_key, meta, bars, error = _daily(symbol)
        if error or not bars:
            return None
        entry = {"meta": meta, "daily": bars, "at": now, "intraday": None}
        charts[symbol_key] = entry
    intraday = entry.get("intraday")
    if not intraday or now - float(intraday.get("at", 0)) > CHART_TTL:
        spec = INSTRUMENTS[symbol]
        try:
            _, bars_15 = fetch_chart(spec["yahoo"], "15m", "5d")
            _, bars_60 = fetch_chart(spec["yahoo"], "60m", "1mo")
        except Exception:
            bars_15, bars_60 = [], []
        intraday = {"bars15": bars_15, "bars60": bars_60, "at": now}
        entry["intraday"] = intraday
    return build_technicals(
        symbol,
        entry["meta"],
        entry["daily"],
        intraday["bars15"],
        intraday["bars60"],
    )


def feed(mode: str) -> dict:
    if mode == "sample":
        return {
            "mode": "sample",
            "fetchedAt": None,
            "sources": source_catalog(),
            "quoteErrors": [],
            "quotes": sample_quotes(),
            "briefs": sample_briefs(),
        }
    return live_feed()


def technicals(symbol: str, mode: str) -> dict | None:
    if mode == "sample":
        return sample_technicals(symbol)
    return live_technicals(symbol)
