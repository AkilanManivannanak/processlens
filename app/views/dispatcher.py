import random
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.common import CITATION, desk, leaf_step_rates, past_outcome, target, ticket_fields  # noqa: E402

d = desk()
th = d.threshold_for(target())
ss = st.session_state
ss.setdefault("log", [])
ss.setdefault("batch_seed", 1)


def new_batch(seed: int, n: int = 8) -> list[int]:
    """A random sample of later tickets; at least one the system would route on its own, so both modes show."""
    rng = random.Random(seed)
    idx = rng.sample(range(len(d.test)), n)
    auto = [k for k in range(len(d.test)) if d._conf[k] >= th]
    if auto and not any(d._conf[k] >= th for k in idx):
        idx[0] = rng.choice(auto)
    return idx


if "queue" not in ss or ss.get("queue_th") != th:
    ss.queue, ss.queue_th, ss.done = new_batch(ss.batch_seed), th, {}

st.title("Dispatcher: route real tickets")
st.caption(f"Later tickets from Rabobank's service desk, never seen in training. Automatic routing is on for tickets "
           f"whose confidence is at least {th:.2f}, the level that kept automatic routing {target():.0%} accurate "
           f"(change it on the Ops lead page).")

log = ss.log
m1, m2, m3, m4 = st.columns(4)
m1.metric("Tickets you routed", len(log))
if log:
    m2.metric("Your choice was the resolving team", f"{sum(x['you_right'] for x in log) / len(log):.0%}")
    m3.metric("System's first suggestion right", f"{sum(x['sys_right'] for x in log) / len(log):.0%}")
    m4.metric("Right team in system's top three", f"{sum(x['in_top3'] for x in log) / len(log):.0%}")

left, right = st.columns([1, 2.2])
with left:
    st.subheader("Queue")
    labels = []
    for k in ss.queue:
        i = d.test[k]
        mark = "✓ " if k in ss.done else ""
        mode = "auto" if d._conf[k] >= th else "you decide"
        labels.append(f"{mark}{i.id} · {i.raw['ci_type']} · {mode}")
    pick = st.radio("Tickets", range(len(ss.queue)), format_func=lambda j: labels[j], label_visibility="collapsed")
    if st.button("New batch of tickets"):
        ss.batch_seed += 1
        ss.queue, ss.done = new_batch(ss.batch_seed), {}
        st.rerun()

k = ss.queue[pick]
inc = d.test[k]
s = d.suggest(inc)
auto = s.confidence >= th

with right:
    st.subheader(f"Ticket {inc.id}")
    f = list(ticket_fields(inc).items())
    for row in (f[:5], f[5:]):
        for col, (name, val) in zip(st.columns(5), row):
            col.caption(name)
            col.markdown(f"**{val}**")

    if auto:
        st.success(f"**Route automatically to {s.teams[0][0]}.** Confidence {s.confidence:.2f} is above {th:.2f}.")
    else:
        st.info(f"**Suggest, you decide.** Confidence {s.confidence:.2f} is below {th:.2f}; the system is not sure "
                f"enough to route on its own.")
    st.markdown(f"**Rule that applies:** *{s.rule}*  \nCovers **{s.similar:,}** past tickets. Who resolved them:")
    bars = pd.DataFrame({"team": [t for t, _ in s.teams], "tickets": [n for _, n in s.teams]})
    bars["label"] = [f"{n} of {s.similar}" for n in bars.tickets]
    base = alt.Chart(bars).encode(y=alt.Y("team:N", sort="-x", title=None), x=alt.X("tickets:Q", title="past tickets resolved"))
    st.altair_chart(base.mark_bar() + base.mark_text(align="left", dx=4).encode(text="label:N"), width="stretch")
    rates = leaf_step_rates(d, s.leaf)
    st.caption("In those past tickets: " + ", ".join(f"{v:.0%} {k.replace('_', ' ')}" for k, v in rates.items() if v >= 0.05))

    with st.expander("Evidence: past tickets under this rule resolved by " + s.teams[0][0]):
        ev = st.selectbox("Past ticket", s.evidence, key=f"ev{k}")
        st.json(past_outcome(d, ev) | {"fields": ticket_fields(d.by_id[ev])}, expanded=False)

    if k not in ss.done:
        options = [t for t, _ in s.teams] + ["Another team", "Not sure: leave in the dispatch queue"]
        choice = st.radio("Send this ticket to", options, key=f"c{k}",
                          index=0 if auto else None, horizontal=False)
        other = st.selectbox("Team", [t for t in d.teams if t not in options], key=f"o{k}") \
            if choice == "Another team" else None
        useful = st.radio("Were the suggestions useful?", ["Yes", "Partly", "No"], horizontal=True, key=f"u{k}",
                          index=None)
        if st.button("Route and see what happened", type="primary", disabled=choice is None):
            team = other if choice == "Another team" else (None if choice.startswith("Not sure") else choice)
            gold = d.label(inc)
            ss.done[k] = team
            log.append({"ticket": inc.id, "you": team or "dispatch queue", "system": s.teams[0][0],
                        "mode": "auto" if auto else "suggest", "resolved_by": inc.resolving_team,
                        "first_team": inc.first_team, "you_right": team == gold, "sys_right": s.teams[0][0] == gold,
                        "in_top3": gold in [t for t, _ in s.teams], "useful": useful or "",
                        "reassigned": "reassign" in inc.steps})
            st.rerun()
    else:
        x = next(x for x in reversed(log) if x["ticket"] == inc.id)
        gold = d.label(inc)
        (st.success if x["you_right"] else st.warning)(
            f"You sent it to **{x['you']}**. It was resolved by **{inc.resolving_team}**"
            + (" (outside the 30 largest teams)" if gold == "OTHER" else "") + ".")
        st.markdown(
            f"- What the service desk did: first sent to **{inc.first_team}**"
            + (f", then reassigned before **{inc.resolving_team}** resolved it." if inc.first_team != inc.resolving_team
               else ", which resolved it.")
            + f"\n- The system's first suggestion was **{'right' if x['sys_right'] else 'wrong'}**; the right team "
            f"was **{'in' if x['in_top3'] else 'not in'}** its top three."
            + ("\n- Sending it straight to the resolving team would have saved at least one handoff."
               if inc.first_team != inc.resolving_team and x["you_right"] else ""))

if log:
    st.subheader("Your session")
    df = pd.DataFrame(log)
    st.dataframe(df[["ticket", "mode", "system", "you", "resolved_by", "you_right", "sys_right", "useful"]],
                 width="stretch", hide_index=True)
    st.download_button("Download your session (CSV)", df.to_csv(index=False), "processlens_dispatcher_session.csv")
st.caption(CITATION)
