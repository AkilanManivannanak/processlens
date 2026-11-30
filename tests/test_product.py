"""The product screen's data, checked against the study on the real data. Skipped when data/bpi2014 is absent."""
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data/bpi2014/Detail_Incident.csv").exists(), reason="real data not downloaded")


@pytest.fixture(scope="module")
def built():
    from processlens.desk import Desk
    from processlens.product import build
    from processlens.realdata import load
    d = Desk(load(ROOT / "data/bpi2014", events_since=datetime(2014, 1, 1)))
    return d, build(d, None, None)


def _holds(c, f):
    v = f[c["field"]]
    return {"in": lambda: v in c["values"], "not in": lambda: v not in c["values"],
            ">": lambda: v > c["values"][0], "<=": lambda: v <= c["values"][0]}[c["op"]]()


def test_exported_rules_hold_exactly_on_their_tickets(built):
    _, P = built
    keys = ("ci_name", "ci_type", "ci_subtype", "service", "km", "impact", "urgency", "priority")
    for t in P["inbox"]:
        raw = {k: (0 if t[k] is None else t[k]) for k in keys}
        assert all(_holds(c, raw) for c in P["leaves"][str(t["leaf"])]["cond"]), t["id"]


def test_screen_operating_point_matches_the_study(built):
    """Replays the browser's threshold rule in Python and compares with Desk."""
    d, P = built
    A = P["arrays"]
    for target in (0.95, 0.90, 0.80):
        groups = sorted({a[0] for a in A}, reverse=True)
        best, n, ok = 1.01, 0, 0
        by = {}
        for a in A:
            by.setdefault(a[0], []).append(a[1] == a[2])
        for v in groups:
            n += len(by[v])
            ok += sum(by[v])
            if ok / n >= target:
                best = v
        cov = sum(a[0] >= best for a in A) / len(A)
        o = d.operating(d.threshold_for(target))
        assert abs(cov - o["coverage"]) < 1e-9 and abs(best - round(d.threshold_for(target), 4)) < 1e-4


def test_inbox_tickets_carry_their_real_activity_log(built):
    _, P = built
    with_log = [t for t in P["inbox"] if t["events"]]
    assert len(with_log) == len(P["inbox"]) and len(P["inbox"]) > 1000
    t = with_log[0]
    assert any(e[1] == "Closed" for e in t["events"]) or len(t["events"]) == 40


def test_page_builds_and_embeds_data(built):
    from app.common import page
    _, P = built
    html = page(P)
    assert "/*__DATA__*/null" not in html and "</script>" in html and '"inbox"' in html
