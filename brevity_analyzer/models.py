"""Canonical data models for Brevity's two-speed tech & trading news analyzer."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class SourceTier(str, Enum):
    TIER_0_WIRE = "tier0"  # <500ms WebSockets, SEC EDGAR, Official Central Bank / EIA releases
    TIER_1_FAST = "tier1"  # 1-15s REST APIs, CISA KEV, Hacker News stream, Exchange blogs
    TIER_2_RSS = "tier2"   # 1-5m Broad editorial RSS, WebSub feeds


class TradingHorizon(str, Enum):
    SCALP = "Scalp (1m-15m)"
    INTRADAY = "Intraday (15m-1d)"
    SWING = "Swing (2d-3w)"
    POSITIONAL = "Positional (1m-6m)"


@dataclass(slots=True)
class RawNewsEvent:
    headline: str
    body: str = ""
    source_id: str = "custom"
    source_name: str = "Custom Input"
    source_tier: SourceTier = SourceTier.TIER_1_FAST
    url: str = ""
    published_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    explicit_tickers: list[str] = field(default_factory=list)


@dataclass(slots=True)
class MarketSnapshot:
    """Real-time technical market state joined from Redis market-tick cache."""

    symbol: str
    price: float
    session_vwap: float
    rsi_14: float = 50.0
    atr_14_pct: float = 2.0
    rvol: float = 1.0
    iv_rank: float | None = None          # 0-100 for equities/options
    funding_rate_bps: float | None = None  # perp funding in bps per 8h


@dataclass(slots=True)
class TechLens:
    """Technical & engineering breakdown surfaced on the Tech News view."""

    domain: str
    engineering_primitives: list[str]
    quantitative_specs: list[str]
    cve_identifiers: list[str]
    architecture_implication: str


@dataclass(slots=True)
class TickerSignal:
    symbol: str
    role: str  # "primary" | "sympathy" | "inverse_hedge"
    asset_class: str
    directional_bias: str
    horizon: str
    rationale: str


@dataclass(slots=True)
class TradeLens:
    """Quantitative trading signal & execution routing."""

    catalyst_category: str
    sentiment_score: float       # [-1.0, +1.0]
    composite_impact: int        # [0, 100]
    priority_tier: str           # "FLASH" | "HIGH" | "STANDARD" | "LOW"
    directional_summary: str
    primary_horizon: str
    signals: list[TickerSignal]
    technical_confluence: str
    invalidation_risk: str
    factor_breakdown: dict[str, int]


@dataclass(slots=True)
class AnalyzedNewsCard:
    cluster_id: str
    simhash_hex: str
    is_breaking: bool
    corroboration_count: int
    analyzed_at_iso: str
    headline: str
    source_name: str
    source_tier: str
    url: str
    tech_lens: TechLens
    trade_lens: TradeLens
    deep_synthesis: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
