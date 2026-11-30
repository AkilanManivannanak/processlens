import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app import theme as T  # noqa: E402
from app.common import CITATION, desk, real_results, target  # noqa: E402

T.setup()
d = desk()
ss = st.session_state

T.label("Learn · measured on 9,322 tickets it never saw", on=True)
st.markdown("# Set the risk. See the value.")

ss.setdefault("target_pct", int(round(target() * 100)))
pct = st.slider("Automatic routing must be right at least", 80, 99, step=1, format="%d%%", key="target_pct")
ss.target = pct / 100
th = d.threshold_for(ss.target)
op = d.operating(th)

T.rings([
    T.ring(op["coverage"], f"{op['coverage']:.0%}", "routed with no person", T.YELLOW2),
    T.ring(op["auto_accuracy"] or 0, f"{(op['auto_accuracy'] or 0):.0%}", f"of those right · {op['auto_wrong']} wrong"),
    T.ring(op["suggest_top3"] or 0, f"{(op['suggest_top3'] or 0):.0%}", "right team in 3 suggestions", T.OLIVE2),
])

curve = pd.DataFrame(d.curve(), columns=["coverage", "accuracy"])
point = pd.DataFrame([{"coverage": op["coverage"], "accuracy": op["auto_accuracy"] or 1.0}])
MONO = "IBM Plex Mono, ui-monospace, Menlo, monospace"
axis = {"labelFont": MONO, "titleFont": MONO, "labelColor": "#8A8C7C", "titleColor": "#8A8C7C",
        "gridColor": "#EEEEE6", "domainColor": "#DCDCD0"}
area = alt.Chart(curve).mark_area(line={"color": T.OLIVE, "strokeWidth": 2}, color=alt.Gradient(
    gradient="linear", stops=[alt.GradientStop(color="#FFFFFB", offset=0), alt.GradientStop(color="#E9EADD", offset=1)],
    x1=1, x2=1, y1=1, y2=0)).encode(
    x=alt.X("coverage", title="ROUTED WITH NO PERSON", axis=alt.Axis(format="%", **axis)),
    y=alt.Y("accuracy", title="RIGHT", axis=alt.Axis(format="%", **axis), scale=alt.Scale(domain=[0.4, 1])))
dot = alt.Chart(point).mark_point(size=260, filled=True, color=T.YELLOW2, stroke=T.INK, strokeWidth=1.5).encode(
    x="coverage", y="accuracy")
st.altair_chart((area + dot).properties(height=280).configure_view(stroke=None), width="stretch")

r = real_results() or {}
reassign = r.get("data", {}).get("step_rates", {}).get("reassign", 0.40)
wrong_start = r.get("data", {}).get("reassigned_tickets_first_ne_resolving", 0.55)
ss.setdefault("roi", {"volume": 6900, "minutes": 15, "rate": 45, "avoid": 25, "dispatch": 2.0, "fix": 30})
R = ss.roi
avoidable = R["volume"] * reassign * wrong_start
saved = avoidable * R["avoid"] / 100
auto_n = R["volume"] * op["coverage"]
wrong_n = auto_n * (1 - (op["auto_accuracy"] or 0))
hours = (saved * R["minutes"] + auto_n * R["dispatch"] - wrong_n * R["fix"]) / 60

T.label("What it is worth", on=True)
c1, c2 = st.columns([3, 1], vertical_alignment="center")
with c1:
    T.stats([(f"${hours * R['rate']:,.0f}", "a month, net"), (f"{hours:,.0f} h", "of desk time a month"),
             (f"{saved:,.0f}", "handoffs avoided"), (f"{auto_n:,.0f}", "tickets routed alone")])
with c2.popover("Your numbers", width="stretch"):
    R["volume"] = st.number_input("Incidents a month", 100, 200000, R["volume"], 100)
    R["minutes"] = st.number_input("Minutes lost per handoff", 1, 120, R["minutes"])
    R["rate"] = st.number_input("Cost per hour ($)", 10, 300, R["rate"])
    R["avoid"] = st.slider("Handoffs suggestions prevent", 0, 100, R["avoid"], 5, format="%d%%")
    R["dispatch"] = st.number_input("Dispatcher minutes per ticket", 0.0, 30.0, R["dispatch"], 0.5)
    R["fix"] = st.number_input("Minutes to fix a wrong route", 0, 240, R["fix"])
st.caption(f"From the data: {reassign:.0%} of tickets are reassigned and {wrong_start:.0%} of those end in a different "
           "team. Money inputs are assumptions; change them.")

if r:
    st.write("")
    a, b = st.columns(2)
    with a:
        T.label("Relearning keeps it sharp", on=True)
        mo = pd.DataFrame(r["resolving"]["monthly"])
        long = mo.melt(id_vars=["month"], value_vars=["frozen", "relearned"], var_name="model", value_name="accuracy")
        long["model"] = long["model"].map({"frozen": "learned once", "relearned": "relearned monthly"})
        st.altair_chart(alt.Chart(long).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6).encode(
            x=alt.X("month:N", title=None, axis=alt.Axis(labelAngle=0, **axis)), xOffset="model:N",
            y=alt.Y("accuracy:Q", title=None, axis=alt.Axis(format="%", **axis)),
            color=alt.Color("model:N", scale=alt.Scale(range=["#C9CBB6", T.OLIVE]),
                            legend=alt.Legend(orient="bottom", title=None, labelFont=MONO))
        ).properties(height=240).configure_view(stroke=None), width="stretch")
    with b:
        T.label("Readable rules vs a black box", on=True)
        m = {x["method"]: x for x in r["resolving"]["methods"]}
        ours = next(k for k in m if "ours" in k)
        T.bars([("Rules: right team", m[ours]["accuracy"], f"{m[ours]['accuracy']:.0%}"),
                ("Black box", m["Gradient boosting (black box)"]["accuracy"], f"{m['Gradient boosting (black box)']['accuracy']:.0%}"),
                ("Rules: top three", m[ours]["top3_accuracy"], f"{m[ours]['top3_accuracy']:.0%}"),
                ("Black box", m["Gradient boosting (black box)"]["top3_accuracy"],
                 f"{m['Gradient boosting (black box)']['top3_accuracy']:.0%}"),
                ("Knowledge article", m["Knowledge article lookup"]["accuracy"], f"{m['Knowledge article lookup']['accuracy']:.0%}")])
        st.caption("Same accuracy; the black box is better at knowing when it is right. "
                   "The rules are the ones a person can read and approve.")
st.caption(CITATION)
