"""Click through every role in the app on the real data. Skipped when data/bpi2014 is absent (CI has no copy)."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data/bpi2014/Detail_Incident.csv").exists(), reason="real data not downloaded")


def page(name):
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(str(ROOT / f"app/views/{name}.py"), default_timeout=240)


def test_dispatcher_routes_a_ticket_and_shows_its_real_path():
    at = page("dispatcher").run()
    assert not at.exception
    team = next(b for b in at.button if b.label.startswith("TEAM") or b.label.startswith("OTHER"))
    team.click().run()
    assert not at.exception
    assert len(at.session_state.log) == 1
    entry = at.session_state.log[0]
    assert entry["you"] == team.label.split(" · ")[0]
    assert set(entry) >= {"resolved_by", "first_team", "you_right", "sys_right", "in_top3"}
    nxt = [b for b in at.button if b.label == "Next ticket"]
    assert nxt, "a next-ticket button follows the reveal"
    nxt[0].click().run()
    assert not at.exception and at.session_state.cursor != 0


def test_dispatcher_new_batch_changes_queue():
    at = page("dispatcher").run()
    first = list(at.session_state.queue)
    next(b for b in at.button if b.label == "New batch").click().run()
    assert at.session_state.batch_seed == 2 and list(at.session_state.queue) != first


def test_owner_approves_a_rule():
    at = page("owner").run()
    next(b for b in at.button if b.label == "Approve").click().run()
    assert not at.exception
    assert len(at.session_state.approvals) == 1
    assert next(iter(at.session_state.approvals.values()))["decision"] == "approved"


def test_ops_slider_moves_the_operating_point():
    from processlens.desk import Desk  # noqa: F401  (imported for clarity: numbers come from Desk.operating)
    at = page("ops").run()
    at.slider[0].set_value(80).run()
    low = at.session_state.target
    from app.common import desk
    d = desk()
    lo = d.operating(d.threshold_for(0.80))
    at.slider[0].set_value(97).run()
    hi = d.operating(d.threshold_for(0.97))
    assert not at.exception and low == 0.80 and at.session_state.target == 0.97
    assert lo["coverage"] > hi["coverage"] and (hi["auto_accuracy"] or 1) >= 0.97


def test_start_and_simulated_pages_load():
    for name in ("start", "simulated"):
        at = page(name).run()
        assert not at.exception
