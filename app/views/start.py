import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.common import CITATION, desk, real_results, target  # noqa: E402

st.title("ProcessLens")
st.markdown(
    "**Learn how work really gets done from the tickets a team already closed, show the evidence, and automate "
    "only what has earned it.**\n\n"
    "This demo runs on **46,606 real incidents from Rabobank's IT service desk**. The system learned from the "
    "37,284 opened before 18 Feb 2014 and has never seen the 9,322 opened after. You work through those later "
    "tickets as they arrived, and after each decision you see what the service desk actually did.")

d = desk()
op = d.operating(d.threshold_for(target()))
c1, c2, c3, c4 = st.columns(4)
c1.metric("Later tickets", f"{op['tickets']:,}")
c2.metric("Right team, first suggestion", f"{op['top1']:.1%}")
c3.metric("Right team in top three", f"{op['top3']:.1%}")
c4.metric(f"Routed with no person at {target():.0%} accuracy", f"{op['coverage']:.1%}")

st.subheader("Pick a role")
a, b, c = st.columns(3)
with a:
    st.markdown("**Dispatcher**  \nRoute incoming tickets. See three suggested teams, the rule behind them and past "
                "tickets as evidence, choose, then see what really happened.")
    if st.button("Start routing", type="primary", width="stretch"):
        st.switch_page("views/dispatcher.py")
with b:
    st.markdown("**Process owner**  \nRead the rules learned for a team, check them against tickets they never saw, "
                "and decide which may route on their own.")
    if st.button("Review rules", width="stretch"):
        st.switch_page("views/owner.py")
with c:
    st.markdown("**Ops lead**  \nSet how accurate automatic routing must be, see how much it then covers, and what "
                "that is worth with your own numbers.")
    if st.button("Set the risk", width="stretch"):
        st.switch_page("views/ops.py")

r = real_results()
with st.expander("What the data says, and the honest limits"):
    if r:
        dd = r["data"]
        st.markdown(
            f"- {dd['step_rates']['reassign']:.0%} of incidents are reassigned at least once; the first team resolves "
            f"only {dd['first_team_is_resolving_team']:.0%} of them.\n"
            "- Readable rules come within one point of a black-box model on accuracy, but the black box is better at "
            "knowing when it is right, so it can route more tickets alone.\n"
            "- At high accuracy, only a small share of tickets can be routed with no person. Suggesting three teams "
            "is the realistic first step.\n"
            "- On a simulated company with fixed procedures the same method automates 95% of tickets at 99% accuracy. "
            "Real tickets carry less of the information that decides them.")
    st.caption(CITATION)
