"""Write the sample feed into web/public so GitHub Pages can serve it."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api.sample_data import sample_technicals
from api.service import feed

PUBLIC = ROOT / "web" / "public" / "data"


def main() -> None:
    PUBLIC.mkdir(parents=True, exist_ok=True)
    (PUBLIC / "feed.json").write_text(json.dumps(feed("sample")), encoding="utf-8")
    tech_dir = PUBLIC / "technicals"
    tech_dir.mkdir(exist_ok=True)
    for symbol in ("CRUDE", "WTI"):
        snapshot = sample_technicals(symbol)
        (tech_dir / f"{symbol}.json").write_text(json.dumps(snapshot), encoding="utf-8")
    print(f"wrote {PUBLIC}")


if __name__ == "__main__":
    main()
