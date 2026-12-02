"""Claude writes routing rules for the real Rabobank service desk, and ProcessLens checks them.

The model sees the same evidence a person would: a table of ticket groups from the training period (ci subtype,
service component, knowledge article), how often each team resolved them, and which team resolved them most in
the last two weeks. It returns routing rules as small expressions over the ticket fields, with a team and how sure
it is. Nothing it writes is trusted:

* conditions go through the same whitelist as the simulated-company comparison (fields, constants, comparisons,
  and/or/not, in); anything else is refused and counted
* a rule's team must be one of the 31 labels
* "checked" confidence is the rule's measured agreement on the training tickets (Wilson lower bound); when a rule's
  last two weeks disagree with its history by more than 10 points, only the recent tickets count (drift)

Methods compared on the 9,322 later tickets: Claude alone (its own confidence), Claude checked by ProcessLens,
and the learner and Claude combined (per ticket, whichever is more confident after checking). A control with no
LLM turns every table row into a rule, so any gain from Claude is a gain over the table it was shown.
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from datetime import timedelta

from processlens.learn import wilson_lb
from processlens.llm import parse_reply, safe_rule

FIELDS = ("ci_name", "ci_type", "ci_subtype", "service", "km", "impact", "urgency", "priority")
GROUP = ("ci_subtype", "service", "km")
RECENT = timedelta(weeks=2)

PROMPT = """You are routing incidents at a bank's IT service desk. Each ticket must go to the team that will
resolve it. Below is what happened to {n:,} past tickets, grouped by configuration-item subtype, service component
and knowledge article ("other" means a rare value). For each group: how many tickets, the teams that resolved them
with counts, and the team that resolved most of them in the last two weeks.

{table}

Fields you can use in a rule: {fields}. Values are strings except impact, urgency and priority (integers 1-5, 0 if
missing). Teams you can route to: {teams}. "OTHER" means any team outside the 30 largest.

Write up to {k} routing rules. Each rule is a Python boolean expression over those fields (only ==, !=, <, <=, >,
>=, in, not in, and, or, not, strings and numbers), the team, and how sure you are (0 to 1) that a ticket matching
the rule is resolved by that team. Cover as many tickets as you can with rules you are sure of; put the most
specific rules first. Prefer the recent pattern where practice has changed.

Reply with JSON only:
{{"rules": [{{"when": "ci_subtype == 'SAP' and service == 'WBS000271'", "team": "TEAM0018", "sure": 0.9,
"why": "one short reason"}}]}}"""


def evidence(train, vocab, label, min_group: int = 20, top: int = 260) -> tuple[str, list[dict]]:
    end = max(i.opened for i in train)
    groups: dict[tuple, Counter] = defaultdict(Counter)
    recent: dict[tuple, Counter] = defaultdict(Counter)
    for i in train:
        f = vocab.fields(i)
        g = tuple(f[k] for k in GROUP)
        groups[g][label(i)] += 1
        if i.opened >= end - RECENT:
            recent[g][label(i)] += 1
    rows = sorted(((g, c) for g, c in groups.items() if sum(c.values()) >= min_group), key=lambda x: -sum(x[1].values()))[:top]
    out, lines = [], []
    for g, c in rows:
        r = recent[g].most_common(1)
        row = {**dict(zip(GROUP, g)), "tickets": sum(c.values()), "teams": c.most_common(4),
               "recent": r[0][0] if r else None}
        out.append(row)
        teams = ", ".join(f"{t} {n}" for t, n in row["teams"])
        lines.append(f"{g[0]} | {g[1]} | {g[2]} | {row['tickets']} | {teams} | recent: {row['recent'] or '-'}")
    head = "ci_subtype | service | km | tickets | resolved by | most in last 2 weeks"
    return head + "\n" + "\n".join(lines), out


def ask_claude(train, vocab, label, labels, model: str = "claude-sonnet-5-5", k: int = 80, client=None) -> dict:
    table, _ = evidence(train, vocab, label)
    prompt = PROMPT.format(n=len(train), table=table, fields=", ".join(FIELDS), teams=", ".join(labels), k=k)
    if client is None:
        import anthropic
        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    msg = client.messages.create(model=model, max_tokens=16000, messages=[{"role": "user", "content": prompt}])
    data = parse_reply(msg)
    return {"rules": data.get("rules", []), "usage": {"input_tokens": msg.usage.input_tokens,
                                                       "output_tokens": msg.usage.output_tokens}}


def table_rules(train, vocab, label) -> list[dict]:
    """The no-LLM control: every row of the table Claude was shown becomes 'route to the group's top team'."""
    _, rows = evidence(train, vocab, label)
    return [{"when": " and ".join(f"{k} == {r[k]!r}" for k in GROUP), "team": r["recent"] or r["teams"][0][0],
             "sure": r["teams"][0][1] / r["tickets"], "why": "table row"} for r in rows]


def compile_rules(raw: list[dict], labels: set[str]) -> tuple[list[dict], int]:
    ok, refused = [], 0
    for r in raw:
        try:
            if r.get("team") not in labels:
                raise ValueError("unknown team")
            ok.append({**r, "fn": safe_rule(str(r["when"]), set(FIELDS)), "sure": float(r.get("sure", 0) or 0)})
        except Exception:  # noqa: BLE001  refused rules are counted, never used
            refused += 1
    return ok, refused


def check(rules: list[dict], train, vocab, label) -> None:
    """Give each rule a measured confidence on the training tickets; prefer the last two weeks if practice moved."""
    end = max(i.opened for i in train)
    F = [(vocab.fields(i), label(i), i.opened >= end - RECENT) for i in train]
    for r in rules:
        hit = [(y == r["team"], rec) for f, y, rec in F if _match(r, f)]
        n, k = len(hit), sum(a for a, _ in hit)
        rn, rk = sum(1 for _, rec in hit if rec), sum(a for a, rec in hit if rec)
        r["n"], r["agree"] = n, k
        r["checked"] = wilson_lb(k, n) if n else 0.0
        r["drift"] = bool(rn >= 20 and n and abs(rk / rn - k / n) > 0.10)
        if r["drift"]:
            r["checked"] = wilson_lb(rk, rn)


def _match(r, f) -> bool:
    try:
        return bool(r["fn"](f))
    except Exception:  # noqa: BLE001  e.g. comparing a string with a number
        return False


def predict(rules: list[dict], f: dict, key: str) -> tuple[str | None, float]:
    """Highest-confidence matching rule ('checked') or first matching rule ('sure', the model's own order)."""
    hits = [r for r in rules if _match(r, f)]
    if not hits:
        return None, 0.0
    best = hits[0] if key == "sure" else max(hits, key=lambda r: r[key])
    return best["team"], best[key]


def public(rules: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if k != "fn"} for r in rules]


def dumps(x) -> str:
    return json.dumps(x, indent=1, default=str)
