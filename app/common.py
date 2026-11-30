"""Builds the ProcessLens product page once per server: real data in, one self-contained page out."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from processlens.desk import Desk, ensure_data  # noqa: E402
from processlens.product import build  # noqa: E402
from processlens.realdata import load  # noqa: E402

DATA = Path(os.environ.get("PROCESSLENS_DATA", ROOT / "data" / "bpi2014"))
CITATION = ("Data: BPI Challenge 2014, Rabobank Group ICT (van Dongen, 2014), 4TU.ResearchData, "
            "doi:10.4121/uuid:c3e5d162-0cfd-4bb0-bd82-af5268819c35. Downloaded from the source at first start, "
            "not redistributed.")


def _json(name: str) -> dict | None:
    p = ROOT / "reports" / name
    return json.loads(p.read_text()) if p.exists() else None


def payload() -> dict:
    ensure_data(DATA)
    d = Desk(load(DATA, events_since=datetime(2014, 1, 1)))
    return build(d, _json("real_results.json"), _json("results.json"))


def page(data: dict) -> str:
    html = (ROOT / "app" / "product.html").read_text()
    blob = json.dumps(data, separators=(",", ":"), default=str).replace("</", "<\\/")
    return html.replace("/*__DATA__*/null", blob)
