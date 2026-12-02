# ProcessLens

**Learn how a company actually runs its processes from the evidence it already has, show the procedure with
citations and confidence, and automate only the tickets the system is sure about.**

Support and IT teams write their procedures down once, then practice moves on. The knowledge base says refunds
are allowed for 14 days; agents have been giving them for 45. ProcessLens reads resolved tickets (fields, chat,
action logs) next to the knowledge base, learns the procedure agents really follow, flags every place the two
disagree, notices when practice changes, and decides per ticket whether to automate or send it to a person.

## Try it

**Live:** https://processlens.streamlit.app · locally: `streamlit run app/streamlit_app.py` (downloads the public data on
first start, about 30 seconds).

An operations product on **46,606 real incidents from Rabobank's IT service desk**, learned from the 37,284 opened before
18 Feb 2014 and run on the 9,322 that came after:

**Sign in and play a role.** Create an account (or continue as a guest) and pick one of three missions on real tickets:

| Role | Mission |
|---|---|
| **Dispatcher** | Route 10 real incoming tickets yourself, then see which team really resolved each and whether ProcessLens had it |
| **Process owner** | Approve, limit or reject 5 learned rules, then see how the approved ones held on later tickets |
| **Ops lead** | Pick the accuracy to automate at and see what it costs and saves |

**Team results** counts only what signed-in people actually did: how often people picked the resolving team, how often
ProcessLens did on the same tickets, which rules people approved, the accuracy targets they chose. Accounts, decisions
and ratings are stored in Postgres (any `postgresql://` URL, e.g. Neon; SQLite locally if none is set). Passwords are
hashed (PBKDF2, 200k rounds) and sessions are signed tokens.

```
# .streamlit/secrets.toml (or Streamlit Cloud > Settings > Secrets)
DATABASE_URL = "postgresql://user:pass@host/db?sslmode=require"
PROCESSLENS_SECRET = "a long random string"
```

The full product behind the missions:

| Module | What you can do |
|---|---|
| **Overview** | Weekly volume and handoffs, where handoffs happen, the latest decisions, what still needs a person |
| **Inbox** | Search, filter and sort 3,152 real tickets. Open one to watch its playbook run, see the rule and the past tickets behind it, route it, then see its **real activity log** |
| **Live replay** | Replay a real day: tickets arrive at the minute they were opened and are routed live, with running accuracy |
| **Playbooks** | One per team: every rule as WHEN / THEN with how it held before and after training. Approve, limit or reject |
| **Process map** | First team to resolving team for every incident; click a flow to see its tickets |
| **Automation** | Choose the accuracy; coverage, errors, per-team results and the monthly value recalculate instantly |
| **Changes** | Practice that moved, and what relearning recovers |
| **Integrations** | Approved rules as ServiceNow assignment rules, Zendesk triggers or plain JSON, each with its evidence |
| **Benchmark** | Every number against the baselines, real and simulated |

The screen runs on numbers computed by `processlens/product.py`; tests check that the screen's automation figures equal
the study's to the ticket, and that every exported rule holds on the tickets it covers.

```
python scripts/run_benchmark.py      # simulated company: about 5 seconds, no API keys
python scripts/run_real.py           # real service desk data (download first, see docs/REAL_DATA.md)
streamlit run app/streamlit_app.py   # the review desk
pytest -q                            # 26 tests (product vs real data, accounts and stats on SQLite and Postgres)
```

Tested two ways: on a **simulated company** where the true procedures are known, so every answer can be scored
exactly, and on **46,606 real incidents from Rabobank's IT service desk** (BPI Challenge 2014), where the only
labels are what people did.

## Real testers

Counted only from people who signed in and routed tickets themselves. Results are updated as more people test.

| Tester | Role | Tickets routed | Picked the resolving team | ProcessLens first pick, same tickets | Right team in its top 3 | Said it helped |
|---|---|---|---|---|---|---|
| Akila Lourdes (first-time user, Dec 1 2026) | Dispatcher | 11 | 9% (1 of 11) | 45% | 55% | 15 of 15 ratings |

