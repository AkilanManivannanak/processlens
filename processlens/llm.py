"""Optional: an LLM writes the instructions from the same evidence, for comparison with the evidence learner.

The model gets the knowledge-base article and a sample of historical tickets (fields + the actions agents took)
and must return, for every step, a condition written as a small expression over the ticket fields and the ids
of tickets that support it. Nothing it writes is trusted:
* conditions are parsed with a whitelist (field names, numbers, strings, comparisons, and/or/not, in); anything
  else is rejected and counted
* every cited ticket must be in the sample and must agree with the rule (rule true and the action taken)
* a rule's confidence is its measured agreement with the full history (Wilson lower bound), not the model's
  own say-so

Needs ANTHROPIC_API_KEY. `python scripts/run_llm.py` writes reports/llm_results.json; the benchmark table marks
the LLM rows "not run" until that file exists.
"""
from __future__ import annotations

import ast
import json
import os
import random
import re

from processlens.evidence import Ticket, kb_article
from processlens.learn import wilson_lb
from processlens.world import vocabulary

OK_NODES = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.Compare, ast.Name, ast.Load,
            ast.Constant, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn, ast.Tuple, ast.List)


def safe_rule(expr: str, fields: set[str]):
    """Compile a model-written condition only if it uses ticket fields, constants and comparisons."""
    tree = ast.parse(expr.strip() or "False", mode="eval")
    for n in ast.walk(tree):
        if not isinstance(n, OK_NODES):
            raise ValueError(f"not allowed in a rule: {type(n).__name__}")
        if isinstance(n, ast.Name) and n.id not in fields | {"True", "False"}:
            raise ValueError(f"unknown field {n.id}")
    code = compile(tree, "<rule>", "eval")
    return lambda f: bool(eval(code, {"__builtins__": {}}, {**f, "True": True, "False": False}))  # noqa: S307


PROMPT = """You are writing the operating procedure for "{title}" tickets at a software company.

Knowledge base article (may be out of date or incomplete):
{kb}

Historical tickets (fields the agent saw -> actions the agent took, in order). Agents sometimes make mistakes.
{rows}

Possible actions: {vocab}

Write the procedure that matches what agents actually do. For each action, give the condition under which it is
taken as a Python boolean expression over these fields only: {fields}. Use "True" for always. Cite 2-5 ticket ids
from above that show the rule. Return JSON only:
{{"steps": [{{"action": "...", "condition": "...", "citations": ["T00001"], "note": "where this differs from the knowledge base"}}]}}"""


def reply_text(msg) -> str:
    """All text blocks of a reply joined (newer models can return thinking or other blocks first)."""
    return "".join(getattr(b, "text", None) or "" for b in msg.content if getattr(b, "type", "text") == "text")


def parse_reply(msg) -> dict:
    text = reply_text(msg)
    text = re.sub(r"```(?:json)?", "", text)
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        kinds = [getattr(b, "type", "?") for b in msg.content]
        raise ValueError(f"no JSON in reply (stop_reason={getattr(msg, 'stop_reason', '?')}, blocks={kinds}): {text[:300]!r}")
    return json.loads(m.group(0))


def learn_llm(history: list[Ticket], category: str, title: str, client=None, model: str = "claude-sonnet-5-5",
              sample: int = 80, seed: int = 0, use_evidence: bool = True) -> dict:
    rng = random.Random(seed)
    rows = [t for t in history if t.category == category]
    shown = rng.sample(rows, min(sample, len(rows))) if use_evidence else []
    fields = sorted({k for t in rows for k in t.fields if k != "day"})
    table = "\n".join(f"{t.id}: {json.dumps({k: v for k, v in t.fields.items() if k != 'day'})} -> {t.actions}"
                      for t in shown) or "(none provided: use the knowledge base only)"
    prompt = PROMPT.format(title=title, kb=kb_article(category), rows=table, vocab=vocabulary(category), fields=fields)
    if client is None:
        import anthropic
        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    msg = client.messages.create(model=model, max_tokens=16000, messages=[{"role": "user", "content": prompt}])
    data = parse_reply(msg)
    shown_ids = {t.id: t for t in shown}
    steps = []
    for s in data.get("steps", []):
        try:
            fn = safe_rule(s["condition"], set(fields))
            agree = sum(fn(t.fields) == (s["action"] in t.actions) for t in rows)
            cites = [c for c in s.get("citations", []) if c in shown_ids
                     and fn(shown_ids[c].fields) and s["action"] in shown_ids[c].actions]
            steps.append({"action": s["action"], "condition": s["condition"], "fn": fn,
                          "confidence": wilson_lb(agree, len(rows)), "citations_given": len(s.get("citations", [])),
                          "citations_verified": len(cites), "note": s.get("note", "")})
        except Exception as e:  # noqa: BLE001  a rule the checker refuses is dropped and counted
            steps.append({"action": s.get("action"), "condition": s.get("condition"), "fn": None, "error": str(e)})
    return {"category": category, "steps": steps,
            "usage": {"input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens}}


def apply_llm(learned: dict, f: dict) -> tuple[list[str], float]:
    acts, confs = [], []
    for s in learned["steps"]:
        if s.get("fn") is None:
            confs.append(0.0)
            continue
        if s["fn"](f) and s["action"] not in acts:
            acts.append(s["action"])
        confs.append(s["confidence"])
    return acts, min(confs) if confs else 0.0
