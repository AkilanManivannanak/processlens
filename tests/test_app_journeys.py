"""Click through every role in the app on the real data. Skipped when data/bpi2014 is absent (CI has no copy)."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data/bpi2014/Detail_Incident.csv").exists(), reason="real data not downloaded")


def page(name):
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(str(ROOT / f"app/views/{name}.py"), default_timeout=240)


def test_dispatcher_routes_a_ticket_and_reveals_the_outcome():
    at = page("dispatcher").run()
    assert not at.exception
    choice = next(r for r in at.radio if r.label == "Send this ticket to")
    choice.set_value(choice.options[0]).run()
    next(r for r in at.radio if r.label == "Were the suggestions useful?").set_value("Yes").run()
    next(b for b in at.button if b.label == "Route and see what happened").click().run()
    assert not at.exception
    assert at.metric[0].value == "1"                                      # one ticket routed
    shown = " ".join(str(x.value) for x in list(at.success) + list(at.warning) + list(at.markdown))
    assert "It was resolved by" in shown and "What the service desk did" in shown
    assert any(b.label == "Download your session (CSV)" for b in at.get("download_button"))


def test_dispatcher_new_batch_changes_queue():
    at = page("dispatcher").run()
    before = list(at.radio[0].options)
    next(b for b in at.button if b.label == "New batch of tickets").click().run()
    assert list(at.radio[0].options) != before or at.session_state.batch_seed == 2


def test_owner_approves_a_rule():
    at = page("owner").run()
    next(b for b in at.button if b.label.startswith("Approve")).click().run()
    assert not at.exception
    assert len(at.session_state.approvals) == 1
    assert next(iter(at.session_state.approvals.values()))["decision"] == "approved"


def test_ops_slider_moves_the_operating_point():
    at = page("ops").run()
    cov = lambda: float(at.metric[0].value.rstrip("%"))  # noqa: E731
    at.slider[0].set_value(80).run()
    low = cov()
    at.slider[0].set_value(97).run()
    high = cov()
    assert not at.exception and low > high
    acc = float(at.metric[1].value.rstrip("%"))
    assert acc >= 97.0 or at.metric[1].value == "none"
    assert any("hours a month" in str(m.value) for m in at.markdown)


def test_start_and_simulated_pages_load():
    for name in ("start", "simulated"):
        at = page(name).run()
        assert not at.exception
