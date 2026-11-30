"""Shared loading for the ProcessLens app: the real service desk, cached once per server."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from processlens.desk import Desk, ensure_data  # noqa: E402
from processlens.realdata import STEPS, load  # noqa: E402

DATA = Path(os.environ.get("PROCESSLENS_DATA", ROOT / "data" / "bpi2014"))
CITATION = ("Data: BPI Challenge 2014, Rabobank Group ICT (van Dongen, 2014), 4TU.ResearchData, "
            "doi:10.4121/uuid:c3e5d162-0cfd-4bb0-bd82-af5268819c35. Downloaded from the source at first start, "
            "not redistributed.")


@st.cache_resource(show_spinner="Loading 46,606 real incidents and learning the routing rules (first start only)...")
def desk() -> Desk:
    ensure_data(DATA)
    return Desk(load(DATA))


@st.cache_data
def real_results() -> dict | None:
    p = ROOT / "reports" / "real_results.json"
    return json.loads(p.read_text()) if p.exists() else None


def past_outcome(d: Desk, iid: str) -> dict:
    i = d.by_id[iid]
    return {"ticket": iid, "opened": i.opened.strftime("%d %b %Y"), "first team": i.first_team,
            "resolved by": i.resolving_team, "steps": ", ".join(s.replace("_", " ") for s in i.steps) or "none"}


def ticket_fields(i) -> dict:
    r = i.raw
    return {"Category": i.category, "Configuration item": r["ci_name"], "Item type": r["ci_type"],
            "Item subtype": r["ci_subtype"], "Service": r["service"], "Knowledge article": r["km"],
            "Impact": r["impact"], "Urgency": r["urgency"], "Priority": r["priority"],
            "Opened": i.opened.strftime("%d %b %Y %H:%M")}


def leaf_step_rates(d: Desk, leaf: int) -> dict[str, float]:
    members = d.leaf_members[leaf]
    return {s: sum(s in d.train[k].steps for k in members) / len(members) for s in STEPS}


def target() -> float:
    return st.session_state.get("target", 0.90)
