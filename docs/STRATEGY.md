# Taking ProcessLens into a company: scoping, playbook, ROI

Written for the team that decides whether and where to deploy, not for the team that builds it.

## 1. Scoping memo (one page, before any code)

**Question to answer in week one:** which processes are worth learning, and is the evidence good enough?

Pick processes that score well on all four:

| Criterion | Good sign | Bad sign |
|---|---|---|
| Volume | 200+ tickets a month | a few a week (not enough evidence per branch) |
| Decisions are recorded | actions appear in the log or as status changes | outcome only in free text, or done in another tool |
| Rules, not judgment | thresholds, eligibility, routing | negotiation, empathy-heavy cases |
| Cost of an error is bounded | refund, access with expiry, routing | irreversible: data deletion, legal holds |

Irreversible processes can still be learned and audited (the knowledge base findings are valuable on their
own) but should start with automation off.

**Data request to the client:** 6 to 12 months of resolved tickets for the chosen processes, with fields,
action or status history, and the current knowledge base articles. Read-only export; no customer messages
need to leave their environment if the learner runs there.

**Week-one deliverable:** the knowledge base audit (`reports/instructions.md` style) for 2 to 3 processes.
It needs no integration, shows value before any automation, and its findings tell you whether the evidence is
good enough: if a lead reads the learned procedure and says "yes, that is what we do", proceed.

## 2. Deployment playbook

| Phase | Weeks | What happens | Exit criterion |
|---|---|---|---|
| 0. Audit | 1–2 | learn from history, review findings with the process owner | owner agrees with or corrects each flagged step |
| 1. Shadow | 3–6 | runs on live tickets, suggests steps, people decide; every disagreement logged | 4 weeks of shadow accuracy at or above target per process |
| 2. Assist | 7–10 | steps pre-filled for the agent (Zendesk macro / Jira checklist); agent confirms | agents accept 90%+ of suggestions unchanged |
| 3. Automate | 11+ | tickets above the threshold run without a person; the rest escalate | error rate below the owner's target, weekly drift report clean |

Rules that hold in every phase:

- **A person owns the threshold per process.** Default target 99% exact; data deletion 99.9% or off.
- **Every knowledge base disagreement goes to the owner.** The system never decides silently that practice
  is right and the article is wrong; sometimes practice is the mistake.
- **Escalated tickets become evidence.** What the person does is fed back; retrain weekly; re-set the threshold
  after each retrain (the benchmark shows accuracy can dip if it is held fixed).
- **Drift alert = back to assist mode** for the affected step until the owner approves the new rule.
- **Kill switch per process** in the review desk; one click returns a process to shadow.

What to measure weekly: share automated, error rate of automated tickets (sampled audit), share of escalated
tickets that actually needed a person (34% in the benchmark; aim to raise it), median handle time, drift flags.

## 3. ROI model

Formula, so a client can put in their own numbers:

```
monthly savings = in-scope tickets × automated share × (minutes saved per ticket / 60) × loaded cost per hour
monthly error cost = in-scope tickets × automated share × error rate × cost to fix one error
net = savings − error cost − running cost
```

Worked example. The automated share and error rate come from the benchmark; **everything else is an assumption
to replace with the client's numbers.**

| Input | Value | Source |
|---|---|---|
| Tickets a month, all types | 10,000 | assumption |
| Share in the chosen processes | 40% → 4,000 | assumption |
| Automated share | 94.9% → 3,796 | benchmark |
| Minutes saved per automated ticket | 7 of 8 (1 minute kept for spot checks) | assumption |
| Loaded cost of an agent hour | $35 | assumption |
| Error rate of automated tickets | 0.6% → 23 a month | benchmark |
| Cost to find and fix one error | $50 | assumption |

Savings ≈ 3,796 × 7/60 × $35 ≈ **$15,500 a month**; error cost ≈ 23 × $50 ≈ **$1,150**; net before running
cost ≈ **$14,300 a month**. At the stricter 0.86 threshold (61.7% automated, no errors in the benchmark) savings
fall to about $10,100 with no error cost: often the right starting point for a cautious client.

The audit has value with no automation at all: 15 out-of-date or missing steps in six processes is the kind
of finding that changes training and compliance, and it is the cheapest thing to deliver first.

## 4. Risks and how they are handled

| Risk | Mitigation |
|---|---|
| Learns a common mistake | knowledge base comparison routes every disagreement to the owner |
| Policy changes, system keeps old rule | drift detection per step; flagged steps drop to assist mode |
| Over-automation of rare cases | Wilson confidence penalizes small leaves; weakest-step rule escalates the ticket |
| Reviewer edits a rule badly | edited conditions are checked and shown against past tickets before approval |
| Client data handling | learner runs in the client's environment; exports are request bodies the client posts |
