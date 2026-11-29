"""Turn approved procedures into what a support team already uses.

Each exporter builds the request body for that tool's public REST API. They are payload builders, not
clients: a team reviews the JSON, then posts it with its own credentials. Nothing here calls a network.

    zendesk_macro(ins)        -> body for POST /api/v2/macros            (agent-facing macro with the steps)
    jira_issue(ins, ticket)   -> body for POST /rest/api/3/issue          (one issue, steps as a checklist)
    servicenow_kb(ins)        -> body for POST /api/now/table/kb_knowledge (corrected knowledge article)
"""
from __future__ import annotations

from processlens.learn import Instructions
from processlens.world import PROCESSES


def _steps_text(ins: Instructions) -> list[str]:
    out = []
    for i, s in enumerate(sorted(ins.steps, key=lambda s: s.order), 1):
        when = "" if s.always else f" when {s.rule}"
        out.append(f"{i}. {s.action.replace('_', ' ').capitalize()}{when}.")
    return out


def zendesk_macro(ins: Instructions) -> dict:
    title = PROCESSES[ins.category].title
    body = "\n".join([f"Procedure: {title}", *_steps_text(ins)])
    return {"macro": {"title": f"ProcessLens: {title}", "active": True,
                      "description": f"Learned from {ins.trained_on} resolved tickets; reviewed before use.",
                      "actions": [{"field": "comment_value", "value": ["channel:all", body]},
                                  {"field": "comment_mode_is_public", "value": "false"},
                                  {"field": "set_tags", "value": f"processlens {ins.category}"}]}}


def jira_issue(ins: Instructions, ticket_fields: dict, project_key: str = "OPS") -> dict:
    """One issue for one incoming ticket: the steps this ticket needs, and each step's confidence."""
    acts, conf, confs = ins.apply(ticket_fields)
    by = dict(confs)
    items = [{"type": "listItem", "content": [{"type": "paragraph", "content": [
        {"type": "text", "text": f"{a.replace('_', ' ')} (confidence {by.get(a, 0):.2f})"}]}]} for a in acts]
    return {"fields": {"project": {"key": project_key}, "issuetype": {"name": "Task"},
                       "summary": f"{PROCESSES[ins.category].title}: {len(acts)} steps",
                       "labels": ["processlens", ins.category] + (["needs-review"] if conf < 0.64 else []),
                       "description": {"type": "doc", "version": 1, "content": [
                           {"type": "paragraph", "content": [{"type": "text", "text": "Steps for this ticket:"}]},
                           {"type": "orderedList", "content": items}]}}}


def servicenow_kb(ins: Instructions) -> dict:
    title = PROCESSES[ins.category].title
    rows = []
    for s in sorted(ins.steps, key=lambda s: s.order):
        note = {"contradicts": "Updated: differs from the previous article.",
                "undocumented": "New: agents already do this; it was not documented."}.get(s.kb, "")
        rows.append(f"<li><b>{s.action.replace('_', ' ')}</b>{'' if s.always else ' when ' + s.rule}. "
                    f"<i>{note}</i></li>")
    return {"short_description": f"{title} (learned from {ins.trained_on} tickets)",
            "text": f"<ol>{''.join(rows)}</ol>", "workflow_state": "draft"}
