import html
import sys
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app import theme as T  # noqa: E402
from app.common import CITATION, desk, past_outcome, real_results  # noqa: E402

T.setup()
d = desk()
ss = st.session_state
ss.setdefault("approvals", {})

T.label("Discover · learned before 18 Feb 2014, checked after", on=True)
st.markdown("# The playbook, rule by rule")

volume = Counter(d.label(i) for i in d.train)
teams = [t for t, _ in volume.most_common() if t != "OTHER"]
team = st.selectbox("Team", teams, format_func=lambda t: f"{t}  ·  {volume[t]:,} past tickets", label_visibility="collapsed")
rows = d.team_rules(team, limit=6)
if not rows:
    st.info("No rule sends tickets here directly; this team is reached through other teams' rules.")
    st.stop()

decided = [v for v in ss.approvals.values() if v["team"] == team]
T.stats([(str(len(rows)), "rules for this team"), (f"{sum(r['past'] for r in rows):,}", "past tickets they cover"),
         (str(sum(v["decision"] == "approved" for v in decided)), "approved to route alone")])


def conditions(rule: str) -> str:
    parts = [p.strip() for p in rule.replace(" OR ", " · or · ").split(" and ")]
    return "".join(f"<span style='display:inline-block;margin:3px 4px 3px 0;padding:4px 9px;border-radius:8px;background:#EEEEE6;"
                   f"font-family:IBM Plex Mono,monospace;font-size:.74rem;color:#2E3024'>{html.escape(p)}</span>" for p in parts)


for j, r in enumerate(rows):
    past, later = r["past_agree"] / r["past"], (r["later_right"] / r["later"] if r["later"] else None)
    state = ss.approvals.get((team, r["leaf"]), {}).get("decision")
    badge = {"approved": T.pill("approved", "g"), "suggest only": T.pill("suggest only", "y"),
             "rejected": T.pill("rejected", "w")}.get(state, T.pill("not reviewed"))
    drop = later is not None and later < past - 0.10
    with st.container(border=False):
        left, right = st.columns([3, 2], vertical_alignment="center")
        with left:
            st.html(f"<div class='pl-card' style='animation:plIn .5s ease {j * .07:.2f}s both'>"
                    f"<div style='display:flex;justify-content:space-between;align-items:center'>"
                    f"<div class='pl-label on'>Rule {j + 1} · {r['past']:,} past tickets</div>{badge}</div>"
                    f"<div style='font-family:IBM Plex Mono,monospace;font-size:.72rem;color:#8A8C7C;margin-top:6px'>WHEN</div>"
                    f"{conditions(r['rule'])}"
                    f"<div style='font-family:IBM Plex Mono,monospace;font-size:.72rem;color:#8A8C7C;margin-top:8px'>THEN</div>"
                    f"<div class='pl-serif' style='font-size:1.35rem'>Resolve with {html.escape(team)}</div>"
                    + (f"<div style='margin-top:6px'>{T.pill('held less often on later tickets', 'w')}</div>" if drop else "")
                    + "</div>")
        with right:
            T.bars([("Past", past, f"{past:.0%}"), ("Later, unseen", later or 0, f"{later:.0%}" if later is not None else "none")])
            b1, b2 = st.columns(2)
            b3, b4 = st.columns(2)
            for col, lab, dec, kind in ((b1, "Approve", "approved", "primary"), (b2, "Suggest", "suggest only", "secondary"),
                                        (b3, "Reject", "rejected", "secondary")):
                if col.button(lab, key=f"{dec}{team}{r['leaf']}", type=kind, width="stretch"):
                    ss.approvals[(team, r["leaf"])] = {"team": team, "rule": r["rule"], "decision": dec, "past": r["past"],
                                                      "past_agree": r["past_agree"], "later": r["later"],
                                                      "later_right": r["later_right"]}
                    st.rerun()
            with b4.popover("Evidence", width="stretch"):
                members = [d.train[x].id for x in d.leaf_members[r["leaf"]]]
                st.dataframe(pd.DataFrame([past_outcome(d, m) for m in members[-120:]]), hide_index=True, width="stretch")

if ss.approvals:
    with st.expander(f"Your decisions · {len(ss.approvals)}"):
        df = pd.DataFrame(ss.approvals.values())
        st.dataframe(df, width="stretch", hide_index=True)
        st.download_button("Download CSV", df.to_csv(index=False), "processlens_rule_decisions.csv")

res = real_results()
if res and any(res["handling"]["drift"].values()):
    st.write("")
    T.label("Practice that moved", on=True)
    day0 = pd.Timestamp(res["handling"]["day0"])
    for cat, flags in res["handling"]["drift"].items():
        for f in flags:
            when = (day0 + pd.Timedelta(days=f["estimated_change_day"])).strftime("%b %Y")
            st.html(f"<div class='pl-card' style='margin-bottom:10px'>{T.pill(when, 'y')} "
                    f"<span class='pl-serif' style='font-size:1.2rem;margin-left:8px'>{html.escape(f['action'].replace('_', ' '))}"
                    f" on {html.escape(cat)} tickets</span>"
                    f"<div style='display:grid;grid-template-columns:70px 1fr;gap:6px;margin-top:10px;font-size:.86rem'>"
                    f"<span class='pl-label'>Before</span><span>{html.escape(f['old_rule'])}</span>"
                    f"<span class='pl-label on'>After</span><span>{html.escape(f['new_rule'])}</span></div></div>")
    st.caption("No record says what changed at Rabobank: these are questions for the team, not findings.")
st.caption(CITATION)
