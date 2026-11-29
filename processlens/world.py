"""The benchmark company: Northbeam, a B2B software company's support and IT operations.

Each ticket category has a hidden TRUE process: an ordered list of actions, each taken only when its
condition holds for the ticket. The learner never sees these definitions. It sees only the evidence a real
company has (see evidence.py): a knowledge base that is partly out of date or silent on exceptions, and
historical tickets with the actions agents actually took, including agent mistakes.

A policy change mid-history (the refund window grows from 30 to 45 days on day 150) tests whether a learner
notices that practice moved away from what it learned.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

CHANGE_DAY = 150          # refund window 30 -> 45 days from this day on

Fields = dict


@dataclass(frozen=True)
class Step:
    action: str
    when: Callable[[Fields], bool] = lambda f: True
    rule: str = "always"          # the condition in words, for reading the truth in the report


@dataclass
class Process:
    category: str
    title: str
    steps: list[Step]
    sample: Callable[[random.Random], Fields] = field(repr=False, default=None)

    def run(self, f: Fields) -> list[str]:
        return [s.action for s in self.steps if s.when(f)]


def _window(f: Fields) -> int:
    return 45 if f.get("day", 0) >= CHANGE_DAY else 30


# ---------------------------------------------------------------------------------------------- processes
def _refund_fields(r: random.Random) -> Fields:
    return {"days_since_purchase": r.randint(1, 120), "amount": round(r.choice([r.uniform(20, 400), r.uniform(400, 3000)]), 2),
            "plan": r.choice(["monthly", "annual", "annual", "enterprise"]), "prior_refunds_90d": r.choice([0, 0, 0, 1, 2, 3])}


REFUND = Process("refund", "Refund request", [
    Step("verify_purchase"),
    Step("check_refund_history"),
    Step("escalate_fraud_review", lambda f: f["prior_refunds_90d"] >= 2, "two or more refunds in the last 90 days"),
    Step("issue_full_refund", lambda f: f["prior_refunds_90d"] < 2 and f["days_since_purchase"] <= _window(f),
         "within the refund window (30 days; 45 from the policy change) and fewer than two recent refunds"),
    Step("issue_prorated_refund", lambda f: f["prior_refunds_90d"] < 2 and _window(f) < f["days_since_purchase"] <= 90
         and f["plan"] in ("annual", "enterprise"), "annual or enterprise plan, past the window but within 90 days"),
    Step("deny_refund", lambda f: f["prior_refunds_90d"] < 2 and f["days_since_purchase"] > _window(f)
         and not (f["days_since_purchase"] <= 90 and f["plan"] in ("annual", "enterprise")),
         "past the window and not eligible for a prorated refund"),
    Step("get_manager_approval", lambda f: f["amount"] > 1000 and f["prior_refunds_90d"] < 2
         and (f["days_since_purchase"] <= 90), "refund over $1,000"),
    Step("notify_customer"),
], _refund_fields)


def _lockout_fields(r: random.Random) -> Fields:
    return {"sso": r.random() < 0.3, "identity_factors": r.choice([1, 2, 2, 3, 3]), "resets_30d": r.choice([0, 0, 1, 2, 3, 4]),
            "plan": r.choice(["monthly", "annual", "enterprise"])}


LOCKOUT = Process("account_lockout", "Account locked out", [
    Step("verify_identity"),
    Step("route_to_customer_it", lambda f: f["sso"], "the account signs in through the customer's SSO"),
    Step("request_more_identity", lambda f: not f["sso"] and f["identity_factors"] < 2, "fewer than two identity factors"),
    Step("reset_credentials", lambda f: not f["sso"] and f["identity_factors"] >= 2, "not SSO and at least two identity factors"),
    Step("flag_security_team", lambda f: not f["sso"] and f["resets_30d"] >= 3, "three or more resets in 30 days"),
    Step("notify_customer"),
], _lockout_fields)


def _access_fields(r: random.Random) -> Fields:
    return {"system": r.choice(["crm", "wiki", "finance", "finance", "prod_db", "analytics"]),
            "duration_days": r.choice([1, 3, 7, 14, 30, 90]),
            "manager_approved": r.random() < 0.85, "employee_type": r.choice(["employee", "employee", "contractor"])}


ACCESS = Process("access_request", "Internal access request", [
    Step("check_manager_approval"),
    Step("reject_request", lambda f: not f["manager_approved"], "no manager approval"),
    Step("get_security_approval", lambda f: f["manager_approved"] and f["system"] in ("finance", "prod_db"),
         "finance or production database access"),
    Step("cap_duration_7_days", lambda f: f["manager_approved"] and f["employee_type"] == "contractor" and f["duration_days"] > 7,
         "contractor asking for more than 7 days"),
    Step("grant_access", lambda f: f["manager_approved"], "manager approved"),
    Step("log_access_grant", lambda f: f["manager_approved"], "manager approved"),
], _access_fields)


def _downgrade_fields(r: random.Random) -> Fields:
    return {"plan": r.choice(["annual", "monthly", "enterprise"]), "days_into_term": r.randint(1, 360),
            "seats": r.choice([5, 10, 25, 50, 120, 400])}


DOWNGRADE = Process("plan_downgrade", "Plan downgrade", [
    Step("check_contract_term"),
    Step("route_to_account_manager", lambda f: f["plan"] == "enterprise" or f["seats"] >= 100, "enterprise plan or 100+ seats"),
    Step("apply_downgrade_now", lambda f: f["plan"] == "monthly" and f["seats"] < 100, "monthly plan under 100 seats"),
    Step("schedule_downgrade_at_renewal", lambda f: f["plan"] == "annual" and f["seats"] < 100 and f["days_into_term"] > 14,
         "annual plan past the first 14 days"),
    Step("apply_downgrade_with_credit", lambda f: f["plan"] == "annual" and f["seats"] < 100 and f["days_into_term"] <= 14,
         "annual plan within the first 14 days"),
    Step("notify_customer"),
], _downgrade_fields)


def _deletion_fields(r: random.Random) -> Fields:
    return {"region": r.choice(["us", "eu", "eu", "uk"]), "identity_verified": r.random() < 0.8, "legal_hold": r.random() < 0.1,
            "has_open_invoices": r.random() < 0.2}


DELETION = Process("data_deletion", "Data deletion request", [
    Step("verify_identity"),
    Step("request_more_identity", lambda f: not f["identity_verified"], "identity not verified"),
    Step("check_legal_hold", lambda f: f["identity_verified"], "identity verified"),
    Step("route_to_legal", lambda f: f["identity_verified"] and f["legal_hold"], "account under legal hold"),
    Step("start_30_day_deletion", lambda f: f["identity_verified"] and not f["legal_hold"] and f["region"] in ("eu", "uk"),
         "EU or UK customer without a legal hold"),
    Step("start_standard_deletion", lambda f: f["identity_verified"] and not f["legal_hold"] and f["region"] == "us",
         "US customer without a legal hold"),
    Step("settle_invoices_first", lambda f: f["identity_verified"] and not f["legal_hold"] and f["has_open_invoices"],
         "open invoices"),
    Step("notify_customer"),
], _deletion_fields)


def _dispute_fields(r: random.Random) -> Fields:
    return {"amount": round(r.uniform(10, 5000), 2), "reason": r.choice(["duplicate", "not_recognized", "service_issue", "duplicate"]),
            "chargeback_filed": r.random() < 0.25}


DISPUTE = Process("billing_dispute", "Billing dispute", [
    Step("pull_invoice"),
    Step("refund_duplicate_charge", lambda f: f["reason"] == "duplicate", "a duplicate charge"),
    Step("send_receipt_and_usage", lambda f: f["reason"] == "not_recognized", "the charge was not recognized"),
    Step("open_service_credit_review", lambda f: f["reason"] == "service_issue", "a service problem"),
    Step("escalate_to_finance", lambda f: f["chargeback_filed"] or f["amount"] > 2500, "a chargeback was filed or over $2,500"),
    Step("notify_customer"),
], _dispute_fields)


PROCESSES = {p.category: p for p in (REFUND, LOCKOUT, ACCESS, DOWNGRADE, DELETION, DISPUTE)}


def vocabulary(category: str) -> list[str]:
    out = []
    for s in PROCESSES[category].steps:
        if s.action not in out:
            out.append(s.action)
    return out


def true_actions(category: str, f: Fields) -> list[str]:
    acts = []
    for a in PROCESSES[category].run(f):
        if a not in acts:
            acts.append(a)
    return acts
