"""Brevity news API. One brief model for every source, plus quote and drawer routes."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .market import INSTRUMENTS
from .normalize import source_catalog
from .service import feed, technicals

app = FastAPI(title="Brevity", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "service": "brevity"}


@app.get("/api/sources")
def sources() -> dict:
    return {
        "news": source_catalog(),
        "quotes": [
            {"symbol": symbol, "yahoo": spec["yahoo"], "venue": spec["venue"], "currency": spec["currency"]}
            for symbol, spec in INSTRUMENTS.items()
        ],
    }


@app.get("/api/feed")
def get_feed(mode: str = Query("live", pattern="^(live|sample)$")) -> dict:
    return feed(mode)


@app.get("/api/technicals/{symbol}")
def get_technicals(
    symbol: str,
    mode: str = Query("live", pattern="^(live|sample)$"),
) -> dict:
    snapshot = technicals(symbol.upper(), mode)
    if snapshot is None:
        raise HTTPException(status_code=404, detail=f"No snapshot for {symbol}")
    return snapshot
