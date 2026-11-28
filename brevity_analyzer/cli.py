"""CLI entrypoint for testing Brevity's Multi-Asset & Tech News Analyzer."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

from .engine import NewsAnalyzer
from .models import AnalyzedNewsCard, MarketSnapshot, RawNewsEvent, SourceTier
from .product import CRUDE_BRIEF, analyze_screenshot
from .sources import SOURCE_CATALOG, fetch_live_public_news, get_adaptive_poll_interval_ms

DEMO_STREAM: list[tuple[RawNewsEvent, MarketSnapshot | None]] = [
    (
        RawNewsEvent(
            headline="TSMC accelerates CoWoS-L advanced packaging capacity by 35% ahead of schedule on surging Blackwell and custom AI ASIC wafer orders",
            body=(
                "Supply-chain filings indicate Taiwan Semiconductor Manufacturing Co. pulled forward "
                "tool installations across two AP8 lines, easing HBM3e packaging bottlenecks by Q3."
            ),
            source_id="alpaca_benzinga_ws",
            source_name="Benzinga Real-Time Wire",
            source_tier=SourceTier.TIER_0_WIRE,
            url="https://brevity.local/wire/tsmc-cowos-expansion?utm_source=wire",
        ),
        MarketSnapshot(
            symbol="NVDA",
            price=142.80,
            session_vwap=139.90,
            rsi_14=63.0,
            atr_14_pct=3.4,
            rvol=2.6,
            iv_rank=54.0,
        ),
    ),
    # Syndicated rewrite 2 minutes later -> tests 64-bit SimHash story clustering!
    (
        RawNewsEvent(
            headline="TSMC pulls forward CoWoS-L AI chip packaging capacity expansion by 35% amid strong Nvidia Blackwell demand",
            body="Taiwan Semiconductor is expanding CoWoS-L and HBM3e packaging output ahead of schedule.",
            source_id="arstechnica_rss",
            source_name="Secondary Tech Syndicate RSS",
            source_tier=SourceTier.TIER_2_RSS,
            url="https://syndicate.local/articles/tsmc-cowos-demand",
        ),
        None,
    ),
    (
        RawNewsEvent(
            headline="US Core CPI jumps +0.5% MoM vs +0.3% consensus as 10Y Treasury yields spike 14 bps",
            body=(
                "Supercore services inflation re-accelerated, prompting FOMC rate futures to price out "
                "near-term cuts while DXY broke above session highs."
            ),
            source_id="fed_monetary_rss",
            source_name="Macro Economic Wire",
            source_tier=SourceTier.TIER_0_WIRE,
            url="https://brevity.local/macro/us-cpi-hot-print",
        ),
        MarketSnapshot(
            symbol="QQQ",
            price=498.20,
            session_vwap=503.40,
            rsi_14=41.0,
            atr_14_pct=1.6,
            rvol=3.1,
            iv_rank=79.0,
        ),
    ),
    (
        RawNewsEvent(
            headline="Binance and Upbit announce spot and 50x perpetual listing as zkEVM rollup cuts prover latency to 400ms",
            body=(
                "The zero-knowledge prover upgrade cut proof costs by 68% on mainnet. Perpetual open "
                "interest surged $190M within 3 minutes of the exchange webhook."
            ),
            source_id="tree_of_alpha_ws",
            source_name="Tree of Alpha WSS",
            source_tier=SourceTier.TIER_0_WIRE,
            url="https://brevity.local/crypto/zkevm-perp-listing",
        ),
        MarketSnapshot(
            symbol="ETH-USD",
            price=3420.0,
            session_vwap=3365.0,
            rsi_14=78.0,
            atr_14_pct=4.2,
            rvol=2.9,
            funding_rate_bps=6.2,
        ),
    ),
    (
        RawNewsEvent(
            headline="CISA adds active unauthenticated RCE zero-day (CVE-2026-4412, CVSS 9.8) in enterprise edge firewall OS",
            body=(
                "Federal agencies ordered to patch within 48 hours after attackers bypassed management "
                "authentication to exfiltrate session tokens."
            ),
            source_id="cisa_kev_json",
            source_name="CISA KEV Feed",
            source_tier=SourceTier.TIER_1_FAST,
            url="https://brevity.local/security/cve-2026-4412",
        ),
        None,
    ),
]


def format_card(card: AnalyzedNewsCard) -> str:
    t = card.trade_lens
    tech = card.tech_lens
    status = (
        "BREAKING FIRST-TO-BREAK"
        if card.is_breaking
        else f"SYNDICATED CORROBORATION (x{card.corroboration_count})"
    )
    lines = [
        "=" * 88,
        f"[{t.priority_tier} | Impact {t.composite_impact}/100 | Sentiment {t.sentiment_score:+.2f}] {status}",
        f"Headline : {card.headline}",
        f"Source   : {card.source_name} ({card.source_tier}) | Cluster {card.cluster_id} ({card.simhash_hex})",
        "-" * 88,
        f"TECH LENS  -> Domain: {tech.domain}",
        f"  Primitives : {', '.join(tech.engineering_primitives)}",
        f"  Specs/CVEs : {', '.join(tech.quantitative_specs + tech.cve_identifiers) or 'Qualitative architecture shift'}",
        f"  Arch Note  : {tech.architecture_implication}",
        "-" * 88,
        f"TRADE LENS -> {t.catalyst_category} | Horizon: {t.primary_horizon}",
        f"  Direction  : {t.directional_summary}",
    ]
    for sig in t.signals:
        lines.append(
            f"  [{sig.role.upper():13s}] {sig.symbol:22s} | {sig.directional_bias:28s} | {sig.horizon}"
        )
    lines.append(f"  Confluence : {t.technical_confluence}")
    lines.append(f"  Risk Rule  : {t.invalidation_risk}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Brevity Multi-Asset Trading & Tech News Analyzer"
    )
    parser.add_argument("--demo", action="store_true", help="Run curated multi-asset & dedup demo stream")
    parser.add_argument("--live", action="store_true", help="Fetch & analyze live public Tech/Cyber/Macro/Crypto feeds")
    parser.add_argument("--sources", action="store_true", help="Print configured source catalog & burst polling schedule")
    parser.add_argument("--headline", type=str, help="Analyze a custom headline")
    parser.add_argument("--body", type=str, default="", help="Optional body snippet for custom headline")
    parser.add_argument("--tier", choices=["tier0", "tier1", "tier2"], default="tier0")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument(
        "--screens",
        action="store_true",
        help="Recompute the feed brief and MCX crude drawer from the product screenshots",
    )
    args = parser.parse_args()

    if args.screens:
        report = analyze_screenshot()
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Brief words: {report['brief_words']} (target {report['brief_word_target']})")
            print(CRUDE_BRIEF)
            print("-" * 72)
            print(f"Reading: {report['technical_reading']}")
            print(
                f"1D RSI {report['drawer_rsi_1d']} {report['drawer_rsi_band']} | "
                f"card chip RSI {report['card_chip_rsi']} (separate field)"
            )
            print(f"{report['trend_regime']}, {report['trend_location']}")
            print(
                f"Pivots match session high/low: {report['pivots_match_session_range']} | "
                f"reference close Rs {report['pivot_reference_close']} | "
                f"last Rs {report['last']} is {report['distance_to_s1']:+.2f} vs S1"
            )
            print(f"Trader note (user-owned): {report['trader_note']}")
        return

    analyzer = NewsAnalyzer()

    if args.sources:
        now = datetime.now(timezone.utc)
        rows = [
            {
                "source_id": s.source_id,
                "vertical": s.vertical,
                "tier": s.tier.value,
                "protocol": s.protocol,
                "steady_ms": s.steady_poll_ms,
                "macro_burst_ms": get_adaptive_poll_interval_ms(s, now, [now]),
                "trading_focus": s.trading_focus,
            }
            for s in SOURCE_CATALOG
        ]
        print(json.dumps(rows, indent=2))
        return

    cards: list[AnalyzedNewsCard] = []

    if args.headline:
        ev = RawNewsEvent(
            headline=args.headline,
            body=args.body,
            source_name="CLI Direct Input",
            source_tier=SourceTier(args.tier),
        )
        card = analyzer.analyze(ev, enable_llm_deep_path=True)
        if card:
            cards.append(card)
    elif args.live:
        live_events = fetch_live_public_news(per_source_limit=2)
        for ev in live_events:
            card = analyzer.analyze(ev, enable_llm_deep_path=True)
            if card:
                cards.append(card)
        cards.sort(key=lambda c: c.trade_lens.composite_impact, reverse=True)
    else:
        for ev, mkt in DEMO_STREAM:
            card = analyzer.analyze(ev, market=mkt)
            if card:
                cards.append(card)

    if args.json:
        print(json.dumps([c.to_dict() for c in cards], indent=2))
    else:
        for card in cards:
            print(format_card(card))


if __name__ == "__main__":
    main()
