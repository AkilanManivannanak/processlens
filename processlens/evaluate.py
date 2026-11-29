"""Run instructions on new tickets and measure what an operations lead would ask about.

* exact process match: the agent took exactly the right set of actions on the ticket
* action F1: partial credit per action
* automate vs escalate: at a confidence threshold, how many tickets run on their own (coverage), how many of
  those are right (accuracy), and how many escalations really needed a person (escalation precision)
* calibration: does a ticket's confidence match how often it is right (expected calibration error)
"""
from __future__ import annotations

from collections import defaultdict

from processlens.evidence import Ticket, kb_actions
from processlens.learn import Instructions


def predict_learned(ins: dict[str, Instructions], t: Ticket) -> tuple[list[str], float]:
    acts, conf, _ = ins[t.category].apply(t.fields)
    return acts, conf


def predict_kb(t: Ticket) -> tuple[list[str], float]:
    return kb_actions(t.category, t.fields), 1.0


def frequent_path(history: list[Ticket]) -> dict[str, list[str]]:
    by = defaultdict(list)
    for t in history:
        by[t.category].append(t)
    out = {}
    for c, ts in by.items():
        cnt = defaultdict(int)
        for t in ts:
            for a in set(t.actions):
                cnt[a] += 1
        out[c] = [a for a, n in cnt.items() if n / len(ts) >= 0.5]
    return out


def score(preds: list[tuple[list[str], float]], tests: list[Ticket]) -> dict:
    exact, tp, fp, fn = 0, 0, 0, 0
    per = defaultdict(lambda: [0, 0])
    for (acts, _), t in zip(preds, tests):
        p, g = set(acts), set(t.actions)
        ok = p == g
        exact += ok
        per[t.category][0] += ok
        per[t.category][1] += 1
        tp += len(p & g)
        fp += len(p - g)
        fn += len(g - p)
    f1 = 2 * tp / max(1, 2 * tp + fp + fn)
    return {"exact_match": round(exact / len(tests), 4), "action_f1": round(f1, 4),
            "by_category": {c: round(a / b, 4) for c, (a, b) in sorted(per.items())}}


def automation_curve(preds, tests, thresholds=None) -> list[dict]:
    thresholds = thresholds or [round(0.5 + 0.02 * i, 2) for i in range(25)]
    rows = []
    for th in thresholds:
        auto = [(set(a) == set(t.actions)) for (a, c), t in zip(preds, tests) if c >= th]
        esc = [(set(a) == set(t.actions)) for (a, c), t in zip(preds, tests) if c < th]
        rows.append({"threshold": th, "coverage": round(len(auto) / len(tests), 4),
                     "accuracy_automated": round(sum(auto) / len(auto), 4) if auto else None,
                     "escalation_precision": round(sum(not x for x in esc) / len(esc), 4) if esc else None,
                     "wrong_automated": len(auto) - sum(auto)})
    return rows


def operating_point(curve: list[dict], target: float = 0.99) -> dict | None:
    """The most automation that keeps automated tickets at or above the target accuracy."""
    ok = [r for r in curve if r["accuracy_automated"] is not None and r["accuracy_automated"] >= target]
    return max(ok, key=lambda r: r["coverage"]) if ok else None


def calibration(preds, tests, bins: int = 10) -> dict:
    b = defaultdict(lambda: [0, 0, 0.0])
    for (a, c), t in zip(preds, tests):
        i = min(bins - 1, int(c * bins))
        b[i][0] += set(a) == set(t.actions)
        b[i][1] += 1
        b[i][2] += c
    n = len(tests)
    ece = sum(abs(k / m - s / m) * m / n for k, m, s in b.values() if m)
    return {"ece": round(ece, 4), "bins": {f"{i / bins:.1f}": {"n": m, "accuracy": round(k / m, 3), "confidence": round(s / m, 3)}
                                          for i, (k, m, s) in sorted(b.items())}}
