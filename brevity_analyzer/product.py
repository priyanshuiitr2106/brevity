"""Screen contract for the Brevity feed and the MCX crude technicals drawer.

Figures and labels come from the product screenshots (sample data). The
functions below recompute the readings the drawer shows. They do not invent
15m, 1h, 4h, or WTI pivot values, because those are not on the screen.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


CRUDE_BRIEF = (
    "Crude oil futures dipped after weekly US Energy Information Administration "
    "data showed commercial stockpiles expanding by 3.6 million barrels, "
    "outpacing consensus estimates of a modest draw. Refinery runs eased ahead "
    "of seasonal maintenance while higher domestic output pressured near-month "
    "spreads, leaving MCX and WTI contracts testing lower support zones near "
    "key short-term moving averages today."
)

TRADER_NOTE = "Watching Rs 5,780 MCX S1 reaction post EIA inventory release."


@dataclass(frozen=True, slots=True)
class QuoteChip:
    symbol: str
    venue: str
    last: float
    change_pct: float
    currency: str


@dataclass(frozen=True, slots=True)
class PivotSet:
    s2: float
    s1: float
    pivot: float
    r1: float
    r2: float
    reference_close: float


@dataclass(frozen=True, slots=True)
class CrudeDrawer:
    """1D MCX crude snapshot as shown. Other timeframes are not in the capture."""

    symbol: str
    venue: str
    delay_label: str
    data_mode: str
    last: float
    change_pct: float
    bias_label: str
    context_label: str
    timeframe: str
    session_low: float
    session_high: float
    week52_low: float
    week52_high: float
    ema20: float
    ema50: float
    rsi14: float
    rvol: float
    open_interest: str
    open_interest_change_pct: float
    catalyst: str
    pivot: float
    s1: float
    s2: float
    r1: float
    r2: float


WATCHLIST: tuple[QuoteChip, ...] = (
    QuoteChip("HDFCBANK", "NSE", 1742.60, 0.85, "INR"),
    QuoteChip("INFY", "NSE", 1894.20, 0.34, "INR"),
    QuoteChip("RELIANCE", "NSE", 1296.40, -0.22, "INR"),
    QuoteChip("NIFTY", "NSE", 24180.50, 0.42, "INR"),
    QuoteChip("CRUDE", "MCX", 5860.0, -1.48, "INR"),
)

WTI_CHIP = QuoteChip("WTI", "reference", 68.40, -1.55, "USD")

CRUDE_DRAWER = CrudeDrawer(
    symbol="CRUDE",
    venue="MCX",
    delay_label="Delayed 15m snapshot",
    data_mode="sample",
    last=5860.0,
    change_pct=-1.48,
    bias_label="Mildly bearish",
    context_label="Active context",
    timeframe="1D",
    session_low=5820.0,
    session_high=5975.0,
    week52_low=5410.0,
    week52_high=6690.0,
    ema20=5954.91,
    ema50=5978.19,
    rsi14=17.1,
    rvol=1.58,
    open_interest="18.4K",
    open_interest_change_pct=6.40,
    catalyst="US inventory data",
    pivot=5914.33,
    s1=5853.67,
    s2=5759.33,
    r1=6008.67,
    r2=6069.33,
)

# Compact chip on the brief card. It is not the 1D drawer RSI.
CARD_CHIP_RSI = 41.8
CARD_CHIP_TREND = "Bearish Trend"


def word_count(text: str) -> int:
    return len(text.split())


def rsi_band(rsi: float) -> str:
    if rsi < 30:
        return "Oversold"
    if rsi > 70:
        return "Overbought"
    return "Mid-range"


def trend_regime(last: float, ema20: float, ema50: float) -> tuple[str, str]:
    """Return (regime name, location vs the 20-period average)."""
    if last < ema20 < ema50:
        regime = "Bearish Trend"
    elif last > ema20 > ema50:
        regime = "Bullish Trend"
    else:
        regime = "Mixed Trend"
    location = "Below 20-day average" if last < ema20 else "Above 20-day average"
    return regime, location


def price_oi_reading(price_change_pct: float, oi_change_pct: float) -> str:
    """Classic price-and-open-interest reading. The falling/rising case matches the drawer."""
    price_down = price_change_pct < 0
    oi_up = oi_change_pct > 0
    if price_down and oi_up:
        return "Falling price with rising open interest suggests fresh selling"
    if price_down and not oi_up:
        return "Falling price with falling open interest suggests long unwinding"
    if (not price_down) and oi_up:
        return "Rising price with rising open interest suggests fresh buying"
    return "Rising price with falling open interest suggests short covering"


def implied_reference_close(pivot: float, high: float, low: float) -> float:
    """Close implied by the floor-pivot identity P = (H + L + C) / 3."""
    return 3 * pivot - high - low


def floor_pivots(high: float, low: float, close: float) -> PivotSet:
    pivot = (high + low + close) / 3
    span = high - low
    return PivotSet(
        pivot=pivot,
        r1=2 * pivot - low,
        s1=2 * pivot - high,
        r2=pivot + span,
        s2=pivot - span,
        reference_close=close,
    )


def pivots_match_drawer(drawer: CrudeDrawer, tolerance: float = 0.02) -> tuple[bool, float]:
    """Check the on-screen S/P/R set against session high, session low, and P."""
    close = implied_reference_close(drawer.pivot, drawer.session_high, drawer.session_low)
    rebuilt = floor_pivots(drawer.session_high, drawer.session_low, close)
    ok = all(
        abs(getattr(rebuilt, name) - getattr(drawer, name)) <= tolerance
        for name in ("s2", "s1", "pivot", "r1", "r2")
    )
    return ok, close


def range_position(last: float, low: float, high: float) -> float:
    span = high - low
    if span <= 0:
        return 0.0
    return (last - low) / span


def analyze_screenshot() -> dict[str, object]:
    drawer = CRUDE_DRAWER
    pivots_ok, reference_close = pivots_match_drawer(drawer)
    regime, location = trend_regime(drawer.last, drawer.ema20, drawer.ema50)
    reading = price_oi_reading(drawer.change_pct, drawer.open_interest_change_pct)
    return {
        "data_mode": drawer.data_mode,
        "delay": drawer.delay_label,
        "brief_words": word_count(CRUDE_BRIEF),
        "brief_word_target": "50-60",
        "brief_in_band": 50 <= word_count(CRUDE_BRIEF) <= 60,
        "byline": "Reuters Energy",
        "deduped_outlets": 2,
        "headline": "Crude slips on rising US inventories",
        "technical_reading": reading,
        "reading_matches_drawer": reading.startswith("Falling price with rising open interest"),
        "bias_label": drawer.bias_label,
        "context_label": drawer.context_label,
        "trend_regime": regime,
        "trend_location": location,
        "ema20": drawer.ema20,
        "ema50": drawer.ema50,
        "drawer_rsi_1d": drawer.rsi14,
        "drawer_rsi_band": rsi_band(drawer.rsi14),
        "card_chip_rsi": CARD_CHIP_RSI,
        "card_chip_label": CARD_CHIP_TREND,
        "rsi_fields_differ": CARD_CHIP_RSI != drawer.rsi14,
        "pivots_match_session_range": pivots_ok,
        "pivot_reference_close": round(reference_close, 2),
        "last": drawer.last,
        "distance_to_s1": round(drawer.last - drawer.s1, 2),
        "session_range_position": round(range_position(drawer.last, drawer.session_low, drawer.session_high), 4),
        "week52_position": round(range_position(drawer.last, drawer.week52_low, drawer.week52_high), 4),
        "rvol": drawer.rvol,
        "open_interest": drawer.open_interest,
        "open_interest_change_pct": drawer.open_interest_change_pct,
        "catalyst": drawer.catalyst,
        "trader_note": TRADER_NOTE,
        "trader_note_owner": "user",
        "wti": asdict(WTI_CHIP),
        "watchlist": [asdict(q) for q in WATCHLIST],
        "video_brief": {
            "title": "Nifty Weekly Outlook: Banking Flows, Expiry OI & Key Levels to Watch",
            "creator": "Market Pulse India",
            "duration": "1:25:20",
            "nested_clip": "Macro Cues, Yields & Rupee Range",
            "nested_duration": "04:10",
            "watchlist_overlap": ["NIFTY", "HDFCBANK", "RELIANCE", "INFY"],
            "label": "Personal opinion, not advice",
            "mentioned_level": "NIFTY Rs 24,200 resistance",
        },
    }
