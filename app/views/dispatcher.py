import random
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app import theme as T  # noqa: E402
from app.common import CITATION, desk, leaf_step_rates, past_outcome, target, ticket_fields  # noqa: E402

T.setup()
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
    ss.queue, ss.queue_th, ss.done, ss.cursor = new_batch(ss.batch_seed), th, {}, 0

T.label(f"Route · automatic at {target():.0%} accuracy", on=True)
st.markdown("# Route the queue")

log = ss.log
if log:
    T.stats([(str(len(log)), "tickets routed"),
             (f"{sum(x['you_right'] for x in log) / len(log):.0%}", "your pick resolved it"),
             (f"{sum(x['sys_right'] for x in log) / len(log):.0%}", "system's first pick right"),
             (f"{sum(x['in_top3'] for x in log) / len(log):.0%}", "right team in its top three")])

names = [f"{'✓ ' if k in ss.done else ''}{d.test[k].id}{' ·  auto' if d._conf[k] >= th else ''}" for k in ss.queue]
c_q, c_new = st.columns([6, 1])
qkey = f"queue{ss.batch_seed}"
ss.setdefault(qkey, ss.cursor)
pick = c_q.pills("Queue", range(len(ss.queue)), format_func=lambda j: names[j], key=qkey, label_visibility="collapsed")
if c_new.button("New batch", width="stretch"):
    ss.batch_seed += 1
    ss.queue, ss.done, ss.cursor = new_batch(ss.batch_seed), {}, 0
    st.rerun()
if pick is None:
    pick = ss.cursor
ss.cursor = pick

k = ss.queue[pick]
inc = d.test[k]
s = d.suggest(inc)
auto = s.confidence >= th
f = ticket_fields(inc)
title = f"{f['Item subtype']} · {f['Configuration item']}"
chips = [f["Category"], f["Service"], f"KB {f['Knowledge article']}", f"P{f['Priority']}", f["Opened"]]
steps = [("Read past tickets like this one", f"{s.similar:,}"),
         ("Matched a learned rule", f"{s.teams[0][1]} of {s.similar} → {s.teams[0][0]}"),
         ("Checked confidence", f"{s.confidence:.2f} vs {th:.2f}")]
verdict = (f"Routing to <b>{s.teams[0][0]}</b> automatically" if auto
           else "Not sure enough to route alone. <b>Pick from three teams.</b>")
T.ticket_card(inc.id, title, steps, verdict, "auto" if auto else "ask", chips)

with st.expander("Why these teams"):
    st.markdown(f"**When** *{s.rule}*")
    rates = leaf_step_rates(d, s.leaf)
    T.bars([(t, n / s.similar, f"{n / s.similar:.0%}") for t, n in s.teams])
    st.caption("In those past tickets: " + ", ".join(f"{v:.0%} {k_.replace('_', ' ')}" for k_, v in rates.items() if v >= 0.05))
    ev = st.selectbox("A past ticket under this rule", s.evidence, key=f"ev{k}")
    st.json(past_outcome(d, ev) | {"fields": ticket_fields(d.by_id[ev])}, expanded=False)


def route(team: str | None, mode_note: str = "") -> None:
    gold = d.label(inc)
    ss.done[k] = team
    log.append({"ticket": inc.id, "you": team or "dispatch queue", "system": s.teams[0][0],
                "mode": "auto" if auto else "suggest", "resolved_by": inc.resolving_team, "first_team": inc.first_team,
                "you_right": team == gold, "sys_right": s.teams[0][0] == gold, "in_top3": gold in [t for t, _ in s.teams],
                "useful": "", "reassigned": "reassign" in inc.steps})


if k not in ss.done:
    T.label("Send to")
    cols = st.columns(len(s.teams) + 1)
    for j, (col, (team, n)) in enumerate(zip(cols, s.teams)):
        if col.button(f"{team} · {n / s.similar:.0%}", key=f"t{k}{team}", type="primary" if j == 0 else "secondary",
                      width="stretch"):
            route(team)
            st.rerun()
    with cols[-1].popover("Other", width="stretch"):
        other = st.selectbox("Team", [t for t in d.teams if t not in [x for x, _ in s.teams]], key=f"o{k}")
        if st.button("Send", key=f"os{k}"):
            route(other)
            st.rerun()
        if st.button("Not sure: leave for a person", key=f"ns{k}"):
            route(None)
            st.rerun()
else:
    x = next(x for x in reversed(log) if x["ticket"] == inc.id)
    nodes = [("Opened", inc.opened.strftime("%d %b"))]
    if inc.first_team != inc.resolving_team:
        nodes += [(inc.first_team, "first sent to"), (inc.resolving_team, "resolved")]
    else:
        nodes += [(inc.resolving_team, "first team, resolved")]
    T.label("What really happened", on=True)
    T.journey(nodes, x["you_right"])
    st.html(" ".join([
        T.pill(f"You: {x['you']}", "g" if x["you_right"] else "w"),
        T.pill(f"System: {x['system']}", "g" if x["sys_right"] else "w"),
        T.pill("Right team in top three" if x["in_top3"] else "Not in top three", "g" if x["in_top3"] else "w"),
        T.pill("Handoff avoidable" if inc.first_team != inc.resolving_team and x["you_right"] else "", "y")
        if inc.first_team != inc.resolving_team and x["you_right"] else ""]))
    c1, c2 = st.columns([1, 3])
    with c1:
        fb = st.feedback("thumbs", key=f"fb{k}")
        if fb is not None:
            x["useful"] = "yes" if fb == 1 else "no"
    nxt = [j for j, q in enumerate(ss.queue) if q not in ss.done]
    if nxt:
        c2.button("Next ticket", type="primary", on_click=lambda: ss.update({qkey: nxt[0], "cursor": nxt[0]}))

if log:
    with st.expander(f"Your session · {len(log)} ticket{'s' if len(log) != 1 else ''}"):
        df = pd.DataFrame(log)
        st.dataframe(df[["ticket", "mode", "system", "you", "resolved_by", "you_right", "sys_right", "useful"]],
                     width="stretch", hide_index=True)
        st.download_button("Download CSV", df.to_csv(index=False), "processlens_dispatcher_session.csv")
st.caption(CITATION)
