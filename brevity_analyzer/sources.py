"""Multi-asset trading & tech news source planning registry and live stdlib fetcher."""

from __future__ import annotations

import json
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from .models import RawNewsEvent, SourceTier


@dataclass(frozen=True, slots=True)
class SourceDefinition:
    source_id: str
    name: str
    vertical: str  # equities | crypto | forex | commodities | options | tech
    tier: SourceTier
    protocol: str
    endpoint: str
    steady_poll_ms: int
    burst_poll_ms: int
    rate_limit_note: str
    requires_api_key: bool
    trading_focus: str


SOURCE_CATALOG: tuple[SourceDefinition, ...] = (
    # --- EQUITIES ---
    SourceDefinition(
        source_id="alpaca_benzinga_ws",
        name="Alpaca / Benzinga Real-Time News WSS",
        vertical="equities",
        tier=SourceTier.TIER_0_WIRE,
        protocol="wss",
        endpoint="wss://stream.data.alpaca.markets/v1beta1/news",
        steady_poll_ms=0,
        burst_poll_ms=0,
        rate_limit_note="Persistent WebSocket stream; ticker-tagged JSON frames",
        requires_api_key=True,
        trading_focus="Earnings beats/misses, guidance changes, M&A rumors, trading halts",
    ),
    SourceDefinition(
        source_id="sec_edgar_8k",
        name="SEC EDGAR Latest 8-K Filings",
        vertical="equities",
        tier=SourceTier.TIER_0_WIRE,
        protocol="atom",
        endpoint="https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&output=atom",
        steady_poll_ms=2000,
        burst_poll_ms=400,
        rate_limit_note="Strict SEC cap <= 10 req/s; requires descriptive User-Agent header",
        requires_api_key=False,
        trading_focus="Material corporate events, executive departures, debt/financing, M&A contracts",
    ),
    # --- CRYPTO & DEFI ---
    SourceDefinition(
        source_id="tree_of_alpha_ws",
        name="Tree of Alpha / Exchange Listing Stream",
        vertical="crypto",
        tier=SourceTier.TIER_0_WIRE,
        protocol="wss",
        endpoint="wss://news.treeofalpha.com/ws",
        steady_poll_ms=0,
        burst_poll_ms=0,
        rate_limit_note="Sub-second push stream covering Binance/Upbit/Coinbase webhooks",
        requires_api_key=False,
        trading_focus="Spot/Perp exchange listings, delistings, ETF flows, protocol exploits",
    ),
    SourceDefinition(
        source_id="coindesk_rss",
        name="CoinDesk Markets & Protocol RSS",
        vertical="crypto",
        tier=SourceTier.TIER_2_RSS,
        protocol="rss",
        endpoint="https://www.coindesk.com/arc/outboundfeeds/rss/",
        steady_poll_ms=45000,
        burst_poll_ms=10000,
        rate_limit_note="Conditional GET with ETag / If-Modified-Since",
        requires_api_key=False,
        trading_focus="L1/L2 upgrades, stablecoin regulation, institutional custody & derivatives",
    ),
    # --- FOREX & MACRO ---
    SourceDefinition(
        source_id="fed_monetary_rss",
        name="Federal Reserve Monetary Policy Releases",
        vertical="forex",
        tier=SourceTier.TIER_0_WIRE,
        protocol="rss",
        endpoint="https://www.federalreserve.gov/feeds/press_monetary.xml",
        steady_poll_ms=15000,
        burst_poll_ms=300,
        rate_limit_note="Burst-polled at FOMC 14:00 ET release windows",
        requires_api_key=False,
        trading_focus="FOMC rate decisions, dot-plot shifts, swap lines, balance sheet QT/QE",
    ),
    # --- COMMODITIES ---
    SourceDefinition(
        source_id="eia_petroleum_api",
        name="EIA Weekly Petroleum & NatGas Inventory API",
        vertical="commodities",
        tier=SourceTier.TIER_0_WIRE,
        protocol="rest_json",
        endpoint="https://api.eia.gov/v2/petroleum/sum/sndw/data/",
        steady_poll_ms=60000,
        burst_poll_ms=400,
        rate_limit_note="Burst-polled Wed/Thu 10:30:00 ET for crude & gas storage surprises",
        requires_api_key=True,
        trading_focus="WTI/Brent crude draws, distillate demand, Henry Hub NatGas storage",
    ),
    SourceDefinition(
        source_id="oilprice_rss",
        name="OilPrice Energy & Geopolitics RSS",
        vertical="commodities",
        tier=SourceTier.TIER_2_RSS,
        protocol="rss",
        endpoint="https://oilprice.com/rss/main",
        steady_poll_ms=60000,
        burst_poll_ms=15000,
        rate_limit_note="Standard RSS conditional polling",
        requires_api_key=False,
        trading_focus="OPEC+ quotas, tanker chokepoints, LNG terminals, metals & mining",
    ),
    # --- OPTIONS & VOLATILITY ---
    SourceDefinition(
        source_id="polygon_options_anomaly",
        name="Polygon / CBOE Options & Volatility Feed",
        vertical="options",
        tier=SourceTier.TIER_1_FAST,
        protocol="wss",
        endpoint="wss://socket.polygon.io/options",
        steady_poll_ms=5000,
        burst_poll_ms=1000,
        rate_limit_note="Commercial market data license",
        requires_api_key=True,
        trading_focus="0DTE sweep clusters, IV Rank spikes ahead of earnings, put-call skew",
    ),
    # --- TECH, AI, SEMICONDUCTORS & CYBERSECURITY ---
    SourceDefinition(
        source_id="hackernews_top",
        name="Hacker News Firebase Realtime API",
        vertical="tech",
        tier=SourceTier.TIER_1_FAST,
        protocol="rest_json",
        endpoint="https://hacker-news.firebaseio.com/v0/topstories.json",
        steady_poll_ms=15000,
        burst_poll_ms=5000,
        rate_limit_note="Public Firebase JSON API; track score velocity pts/min",
        requires_api_key=False,
        trading_focus="AI model releases, cloud outages, open-source disrupters, silicon benchmarks",
    ),
    SourceDefinition(
        source_id="cisa_kev_json",
        name="CISA Known Exploited Vulnerabilities (KEV)",
        vertical="tech",
        tier=SourceTier.TIER_1_FAST,
        protocol="rest_json",
        endpoint="https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
        steady_poll_ms=30000,
        burst_poll_ms=10000,
        rate_limit_note="Public U.S. government JSON feed",
        requires_api_key=False,
        trading_focus="Active zero-day exploits affecting enterprise software & cyber stocks (PANW, CRWD, FTNT)",
    ),
    SourceDefinition(
        source_id="arstechnica_rss",
        name="Ars Technica Tech & Silicon RSS",
        vertical="tech",
        tier=SourceTier.TIER_2_RSS,
        protocol="rss",
        endpoint="https://feeds.arstechnica.com/arstechnica/index",
        steady_poll_ms=60000,
        burst_poll_ms=20000,
        rate_limit_note="Public RSS",
        requires_api_key=False,
        trading_focus="Deep hardware, semiconductor node shifts, OS kernel & cloud architecture",
    ),
)


