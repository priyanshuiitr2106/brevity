"""Brevity Multi-Asset Trading & Technical News Analyzer."""

from .dedup import StoryCluster, StoryDeduplicator
from .engine import NewsAnalyzer
from .models import (
    AnalyzedNewsCard,
    MarketSnapshot,
    RawNewsEvent,
    SourceTier,
    TechLens,
    TickerSignal,
    TradeLens,
)
from .sources import SOURCE_CATALOG, SourceDefinition, fetch_live_public_news, get_adaptive_poll_interval_ms

__all__ = [
    "AnalyzedNewsCard",
    "MarketSnapshot",
    "NewsAnalyzer",
    "RawNewsEvent",
    "SOURCE_CATALOG",
    "SourceDefinition",
    "SourceTier",
    "StoryCluster",
    "StoryDeduplicator",
    "TechLens",
    "TickerSignal",
    "TradeLens",
    "fetch_live_public_news",
    "get_adaptive_poll_interval_ms",
]
