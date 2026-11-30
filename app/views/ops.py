import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.common import CITATION, desk, real_results, target  # noqa: E402

d = desk()
ss = st.session_state

st.title("Ops lead: set the risk, see the value")
st.caption("Every number below is measured on the 9,322 later tickets the system never saw.")

ss.setdefault("target_pct", int(round(target() * 100)))
pct = st.slider("Automatic routing must be right at least this often", 80, 99, step=1, format="%d%%", key="target_pct")
ss.target = pct / 100
th = d.threshold_for(ss.target)
op = d.operating(th)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Routed with no person", f"{op['coverage']:.1%}")
c1.caption(f"{op['automated']:,} of {op['tickets']:,} tickets")
c2.metric("Of those, right", f"{op['auto_accuracy']:.1%}" if op["auto_accuracy"] is not None else "none")
c2.caption(f"{op['auto_wrong']} sent to the wrong team")
c3.metric("Sent to a dispatcher with 3 suggestions", f"{op['suggested']:,}")
c4.metric("Right team among the 3 suggestions",
          f"{op['suggest_top3']:.1%}" if op["suggest_top3"] is not None else "none")

curve = pd.DataFrame(d.curve(), columns=["coverage", "accuracy"])
point = pd.DataFrame([{"coverage": op["coverage"], "accuracy": op["auto_accuracy"] or 1.0}])
chart = alt.Chart(curve).mark_line().encode(
    x=alt.X("coverage", title="Tickets routed with no person", axis=alt.Axis(format="%")),
    y=alt.Y("accuracy", title="Accuracy of those tickets", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0.4, 1])))
chart += alt.Chart(point).mark_point(size=150, filled=True, color="black").encode(x="coverage", y="accuracy")
st.altair_chart(chart, width="stretch")
st.caption("Raise the bar and fewer tickets are routed alone; the rest still get three suggestions.")

st.subheader("What it is worth, with your numbers")
st.caption("The ticket volume and reassignment rates come from the data. Every money input is an assumption: change it.")
r = real_results() or {}
reassign = r.get("data", {}).get("step_rates", {}).get("reassign", 0.40)
wrong_start = r.get("data", {}).get("reassigned_tickets_first_ne_resolving", 0.55)
a1, a2, a3 = st.columns(3)
volume = a1.number_input("Incidents a month", 100, 200000, 6900, 100,
                         help="About 6,900 a month in the test period.")
minutes = a2.number_input("Minutes lost per avoidable handoff", 1, 120, 15)
rate = a3.number_input("Loaded cost per hour ($)", 10, 300, 45)
b1, b2, b3 = st.columns(3)
avoid = b1.slider("Share of avoidable handoffs that suggestions prevent", 0, 100, 25, 5, format="%d%%") / 100
dispatch_min = b2.number_input("Dispatcher minutes per ticket", 0.0, 30.0, 2.0, 0.5)
fix_min = b3.number_input("Minutes to fix a wrongly routed ticket", 0, 240, 30)

avoidable = volume * reassign * wrong_start
saved_handoffs = avoidable * avoid
auto_n = volume * op["coverage"]
wrong_n = auto_n * (1 - (op["auto_accuracy"] or 0))
hours = (saved_handoffs * minutes + auto_n * dispatch_min - wrong_n * fix_min) / 60
st.markdown(
    f"- Handoffs that started in the wrong team: **{avoidable:,.0f} a month** "
    f"({reassign:.0%} reassigned × {wrong_start:.0%} ended in a different team, from the data).\n"
    f"- Suggestions prevent **{saved_handoffs:,.0f}** of them; automatic routing handles **{auto_n:,.0f}** tickets "
    f"and gets about **{wrong_n:,.0f}** wrong.\n"
    f"- Net time saved: **{hours:,.0f} hours a month**, about **${hours * rate:,.0f}**.")

if r:
    st.subheader("Relearning")
    mo = pd.DataFrame(r["resolving"]["monthly"])
    long = mo.melt(id_vars=["month"], value_vars=["frozen", "relearned"], var_name="model", value_name="accuracy")
    long["model"] = long["model"].map({"frozen": "learned once", "relearned": "relearned before the month"})
    st.altair_chart(alt.Chart(long).mark_bar().encode(
        x=alt.X("model:N", title=None), y=alt.Y("accuracy:Q", axis=alt.Axis(format="%")), color="model:N",
        column=alt.Column("month:N", title=None)), width="content")
    st.caption("A model trained once lost accuracy within six weeks; relearning before each month kept it. Plan to "
               "relearn monthly.")

    st.subheader("How the readable rules compare")
    t = pd.DataFrame(r["resolving"]["methods"])[["method", "accuracy", "top3_accuracy", "coverage_at_95",
                                                  "coverage_at_90"]]
    t.columns = ["Method", "Right team", "In top 3", "Alone at 95%", "Alone at 90%"]
    for c in t.columns[1:]:
        t[c] = t[c].map(lambda v: "" if pd.isna(v) else f"{v:.1%}")
    st.dataframe(t, width="stretch", hide_index=True)
    st.caption("A black-box model is about as accurate but better at knowing when it is right. The rules are what a "
               "process owner can read, check and approve.")
st.caption(CITATION)
