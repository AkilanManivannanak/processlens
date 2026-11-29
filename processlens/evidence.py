"""The evidence Northbeam actually has, generated from the hidden processes in world.py.

* Knowledge base: one article per process, written from an OLDER version of each process. It is wrong in
  the ways real knowledge bases are: an outdated threshold (refund window 14 days), a wrong one (manager
  approval over $500, practice is $1,000), and exceptions it never mentions (fraud review, security flag,
  the contractor cap, finance escalation over $2,500, settling invoices before deletion).
* History: 3,000 tickets over 300 days with the fields an agent sees and the actions the agent actually
  took, in order. Agents make mistakes: 3% skip a step, 2% take a step that wasn't needed.
* Chats and logs: the customer's message and timestamped action log lines, for citing.
* Test set: 1,200 new tickets after the history, labelled with the true actions (never shown to a learner).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from processlens import world
from processlens.world import PROCESSES, Process, Step

SKIP, EXTRA = 0.03, 0.02


@dataclass
class Ticket:
    id: str
    category: str
    day: int
    fields: dict
    actions: list[str] = field(default_factory=list)       # what the agent did (noisy) / the truth (test set)
    chat: str = ""
    log: list[str] = field(default_factory=list)


# ------------------------------------------------------------------------- knowledge base (out of date)
KB_PROCESSES: dict[str, Process] = {
    "refund": Process("refund", "Refund request", [
        Step("verify_purchase"), Step("check_refund_history"),
        Step("issue_full_refund", lambda f: f["days_since_purchase"] <= 14, "within 14 days of purchase"),
        Step("issue_prorated_refund", lambda f: 14 < f["days_since_purchase"] <= 90 and f["plan"] == "annual",
             "annual plans between 15 and 90 days"),
        Step("deny_refund", lambda f: f["days_since_purchase"] > 14 and not (f["days_since_purchase"] <= 90 and f["plan"] == "annual"),
             "otherwise"),
        Step("get_manager_approval", lambda f: f["amount"] > 500, "refunds over $500"),
        Step("notify_customer")]),
    "account_lockout": Process("account_lockout", "Account locked out", [
        Step("verify_identity"),
        Step("route_to_customer_it", lambda f: f["sso"], "SSO accounts"),
        Step("request_more_identity", lambda f: not f["sso"] and f["identity_factors"] < 2, "fewer than two identity factors"),
        Step("reset_credentials", lambda f: not f["sso"] and f["identity_factors"] >= 2, "otherwise"),
        Step("notify_customer")]),
    "access_request": Process("access_request", "Internal access request", [
        Step("check_manager_approval"),
        Step("reject_request", lambda f: not f["manager_approved"], "no manager approval"),
        Step("get_security_approval", lambda f: f["manager_approved"] and f["system"] == "finance", "finance systems"),
        Step("grant_access", lambda f: f["manager_approved"], "approved"),
        Step("log_access_grant", lambda f: f["manager_approved"], "approved")]),
    "plan_downgrade": Process("plan_downgrade", "Plan downgrade", [
        Step("check_contract_term"),
        Step("route_to_account_manager", lambda f: f["plan"] == "enterprise", "enterprise plans"),
        Step("apply_downgrade_now", lambda f: f["plan"] == "monthly", "monthly plans"),
        Step("schedule_downgrade_at_renewal", lambda f: f["plan"] == "annual", "annual plans"),
        Step("notify_customer")]),
    "data_deletion": Process("data_deletion", "Data deletion request", [
        Step("verify_identity"),
        Step("request_more_identity", lambda f: not f["identity_verified"], "identity not verified"),
        Step("check_legal_hold", lambda f: f["identity_verified"], "verified"),
        Step("route_to_legal", lambda f: f["identity_verified"] and f["legal_hold"], "legal hold"),
        Step("start_30_day_deletion", lambda f: f["identity_verified"] and not f["legal_hold"] and f["region"] == "eu", "EU customers"),
        Step("start_standard_deletion", lambda f: f["identity_verified"] and not f["legal_hold"] and f["region"] != "eu", "everyone else"),
        Step("notify_customer")]),
    "billing_dispute": Process("billing_dispute", "Billing dispute", [
        Step("pull_invoice"),
        Step("refund_duplicate_charge", lambda f: f["reason"] == "duplicate", "duplicate charges"),
        Step("send_receipt_and_usage", lambda f: f["reason"] == "not_recognized", "unrecognized charges"),
        Step("open_service_credit_review", lambda f: f["reason"] == "service_issue", "service problems"),
        Step("escalate_to_finance", lambda f: f["chargeback_filed"], "chargebacks"),
        Step("notify_customer")]),
}


def kb_actions(category: str, f: dict) -> list[str]:
    out = []
    for a in KB_PROCESSES[category].run(f):
        if a not in out:
            out.append(a)
    return out


def kb_article(category: str) -> str:
    p = KB_PROCESSES[category]
    lines = [f"KB-{category.upper()}: How to handle a {p.title.lower()}", ""]
    for i, s in enumerate(p.steps, 1):
        cond = "" if s.rule == "always" else f" (only for {s.rule})"
        lines.append(f"{i}. {s.action.replace('_', ' ').capitalize()}{cond}.")
    lines.append("")
    lines.append("Last reviewed: 14 months ago.")
    return "\n".join(lines)


# ------------------------------------------------------------------------- tickets
CHAT = {
    "refund": "Hi, I bought the {plan} plan {days_since_purchase} days ago (${amount}) and would like a refund.",
    "account_lockout": "I'm locked out of my account. {sso_txt}",
    "access_request": "Requesting {system} access for {duration_days} days ({employee_type}).",
    "plan_downgrade": "We'd like to downgrade our {plan} plan ({seats} seats).",
    "data_deletion": "Please delete all my data ({region} customer).",
    "billing_dispute": "There's a charge of ${amount} I want to dispute ({reason}).",
}


def _chat(cat: str, f: dict) -> str:
    return CHAT[cat].format(**f, sso_txt="We sign in with our company SSO." if f.get("sso") else "")


def _noisy(actions: list[str], vocab: list[str], r: random.Random) -> list[str]:
    acts = list(actions)
    if len(acts) > 2 and r.random() < SKIP:
        acts.pop(r.randrange(1, len(acts) - 1))
    if r.random() < EXTRA:
        extra = r.choice([a for a in vocab if a not in acts] or [acts[-1]])
        acts.insert(r.randrange(1, len(acts)), extra)
    return acts


def make_ticket(i: int, cat: str, day: int, r: random.Random, noisy: bool) -> Ticket:
    f = PROCESSES[cat].sample(r)
    f["day"] = day
    truth = world.true_actions(cat, f)
    acts = _noisy(truth, world.vocabulary(cat), r) if noisy else truth
    t = Ticket(f"T{i:05d}", cat, day, f, acts, _chat(cat, f))
    t.log = [f"day {day} {t.id} agent:{a}" for a in acts]
    return t


def history(n: int = 3000, days: int = 300, seed: int = 7) -> list[Ticket]:
    r = random.Random(seed)
    cats = list(PROCESSES)
    out = [make_ticket(i, r.choice(cats), r.randrange(days), r, noisy=True) for i in range(n)]
    return sorted(out, key=lambda t: (t.day, t.id))


def test_set(n: int = 1200, start: int = 300, days: int = 60, seed: int = 99) -> list[Ticket]:
    """New tickets after the history, labelled with the TRUE actions (current policy)."""
    r = random.Random(seed)
    cats = list(PROCESSES)
    return [make_ticket(100000 + i, r.choice(cats), start + r.randrange(days), r, noisy=False) for i in range(n)]
