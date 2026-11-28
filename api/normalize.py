"""Turn raw wire items into one brief model, then attach live quotes."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from brevity_analyzer.dedup import StoryDeduplicator
from brevity_analyzer.models import RawNewsEvent, SourceTier

from .sources import FEED_SOURCES, FeedSource, fetch_source

MARKET_WORDS = (
    "nifty", "sensex", "stock", "share", "shares", "crude", "oil", "gold",
    "silver", "rupee", "bond", "yield", "bitcoin", "ethereum", "crypto",
    "bank", "reliance", "infosys", "hdfc", "market", "markets", "futures",
    "mcx", "nse", "bse", "inflation", "opec", "copper", "gas", "ipo",
    "fii", "dii", "results", "earnings",
)

TICKER_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("hdfc",), "HDFCBANK"),
    (("infosys", "infy"), "INFY"),
    (("reliance",), "RELIANCE"),
    (("nifty", "sensex"), "NIFTY"),
    (("crude", "wti", "brent", "opec", " oil", "oil "), "WTI"),
    (("gold", "bullion"), "GOLD"),
    (("bitcoin", "btc"), "BTC"),
    (("ethereum", "ether", "eth "), "ETH"),
)

CRYPTO_WORDS = (
    "bitcoin", "ethereum", "crypto", "token", "btc", "ether",
    "binance", "solana", "dogecoin", "stablecoin", "defi",
)
COMMODITY_WORDS = (
    "crude", "brent", "wti", "opec", "gold", "silver", "bullion",
    "natural gas", "copper", "oil ",
)


def clip_words(text: str, limit: int) -> tuple[str, int, bool]:
    words = text.split()
    if len(words) <= limit:
        return text, len(words), False
    clipped = " ".join(words[:limit]).rstrip(".,;:") + "."
    return clipped, limit, True


def classify_lane(feed_lane: str, text: str) -> str:
    lowered = text.lower()
    if any(word in lowered for word in CRYPTO_WORDS):
        return "crypto"
    if any(word in lowered for word in COMMODITY_WORDS):
        return "commodities"
    return feed_lane


def match_tickers(text: str) -> list[str]:
    lowered = f" {text.lower()} "
    found: list[str] = []
    for words, symbol in TICKER_RULES:
        if any(word in lowered for word in words) and symbol not in found:
            found.append(symbol)
    return found[:4]


def catalyst_for(text: str) -> str | None:
    lowered = text.lower()
    if "inventory" in lowered or "eia" in lowered or "stockpile" in lowered:
        return "US inventory data"
    if "rbi" in lowered or "rupee" in lowered:
        return "Rupee and rates"
    if "fomc" in lowered or "federal reserve" in lowered or "rate" in lowered:
        return "Rates"
    if "earnings" in lowered or "results" in lowered:
        return "Earnings"
    return None


def _brief_from_raw(raw: dict) -> dict:
    combined = f"{raw['title']} {raw['body']}"
    if raw["keep"] == "markets" and not any(word in combined.lower() for word in MARKET_WORDS):
        return {}
    lane = classify_lane(raw["sourceLane"], combined)
    body_source = raw["body"] or raw["title"]
    body, word_count, clipped = clip_words(body_source, 60)
    full, _, _ = clip_words(body_source, 180)
    published: datetime | None = raw["publishedAt"]
    if published is None:
        published = datetime.now(timezone.utc)
    url = raw["url"] or raw["title"]
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    return {
        "id": digest,
        "kind": "brief",
        "lane": lane,
        "headline": raw["title"],
        "body": body,
        "bodyFull": full,
        "wordCount": word_count,
        "wordTarget": "50-60",
        "clipped": clipped,
        "publishedAt": published.isoformat(),
        "source": {"name": raw["sourceName"], "url": raw["url"]},
        "dedupedOutlets": 0,
        "tickerSymbols": match_tickers(combined),
        "catalyst": catalyst_for(combined),
        "traderNote": "",
        "dataMode": "live",
        "desk": raw["sourceName"],
    }


def collect_raw() -> tuple[list[dict], list[dict]]:
    statuses: list[dict] = []
    raw_items: list[dict] = []
    for source in FEED_SOURCES:
        items, error = fetch_source(source)
        statuses.append(
            {
                "id": source.id,
                "name": source.name,
                "lane": source.lane,
                "url": source.url,
                "ok": error is None,
                "count": len(items),
                "error": error,
            }
        )
        raw_items.extend(items)
    return raw_items, statuses


def normalize_briefs(raw_items: list[dict]) -> list[dict]:
    ordered = sorted(
        raw_items,
        key=lambda item: item["publishedAt"] or datetime.min.replace(tzinfo=timezone.utc),
    )
    deduper = StoryDeduplicator()
    kept: dict[str, dict] = {}
    sequence: list[str] = []
    for raw in ordered:
        brief = _brief_from_raw(raw)
        if not brief:
            continue
        published = datetime.fromisoformat(brief["publishedAt"])
        event = RawNewsEvent(
            headline=brief["headline"],
            body=brief["body"],
            source_id=raw["sourceId"],
            source_name=brief["source"]["name"],
            source_tier=SourceTier.TIER_2_RSS,
            url=brief["source"]["url"],
            published_at=published,
        )
        result = deduper.ingest(event)
        if result.is_exact_duplicate:
            continue
        cluster_id = result.cluster.cluster_id
        if not result.is_breaking_cluster and cluster_id in kept:
            kept[cluster_id]["dedupedOutlets"] = result.cluster.corroboration_count - 1
            continue
        if cluster_id not in kept:
            sequence.append(cluster_id)
        kept[cluster_id] = brief
    briefs = [kept[key] for key in sequence if key in kept]
    briefs.sort(key=lambda item: item["publishedAt"], reverse=True)
    return briefs[:24]


def attach_quotes(briefs: list[dict], quotes_by_symbol: dict[str, dict]) -> list[dict]:
    for brief in briefs:
        chips = []
        spark = None
        for symbol in brief.get("tickerSymbols") or []:
            quote = quotes_by_symbol.get(symbol)
            if not quote:
                continue
            chips.append(
                {
                    "symbol": quote["symbol"],
                    "venue": quote["venue"],
                    "last": quote["last"],
                    "changePct": quote["changePct"],
                    "currency": quote["currency"],
                }
            )
            if spark is None and quote.get("spark"):
                spark = quote["spark"]
        brief["tickers"] = chips
        brief["spark"] = spark
        brief.pop("tickerSymbols", None)
    return briefs


def source_catalog() -> list[dict]:
    return [
        {"id": source.id, "name": source.name, "lane": source.lane, "url": source.url, "kind": "rss"}
        for source in FEED_SOURCES
    ]


def empty_source_status(source: FeedSource) -> dict:
    return {
        "id": source.id,
        "name": source.name,
        "lane": source.lane,
        "url": source.url,
        "ok": False,
        "count": 0,
        "error": None,
    }
