"""News source adapters. Each feed returns the same raw item shape."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape

from .http_client import fetch_bytes

ATOM = "{http://www.w3.org/2005/Atom}"


@dataclass(frozen=True, slots=True)
class FeedSource:
    id: str
    name: str
    url: str
    lane: str  # equities | commodities | crypto | macro
    keep: str  # all | markets


FEED_SOURCES: tuple[FeedSource, ...] = (
    FeedSource(
        id="et-markets",
        name="Economic Times Markets",
        url="https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        lane="equities",
        keep="all",
    ),
    FeedSource(
        id="livemint-markets",
        name="Mint Markets",
        url="https://www.livemint.com/rss/markets",
        lane="equities",
        keep="all",
    ),
    FeedSource(
        id="moneycontrol",
        name="Moneycontrol",
        url="https://www.moneycontrol.com/rss/latestnews.xml",
        lane="equities",
        keep="markets",
    ),
    FeedSource(
        id="oilprice",
        name="OilPrice",
        url="https://oilprice.com/rss/main",
        lane="commodities",
        keep="all",
    ),
    FeedSource(
        id="coindesk",
        name="CoinDesk",
        url="https://www.coindesk.com/arc/outboundfeeds/rss",
        lane="crypto",
        keep="all",
    ),
    FeedSource(
        id="fed-monetary",
        name="Federal Reserve",
        url="https://www.federalreserve.gov/feeds/press_monetary.xml",
        lane="macro",
        keep="all",
    ),
)


def strip_html(raw: str) -> str:
    out: list[str] = []
    in_tag = False
    for char in raw:
        if char == "<":
            in_tag = True
        elif char == ">":
            in_tag = False
            out.append(" ")
        elif not in_tag:
            out.append(char)
    return " ".join(unescape("".join(out)).split())


def parse_time(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    try:
        parsed = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        parsed = None
    if parsed is None:
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _child_text(node: ET.Element, names: tuple[str, ...]) -> str:
    for name in names:
        found = node.find(name)
        if found is not None and found.text:
            return found.text.strip()
    return ""


def _atom_link(entry: ET.Element) -> str:
    for link in entry.findall(f"{ATOM}link"):
        href = link.attrib.get("href") or ""
        rel = link.attrib.get("rel") or "alternate"
        if href and rel == "alternate":
            return href
    link = entry.find(f"{ATOM}link")
    return (link.attrib.get("href") if link is not None else "") or ""


def parse_feed(blob: bytes, source: FeedSource, limit: int = 12) -> list[dict]:
    root = ET.fromstring(blob)
    items: list[dict] = []
    nodes = root.findall(".//item")
    atom = False
    if not nodes:
        nodes = root.findall(f".//{ATOM}entry")
        atom = True
    for node in nodes[:limit]:
        if atom:
            title = _child_text(node, (f"{ATOM}title",))
            body = _child_text(node, (f"{ATOM}summary", f"{ATOM}content"))
            url = _atom_link(node)
            published = parse_time(_child_text(node, (f"{ATOM}updated", f"{ATOM}published")))
        else:
            title = _child_text(node, ("title",))
            body = _child_text(node, ("description",))
            url = _child_text(node, ("link",))
            published = parse_time(_child_text(node, ("pubDate", "published", "dc:date")))
        title = strip_html(title)
        body = strip_html(body)
        if not title:
            continue
        items.append(
            {
                "title": title,
                "body": body,
                "url": url,
                "publishedAt": published,
                "sourceId": source.id,
                "sourceName": source.name,
                "sourceLane": source.lane,
                "keep": source.keep,
            }
        )
    return items


def fetch_source(source: FeedSource) -> tuple[list[dict], str | None]:
    try:
        blob = fetch_bytes(source.url)
        return parse_feed(blob, source), None
    except Exception as exc:  # network, parse, or HTTP errors stay per-source
        return [], f"{type(exc).__name__}: {exc}"
