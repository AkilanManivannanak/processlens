# Real data: Rabobank's IT service desk

The simulated benchmark shows the method works when the right answer is known. This study asks what happens on
real tickets, where nobody wrote down the true procedure and people's choices are the only labels.

**Data.** BPI Challenge 2014, Rabobank Group ICT (van Dongen, 2014;
[doi:10.4121/uuid:c3e5d162-0cfd-4bb0-bd82-af5268819c35](https://doi.org/10.4121/uuid:c3e5d162-0cfd-4bb0-bd82-af5268819c35)).
Records from an ITIL service management tool (HP Service Manager): 46,606 incidents with both an incident record
and an activity log, 198 support teams. The data is not redistributed here (4TU General Terms of Use); download
the two files into `data/bpi2014/` and run `python scripts/run_real.py` (about 2.5 minutes).

**Setup.** Inputs are only what is on the ticket when it is opened: affected configuration item (name, type,
subtype), service component, impact, urgency, priority, category and knowledge article. Split by time: train on
the 37,284 incidents opened up to 18 Feb 2014, test on the 9,322 opened from 18 Feb to 31 Mar 2014. Model
choices (tree depth) are made on the last 20% of the training period.

Three questions, each a real decision the service desk made:

1. **First team:** which team was the ticket assigned to first?
2. **Resolving team:** which team closed it? Sending tickets there directly is what avoids reassignments.
3. **Handling steps:** was it reassigned, sent to a vendor, did it need customer contact, was it reopened, was its
   priority changed?

Teams outside the 30 most common are grouped as "other" (a person routes those); 27% of test tickets resolve in
such a team.

## What the data says before any model

- 40.0% of incidents are reassigned at least once.
- The first team is also the resolving team for only 65.2% of incidents.
- Of reassigned incidents, 55.1% end in a different team than the one they started with.

## Results

**Resolving team (the routing that matters)**

| Method | Right team | Right team in top 3 | Routed automatically at 95% accuracy | at 90% | at 80% |
|---|---|---|---|---|---|
| Most common team | 27.0% | 39.8% | 0% | 0% | 0% |
| Service component lookup | 33.3% | | 1.0% | 4.4% | 11.8% |
| Knowledge article lookup | 38.5% | | 10.5% | 14.4% | 16.1% |
| **Readable rules (ours)** | **43.9%** | **71.7%** | 5.3% | 8.7% | 24.8% |
| Gradient boosting (black box) | 44.8% | 80.9% | 16.0% | 25.5% | 34.6% |

"Routed automatically" uses one confidence threshold, the lowest at which the tickets above it are still right
at the stated rate; tickets with equal confidence stay together, as they would in production.

**First team:** readable rules 40.1% (top 3: 80.2%), black box 41.4% (81.8%), knowledge article lookup 35.7%,
most common team 23.4%.

![coverage](../reports/figures/real_coverage.png)

**Handling steps** (the exact set of five yes/no steps):

| Method | Exactly right |
|---|---|
| Most common steps, no conditions | 44.6% |
| Knowledge article lookup | 52.4% |
| Learned steps (ours) | 53.9% |

By step: vendor involvement is predicted with 81% precision (46% recall), reassignment with 76% precision (34%
recall). Customer contact, reopening and priority changes are close to unpredictable from what is known at
opening (recall 2%, 0% and 6%).

**Relearning.** A model learned once loses accuracy in the last test month; relearning before the month on all
tickets seen so far recovers it: first team 38.7% → 43.2%, resolving team 43.2% → 46.8% (March 2014, 6,332
tickets).

![monthly](../reports/figures/real_monthly.png)

**Drift.** The drift check flags two changes in practice: customer contact on incidents (estimated around
27 Oct 2012) and reassignment of requests for information (around 4 Sep 2013). With no record of what actually
changed at Rabobank, these are leads for a process owner to confirm, not findings.

## What this means

1. **The simulated benchmark overstates what is possible.** There, 95% of tickets could be automated at 99%
   accuracy. Here, at 95% accuracy, 5% (readable rules) to 16% (black box) of tickets can be routed without a
   person. Real tickets carry less of the information that decides their handling, and the labels are people's
   choices, mistakes included.
2. **Readability costs little accuracy but a lot of confidence ranking.** The readable rules come within one
   point of the black box on the right team (43.9% vs 44.8%), but the black box knows better when it is right:
   at 90% accuracy it routes 25.5% of tickets automatically against 8.7%. A leaf's agreement rate is a coarser
   confidence signal than a boosted model's probability. Closing that gap (calibrated confidence for the rules,
   or the black box deciding when and the rules explaining what) is the clearest next step.
3. **The realistic product is assistance, not automation.** Suggesting three teams contains the right one for
   72% (rules) to 81% (black box) of tickets, against 40% for the three most common teams. A dispatcher choosing
   from three suggestions is a change a service desk can adopt on day one.
4. **Relearning has to be routine.** Four points of accuracy were lost within six weeks of training.
5. **Which history to learn from matters most.** The desk reorganised shortly before the test period. Learning
   from the last six weeks (window picked on a two-week validation split before the test) lifts the readable
   rules from 41.6% to 62.9% and automation at 80% accuracy from 26.5% to 48.5%; gradient boosting on the same
   window reaches 66.2% and 59.1%. Only tickets already resolved when the test period starts are used.
6. **Claude reads the evidence about as well as the rules do, no better.** Given the six weeks as a grouped
   table, claude-sonnet-5-5 (3 runs) scores 61.7% and routes 51.0% alone at 80% accuracy; the table turned
   directly into rules scores 59.7% and 52.4%. Checking its rules against training tickets lowered coverage at
   80% to 42.6%, and combining with the learner added nothing. Full output: `reports/llm_real_results.json`.
7. **The knowledge articles carry real routing knowledge** (38.5% from the article alone), and learning from the
   other fields adds five points on top.

## Limits

- The test period is six weeks; month-level effects rest on two months.
- "Resolving team" is the team on the last Closed activity, which may be an administrative close.
- Readable rules over 200 configuration items still produce long conditions; the rule writer shortens them
  ("is not one of A, B (+6 more)"), and the full sets are in `reports/real_results.json`.
- Claude was run on this data with a grouped evidence table, not raw tickets; a different presentation of the
  evidence could change its result. Three runs, one model.

Rules learned from this data: [`reports/real_routing_rules.md`](../reports/real_routing_rules.md).
