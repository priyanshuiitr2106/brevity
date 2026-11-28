"""HTTPS fetch using the certifi trust store."""

from __future__ import annotations

import ssl
import urllib.request

import certifi

SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
USER_AGENT = "BrevityNews/1.0 (+local research; contact@localhost)"


def fetch_bytes(url: str, timeout: float = 12.0) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/xml, application/json, text/xml;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout, context=SSL_CONTEXT) as response:
        return response.read()
