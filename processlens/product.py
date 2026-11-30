"""Everything the ProcessLens product screen shows, computed once from the real data and sent to the browser.

The browser then runs on its own (search, filters, the risk slider, replay, approvals) with no round trips.
Every number on screen comes from here; nothing is invented in the front end.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from processlens import rules as R
from processlens.desk import Desk
from processlens.realdata import STEPS

FIELD_NAMES = {"ci_name": "Configuration item", "ci_type": "Item type", "ci_subtype": "Item subtype",
               "service": "Service component", "km": "Knowledge article", "impact": "Impact", "urgency": "Urgency",
               "priority": "Priority"}
SOURCE_FIELDS = {"ci_name": "CI Name (aff)", "ci_type": "CI Type (aff)", "ci_subtype": "CI Subtype (aff)",
                 "service": "Service Component WBS (aff)", "km": "KM number", "impact": "Impact", "urgency": "Urgency",
                 "priority": "Priority"}


def conditions(d: Desk, leaf: int) -> list[dict]:
    """A rule as structured conditions: field, operator, values. 'other' (a rare value) is expressed as
    'not one of the known values', so every condition can be evaluated on a real ticket."""
    (term,) = R.simplify([R.term_from_path(d._paths[leaf], d.enc)], d.enc) or [{}]
    out = []
    for k, (kind, val) in sorted(term.items()):
        if kind == "cat":
            dom = {v for kk, v in d.enc.columns if kk == k and v is not None}
            if "other" in val:
                op, vals = "not in", sorted(dom - val)
            else:
                rest = dom - val
                op, vals = ("not in", sorted(rest)) if (len(rest) < len(val) and "other" not in rest) else ("in", sorted(val))
            out.append({"field": k, "label": FIELD_NAMES.get(k, k), "source": SOURCE_FIELDS.get(k, k), "op": op,
                        "values": vals})
        elif kind == "num":
            lo, hi = val
            if lo != -math.inf:
                out.append({"field": k, "label": FIELD_NAMES.get(k, k), "source": SOURCE_FIELDS.get(k, k), "op": ">", "values": [lo]})
            if hi != math.inf:
                out.append({"field": k, "label": FIELD_NAMES.get(k, k), "source": SOURCE_FIELDS.get(k, k), "op": "<=", "values": [hi]})
    return out


def _ts(s: str) -> str:
    """yyyymmddHH:MM:SS -> 'yyyy-mm-dd HH:MM'."""
    return f"{s[0:4]}-{s[4:6]}-{s[6:8]} {s[8:13]}"


def _name(t: str) -> str:
    return "Other teams" if t == "OTHER" else t


def build(d: Desk, real_results: dict | None, sim_results: dict | None, window_days: int = 14) -> dict:
    test = d.test
    # ---------------------------------------------------------------- all later tickets, compact (for live math)
    teams = d.teams + ["OTHER"]
    tix = {t: i for i, t in enumerate(teams)}
    shown_teams = [_name(t) for t in teams]
    arrays = [[round(float(d._conf[k]), 4), tix[d._top1[k]], tix[d._gold[k]], int(d._gold[k] in d._top3[k]),
               test[k].opened.strftime("%Y-%m")] for k in range(len(test))]

    # ---------------------------------------------------------------- inbox: the last `window_days` of tickets
    end = test[-1].opened
    start = (end - timedelta(days=window_days)).replace(hour=0, minute=0, second=0)
    inbox_idx = [k for k, i in enumerate(test) if i.opened >= start]
    leaves: dict[int, dict] = {}

    def leaf_info(leaf: int) -> dict:
        if leaf not in leaves:
            c = d.leaf_counts[leaf]
            members = d.leaf_members[leaf]
            top = c.most_common(1)[0][0]
            ev = [d.train[m] for m in members if d.label(d.train[m]) == top][-6:]
            leaves[leaf] = {"rule": d.rule(leaf), "cond": conditions(d, leaf), "n": sum(c.values()),
                            "top": [[_name(t), n] for t, n in c.most_common(3)],
                            "rates": {s: round(sum(s in d.train[m].steps for m in members) / len(members), 3) for s in STEPS},
                            "ev": [{"id": e.id, "opened": e.opened.strftime("%Y-%m-%d"), "first": e.first_team,
                                    "resolved": e.resolving_team, "steps": e.steps} for e in reversed(ev)]}
        return leaves[leaf]

    inbox = []
    for k in inbox_idx:
        i = test[k]
        leaf = int(d.test_leaf[k])
        leaf_info(leaf)
        inbox.append({"k": k, "id": i.id, "opened": i.opened.strftime("%Y-%m-%d %H:%M"), "cat": i.category,
                      **{f: i.raw[f] for f in ("ci_name", "ci_type", "ci_subtype", "service", "km", "impact", "urgency", "priority")},
                      "leaf": leaf, "conf": round(float(d._conf[k]), 4), "gold": _name(d._gold[k]), "first": i.first_team,
                      "resolved": i.resolving_team, "steps": i.steps,
                      "events": [[_ts(ts), t, g] for ts, t, g in i.events[:40]]})

    # ---------------------------------------------------------------- playbooks, one per team
    vol = Counter(d.label(i) for i in d.train)
    team_first_ok = defaultdict(lambda: [0, 0])
    for i in d.train:
        lab = d.label(i)
        team_first_ok[lab][0] += 1
        team_first_ok[lab][1] += i.first_team == i.resolving_team
    playbooks = []
    for t in sorted(d.teams, key=lambda t: -vol[t]):
        rules = d.team_rules(t, limit=8)
        for r in rules:
            leaf_info(r["leaf"])
        res = [i for i in d.train if d.label(i) == t]
        playbooks.append({"team": t, "resolved": vol[t], "rules": [{k: (round(v, 4) if isinstance(v, float) else v)
                                                                    for k, v in r.items() if k != "rule"} for r in rules],
                          "direct": round(team_first_ok[t][1] / max(1, team_first_ok[t][0]), 3),
                          "kb": [k for k, _ in Counter(i.raw["km"] for i in res).most_common(4)],
                          "items": [k for k, _ in Counter(i.raw["ci_subtype"] for i in res).most_common(4)]})

    # ---------------------------------------------------------------- flows: where tickets start vs where they end
    every = d.train + test
    firsts = [t for t, _ in Counter(i.first_team for i in every).most_common(9)]
    ends = [t for t, _ in Counter(i.resolving_team for i in every).most_common(9)]
    flow = Counter((i.first_team if i.first_team in firsts else "Other teams",
                    i.resolving_team if i.resolving_team in ends else "Other teams") for i in every)

    # ---------------------------------------------------------------- weekly volume and handoffs
    weeks: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for i in every:
        if i.opened >= datetime(2013, 10, 1):
            wk = (i.opened - timedelta(days=i.opened.weekday())).strftime("%Y-%m-%d")
            weeks[wk][0] += 1
            weeks[wk][1] += i.first_team != i.resolving_team

    totals = {"incidents": len(every), "train": len(d.train), "test": len(test),
              "train_period": [d.train[0].opened.strftime("%d %b %Y"), d.train[-1].opened.strftime("%d %b %Y")],
              "test_period": [test[0].opened.strftime("%d %b %Y"), test[-1].opened.strftime("%d %b %Y")],
              "inbox_period": [start.strftime("%d %b"), end.strftime("%d %b %Y")],
              "reassigned": round(sum("reassign" in i.steps for i in every) / len(every), 4),
              "reassigned_wrong_start": round(sum(i.first_team != i.resolving_team for i in every if "reassign" in i.steps)
                                              / max(1, sum("reassign" in i.steps for i in every)), 4),
              "first_is_resolving": round(sum(i.first_team == i.resolving_team for i in every) / len(every), 4),
              "teams_resolving": len({i.resolving_team for i in d.train}), "teams_any": len({i.first_team for i in every})}

    rr = real_results or {}
    return {"teams": shown_teams, "arrays": arrays, "inbox": inbox, "leaves": {str(k): v for k, v in leaves.items()},
            "playbooks": playbooks,
            "flow": {"firsts": firsts + ["Other teams"], "ends": ends + ["Other teams"],
                     "links": [[a, b, n] for (a, b), n in flow.items()]},
            "weeks": sorted([w, n, h] for w, (n, h) in weeks.items()), "totals": totals,
            "methods": rr.get("resolving", {}).get("methods", []), "monthly": rr.get("resolving", {}).get("monthly", []),
            "first_methods": rr.get("routing", {}).get("methods", []),
            "handling": {"methods": rr.get("handling", {}).get("methods", []), "per_step": rr.get("handling", {}).get("per_step", {}),
                         "drift": rr.get("handling", {}).get("drift", {}), "day0": rr.get("handling", {}).get("day0")},
            "sim": {"methods": (sim_results or {}).get("methods", {}), "op": (sim_results or {}).get("operating_point", {}),
                    "kb": len((sim_results or {}).get("kb_findings", [])), "drift": (sim_results or {}).get("drift", {}),
                    "calibration": (sim_results or {}).get("calibration", {})},
            "steps": list(STEPS)}
