import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app import theme as T  # noqa: E402
from app.common import CITATION, constellation_points, desk, real_results, target  # noqa: E402

T.setup()
d = desk()
th = d.threshold_for(target())
op = d.operating(th)

T.label("ProcessLens · Rabobank IT service desk", on=True)
st.markdown("# Real tickets in.<br>Readable routing rules out.", unsafe_allow_html=True)
st.html("<div class='pl-lede'>Learned from 37,284 resolved incidents. Tested on the 9,322 that came after.</div>")

T.constellation(constellation_points(th))
n_teams = len({i.resolving_team for i in d.train})
T.stats([(f"{len(d.train) + len(d.test):,}", "real incidents"), (f"{n_teams}", "teams that resolve tickets"),
         (f"{op['top3']:.0%}", "right team in the top three"),
         (f"{op['coverage']:.1%}", f"routed with no person at {target():.0%} accuracy")])

st.write("")
cards = [("01", "Route", "Work the live queue. See the rule, choose a team, watch where the ticket really went.",
          "views/dispatcher.py", "Start routing"),
         ("02", "Discover", "Read every rule as a playbook. Approve what has earned it.", "views/owner.py", "Review rules"),
         ("03", "Learn", "Set the risk. Watch coverage, errors and value move.", "views/ops.py", "Set the risk")]
for col, (n, title, text, page, cta) in zip(st.columns(3), cards):
    with col:
        st.html(f"<div class='pl-card' style='min-height:170px'><div class='pl-label on'>{n}</div>"
                f"<div class='pl-serif' style='font-size:1.6rem;margin:2px 0 6px'>{title}</div>"
                f"<div style='color:#6E705F;font-size:.95rem;line-height:1.5'>{text}</div></div>")
        if st.button(cta, key=f"go{n}", type="primary" if n == "01" else "secondary", width="stretch"):
            st.switch_page(page)

r = real_results()
with st.expander("The honest part"):
    if r:
        dd = r["data"]
        T.bars([("Reassigned", dd["step_rates"]["reassign"], f"{dd['step_rates']['reassign']:.0%}"),
                ("First team resolves", dd["first_team_is_resolving_team"], f"{dd['first_team_is_resolving_team']:.0%}")])
    st.markdown("- Readable rules are as accurate as a black-box model, but less sure of when they are right.\n"
                "- At high accuracy only a few tickets can be routed with no person; three suggestions is the realistic start.\n"
                "- On a simulated company the same method automates 95%. Real tickets carry less of what decides them.")
st.caption(CITATION)
