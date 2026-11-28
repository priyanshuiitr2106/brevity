"""Two-stage deduplication & story clustering (URL canonical hash + 64-bit SimHash)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from .models import RawNewsEvent

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "ref",
    "fbclid",
    "gclid",
    "mc_cid",
}

TOKEN_RE = re.compile(r"[a-z0-9%$#+.\-]{2,}")
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over",
    "after", "amid", "says", "said", "will", "its", "are", "was", "has",
    "have", "new", "more", "than", "about", "while", "their",
}


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url.strip())
    clean_query = urlencode(
        sorted((k, v) for k, v in parse_qsl(parsed.query) if k.lower() not in TRACKING_PARAMS)
    )
    clean_path = parsed.path.rstrip("/") or "/"
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), clean_path, "", clean_query, ""))


def extract_shingles(text: str) -> list[str]:
    tokens = [
        tok for tok in TOKEN_RE.findall(text.lower())
        if tok not in STOPWORDS and len(tok) > 2
    ]
    if len(tokens) < 2:
        return tokens
    # Combine unigrams (weighted for tickers/numbers) + bigrams for order sensitivity
    shingles = list(tokens)
    shingles.extend(f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1))
    return shingles


def compute_simhash64(text: str) -> int:
    """Compute a 64-bit Charikar SimHash fingerprint for near-duplicate detection."""
    shingles = extract_shingles(text)
    if not shingles:
        return 0
    weights = [0] * 64
    for shingle in shingles:
        digest = hashlib.blake2b(shingle.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, "big")
        weight = 2 if "_" in shingle or any(ch.isdigit() for ch in shingle) else 1
        for bit in range(64):
            if (h >> bit) & 1:
                weights[bit] += weight
            else:
                weights[bit] -= weight

    fingerprint = 0
    for bit in range(64):
        if weights[bit] > 0:
            fingerprint |= 1 << bit
    return fingerprint


def hamming_distance64(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def weighted_entity_overlap(a_tokens: set[str], b_tokens: set[str]) -> float:
    """
    Weighted Szymkiewicz-Simpson overlap favoring specific entities, tickers,
    hyphenated specs (cowos-l, cve-2026), and quantitative figures (35%, 14bps).
    """
    if not a_tokens or not b_tokens:
        return 0.0

    def tok_weight(tok: str) -> float:
        if any(ch.isdigit() for ch in tok) or "-" in tok:
            return 2.2
        if len(tok) >= 6:
            return 1.3
        return 1.0

    shared_w = sum(tok_weight(t) for t in (a_tokens & b_tokens))
    min_denom = min(
        sum(tok_weight(t) for t in a_tokens),
        sum(tok_weight(t) for t in b_tokens),
    )
    return shared_w / min_denom if min_denom > 0 else 0.0


@dataclass(slots=True)
class StoryCluster:
    cluster_id: str
    simhash: int
    tokens: set[str]
    first_seen_at: datetime
    last_seen_at: datetime
    origin_source: str
    corroboration_count: int = 1
    seen_sources: set[str] = field(default_factory=set)


@dataclass(slots=True)
class DedupResult:
    is_exact_duplicate: bool
    is_breaking_cluster: bool
    cluster: StoryCluster


class StoryDeduplicator:
    """
    In-memory reference implementation of Brevity's 2-Stage Deduplicator:
      Stage 1: Exact canonical URL hash (mirrors Redis SETNX)
      Stage 2: 64-bit SimHash + token Jaccard within a rolling window (mirrors Qdrant/SimHash)
    """

    def __init__(
        self,
        window_hours: float = 6.0,
        max_hamming_bits: int = 13,
        min_jaccard: float = 0.36,
    ) -> None:
        self.window = timedelta(hours=window_hours)
        self.max_hamming_bits = max_hamming_bits
        self.min_jaccard = min_jaccard
        self._seen_url_hashes: set[str] = set()
        self._clusters: list[StoryCluster] = []

    def ingest(self, event: RawNewsEvent) -> DedupResult:
        now = event.published_at or datetime.now(timezone.utc)
        if event.url:
            canon = canonicalize_url(event.url)
            url_hash = hashlib.sha256(canon.encode("utf-8")).hexdigest()
            if url_hash in self._seen_url_hashes:
                # Match existing cluster or return synthetic duplicate marker
                existing = self._clusters[-1] if self._clusters else StoryCluster(
                    cluster_id="dup",
                    simhash=0,
                    tokens=set(),
                    first_seen_at=now,
                    last_seen_at=now,
                    origin_source=event.source_name,
                )
                return DedupResult(
                    is_exact_duplicate=True,
                    is_breaking_cluster=False,
                    cluster=existing,
                )
            self._seen_url_hashes.add(url_hash)

        # Prune expired clusters outside sliding window
        cutoff = now - self.window
        self._clusters = [c for c in self._clusters if c.last_seen_at >= cutoff]

        # Compute SimHash over headline + top quantitative/entity tokens so varying
        # wire snippet lengths do not dilute headline equivalence
        simhash = compute_simhash64(event.headline)
        tok_set = {
            t for t in TOKEN_RE.findall(event.headline.lower())
            if t not in STOPWORDS and len(t) > 2
        }

        for cluster in self._clusters:
            dist = hamming_distance64(simhash, cluster.simhash)
            overlap = weighted_entity_overlap(tok_set, cluster.tokens)
            if dist <= self.max_hamming_bits or overlap >= self.min_jaccard:
                cluster.last_seen_at = max(cluster.last_seen_at, now)
                if event.source_name not in cluster.seen_sources:
                    cluster.seen_sources.add(event.source_name)
                    cluster.corroboration_count += 1
                return DedupResult(
                    is_exact_duplicate=False,
                    is_breaking_cluster=False,
                    cluster=cluster,
                )

        cluster_id = f"clu_{simhash:016x}"[:16]
        new_cluster = StoryCluster(
            cluster_id=cluster_id,
            simhash=simhash,
            tokens=tok_set,
            first_seen_at=now,
            last_seen_at=now,
            origin_source=event.source_name,
            corroboration_count=1,
            seen_sources={event.source_name},
        )
        self._clusters.append(new_cluster)
        return DedupResult(
            is_exact_duplicate=False,
            is_breaking_cluster=True,
            cluster=new_cluster,
        )
