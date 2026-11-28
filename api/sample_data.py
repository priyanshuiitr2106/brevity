"""Screenshot fixture, in the same brief and drawer shape as the live API."""

from __future__ import annotations

from brevity_analyzer.product import (
    CARD_CHIP_RSI,
    CARD_CHIP_TREND,
    CRUDE_BRIEF,
    CRUDE_DRAWER,
    TRADER_NOTE,
    WATCHLIST,
    WTI_CHIP,
    word_count,
)

# Illustration of the sample pane's rise-then-drop. Not a market history.
_SAMPLE_PATH = [5810, 5795, 5835, 5888, 5936, 5972, 5994, 6006, 6012, 6004, 5988, 5955, 5910, 5872, 5860]


def sample_quotes() -> list[dict]:
    quotes = []
    for chip in WATCHLIST:
        quotes.append(
            {
                "symbol": chip.symbol,
                "name": chip.symbol,
                "venue": chip.venue,
                "currency": chip.currency,
                "last": chip.last,
                "changePct": chip.change_pct,
                "dataMode": "sample",
            }
        )
    quotes.append(
        {
            "symbol": "WTI",
            "name": "WTI",
            "venue": "reference",
            "currency": WTI_CHIP.currency,
            "last": WTI_CHIP.last,
            "changePct": WTI_CHIP.change_pct,
            "dataMode": "sample",
        }
    )
    return quotes


def sample_briefs() -> list[dict]:
    drawer = CRUDE_DRAWER
    crude = {
        "id": "sample-crude",
        "kind": "brief",
        "lane": "commodities",
        "headline": "Crude slips on rising US inventories",
        "body": CRUDE_BRIEF,
        "bodyFull": CRUDE_BRIEF,
        "wordCount": word_count(CRUDE_BRIEF),
        "wordTarget": "50-60",
        "clipped": False,
        "publishedAt": None,
        "ageLabel": "1d ago",
        "source": {"name": "Reuters Energy", "url": ""},
        "dedupedOutlets": 2,
        "tickers": [
            {
                "symbol": "CRUDE",
                "venue": "MCX",
                "last": drawer.last,
                "changePct": drawer.change_pct,
                "currency": "INR",
            },
            {
                "symbol": "WTI",
                "venue": "reference",
                "last": WTI_CHIP.last,
                "changePct": WTI_CHIP.change_pct,
                "currency": "USD",
            },
        ],
        "spark": {
            "rsi": CARD_CHIP_RSI,
            "trend": CARD_CHIP_TREND,
            "points": [{"t": str(13 + index), "v": value} for index, value in enumerate(_SAMPLE_PATH)],
        },
        "catalyst": drawer.catalyst,
        "traderNote": TRADER_NOTE,
        "dataMode": "sample",
        "desk": "Demo Commodity Desk",
    }
    video = {
        "id": "sample-nifty-video",
        "kind": "video",
        "lane": "equities",
        "headline": "Nifty Weekly Outlook: Banking Flows, Expiry OI & Key Levels to Watch",
        "body": (
            "Creator commentary outlines how NIFTY index structure depends on private bank "
            "leadership near Rs 24,200 resistance, steady IT participation from INFY, and "
            "FII index futures positioning into weekly expiry."
        ),
        "bodyFull": (
            "Creator commentary outlines how NIFTY index structure depends on private bank "
            "leadership near Rs 24,200 resistance, steady IT participation from INFY, and "
            "FII index futures positioning into weekly expiry."
        ),
        "wordCount": 32,
        "wordTarget": "50-60",
        "clipped": False,
        "publishedAt": None,
        "ageLabel": "1d ago",
        "source": {"name": "Market Pulse India", "url": ""},
        "dedupedOutlets": 0,
        "tickers": [
            {"symbol": "NIFTY", "venue": "NSE", "last": 24180.50, "changePct": 0.42, "currency": "INR"},
            {"symbol": "HDFCBANK", "venue": "NSE", "last": 1742.60, "changePct": 0.85, "currency": "INR"},
            {"symbol": "RELIANCE", "venue": "NSE", "last": 1296.40, "changePct": -0.22, "currency": "INR"},
            {"symbol": "INFY", "venue": "NSE", "last": 1894.20, "changePct": 0.34, "currency": "INR"},
        ],
        "spark": None,
        "catalyst": None,
        "traderNote": "",
        "dataMode": "sample",
        "desk": "Market Pulse India",
        "video": {
            "duration": "1:25:20",
            "creator": "Market Pulse India",
            "handle": "@marketpulseindia",
            "watchlistOverlap": ["NIFTY", "HDFCBANK", "RELIANCE", "INFY"],
            "opinionLabel": "Personal opinion, not advice",
            "nestedClip": "Macro Cues, Yields & Rupee Range",
            "nestedDuration": "04:10",
            "nestedNote": "Global bond yield moderation and steady crude prices eased imported inflation pressure on domestic risk sentiment.",
            "nestedTag": "Macro Thesis",
        },
    }
    return [crude, video]


def _sample_frame() -> dict:
    return {
        "rsi14": CRUDE_DRAWER.rsi14,
        "rsiBand": "Oversold",
        "ema20": CRUDE_DRAWER.ema20,
        "ema50": CRUDE_DRAWER.ema50,
        "trend": "Bearish Trend",
        "trendLocation": "Below 20-day average",
        "points": [{"t": str(13 + index), "v": value} for index, value in enumerate(_SAMPLE_PATH)],
    }


def sample_technicals(symbol: str) -> dict | None:
    drawer = CRUDE_DRAWER
    if symbol == "WTI":
        return {
            "symbol": "WTI",
            "name": "WTI",
            "venue": "reference",
            "currency": "USD",
            "dataMode": "sample",
            "delayLabel": "Quote chip only",
            "last": WTI_CHIP.last,
            "changePct": WTI_CHIP.change_pct,
            "biasLabel": "Mildly bearish",
            "contextLabel": "Active context",
            "sessionLow": None,
            "sessionHigh": None,
            "week52Low": None,
            "week52High": None,
            "rvol": None,
            "openInterest": None,
            "openInterestChangePct": None,
            "catalyst": None,
            "pivots": None,
            "levelsAvailable": False,
            "technicalReading": "The sample pane's pivots, RSI, and open interest belong to MCX crude.",
            "frames": {},
        }
    if symbol != "CRUDE":
        return None
    return {
        "symbol": "CRUDE",
        "name": "MCX Crude Oil",
        "venue": drawer.venue,
        "currency": "INR",
        "dataMode": "sample",
        "delayLabel": drawer.delay_label,
        "last": drawer.last,
        "changePct": drawer.change_pct,
        "biasLabel": drawer.bias_label,
        "contextLabel": drawer.context_label,
        "sessionLow": drawer.session_low,
        "sessionHigh": drawer.session_high,
        "week52Low": drawer.week52_low,
        "week52High": drawer.week52_high,
        "rvol": drawer.rvol,
        "openInterest": drawer.open_interest,
        "openInterestChangePct": drawer.open_interest_change_pct,
        "catalyst": drawer.catalyst,
        "pivots": {
            "s2": drawer.s2,
            "s1": drawer.s1,
            "pivot": drawer.pivot,
            "r1": drawer.r1,
            "r2": drawer.r2,
        },
        "levelsAvailable": True,
        "technicalReading": "Falling price with rising open interest suggests fresh selling",
        "frames": {"1D": _sample_frame()},
    }
