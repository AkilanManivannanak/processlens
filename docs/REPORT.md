# ProcessLens: learning operating procedures from evidence

Technical report. Every number is produced by `python scripts/run_benchmark.py` and stored in
`reports/results.json`.

## 1. Problem

A company's written procedures (knowledge base articles, runbooks) and what its people actually do drift apart.
Automating from the written version automates the wrong thing; automating from raw history copies agents'
mistakes. The question: from imperfect evidence (resolved tickets with action logs, plus an outdated knowledge
base), can a system recover the procedure people really follow, say how sure it is per step, show its evidence,
notice when practice changes, and know which new tickets it should not handle alone?

## 2. Benchmark

Real ticket data has no ground truth for "the correct procedure", so the benchmark simulates a software company
whose true procedures are known and hidden from the learner.

| | |
|---|---|
| Processes | refund, account lockout, internal access request, plan downgrade, data deletion, billing dispute |
| History | 3,000 tickets over 300 days; fields, customer chat, agent action log |
| Agent noise | 3% of steps skipped, 2% extra steps added |
| Knowledge base | written once: wrong thresholds (refund 14 days, manager approval above $500), missing steps |
| Policy change | day 150: full-refund window 30 → 45 days |
| Test | 1,200 tickets from days 300 to 360, labeled with the true procedure |

Metrics: **exact match** (the full set of actions is right), action-level F1, per-category accuracy, the
coverage/accuracy curve for automate-or-escalate, expected calibration error.

## 3. Method

**Learner.** For each action seen in at least 2% of tickets of a category, fit a decision tree (depth 4,
minimum 12 tickets per leaf) predicting whether the agent took it. Actions taken 97%+ of the time are "always"
steps. Each leaf path becomes a conjunction of readable conditions; conjunctions for the same outcome are
merged, absorbed and subsumed (`rules.py`), so "days ≤ 37 OR (days 38–45 and annual)" is what a reviewer sees,
not twelve leaves. Depth was selected on a validation split (last 20% of history, agent labels): depth 2 86.1%,
3 89.1%, 4 91.7%, 5 91.7%; the smaller tie wins.

**Confidence.** Per leaf, the Wilson 95% lower bound on agreement with the leaf's majority. Small leaves get
low confidence even when unanimous. A ticket's confidence is its weakest step.

**Evidence.** Each step cites tickets in which the agent took it under the stated condition.

**Knowledge base comparison.** The knowledge base procedure is run on the same history; each step is labeled
matches, contradicts (with the number of disagreeing tickets), or undocumented.

**Drift.** Rules learned on the older half of history predict the newer half; a step whose error rises by 5+
points (and 8+ tickets) is flagged, and the change day is estimated as the split that best separates low and
high error. When drift is found, tickets are marked as before/after the earliest flagged day, and the tree may
split on that mark. New tickets are read as "after".

**Calibration.** Isotonic regression fit on the last 20% of history maps raw confidence to probability of being
exactly right, for display. The automate threshold uses the raw ranking.

**LLM comparison.** A model gets the knowledge base, optionally 80 historical tickets, and must
return conditions in a small expression language. Conditions are parsed with an AST whitelist (comparisons,
and/or/not, field names, constants; no calls or attributes); rules that fail are dropped and counted. Citations
are verified against the tickets it was shown. It is scored on the same test set (`scripts/run_llm.py`). Result with claude-sonnet-5-5: 99.4% exact match with the evidence (3 seeds, 98.9 to 99.7; 496 of 508 citations verified; no rules refused; about 48k tokens per run), 51.0% with the knowledge base only, against 97.7% for the learner and 66.6% for the knowledge base as written.

## 4. Results

| Method | Exact match | Refund | Data deletion | Access |
|---|---|---|---|---|
| Knowledge base only | 66.6% | 30.9% | 68.7% | 74.5% |
| Most common path | 32.8% | 0.0% | 49.3% | 33.3% |
| Learned, last 120 days | 92.7% | 85.1% | 86.7% | 90.7% |
| Learned, all history | 97.8% | 98.5% | 93.4% | 96.1% |
| Learned, drift-aware | 97.7% | 97.5% | 93.4% | 96.1% |

**Learning beats the written procedure by 31 points.** The knowledge base is worst on refunds (30.9%), the
process whose thresholds changed most.

**The recent-window baseline loses** (92.7%): it throws away evidence for steps that never changed to protect
against the one that did.

**Drift-aware learning ties all-history learning** (−0.17 points). In this world the tree can already separate
the 30- and 45-day regimes for most tickets using the other fields, so the explicit period mark adds little
accuracy. What it does add is an explanation: the refund steps are flagged with old rule, new rule, and an
estimated change day of 150 (full refund) and 160 (deny refund) against a true 150. The prorated-refund estimate
is 265, which is wrong; that step changes only for annual plans between 31 and 45 days, a thin slice.

**Automate or escalate.** At the threshold chosen for 99% accuracy, 94.9% of tickets are automated at 99.4%
accuracy (7 errors in 1,139). Raising the threshold to 0.86 gives 61.7% automated with zero errors. Escalation
precision is 34%: two out of three escalated tickets would have been handled correctly. That is the cost of a
conservative operating point, and the main thing to tune with a real team.

![curve](../reports/figures/automation_curve.png)

**Calibration.** ECE drops from 0.142 to 0.039 after isotonic calibration.

**People in the loop.** Each round, 240 new tickets arrive; those below the threshold go to a person, whose
correct handling is added as evidence (weight 3), and the learner retrains. After 51 reviewed tickets over five
rounds, automation rises from 95.1% to 97.8% and exact match from 97.8% to 98.3%. Accuracy of the automated set
dips to 98.4% in round 3 before recovering to 99.0%; the threshold should be re-set after retraining, which this
experiment holds fixed.

![rounds](../reports/figures/review_rounds.png)

**Knowledge base audit.** 15 learned steps differ from or are missing in the knowledge base, for example:
access requests to finance need security approval (written: production database only), contractors' access is
capped at 7 days (undocumented), repeated lockouts are flagged to security (undocumented), and the refund
thresholds.

## 5. Real data

The same learner on 46,606 real incidents from Rabobank's IT service desk is in [REAL_DATA.md](REAL_DATA.md).
In short: the readable rules pick the resolving team 43.9% of the time (black box 44.8%, knowledge article lookup
38.5%), suggest the right team in their top three 71.7% of the time, but can route only 5% of tickets on their own
at 95% accuracy, against 95% in the simulation. The sections below were written before that study; it confirmed
the first and third points.

## 6. What would change with real data

- **Fields are not given.** Real tickets need extraction from chat and forms; extraction errors become a new
  noise source and should be measured separately from procedure learning.
- **Action logs are incomplete.** Many tools record status changes, not actions. Process mining over event logs
  (case id, activity, timestamp) is the closer real input; the learner's interface is the same.
- **Labels are agent behavior, not correctness.** If most agents do something wrong, this learns it. The
  knowledge base comparison is the guard: every disagreement goes to a person, it is never resolved silently.
- **Thresholds need owners.** The 99% target is a business decision per process (a wrong refund is cheaper than
  a wrong data deletion). The playbook sets it per process.

## 7. Reproduce

```
pip install -r requirements.txt
python scripts/run_benchmark.py          # results.json, instructions.md, figures
ANTHROPIC_API_KEY=... python scripts/run_llm.py --seeds 3   # optional LLM rows
pytest -q
```
