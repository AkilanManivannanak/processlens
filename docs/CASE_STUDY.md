# Case study: routing at a bank's IT service desk

*A memo of the kind I would send a COO after a two-week assessment, written from Rabobank Group ICT's public
service desk data (BPI Challenge 2014). The figures are from that data; the cost assumptions are marked.*

---

**To:** COO, Group ICT  **Re:** where AI should and should not go in the service desk

**The problem in one number.** 40% of incidents are reassigned at least once, and for 35% the first team is not
the team that resolves them. Every reassignment is a handoff: a queue, a re-read of the ticket, a delay for the
customer.

**What we tested.** We learned routing from 37,284 past incidents and tested it on the next 9,322 (18 Feb to 31
Mar 2014), using only what is on the ticket when it is opened.

**What we found.**

| Option | What it does | Result on the test period |
|---|---|---|
| A. Route automatically | system assigns the ticket, no person | safe for only 5% to 16% of tickets at 95% accuracy |
| B. Suggest three teams | dispatcher picks from three | the right team is among them for 72% to 81% of tickets |
| C. Keep as is, use the knowledge article | the team linked to the article | right 38.5% of the time |

**Recommendation: B now, A only where it has earned it.**

1. **Weeks 1 to 4, suggestions only.** Show dispatchers the three most likely resolving teams with the reason
   ("tickets on this application with this priority went first to team 31 in 397 of 1,264 past cases"). Measure how often
   the dispatcher picks a suggestion and how many reassignments follow.
2. **Week 5 on, automate a narrow slice.** Turn on automatic routing only for the ticket types where suggestions
   were right 95%+ of the time in weeks 1 to 4. Expect this to be about one ticket in ten at first.
3. **Relearn monthly.** In our test, a model trained once lost four points of accuracy within six weeks; one
   retrained before each month did not.
4. **Do not automate customer contact or reopen handling.** Nothing known at opening predicts them (2% and 0%
   recall); leave them with people.

**What it is worth.** Our assumptions, to replace with yours: about 6,900 incidents a month (the test-period
rate), 15 minutes of combined effort per avoidable reassignment, $45 an hour loaded cost.

- If suggestions cut reassignments on reassigned tickets that started in the wrong team by a quarter:
  6,900 × 40% reassigned × 55% wrong start × 25% avoided ≈ **380 handoffs a month**, about **95 hours, roughly
  $4,300 a month**, plus faster resolution for those customers.
- The bigger value is time to resolution, which this data does not let us price honestly; we would measure it in
  weeks 1 to 4.

**Risks.** Suggestions copy past habits, including bad ones: every rule shown to a dispatcher carries its
evidence and confidence, and team leads review the top rules monthly. Practice changes: the system flags rules
whose error rises, and those return to suggestion-only.

**Decision needed.** Approve a four-week suggestion pilot on one service line, with reassignment rate and time to
resolution as the two measures.
