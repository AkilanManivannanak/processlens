"""Builds what the ProcessLens screen needs once per server, and the component that shows it."""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit.components.v1 as components  # noqa: E402

from processlens.desk import Desk, ensure_data  # noqa: E402
from processlens.product import build  # noqa: E402
from processlens.realdata import load  # noqa: E402

DATA = Path(os.environ.get("PROCESSLENS_DATA", ROOT / "data" / "bpi2014"))
CDIR = ROOT / "app" / "component"
COMPONENT = components.declare_component("processlens", path=str(CDIR))


def secret(name: str) -> str | None:
    """Streamlit secrets first (Streamlit Cloud), then the environment."""
    try:
        import streamlit as st
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:
        pass
    return os.environ.get(name)


def _json(name: str) -> dict | None:
    p = ROOT / "reports" / name
    return json.loads(p.read_text()) if p.exists() else None


def payload() -> dict:
    ensure_data(DATA)
    d = Desk(load(DATA, events_since=datetime(2014, 1, 1)))
    return build(d, _json("real_results.json"), _json("results.json"))


def data_file() -> str:
    """Write the screen's data next to the page, named by its content, so a browser never shows stale numbers."""
    blob = json.dumps(payload(), separators=(",", ":"), default=str)
    name = f"data-{hashlib.sha1(blob.encode()).hexdigest()[:12]}.json"
    if not (CDIR / name).exists():
        for old in CDIR.glob("data-*.json"):
            old.unlink(missing_ok=True)
        (CDIR / name).write_text(blob)
    return name


def page(data: dict) -> str:
    """The same screen as one standalone file with the data inside (used by tests and the browser journey)."""
    html = (CDIR / "index.html").read_text()
    blob = json.dumps(data, separators=(",", ":"), default=str).replace("</", "<\\/")
    return html.replace("/*__DATA__*/null", blob, 1)