She rated the app 10/10, reported no bugs and nothing confusing, and recorded the session
(`ProcessLens_test_Akila.mp4`, kept outside the repo). One tester is an anecdote, not a result: the gap between a new
dispatcher and the learned rules is the number to watch as more people route tickets. Process owner and Ops lead missions
have not been tested by anyone yet.

## Real data: Rabobank IT service desk (9,322 later tickets)

| Which team should resolve this ticket? | Right team | In top 3 | Routed automatically at 90% accuracy |
|---|---|---|---|
| Most common team | 27.0% | 39.8% | 0% |
| Knowledge article lookup | 38.5% | | 14.4% |
| **Readable rules (ours)** | **43.9%** | **71.7%** | 8.7% |
| Gradient boosting (black box) | 44.8% | 80.9% | 25.5% |

- 40% of incidents are reassigned; for 35% the first team is not the one that resolves it.
- The readable rules are within one point of the black box on accuracy, but the black box knows better when it is
  right. The realistic product is **suggesting three teams** (right team among them 72 to 81% of the time), not
  full automation.
- Relearning before the last test month recovers four points that a model trained once had lost.
- Full study: [docs/REAL_DATA.md](docs/REAL_DATA.md). Written for a COO: [docs/CASE_STUDY.md](docs/CASE_STUDY.md).

**How much history to learn from.** The desk reorganised shortly before the test period (TEAM0039 resolves 15% of
later tickets but is not among the largest teams before). Learning only from recent tickets, with the window picked
on a validation split that ends before the test period (all / 12 / 6 / 4 weeks: 40.0 / 47.6 / **67.5** / 66.8%),
and counting only tickets already resolved when the test period starts:

| Resolving team, 9,322 later tickets | Right team | Routed automatically at 90% | at 80% |
|---|---|---|---|
| Readable rules, all history | 41.6% | 11.8% | 26.5% |
| Gradient boosting, all history | 44.1% | 24.9% | 35.2% |
| **Readable rules, last 6 weeks** | **62.9%** | 13.7% | **48.5%** |
| Gradient boosting, last 6 weeks | 66.2% | 28.9% | 59.1% |
| Evidence table as rules (no LLM) | 59.7% | 21.4% | 52.4% |
| Claude alone, its own confidence (3 runs) | 61.7% (61.6 to 61.8) | 21.7% | 51.0% (49.7 to 51.7) |
| Claude, checked by ProcessLens | 60.7% | 21.2% | 42.6% |
| Learner (6 weeks) + Claude, combined | 62.5% | 18.7% | 50.2% |

The window is worth 21 points of accuracy, more than any model choice. The black box still knows better when it is
right. The first table counts every training ticket, including about 1,100 that were only closed after the test
period began; dropping them is the honest version and costs the all-history rules 2.3 points. The app still learns
from all history; moving it to the validated window is the next update.

**Claude on the real tickets** (claude-sonnet-5-5, `scripts/run_llm_real.py`, 33k tokens for three runs). Shown a
table of the same six weeks of tickets grouped by item, service and knowledge article, it wrote 67 to 79 routing
rules, none refused by the sandbox, covering 97% of later tickets. It matches the drift-aware readable rules (61.7%
vs 62.9%), adds little over the table it was shown, and stays below gradient boosting on the same window. Unlike in
the simulation, checking its rules against the training tickets did not help: picking the rule with the highest
measured confidence, and trusting only the last two weeks for drifting rules (9 to 14 per run), lowered automation
at 80% from 51.0% to 42.6%, and combining it with the learner added nothing. On this desk, *which history you learn
from* matters far more than *which model* reads it.

## Simulated company (1,200 new tickets, six processes)

| Method | Exactly right | Action F1 |
|---|---|---|
| Knowledge base only | 66.6% | 0.927 |
| Most common path, no conditions | 32.8% | 0.832 |
| Learned, last 120 days only | 92.7% | 0.989 |
| Learned, all history | **97.8%** | 0.997 |
| Learned, drift-aware (ours, default) | 97.7% | 0.997 |
| LLM (claude-sonnet-5-5), knowledge base only | 51.0% | 0.881 |
| LLM (claude-sonnet-5-5), knowledge base + 80 tickets per process | **99.4%** (98.9 to 99.7, 3 seeds) | 0.999 |

