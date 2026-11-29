"""Notice when practice moves away from what was learned, and say when it moved.

For each step, instructions learned on the older half of the history predict what agents did in the newer
half. Where they disagree on more than `min_rate` of recent tickets, the step is flagged with: the old rule,
the new rule, how many recent tickets follow the new one, and the day the change most likely happened (the
split that best separates "old rule fits" from "old rule fails").
"""
from __future__ import annotations

import numpy as np

from processlens.evidence import Ticket
from processlens.learn import learn


def detect(tickets: list[Ticket], category: str, min_rate: float = 0.05, min_tickets: int = 8) -> list[dict]:
    rows = sorted([t for t in tickets if t.category == category], key=lambda t: t.day)
    if len(rows) < 80:
        return []
    mid = rows[len(rows) // 2].day
    old = learn([t for t in rows if t.day < mid], category, window=None)
    new = learn([t for t in rows if t.day >= mid], category, window=None)
    old_by = {s.action: s for s in old.steps}
    new_by = {s.action: s for s in new.steps}
    out = []
    for a, ns in new_by.items():
        os_ = old_by.get(a)
        if os_ is None:
            continue
        err = []
        for t in rows:
            x = np.nan_to_num(np.array(old.encoder.row(t.fields)), nan=-1.0)
            take, _, _ = os_.decide(x, old.encoder)
            err.append(int(take != (a in t.actions)))
        err = np.array(err)
        recent = err[[t.day >= mid for t in rows]]
        early = err[[t.day < mid for t in rows]]
        if recent.mean() - early.mean() < min_rate or recent.sum() < min_tickets:
            continue
        days = np.array([t.day for t in rows])
        best, best_gap = None, -1.0
        for d in range(int(days.min()) + 20, int(days.max()) - 20, 5):
            before, after = err[days < d], err[days >= d]
            if len(before) < 15 or len(after) < 15:
                continue
            gap = after.mean() - before.mean()
            if gap > best_gap:
                best, best_gap = d, gap
        out.append({"category": category, "action": a, "old_rule": os_.rule, "new_rule": ns.rule,
                    "recent_error_of_old_rule": round(float(recent.mean()), 3),
                    "early_error_of_old_rule": round(float(early.mean()), 3),
                    "estimated_change_day": best, "evidence": [t.id for t, e in zip(rows, err) if e and t.day >= (best or mid)][:5]})
    return out
