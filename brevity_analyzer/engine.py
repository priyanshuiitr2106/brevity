"""Core two-speed News Analyzer engine for Tech & Multi-Asset Trading."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone

from .dedup import StoryDeduplicator
from .models import (
    AnalyzedNewsCard,
    MarketSnapshot,
    RawNewsEvent,
    SourceTier,
    TechLens,
    TickerSignal,
    TradeLens,
    TradingHorizon,
)


@dataclass(frozen=True, slots=True)
class KnowledgeNode:
    name: str
    keywords: tuple[str, ...]
    primary_symbols: tuple[str, ...]
    asset_class: str
    sympathy_symbols: tuple[str, ...]
    inverse_symbols: tuple[str, ...]
    tech_domain: str
    architecture_note: str


KNOWLEDGE_GRAPH: tuple[KnowledgeNode, ...] = (
    KnowledgeNode(
        name="AI Accelerators & Advanced Foundry",
        keywords=(
            "nvidia", "nvda", "tsmc", "cowos", "hbm", "hbm3e", "hbm4", "blackwell",
            "rubin", "wafer", "2nm", "3nm", "euv", "asml", "asic", "cuda", "tensor",
            "semiconductor", "chip", "foundry", "amd", "broadcom",
        ),
        primary_symbols=("NVDA", "TSM"),
        asset_class="Equities & Semiconductor ETFs",
        sympathy_symbols=("AVGO", "AMD", "ASML", "MU", "SOXX"),
        inverse_symbols=(),
        tech_domain="Semiconductors, Packaging & AI Compute",
        architecture_note="Evaluates wafer yield, CoWoS/HBM memory bandwidth bottlenecks, and compute TCO.",
    ),
    KnowledgeNode(
        name="Foundation Models & Hyperscale Cloud",
        keywords=(
            "openai", "anthropic", "deepseek", "llm", "transformer", "inference",
            "aws", "azure", "gcp", "cloudflare", "kubernetes", "hyperscaler",
            "datacenter", "token", "open-weights", "moe", "microsoft", "google", "meta",
        ),
        primary_symbols=("MSFT", "GOOGL", "AMZN"),
        asset_class="Equities (Cloud & AI Infra)",
        sympathy_symbols=("META", "ORCL", "ANET", "VRT", "NET"),
        inverse_symbols=("CRM", "ADBE"),
        tech_domain="Distributed Cloud Systems & Foundation AI",
        architecture_note="Tracks inference latency/cost curves, CapEx intensity, and SaaS seat-compression risk.",
    ),
    KnowledgeNode(
        name="Cybersecurity & Enterprise Zero-Days",
        keywords=(
            "cisa", "cve-", "cvss", "zero-day", "rce", "unauthenticated", "firewall",
            "ransomware", "exploit", "vulnerability", "kernel", "privilege escalation",
            "palo alto", "crowdstrike", "fortinet", "cisco", "ivanti", "microsoft exchange",
        ),
        primary_symbols=("PANW", "CRWD", "FTNT"),
        asset_class="Equities (Cybersecurity)",
        sympathy_symbols=("ZS", "S", "NET", "OKTA", "HACK"),
        inverse_symbols=(),
        tech_domain="Cybersecurity, OS Internals & Zero-Trust Networking",
        architecture_note="Maps CVE attack surface (auth bypass, memory corruption, RCE) to incident-response demand and vendor rotation.",
    ),
    KnowledgeNode(
        name="Crypto Spot, L1/L2 Rollups & Perpetuals",
        keywords=(
            "bitcoin", "btc", "ethereum", "eth", "solana", "binance", "upbit", "coinbase",
            "perpetual", "funding rate", "open interest", "zkevm", "zkvm", "rollup",
            "mainnet", "etf", "defi", "bridge", "validator", "stablecoin", "crypto",
        ),
        primary_symbols=("BTC-USD", "ETH-USD"),
        asset_class="Crypto Spot & Perpetual Futures",
        sympathy_symbols=("SOL-USD", "ARB-USD", "COIN", "IBIT"),
        inverse_symbols=(),
        tech_domain="Cryptographic Consensus, ZK Provers & DeFi Microstructure",
        architecture_note="Assesses finality latency, prover throughput, bridge security, and CEX perp liquidity.",
    ),
    KnowledgeNode(
        name="Central Banks, FX & Rates Macro",
        keywords=(
            "federal reserve", "fomc", "powell", "ecb", "boj", "rbi", "cpi", "pce",
            "inflation", "nonfarm", "nfp", "payroll", "treasury", "yield", "bps",
            "rate cut", "rate hike", "hawkish", "dovish", "dxy", "forex", "tariff",
        ),
        primary_symbols=("DXY", "ZN=F", "EUR/USD"),
        asset_class="Forex, Sovereign Rates & Index Futures",
        sympathy_symbols=("USD/JPY", "GBP/USD", "TLT"),
        inverse_symbols=("QQQ", "XAU/USD", "BTC-USD", "IWM"),
        tech_domain="Macro Liquidity & Discount-Rate Regime",
        architecture_note="Models risk-free curve repricing impact on high-duration tech multiples and FX carry.",
    ),
    KnowledgeNode(
        name="Energy, Metals & Commodity Futures",
        keywords=(
            "eia", "crude", "wti", "brent", "opec", "barrel", "hormuz", "suez",
            "tanker", "vlcc", "refinery", "natgas", "lng", "gold", "bullion",
            "copper", "backwardation", "contango", "inventory draw", "oil",
        ),
        primary_symbols=("CL=F", "BZ=F", "NG=F"),
        asset_class="Commodities & Futures",
        sympathy_symbols=("XLE", "XOP", "GLD", "HG=F"),
        inverse_symbols=("JETS", "FDX"),
        tech_domain="Physical Supply Chain, Grid Power & Curve Structure",
        architecture_note="Tracks physical inventory balances, shipping chokepoints, and AI datacenter power costs.",
    ),
    KnowledgeNode(
        name="Options, Volatility & Positioning Flows",
        keywords=(
            "0dte", "vix", "implied volatility", "iv rank", "gamma", "call sweep",
            "put sweep", "skew", "short squeeze", "liquidation", "dark pool", "13f",
        ),
        primary_symbols=("VIX", "SPX", "NDX"),
        asset_class="Options & Volatility Derivatives",
        sympathy_symbols=("SPY", "QQQ", "UVXY"),
        inverse_symbols=("SVIX",),
        tech_domain="Derivatives Dealer Hedging & Gamma Microstructure",
        architecture_note="Quantifies dealer gamma flip zones, IV crush exposure, and tail-risk skew.",
    ),
)

BULLISH_PHRASES: dict[str, float] = {
    "beats": 1.4,
    "ahead of schedule": 1.5,
    "accelerates": 1.2,
    "surging": 1.3,
    "raises guidance": 1.7,
    "hikes guidance": 1.7,
    "listing": 1.4,
    "approval": 1.4,
    "approved": 1.4,
    "breakthrough": 1.2,
    "record": 1.1,
    "inventory draw": 1.3,
    "crude draw": 1.4,
    "upgrade": 1.1,
    "cuts latency": 1.2,
    "reducing proof": 1.1,
    "rate cut": 1.3,
    "dovish": 1.2,
    "buyback": 1.2,
}

BEARISH_PHRASES: dict[str, float] = {
    "misses": -1.4,
    "cuts guidance": -1.8,
    "lowers guidance": -1.7,
    "zero-day": -1.4,
    "known exploited": -1.3,
    "unauthenticated": -1.3,
    "exploit": -1.7,
    "drained": -1.8,
    "halt": -1.5,
    "delisting": -1.6,
    "outage": -1.4,
    "export ban": -1.6,
    "export control": -1.4,
    "antitrust": -1.1,
    "subpoena": -1.5,
    "probe": -1.2,
    "layoffs": -0.8,
    "selling pressure": -1.2,
    "delays": -1.3,
}

NEGATION_WORDS = {"not", "no", "never", "denies", "denied", "without", "avoids"}

CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.IGNORECASE)
QUANT_SPEC_RE = re.compile(
    r"\b(?:\d+(?:\.\d+)?\s*(?:%|bps|ms|ns|gbps|tb/s|tops|tflops|nm|mw|gw|m\s*barrel|b\b|m\b)|cvss\s*\d+(?:\.\d+)?|\$\d+(?:\.\d+)?\s*[bmk]?)",
    re.IGNORECASE,
)
TICKER_CASHTAG_RE = re.compile(r"\$([A-Z]{2,5})\b")

TECH_PRIMITIVE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Advanced Silicon / Packaging", re.compile(r"\b(cowos[-\w]*|hbm\w*|2nm|3nm|5nm|euv|asic|fp8|int8)\b", re.I)),
    ("Zero-Knowledge / Consensus", re.compile(r"\b(zkevm|zkvm|prover|rollup|finality|mainnet|validator|mev)\b", re.I)),
    ("Exploit / Vulnerability Vector", re.compile(r"\b(cve-\d{4}-\d+|cvss|rce|zero-day|buffer overflow|auth\w* bypass)\b", re.I)),
    ("Distributed Cloud / Systems", re.compile(r"\b(kubernetes|hypervisor|bgp|dns|cdn|raft|ebpf|linux kernel|latency)\b", re.I)),
    ("AI Architecture & Inference", re.compile(r"\b(moe|mixture-of-experts|transformer|kv-cache|context window|open-weights|rlhf)\b", re.I)),
    ("Derivatives & Curve Structure", re.compile(r"\b(backwardation|contango|0dte|gamma|iv rank|open interest|funding rate|bps)\b", re.I)),
)


class NewsAnalyzer:
    """
    Production-ready deterministic Fast-Path News Analyzer (<5ms in-process)
    with optional Deep-Path LLM synthesis when OPENAI_API_KEY is present.
    """

    def __init__(self, deduplicator: StoryDeduplicator | None = None) -> None:
        self.deduplicator = deduplicator or StoryDeduplicator()

    def analyze(
        self,
        event: RawNewsEvent,
        market: MarketSnapshot | None = None,
        enable_llm_deep_path: bool = False,
    ) -> AnalyzedNewsCard | None:
        dedup = self.deduplicator.ingest(event)
        if dedup.is_exact_duplicate:
            return None

        full_text = f"{event.headline}. {event.body}".strip()
        lower = full_text.lower()

        # 1. Knowledge Graph Node Resolution
        node = self._match_knowledge_node(lower)

        # 2. Extract Tech Lens
        cves = sorted({m.upper() for m in CVE_RE.findall(full_text)})
        quant_specs = [m.strip() for m in QUANT_SPEC_RE.findall(full_text)][:6]
        primitives = [
            label for label, pattern in TECH_PRIMITIVE_RULES if pattern.search(full_text)
        ]
        if not primitives:
            primitives.append("Sector Architecture & Supply-Chain Signal")

        tech_lens = TechLens(
            domain=node.tech_domain,
            engineering_primitives=primitives,
            quantitative_specs=quant_specs,
            cve_identifiers=cves,
            architecture_implication=node.architecture_note,
        )

        # 3. Context-Aware Sentiment & Macro Inversion
        sentiment, is_macro_hawkish = self._score_sentiment(lower)

        # 4. Catalyst Materiality & Factor Scoring
        catalyst_category, catalyst_weight = self._classify_catalyst(lower, cves)
        source_weight = {
            SourceTier.TIER_0_WIRE: 0.96,
            SourceTier.TIER_1_FAST: 0.80,
            SourceTier.TIER_2_RSS: 0.56,
        }[event.source_tier]

        novelty_weight = 0.95 if dedup.is_breaking_cluster else max(
            0.40, 0.85 - 0.12 * (dedup.cluster.corroboration_count - 1)
        )
        quant_weight = min(1.0, 0.30 + 0.16 * len(quant_specs) + (0.20 if cves else 0.0))
        posture_weight, confluence_note, invalidation_note = self._evaluate_market_confluence(
            sentiment=sentiment,
            is_macro_hawkish=is_macro_hawkish,
            market=market,
        )

        factor_breakdown = {
            "catalyst_materiality": round(30 * catalyst_weight),
            "source_credibility": round(20 * source_weight),
            "story_novelty": round(16 * novelty_weight),
            "sentiment_conviction": round(16 * max(0.30, abs(sentiment))),
            "quantitative_density": round(10 * quant_weight),
            "market_confluence": round(8 * posture_weight),
        }
        composite_impact = max(15, min(99, sum(factor_breakdown.values())))

        priority_tier = (
            "FLASH" if composite_impact >= 78
            else "HIGH" if composite_impact >= 62
            else "STANDARD" if composite_impact >= 45
            else "LOW"
        )

        primary_horizon = (
            TradingHorizon.SCALP.value
            if event.source_tier == SourceTier.TIER_0_WIRE and composite_impact >= 76
            else TradingHorizon.INTRADAY.value
            if composite_impact >= 60
            else TradingHorizon.SWING.value
            if composite_impact >= 42
            else TradingHorizon.POSITIONAL.value
        )

        if is_macro_hawkish:
            directional_summary = "Hawkish Repricing: Bullish USD/Front-End Yields; Bearish High-Duration Tech & Gold"
        elif sentiment >= 0.18:
            directional_summary = "Bullish Catalyst Momentum"
        elif sentiment <= -0.18:
            directional_summary = "Bearish Shock / Defensive Sector Rotation"
        else:
            directional_summary = "Two-Sided Volatility Expansion"

        signals = self._build_ticker_signals(
            event=event,
            node=node,
            sentiment=sentiment,
            is_macro_hawkish=is_macro_hawkish,
            primary_horizon=primary_horizon,
        )

        trade_lens = TradeLens(
            catalyst_category=catalyst_category,
            sentiment_score=sentiment,
            composite_impact=composite_impact,
            priority_tier=priority_tier,
            directional_summary=directional_summary,
            primary_horizon=primary_horizon,
            signals=signals,
            technical_confluence=confluence_note,
            invalidation_risk=invalidation_note,
            factor_breakdown=factor_breakdown,
        )

        deep_synthesis = None
        if enable_llm_deep_path and composite_impact >= 45 and os.getenv("OPENAI_API_KEY"):
            deep_synthesis = self._run_optional_llm_synthesis(event, tech_lens, trade_lens)

        return AnalyzedNewsCard(
            cluster_id=dedup.cluster.cluster_id,
            simhash_hex=f"0x{dedup.cluster.simhash:016x}",
            is_breaking=dedup.is_breaking_cluster,
            corroboration_count=dedup.cluster.corroboration_count,
            analyzed_at_iso=datetime.now(timezone.utc).isoformat(),
            headline=event.headline,
            source_name=event.source_name,
            source_tier=event.source_tier.value,
            url=event.url,
            tech_lens=tech_lens,
            trade_lens=trade_lens,
            deep_synthesis=deep_synthesis,
        )

    def _match_knowledge_node(self, lower_text: str) -> KnowledgeNode:
        best_node = KNOWLEDGE_GRAPH[1]  # Default Cloud/AI Tech
        best_score = 0
        for node in KNOWLEDGE_GRAPH:
            hits = sum(1 for kw in node.keywords if kw in lower_text)
            if hits > best_score:
                best_score = hits
                best_node = node
        return best_node

    def _score_sentiment(self, lower_text: str) -> tuple[float, bool]:
        score = 0.0
        words = lower_text.split()

        for phrase, weight in BULLISH_PHRASES.items():
            idx = lower_text.find(phrase)
            if idx != -1:
                prefix_words = lower_text[max(0, idx - 25): idx].split()
                negated = any(w in NEGATION_WORDS for w in prefix_words[-3:])
                score += -weight * 0.8 if negated else weight

        for phrase, weight in BEARISH_PHRASES.items():
            idx = lower_text.find(phrase)
            if idx != -1:
                prefix_words = lower_text[max(0, idx - 25): idx].split()
                negated = any(w in NEGATION_WORDS for w in prefix_words[-3:])
                score += -weight * 0.6 if negated else weight

        is_hot_inflation = (
            any(k in lower_text for k in ("cpi", "pce", "inflation"))
            and any(k in lower_text for k in ("jumps", "hot", "accelerates", "spike", "above consensus", "rate hike", "hawkish"))
        )
        if is_hot_inflation:
            return -0.74, True

        # Normalize smoothly into [-0.98, +0.98]
        if score == 0.0:
            # Slight positive bias if HN high-velocity launch, neutral otherwise
            norm = 0.08 if "velocity signal" in lower_text and len(words) > 5 else 0.0
        else:
            norm = max(-0.98, min(0.98, score / (abs(score) + 1.8)))
        return round(norm, 2), False

    def _classify_catalyst(self, lower_text: str, cves: list[str]) -> tuple[str, float]:
        if cves or any(k in lower_text for k in ("zero-day", "known exploited", "exploit", "drained", "outage")):
            return "Security Incident / Infrastructure Outage", 0.92
        if any(k in lower_text for k in ("fomc", "cpi", "nonfarm", "rate decision", "central bank", "eia")):
            return "Scheduled Macro / Inventory Release", 0.95
        if any(k in lower_text for k in ("8-k", "beats", "misses", "guidance", "merger", "acquisition", "buyback")):
            return "Corporate Earnings / Filing / M&A", 0.88
        if any(k in lower_text for k in ("listing", "delisting", "etf", "perpetual", "upbit", "binance")):
            return "Exchange Liquidity / Derivative Listing", 0.87
        if any(k in lower_text for k in ("cowos", "2nm", "3nm", "mainnet", "open-weights", "launch", "benchmark")):
            return "Technical Architecture / Product Milestone", 0.72
        return "Sector & Ecosystem Commentary", 0.48

    def _evaluate_market_confluence(
        self,
        sentiment: float,
        is_macro_hawkish: bool,
        market: MarketSnapshot | None,
    ) -> tuple[float, str, str]:
        if market is None:
            return (
                0.70,
                "No live tick snapshot attached: require session VWAP alignment and 15m RVOL > 1.8x before entry.",
                "Invalidate trade thesis if initial impulse candle retraces > 65% on declining volume.",
            )

        above_vwap = market.price >= market.session_vwap
        vwap_dist_pct = ((market.price - market.session_vwap) / market.session_vwap) * 100.0

        notes: list[str] = [
            f"{market.symbol} @ {market.price:.2f} ({vwap_dist_pct:+.2f}% vs VWAP), RVOL {market.rvol:.1f}x, RSI {market.rsi_14:.0f}"
        ]
        risks: list[str] = []
        posture_score = 0.72

        if sentiment > 0.15 and above_vwap and market.rvol >= 1.8 and market.rsi_14 < 74:
            posture_score = 0.94
            notes.append("Strong bullish VWAP + RVOL breakout alignment.")
        elif sentiment > 0.15 and market.rsi_14 >= 75:
            posture_score = 0.52
            notes.append("Overbought RSI >= 75 into bullish headline: elevated sell-the-news exhaustion risk.")
            risks.append("Wait for pullback hold at session VWAP rather than chasing market order.")
        elif (sentiment < -0.15 or is_macro_hawkish) and not above_vwap:
            posture_score = 0.90
            notes.append("Bearish catalyst confirmed below session VWAP; momentum favors downside continuation.")

        if market.iv_rank is not None and market.iv_rank >= 75:
            risks.append(
                f"Elevated Options IV Rank ({market.iv_rank:.0f}): prefer vertical spreads or underlying shares over naked short-dated calls/puts to avoid IV crush."
            )
        if market.funding_rate_bps is not None and abs(market.funding_rate_bps) >= 4.5:
            risks.append(
                f"Crowded Perp Funding ({market.funding_rate_bps:+.1f} bps/8h): watch for liquidation wick before trend continuation."
            )

        if not risks:
            risks.append(
                f"Hard stop / thesis invalidation on 15m close across session VWAP ({market.session_vwap:.2f}) or 1.0x ATR ({market.atr_14_pct:.1f}%) adverse move."
            )

        return posture_score, " ".join(notes), " ".join(risks)

    def _build_ticker_signals(
        self,
        event: RawNewsEvent,
        node: KnowledgeNode,
        sentiment: float,
        is_macro_hawkish: bool,
        primary_horizon: str,
    ) -> list[TickerSignal]:
        explicit = list(dict.fromkeys(
            list(event.explicit_tickers) + TICKER_CASHTAG_RE.findall(event.headline)
        ))
        primaries = tuple(explicit) if explicit else node.primary_symbols

        primary_bias = (
            "Long USD / Short Front-End Bonds"
            if is_macro_hawkish
            else "Bullish" if sentiment >= 0.15
            else "Bearish / Event-Risk" if sentiment <= -0.15
            else "Long Volatility"
        )

        signals: list[TickerSignal] = [
            TickerSignal(
                symbol=", ".join(primaries),
                role="primary",
                asset_class=node.asset_class,
                directional_bias=primary_bias,
                horizon=primary_horizon,
                rationale=f"Direct exposure via {node.name}.",
            )
        ]

        if node.sympathy_symbols:
            signals.append(
                TickerSignal(
                    symbol=", ".join(node.sympathy_symbols[:4]),
                    role="sympathy",
                    asset_class="2nd-Order Supply Chain / Peers",
                    directional_bias="Sympathy Beta / Peer Rotation",
                    horizon=TradingHorizon.INTRADAY.value,
                    rationale="Secondary orderbook spillover with lower initial spread widening.",
                )
            )

        if node.inverse_symbols:
            signals.append(
                TickerSignal(
                    symbol=", ".join(node.inverse_symbols[:4]),
                    role="inverse_hedge",
                    asset_class="Cross-Asset Inverse / Input-Cost Hedge",
                    directional_bias="Bearish Pressure" if (is_macro_hawkish or sentiment >= 0) else "Relief Bid",
                    horizon=TradingHorizon.INTRADAY.value,
                    rationale="Inverse sensitivity via discount yields, input costs, or competitive displacement.",
                )
            )
        return signals

    def _run_optional_llm_synthesis(
        self,
        event: RawNewsEvent,
        tech: TechLens,
        trade: TradeLens,
    ) -> str | None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return None
        payload = {
            "model": os.getenv("BREVITY_LLM_MODEL", "gpt-4o-mini"),
            "temperature": 0.2,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are Brevity's senior quant & systems architect. Write a concise 3-sentence "
                        "synthesis covering: (1) core engineering mechanism, (2) 1st/2nd-order trading "
                        "implication, and (3) key invalidation risk."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Headline: {event.headline}\nBody: {event.body}\n"
                        f"Tech Domain: {tech.domain}\nImpact: {trade.composite_impact}/100 ({trade.directional_summary})"
                    ),
                },
            ],
        }
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                body = json.loads(resp.read())
                return body["choices"][0]["message"]["content"].strip()
        except Exception:
            return None