def get_adaptive_poll_interval_ms(
    source: SourceDefinition,
    now: datetime,
    scheduled_macro_releases: list[datetime],
) -> int:
    """
    Compute dynamic polling interval. Switches from steady_poll_ms to burst_poll_ms
    inside [T - 30s, T + 180s] around scheduled CPI, FOMC, NFP, EIA, or Earnings prints.
    """
    if source.steady_poll_ms == 0:
        return 0  # Persistent streaming WebSocket
    for release_ts in scheduled_macro_releases:
        delta_sec = (now - release_ts).total_seconds()
        if -30.0 <= delta_sec <= 180.0:
            return source.burst_poll_ms
    return source.steady_poll_ms


def _http_get(url: str, timeout: float = 6.0) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "BrevityNewsAnalyzer/1.0 (+https://brevity.local; research@brevity.local)",
            "Accept": "application/rss+xml, application/xml, application/json, text/xml;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _parse_rss_items(
    xml_bytes: bytes,
    source: SourceDefinition,
    limit: int = 4,
) -> list[RawNewsEvent]:
    events: list[RawNewsEvent] = []
    root = ET.fromstring(xml_bytes)

    # RSS 2.0 <item>
    for item in root.findall(".//item")[:limit]:
        title = (item.findtext("title") or "").strip()
        desc = (item.findtext("description") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_raw = (item.findtext("pubDate") or "").strip()
        pub_dt = datetime.now(timezone.utc)
        if pub_raw:
            try:
                pub_dt = parsedate_to_datetime(pub_raw).astimezone(timezone.utc)
            except Exception:
                pass
        if title:
            events.append(
                RawNewsEvent(
                    headline=title,
                    body=re_strip_html(desc)[:500],
                    source_id=source.source_id,
                    source_name=source.name,
                    source_tier=source.tier,
                    url=link,
                    published_at=pub_dt,
                )
            )
    return events


def re_strip_html(raw: str) -> str:
    out: list[str] = []
    in_tag = False
    for ch in raw:
        if ch == "<":
            in_tag = True
        elif ch == ">":
            in_tag = False
            out.append(" ")
        elif not in_tag:
            out.append(ch)
    return " ".join("".join(out).split())


def fetch_live_public_news(per_source_limit: int = 3) -> list[RawNewsEvent]:
    """
    Fetch real, live news events from public keyless Tech, Cyber, Crypto, and Macro feeds
    using Python's standard library.
    """
    collected: list[RawNewsEvent] = []

    # 1. Hacker News top stories (Firebase JSON)
    hn_def = next(s for s in SOURCE_CATALOG if s.source_id == "hackernews_top")
    try:
        story_ids = json.loads(_http_get(hn_def.endpoint))[:per_source_limit]
        for sid in story_ids:
            item = json.loads(
                _http_get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json")
            )
            if item and item.get("title"):
                ts = item.get("time")
                pub = (
                    datetime.fromtimestamp(ts, tz=timezone.utc)
                    if isinstance(ts, (int, float))
                    else datetime.now(timezone.utc)
                )
                score = item.get("score", 0)
                comments = item.get("descendants", 0)
                collected.append(
                    RawNewsEvent(
                        headline=item["title"],
                        body=f"Hacker News velocity signal: {score} points, {comments} engineering comments.",
                        source_id=hn_def.source_id,
                        source_name=hn_def.name,
                        source_tier=hn_def.tier,
                        url=item.get("url") or f"https://news.ycombinator.com/item?id={sid}",
                        published_at=pub,
                    )
                )
    except Exception:
        pass

    # 2. CISA Known Exploited Vulnerabilities (latest entries)
    cisa_def = next(s for s in SOURCE_CATALOG if s.source_id == "cisa_kev_json")
    try:
        kev_payload = json.loads(_http_get(cisa_def.endpoint))
        vulns = kev_payload.get("vulnerabilities", [])
        vulns_sorted = sorted(
            vulns, key=lambda v: v.get("dateAdded", ""), reverse=True
        )[:per_source_limit]
        for v in vulns_sorted:
            cve = v.get("cveID", "CVE")
            vendor = v.get("vendorProject", "Enterprise")
            product = v.get("product", "System")
            name = v.get("vulnerabilityName", "")
            short_desc = v.get("shortDescription", "")
            collected.append(
                RawNewsEvent(
                    headline=f"CISA KEV Alert ({cve}): {vendor} {product} — {name}",
                    body=short_desc,
                    source_id=cisa_def.source_id,
                    source_name=cisa_def.name,
                    source_tier=cisa_def.tier,
                    url=f"https://nvd.nist.gov/vuln/detail/{cve}",
                )
            )
    except Exception:
        pass

    # 3. RSS feeds (CoinDesk, Fed, OilPrice, Ars Technica)
    for sid in ("fed_monetary_rss", "coindesk_rss", "oilprice_rss", "arstechnica_rss"):
        src = next(s for s in SOURCE_CATALOG if s.source_id == sid)
        try:
            xml_data = _http_get(src.endpoint)
            collected.extend(_parse_rss_items(xml_data, src, limit=per_source_limit))
        except Exception:
            continue

    return collected
