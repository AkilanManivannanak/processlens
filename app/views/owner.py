import sys
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.common import CITATION, desk, past_outcome, real_results  # noqa: E402
from processlens.learn import wilson_lb  # noqa: E402

d = desk()
ss = st.session_state
ss.setdefault("approvals", {})

st.title("Process owner: review the rules")
st.caption("Every routing rule was learned from tickets opened before 18 Feb 2014. The 'later' columns show how each "
           "rule did on tickets it never saw. Approve a rule to let it route on its own; keep it as a suggestion; or "
           "reject it.")

volume = Counter(d.label(i) for i in d.train)
teams = [t for t, _ in volume.most_common() if t != "OTHER"]
team = st.selectbox("Team", teams, format_func=lambda t: f"{t} ({volume[t]:,} past tickets resolved)")
rows = d.team_rules(team)
if not rows:
    st.info("No rule sends tickets to this team first; it is reached through other teams' rules (top three).")
    st.stop()

table = pd.DataFrame([{
    "rule": r["rule"], "past tickets": r["past"], "past: resolved here": f"{r['past_agree'] / r['past']:.0%}",
    "confidence": round(r["confidence"], 2), "later tickets": r["later"],
    "later: resolved here": f"{r['later_right'] / r['later']:.0%}" if r["later"] else "none yet",
    "decision": ss.approvals.get((team, r["leaf"]), {}).get("decision", ""),
} for r in rows])
st.dataframe(table, width="stretch", hide_index=True)

j = st.selectbox("Open a rule", range(len(rows)), format_func=lambda j: f"{rows[j]['past']:,} past tickets: {rows[j]['rule'][:90]}")
r = rows[j]
st.markdown(f"**When** *{r['rule']}*  \n**then resolve with {team}.**")
c1, c2, c3 = st.columns(3)
c1.metric("Past tickets, resolved here", f"{r['past_agree']:,} of {r['past']:,}")
c2.metric("Confidence (lower bound)", f"{r['confidence']:.2f}")
later_lb = wilson_lb(r["later_right"], r["later"]) if r["later"] else 0.0
c3.metric("Later tickets, resolved here", f"{r['later_right']} of {r['later']}" if r["later"] else "none yet")
if r["later"]:
    c3.caption(f"Lower bound on later tickets: {later_lb:.2f}")
if r["later"] and r["later_right"] / r["later"] < r["past_agree"] / r["past"] - 0.10:
    st.warning("This rule held less often on later tickets than in the past. Practice may have changed: check with the "
               "team before approving it.")

members = [d.train[k].id for k in d.leaf_members[r["leaf"]]]
with st.expander(f"Evidence: the {len(members):,} past tickets under this rule"):
    ev = pd.DataFrame([past_outcome(d, m) for m in members[-200:]])
    st.dataframe(ev, width="stretch", hide_index=True)

note = st.text_input("Note (optional)", key=f"note{team}{r['leaf']}")
b1, b2, b3 = st.columns(3)
for col, label, decision in ((b1, "Approve: may route on its own", "approved"),
                             (b2, "Suggestion only", "suggest only"), (b3, "Reject", "rejected")):
    if col.button(label, key=f"{decision}{team}{r['leaf']}", width="stretch"):
        ss.approvals[(team, r["leaf"])] = {"team": team, "rule": r["rule"], "decision": decision, "note": note,
                                          "past": r["past"], "past_agree": r["past_agree"], "later": r["later"],
                                          "later_right": r["later_right"]}
        st.rerun()

if ss.approvals:
    st.subheader("Your decisions")
    df = pd.DataFrame(ss.approvals.values())
    st.dataframe(df, width="stretch", hide_index=True)
    st.download_button("Download approved rules (CSV)", df.to_csv(index=False), "processlens_rule_decisions.csv")

res = real_results()
if res:
    st.subheader("Changes in practice to check")
    st.caption("Steps whose past rule stopped fitting newer tickets. With no record of what changed at Rabobank, these "
               "are questions for the team, not findings.")
    day0 = pd.Timestamp(res["handling"]["day0"])
    for cat, flags in res["handling"]["drift"].items():
        for f in flags:
            when = (day0 + pd.Timedelta(days=f["estimated_change_day"])).strftime("%b %Y") if f.get(
                "estimated_change_day") is not None else "unknown"
            st.markdown(f"- **{f['action'].replace('_', ' ')}** on *{cat}* tickets, around **{when}**.  \n"
                        f"  Before: {f['old_rule']}  \n  After: {f['new_rule']}")
st.caption(CITATION)