- **Automate or escalate:** 94.9% of tickets handled without a person at **99.4% accuracy** (7 wrong of 1,139 automated).
- **Knowledge base audit:** 15 steps where practice differs from or is missing from the written procedure, each with the tickets that show it.
- **Drift:** the refund window change on day 150 is detected and dated to day 150 (full refund) and day 160 (deny).
- **Calibration:** expected calibration error 0.142 raw, 0.039 after isotonic calibration.
- **People in the loop:** 51 escalated tickets handled by people and fed back raise automation from 95.1% to 97.8%.

![methods](reports/figures/methods.png)

What each step looks like to a reviewer (from `reports/instructions.md`):

> **flag security team** when *resets 30d > 2 and not sso*. Confidence 0.93. **(not in the knowledge base)**
> Not in the knowledge base; agents did it on 117 of 533 tickets. Evidence: T01635, T01024, T01505, T00656

## How it works

1. **Evidence** (`evidence.py`): 3,000 historical tickets over 300 days with the fields the agent saw, the chat,
   and the action log. Agents make mistakes (3% skipped steps, 2% extra steps). The knowledge base is outdated
   (wrong thresholds) and incomplete (missing steps). Policy changes on day 150.
2. **Learn** (`learn.py`, `rules.py`): one shallow decision tree per action. Leaves become plain-English
   conditions, simplified (merged, absorbed, subsumed) so a support lead can read them. Confidence is the Wilson
   lower bound of how often agents agreed in that leaf; a ticket's confidence is its weakest step.
3. **Compare** with the knowledge base: matches, contradicts (with how many tickets disagree), or undocumented.
4. **Drift** (`drift.py`): rules learned on older tickets predict newer ones; where error jumps, the step is
   flagged and the change day estimated. The learner then marks tickets before/after the change so rules can
   differ by period only where practice did.
5. **Decide** (`evaluate.py`): automate when confidence clears a threshold set for 99% accuracy; else escalate.
6. **Review** (`app/`): a person approves each step, edits a condition (checked by a sandboxed rule language,
   with how many past tickets it agrees with), or keeps it with a person.
7. **Export** (`adapters.py`): Zendesk macro, Jira issue, ServiceNow knowledge article (request bodies only).

Tree depth is chosen on the last 20% of history (agent labels), never on the test set.

## Limits, stated plainly

- The simulated company overstates what is possible: 95% automated at 99% accuracy there, 5 to 16% at 95% on
  real tickets. Both numbers are reported; the real one is the one to plan with.
- Drift-aware learning does not beat all-history learning on accuracy here (97.7% vs 97.8%). Its value is that
  it says *what changed and when*; accuracy alone would not justify it.
- One change-day estimate is wrong: prorated refunds are dated to day 265 (true 150), because few tickets fall
  in the affected range.
- Escalation is cautious: only 34% of escalated tickets would actually have been handled wrong.
- **On the real desk it does not**: Claude reaches 61.7% against 62.9% for the drift-aware rules and 66.2% for
  gradient boosting, and ProcessLens's check of its rules lowered coverage instead of raising it (see above).
- **In the simulation, a frontier LLM given the same evidence beats the learner** (99.4% vs 97.7%), with every rule it wrote passing the
  sandboxed checker and 496 of 508 citations verified (12 cited tickets did not show the rule). It costs about 48k tokens
  per run against 4 seconds of CPU, gives no per-ticket confidence for automate/escalate and does not date drift. Given
  the knowledge base alone it scores 51.0%, *below* following the knowledge base literally (66.6%): without evidence it
  adds its own assumptions. The evidence, not the model, is what makes the procedure right. Next step: let the LLM
  propose rules and keep the learner's confidence and drift checks around them.

Paper: [ProcessLens (PDF, 5 pages)](paper/processlens.pdf)

Docs: [technical report](docs/REPORT.md) · [real data study](docs/REAL_DATA.md) · [case study for a COO](docs/CASE_STUDY.md) · [deployment playbook, scoping and ROI](docs/STRATEGY.md)
