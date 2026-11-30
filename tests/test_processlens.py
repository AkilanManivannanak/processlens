import json
import random

import pytest

from processlens import evaluate as E
from processlens.adapters import jira_issue, servicenow_kb, zendesk_macro
from processlens.calibrate import Calibrator
from processlens.evidence import history, make_ticket
from processlens.evidence import test_set as fresh_tickets
from processlens.learn import learn, learn_drift_aware, wilson_lb
from processlens.llm import safe_rule
from processlens.world import CHANGE_DAY, PROCESSES, true_actions


@pytest.fixture(scope="module")
def data():
    return history(), fresh_tickets()


def test_evidence_is_reproducible():
    a, b = history(n=200, seed=3), history(n=200, seed=3)
    assert [t.actions for t in a] == [t.actions for t in b]


def test_history_is_noisy_but_test_set_is_truth(data):
    h, T = data
    wrong = sum(set(t.actions) != set(true_actions(t.category, t.fields)) for t in h) / len(h)
    assert 0.02 < wrong < 0.15
    assert all(set(t.actions) == set(true_actions(t.category, t.fields)) for t in T)


def test_wilson_is_conservative():
    assert wilson_lb(12, 12) < 1.0
    assert wilson_lb(1200, 1200) > wilson_lb(12, 12)
    assert wilson_lb(0, 0) == 0.0


def test_learned_beats_knowledge_base(data):
    h, T = data
    ins = {c: learn_drift_aware(h, c, depth=4)[0] for c in PROCESSES}
    ours = E.score([E.predict_learned(ins, t) for t in T], T)["exact_match"]
    kb = E.score([E.predict_kb(t) for t in T], T)["exact_match"]
    assert ours > 0.95 and kb < 0.75


def test_learned_rule_recovers_hidden_threshold(data):
    h, _ = data
    ins = learn(h, "refund", window=None, depth=4)
    step = next(s for s in ins.steps if s.action == "escalate_fraud_review")
    assert "prior refunds 90d > 1" in step.rule


def test_drift_found_near_true_day(data):
    h, _ = data
    _, flags = learn_drift_aware(h, "refund", depth=4)
    assert flags, "refund window change should be detected"
    assert abs(min(f["estimated_change_day"] for f in flags) - CHANGE_DAY) <= 20
    for c in ("account_lockout", "plan_downgrade"):
        assert learn_drift_aware(h, c, depth=4)[1] == []


def test_kb_conflicts_flagged(data):
    h, _ = data
    ins = learn(h, "account_lockout", window=None, depth=4)
    assert any(s.kb == "undocumented" and s.action == "flag_security_team" for s in ins.steps)


def test_every_step_cites_real_tickets(data):
    h, _ = data
    ids = {t.id for t in h}
    ins = learn(h, "data_deletion", window=None, depth=4)
    assert all(s.citations and set(s.citations) <= ids for s in ins.steps)


def test_operating_point_meets_target(data):
    h, T = data
    ins = {c: learn_drift_aware(h, c, depth=4)[0] for c in PROCESSES}
    op = E.operating_point(E.automation_curve([E.predict_learned(ins, t) for t in T], T))
    assert op["accuracy_automated"] >= 0.99 and op["coverage"] > 0.85


def test_calibrator_is_monotone():
    C = Calibrator().fit([0.1, 0.4, 0.6, 0.9] * 10, [0, 0, 1, 1] * 10)
    assert C(0.1) <= C(0.5) <= C(0.95)


def test_rules_are_simplified(data):
    h, _ = data
    ins = learn(h, "account_lockout", window=None, depth=4)
    # the tree splits this step over several leaves; simplification must leave one plain condition
    assert all(" OR " not in s.rule for s in ins.steps if s.action in ("route_to_customer_it", "verify_identity"))


def test_llm_rule_language_is_sandboxed():
    fields = {"amount", "plan"}
    assert safe_rule("amount > 500 and plan == 'annual'", fields)
    for bad in ("__import__('os').system('ls')", "open('x')", "secret > 1"):
        with pytest.raises(ValueError):
            safe_rule(bad, fields)


def test_adapters_produce_valid_payloads(data):
    h, _ = data
    ins = learn(h, "refund", window=None, depth=4)
    f = make_ticket(1, "refund", 310, random.Random(1), noisy=False).fields
    for p in (zendesk_macro(ins), jira_issue(ins, f), servicenow_kb(ins)):
        json.dumps(p)
    assert jira_issue(ins, f)["fields"]["project"]["key"] == "OPS"
    assert zendesk_macro(ins)["macro"]["title"].startswith("ProcessLens")


class _FakeClient:
    """Stands in for the model: returns one good rule, one unsafe rule, one invented citation."""
    class messages:  # noqa: N801
        @staticmethod
        def create(**_):
            body = json.dumps({"steps": [
                {"action": "verify_identity", "condition": "True", "citations": ["T99999"]},
                {"action": "route_to_customer_it", "condition": "sso", "citations": []},
                {"action": "reset_credentials", "condition": "__import__('os')", "citations": []}]})

            class M:
                content = [type("C", (), {"text": body})]
                usage = type("U", (), {"input_tokens": 10, "output_tokens": 5})
            return M


def test_llm_path_checks_rules_and_citations(data):
    from processlens.llm import apply_llm, learn_llm
    h, _ = data
    L = learn_llm(h, "account_lockout", "Account locked out", client=_FakeClient())
    good, sso, bad = L["steps"]
    assert good["citations_verified"] == 0 and good["citations_given"] == 1
    assert bad["fn"] is None and "not allowed" in bad["error"]
    acts, conf = apply_llm(L, {"sso": True, "identity_factors": 1, "resets_30d": 0, "plan": "monthly"})
    assert acts == ["verify_identity", "route_to_customer_it"] and conf == 0.0


def test_real_data_loader_on_fixture():
    """Same column layout as the BPI Challenge 2014 files (rows made up for the test)."""
    from pathlib import Path

    from processlens.realdata import Vocab, load, split
    incs = load(Path(__file__).parent / "fixtures" / "bpi_mini")
    assert [i.id for i in incs] == ["IM0000004", "IM0000005"]          # unparseable open time is dropped
    a, b = incs
    assert a.first_team == "TEAM0003"                                   # first Assignment, not the Open row
    assert a.steps == ["reassign", "involve_vendor", "contact_customer"]
    assert b.first_team == "TEAM0007" and b.steps == ["reopen"]           # no Assignment: first activity's team
    assert a.raw["priority"] == 4 and b.category == "request for information"
    train, test = split(incs, 0.5)
    v = Vocab(train, {"km": 1})
    assert v.fields(test[0])["km"] == "other"
