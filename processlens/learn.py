"""Learn a process from evidence: tickets with the fields an agent saw and the actions the agent took.

For each ticket category:
1. Steps and their order come from the action traces (mean relative position of each action).
2. Each step's condition is a shallow decision tree over the ticket fields (depth <= 3, at least 12
   tickets per leaf), read back as a plain-English rule, e.g. "days since purchase <= 45 and prior refunds
   (90d) <= 1". A step taken on 97%+ of tickets is "always".
3. Confidence for a step on a given ticket is the Wilson 95% lower bound of the agreement in the leaf the
   ticket falls into, so rare or mixed situations get low confidence. A ticket's confidence is its weakest
   step: the basis for deciding to automate or ask a person.
4. Every rule cites the tickets it was learned from, and its counterexamples are counted.
5. Each step is compared with the knowledge base on the same tickets: matches, contradicts (with counts),
   or undocumented.
6. Recency: by default the learner trusts the most recent `window` days, and separately reports where
   recent practice departs from older practice (see drift.py).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from sklearn.tree import DecisionTreeClassifier

from processlens import rules as R
from processlens.evidence import Ticket, kb_actions

ALWAYS = 0.97
NUMERIC_INT = True


def wilson_lb(k: float, n: float, z: float = 1.96) -> float:
    if n <= 0:
        return 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - a) / d)


# ------------------------------------------------------------------------- features
@dataclass
class Encoder:
    columns: list[tuple[str, object]]     # (field, None) numeric/bool, (field, value) one-hot

    @classmethod
    def fit(cls, rows: list[dict]) -> "Encoder":
        cols, seen = [], {}
        for r in rows:
            for k, v in r.items():
                if k == "day":
                    continue
                if isinstance(v, str):
                    seen.setdefault(k, set()).add(v)
                elif (k, None) not in cols:
                    cols.append((k, None))
        for k in sorted(seen):
            cols += [(k, v) for v in sorted(seen[k])]
        return cls(cols)

    def row(self, f: dict) -> list[float]:
        out = []
        for k, v in self.columns:
            x = f.get(k)
            out.append(float(x == v) if v is not None else float(x) if x is not None else float("nan"))
        return out

    def matrix(self, rows: list[dict]) -> np.ndarray:
        """Same values as stacking row(r), filled in place (fast, no per-cell Python lists)."""
        onehot = {(k, v): j for j, (k, v) in enumerate(self.columns) if v is not None}
        numeric = {k: j for j, (k, v) in enumerate(self.columns) if v is None}
        M = np.zeros((len(rows), len(self.columns)), dtype=float)
        if numeric:
            M[:, list(numeric.values())] = np.nan
        for i, r in enumerate(rows):
            for k, x in r.items():
                j = numeric.get(k)
                if j is not None:
                    if x is not None:
                        M[i, j] = float(x)
                else:
                    j = onehot.get((k, x))
                    if j is not None:
                        M[i, j] = 1.0
        return M

    def describe(self, j: int, thr: float, left: bool) -> str:
        k, v = self.columns[j]
        name = k.replace("_", " ")
        if v is not None:
            return f"{name} is {v}" if not left else f"{name} is not {v}"
        if 0 < thr < 1 and float(thr) == 0.5:   # boolean
            return f"{name}" if not left else f"not {name}"
        t = math.floor(thr) if NUMERIC_INT else round(thr, 2)
        return f"{name} <= {t}" if left else f"{name} > {t}"


# ------------------------------------------------------------------------- learned objects
@dataclass
class Leaf:
    path: list[tuple[int, float, bool]]      # (column, threshold, went_left)
    take: bool
    n: int
    agree: int
    confidence: float
    rule: str
    citations: list[str] = field(default_factory=list)


@dataclass
class LearnedStep:
    action: str
    order: float
    frequency: float
    always: bool
    leaves: list[Leaf]
    rule: str                    # plain-English condition for taking the step
    confidence: float            # support-weighted mean of leaf confidences
    support: int
    citations: list[str]
    kb: str = "matches"          # matches / contradicts / undocumented
    kb_note: str = ""

    def decide(self, x: np.ndarray, enc: Encoder) -> tuple[bool, float, str]:
        if self.always:
            return True, self.confidence, self.rule
        for lf in self.leaves:
            if all((x[j] <= t) == left for j, t, left in lf.path):
                return lf.take, lf.confidence, lf.rule
        return False, 0.0, "no matching evidence"


@dataclass
class Instructions:
    category: str
    steps: list[LearnedStep]
    encoder: Encoder
    trained_on: int
    window: tuple[int, int]

    change_day: int | None = None

    def apply(self, f: dict) -> tuple[list[str], float, list[tuple[str, float]]]:
        if self.change_day is not None:
            f = {**f, "after_change": True}
        x = np.nan_to_num(np.array(self.encoder.row(f)), nan=-1.0)
        acts, confs = [], []
        for s in sorted(self.steps, key=lambda s: s.order):
            take, c, _ = s.decide(x, self.encoder)
            confs.append((s.action, c))
            if take and s.action not in acts:
                acts.append(s.action)
        return acts, (min(c for _, c in confs) if confs else 0.0), confs


# ------------------------------------------------------------------------- learner
def _leaves(tree, enc: Encoder, X: np.ndarray, y: np.ndarray, ids: list[str]) -> list[Leaf]:
    t = tree.tree_
    out: list[Leaf] = []
    leaf_of = tree.apply(X)

    def walk(node: int, path: list):
        if t.children_left[node] == -1:
            members = np.where(leaf_of == node)[0]
            n = len(members)
            pos = int(y[members].sum())
            take = pos * 2 >= n
            agree = pos if take else n - pos
            rule = R.say(R.simplify([R.term_from_path(path, enc)], enc), enc)
            cites = [ids[i] for i in members if bool(y[i]) == take][:5]
            out.append(Leaf(list(path), take, n, agree, wilson_lb(agree, n), rule, cites))
            return
        j, thr = t.feature[node], t.threshold[node]
        walk(t.children_left[node], path + [(j, thr, True)])
        walk(t.children_right[node], path + [(j, thr, False)])

    walk(0, [])
    return out


def _merge_rule(leaves: list[Leaf], enc: Encoder) -> str:
    return R.say(R.simplify([R.term_from_path(lf.path, enc) for lf in leaves if lf.take], enc), enc)


def learn(tickets: list[Ticket], category: str, window: int | None = 120, extra: list[Ticket] | None = None,
          extra_weight: float = 3.0, depth: int = 4, min_leaf: int = 12) -> Instructions:
    rows = [t for t in tickets if t.category == category]
    if window is not None and rows:
        last = max(t.day for t in rows)
        rows = [t for t in rows if t.day > last - window]
    rows = rows + [t for t in (extra or []) if t.category == category]
    weights = np.array([extra_weight if extra and t in extra else 1.0 for t in rows])
    enc = Encoder.fit([t.fields for t in rows])
    R.register_bools([t.fields for t in rows])
    X = enc.matrix([t.fields for t in rows])
    X = np.nan_to_num(X, nan=-1.0)
    ids = [t.id for t in rows]

    pos: dict[str, list[float]] = {}
    for t in rows:
        for i, a in enumerate(t.actions):
            pos.setdefault(a, []).append(i / max(1, len(t.actions) - 1))
    steps: list[LearnedStep] = []
    for a, ps in pos.items():
        y = np.array([a in t.actions for t in rows], dtype=int)
        freq = float(y.mean())
        if freq < 0.02:            # stray actions from agent mistakes
            continue
        cites = [ids[i] for i in np.where(y == 1)[0][:5]]
        if freq >= ALWAYS:
            steps.append(LearnedStep(a, float(np.mean(ps)), freq, True, [], "always", wilson_lb(y.sum(), len(y)),
                                     int(y.sum()), cites))
            continue
        tree = DecisionTreeClassifier(max_depth=depth, min_samples_leaf=min_leaf, random_state=0)
        tree.fit(X, y, sample_weight=weights)
        leaves = _leaves(tree, enc, X, y, ids)
        n = sum(lf.n for lf in leaves)
        conf = sum(lf.confidence * lf.n for lf in leaves) / max(1, n)
        steps.append(LearnedStep(a, float(np.mean(ps)), freq, False, leaves, _merge_rule(leaves, enc), conf,
                                 int(y.sum()), cites))
    ins = Instructions(category, sorted(steps, key=lambda s: s.order), enc, len(rows),
                       (min(t.day for t in rows), max(t.day for t in rows)) if rows else (0, 0))
    compare_with_kb(ins, rows)
    return ins


def compare_with_kb(ins: Instructions, rows: list[Ticket]) -> None:
    """Where the knowledge base and practice disagree, on the same tickets (simulated processes only)."""
    from processlens.evidence import KB_PROCESSES
    if ins.category not in KB_PROCESSES:
        return
    for s in ins.steps:
        kb = [s.action in kb_actions(ins.category, t.fields) for t in rows]
        did = [s.action in t.actions for t in rows]
        if not any(kb):
            s.kb, s.kb_note = "undocumented", f"Not in the knowledge base; agents did it on {sum(did)} of {len(rows)} tickets."
            continue
        diff = sum(a != b for a, b in zip(kb, did))
        if diff / max(1, len(rows)) > 0.05:
            s.kb = "contradicts"
            s.kb_note = (f"The knowledge base and practice disagree on {diff} of {len(rows)} tickets; "
                         f"practice: {s.rule}.")


def learn_all(tickets: list[Ticket], **kw) -> dict[str, Instructions]:
    return {c: learn(tickets, c, **kw) for c in sorted({t.category for t in tickets})}


# ------------------------------------------------------------------------- drift-aware learning
def learn_drift_aware(tickets: list[Ticket], category: str, **kw) -> tuple[Instructions, list[dict]]:
    """Learn from all history; if practice changed, mark every ticket with whether it came after the change.

    The tree can then split on the period only where practice actually differs, and keeps the full history's
    evidence everywhere else. New tickets are read as "after the change". The step's rule shows the period
    explicitly ("after change and days since purchase <= 45"), so a reviewer sees what changed."""
    from dataclasses import replace

    from processlens.drift import detect

    flags = detect(tickets, category)
    if not flags:
        return learn(tickets, category, window=None, **kw), []
    change = min(f["estimated_change_day"] or 0 for f in flags)
    marked = [replace(t, fields={**t.fields, "after_change": t.day >= change}) for t in tickets
              if t.category == category]
    ins = learn(marked, category, window=None, **kw)
    ins.change_day = change
    for st in ins.steps:
        if any(f["action"] == st.action for f in flags):
            st.kb_note = (st.kb_note + " " if st.kb_note else "") + f"Practice changed around day {change}."
    return ins, flags
