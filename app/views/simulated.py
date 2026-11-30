"""Simulated company: a support lead checks each learned step before anything is automated."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from processlens.adapters import jira_issue, servicenow_kb, zendesk_macro  # noqa: E402
from processlens.evidence import history, kb_article, make_ticket  # noqa: E402
from processlens.learn import learn_drift_aware  # noqa: E402
from processlens.llm import safe_rule  # noqa: E402
from processlens.world import PROCESSES  # noqa: E402
from app import theme as T  # noqa: E402

T.setup()

THRESHOLD = 0.64


@st.cache_resource
def load_sim():
    h = history()
    out = {c: learn_drift_aware(h, c, depth=4) for c in PROCESSES}
    return h, {t.id: t for t in h}, out


h, by_id, learned = load_sim()
results = json.loads((ROOT / "reports/results.json").read_text()) if (ROOT / "reports/results.json").exists() else None
st.session_state.setdefault("decisions", {})

T.label("Simulated company · the truth is known, so every answer is scored", on=True)
st.markdown("# A company whose rules we wrote")
st.caption("A software company whose true procedures are known, so every answer can be scored exactly. Procedures "
           "learned from 3,000 resolved tickets and an out-of-date knowledge base. Nothing is automated until a "
           "person approves the step.")

tab_review, tab_try, tab_results = st.tabs(["Review procedures", "Try a ticket", "Benchmark"])

with tab_review:
    cat = st.selectbox("Procedure", sorted(PROCESSES), format_func=lambda c: PROCESSES[c].title)
    ins, flags = learned[cat]
    rows = [t for t in h if t.category == cat]
    fields = sorted({k for t in rows for k in t.fields if k != "day"})
    left, right = st.columns([3, 2])
    with left:
        for f in flags:
            st.warning(f"Practice changed around day {f['estimated_change_day']} for **{f['action'].replace('_', ' ')}**. "
                       f"Before: {f['old_rule']}. After: {f['new_rule']}.")
        for s in sorted(ins.steps, key=lambda s: s.order):
            key = f"{cat}:{s.action}"
            badge = {"matches": "", "contradicts": " · differs from KB", "undocumented": " · not in KB"}[s.kb]
            with st.expander(f"{s.action.replace('_', ' ')} · confidence {s.confidence:.2f}{badge}",
                             expanded=s.kb != "matches"):
                st.markdown(f"**When:** {s.rule}")
                if s.kb_note:
                    st.info(s.kb_note)
                ev = st.selectbox("Evidence", s.citations[:8], key=key + ":ev")
                t = by_id.get(ev)
                if t:
                    st.code(f"{t.chat}\nfields: {t.fields}\n" + "\n".join(t.log), language="text")
                edit = st.text_input("Change the condition (optional, e.g. days_since_purchase <= 45)", key=key + ":edit")
                if edit:
                    try:
                        rule = safe_rule(edit, set(fields))
                        agree = sum(rule(t.fields) == (s.action in t.actions) for t in rows)
                        st.write(f"Your condition matches what agents did on {agree} of {len(rows)} past tickets.")
                    except (ValueError, SyntaxError) as e:
                        st.error(f"Can't use that condition: {e}")
                c1, c2 = st.columns(2)
                if c1.button("Approve", key=key + ":ok"):
                    st.session_state.decisions[key] = {"status": "approved", "rule": edit or s.rule}
                if c2.button("Keep with a person", key=key + ":no"):
                    st.session_state.decisions[key] = {"status": "human", "rule": s.rule}
                d = st.session_state.decisions.get(key)
                if d:
                    st.caption(f"Decision: {d['status']}")
    with right:
        st.subheader("Knowledge base article today")
        st.markdown(kb_article(cat))
        st.subheader("Export")
        st.download_button("Zendesk macro", json.dumps(zendesk_macro(ins), indent=1), f"{cat}_zendesk.json")
        st.download_button("ServiceNow article", json.dumps(servicenow_kb(ins), indent=1), f"{cat}_servicenow.json")

with tab_try:
    cat2 = st.selectbox("Ticket type", sorted(PROCESSES), format_func=lambda c: PROCESSES[c].title, key="try")
    if st.button("New ticket") or "try_t" not in st.session_state or st.session_state.try_t.category != cat2:
        st.session_state.try_t = make_ticket(random.randrange(10**6), cat2, 320, random.Random(), noisy=False)
    t = st.session_state.try_t
    ins2, _ = learned[cat2]
    acts, conf, confs = ins2.apply(t.fields)
    st.code(f"{t.chat}\n{t.fields}", language="text")
    st.write("**Steps:** " + " → ".join(a.replace("_", " ") for a in acts))
    st.write(f"Weakest step confidence {conf:.2f}: " + ("handled automatically" if conf >= THRESHOLD else "sent to a person"))
    st.write("Correct handling: " + ("matches" if set(acts) == set(t.actions) else "differs: " + ", ".join(t.actions)))
    st.download_button("Jira issue for this ticket", json.dumps(jira_issue(ins2, t.fields), indent=1), "jira_issue.json")

with tab_results:
    if not results:
        st.info("Run `python scripts/run_benchmark.py` first.")
    else:
        st.dataframe([{"method": m["label"], "exactly right": m.get("exact_match")} for m in results["methods"].values()])
        op = results["operating_point"]
        st.metric("Automated at 99% accuracy", f"{op['coverage']:.1%}", f"{op['accuracy_automated']:.2%} accurate")
        for f in ("methods", "automation_curve", "review_rounds"):
            p = ROOT / f"reports/figures/{f}.png"
            if p.exists():
                st.image(str(p))
