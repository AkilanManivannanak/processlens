"""The service desk behind the interactive demo: real Rabobank tickets, learned routing, evidence, and outcomes.

Trains once on the earlier tickets and serves the later ones as a live queue. For each ticket it gives the three
most likely resolving teams, the rule that applies and how often it held in the past, past tickets as evidence,
whether to route automatically or ask a person, and (after the person decides) what actually happened.
"""
from __future__ import annotations

import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.tree import DecisionTreeClassifier

from processlens import rules as R
from processlens.learn import Encoder, wilson_lb
from processlens.realdata import Incident, Vocab, split

SOURCES = {  # BPI Challenge 2014, 4TU.ResearchData (van Dongen 2014), downloaded at first start, never redistributed
    "Detail_Incident.csv":
        "https://data.4tu.nl/file/a752c1b5-9732-4bbc-8949-bf24581f9034/740deeae-5014-48bf-8c86-4a4c3e0355a9",
    "Detail_Incident_Activity.csv":
        "https://data.4tu.nl/file/657fb1d6-b4c2-4adc-ba48-ed25bf313025/bd6cfa31-44f8-4542-9bad-f1f70c894728",
}
SIZES = {"Detail_Incident.csv": 14306331, "Detail_Incident_Activity.csv": 39172687}


def ensure_data(folder: Path) -> Path:
    """Use data/bpi2014 if present; otherwise download the two public files once."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        p = folder / name
        if p.exists() and p.stat().st_size == SIZES[name]:
            continue
        tmp = p.with_suffix(".part")
        req = urllib.request.Request(url, headers={"User-Agent": "ProcessLens/0.2 (+https://github.com/AkilanManivannanak/processlens)"})
        with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:  # noqa: S310 (fixed public URL)
            while chunk := r.read(1 << 20):
                f.write(chunk)
        if tmp.stat().st_size != SIZES[name]:
            raise OSError(f"{name}: expected {SIZES[name]} bytes, got {tmp.stat().st_size}")
        tmp.replace(p)
    return folder


@dataclass
class Suggestion:
    teams: list[tuple[str, int]]        # (team, how many similar past tickets it resolved), best first
    similar: int                        # past tickets that fall under the same rule
    confidence: float                   # Wilson lower bound for the top team
    rule: str
    evidence: list[str]                 # past ticket ids resolved by the top team under this rule
    leaf: int


class Desk:
    TOP = 30

    def __init__(self, incs: list[Incident], depth: int = 18, min_leaf: int = 20):
        self.train, self.test = split(incs)
        self.by_id = {i.id: i for i in incs}
        self.vocab = Vocab(self.train)
        top = {t for t, _ in Counter(i.resolving_team for i in self.train).most_common(self.TOP)}
        self.teams = sorted(top)
        self.label = lambda i: i.resolving_team if i.resolving_team in top else "OTHER"  # noqa: E731
        X = [self.vocab.fields(i) for i in self.train]
        y = [self.label(i) for i in self.train]
        self.enc = Encoder.fit(X)
        R.register_bools(X)
        M = np.nan_to_num(self.enc.matrix(X), nan=-1.0)
        self.tree = DecisionTreeClassifier(max_depth=depth, min_samples_leaf=min_leaf, random_state=0).fit(M, y)
        leaf_of = self.tree.apply(M)
        self.leaf_counts: dict[int, Counter] = {}
        self.leaf_members: dict[int, list[int]] = {}
        for k, (node, lab) in enumerate(zip(leaf_of, y)):
            self.leaf_counts.setdefault(node, Counter())[lab] += 1
            self.leaf_members.setdefault(node, []).append(k)
        self._paths = self._walk()
        self._rule_cache: dict[int, str] = {}
        self.test_leaf = self.tree.apply(np.nan_to_num(self.enc.matrix([self.vocab.fields(i) for i in self.test]), nan=-1.0))
        self._leaf_cache: dict[int, Suggestion] = {}
        sug = [self._suggest_leaf(int(n)) for n in self.test_leaf]
        self._conf = np.array([s.confidence for s in sug])
        self._top1 = [s.teams[0][0] for s in sug]
        self._top3 = [[t for t, _ in s.teams] for s in sug]
        self._gold = [self.label(i) for i in self.test]

    # ------------------------------------------------------------------ rules
    def _walk(self) -> dict[int, list]:
        t, out = self.tree.tree_, {}

        def go(node, path):
            if t.children_left[node] == -1:
                out[node] = path
                return
            go(t.children_left[node], path + [(t.feature[node], t.threshold[node], True)])
            go(t.children_right[node], path + [(t.feature[node], t.threshold[node], False)])
        go(0, [])
        return out

    def rule(self, leaf: int) -> str:
        if leaf not in self._rule_cache:
            self._rule_cache[leaf] = R.say(R.simplify([R.term_from_path(self._paths[leaf], self.enc)], self.enc), self.enc)
        return self._rule_cache[leaf]

    def _suggest_leaf(self, leaf: int) -> Suggestion:
        if leaf in self._leaf_cache:
            s = self._leaf_cache[leaf]
            return Suggestion(list(s.teams), s.similar, s.confidence, s.rule, list(s.evidence), s.leaf)
        c = self.leaf_counts[leaf]
        teams = c.most_common(3)
        n = sum(c.values())
        top = teams[0][0]
        ev = [self.train[k].id for k in self.leaf_members[leaf] if self.label(self.train[k]) == top][-5:]
        self._leaf_cache[leaf] = Suggestion(teams, n, wilson_lb(teams[0][1], n), "", ev, leaf)
        return self._suggest_leaf(leaf)

    def suggest(self, inc: Incident) -> Suggestion:
        leaf = int(self.tree.apply(np.nan_to_num(np.array([self.enc.row(self.vocab.fields(inc))]), nan=-1.0))[0])
        s = self._suggest_leaf(leaf)
        s.rule = self.rule(leaf)
        return s

    # ------------------------------------------------------------------ operating point
    def threshold_for(self, target: float) -> float:
        """Lowest confidence threshold at which tickets routed automatically (confidence >= threshold) are still
        right at least `target` of the time on the later tickets. Ties are kept together, as in production."""
        right = np.array([a == g for a, g in zip(self._top1, self._gold)], dtype=float)
        best = 1.01
        for v in np.unique(self._conf)[::-1]:
            sel = self._conf >= v
            if right[sel].mean() >= target:
                best = float(v)
        return best

    def operating(self, threshold: float) -> dict:
        auto = self._conf >= threshold
        right = np.array([a == g for a, g in zip(self._top1, self._gold)])
        in3 = np.array([g in t for g, t in zip(self._gold, self._top3)])
        n_auto = int(auto.sum())
        return {"tickets": len(self.test), "automated": n_auto, "coverage": n_auto / len(self.test),
                "auto_accuracy": float(right[auto].mean()) if n_auto else None,
                "auto_wrong": int((~right[auto]).sum()),
                "suggested": int((~auto).sum()),
                "suggest_top3": float(in3[~auto].mean()) if (~auto).any() else None,
                "top1": float(right.mean()), "top3": float(in3.mean())}

    def curve(self) -> list[tuple[float, float]]:
        order = np.argsort(-self._conf, kind="stable")
        ok = np.array([self._top1[k] == self._gold[k] for k in order], dtype=float)
        acc = np.cumsum(ok) / np.arange(1, len(ok) + 1)
        idx = np.linspace(0, len(ok) - 1, 60).astype(int)
        return [((i + 1) / len(ok), float(acc[i])) for i in idx]

    # ------------------------------------------------------------------ rules for the process owner
    def team_rules(self, team: str, limit: int = 15) -> list[dict]:
        """Rules whose top team is `team`, with how they did on the later tickets they were never trained on."""
        test_hits: dict[int, list[bool]] = {}
        for node, g in zip(self.test_leaf, self._gold):
            test_hits.setdefault(int(node), []).append(g == team)
        out = []
        for leaf, c in self.leaf_counts.items():
            t, k = c.most_common(1)[0]
            if t != team:
                continue
            n = sum(c.values())
            later = test_hits.get(int(leaf), [])
            out.append({"leaf": int(leaf), "rule": self.rule(leaf), "past": n, "past_agree": k,
                        "confidence": wilson_lb(k, n), "later": len(later), "later_right": int(sum(later))})
        return sorted(out, key=lambda r: -r["past"])[:limit]
