"""Real-data study on Rabobank's IT service desk (BPI Challenge 2014). Needs data/bpi2014/ (see processlens/realdata.py).

    python scripts/run_real.py

Writes reports/real_results.json, reports/real_routing_rules.md and reports/figures/real_*.png.
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from processlens import rules as R  # noqa: E402
from processlens.drift import detect  # noqa: E402
from processlens.evidence import Ticket  # noqa: E402
from processlens.learn import Encoder, learn, wilson_lb  # noqa: E402
from processlens.realdata import STEPS, Vocab, load, split  # noqa: E402

OUT, FIG = ROOT / "reports", ROOT / "reports" / "figures"
TARGETS = (0.95, 0.90, 0.80)


def coverage_at(conf, correct, target):
    """Share of tickets handled automatically at the lowest confidence threshold whose automated tickets are still
    right at least `target` of the time. Tickets with equal confidence are kept together (a threshold cannot
    split them in production)."""
    conf, ok = np.asarray(conf, dtype=float), np.asarray(correct, dtype=float)
    best = 0.0
    for v in np.unique(conf)[::-1]:
        sel = conf >= v
        if ok[sel].mean() >= target:
            best = float(sel.mean())
    return round(best, 4)


def curve(conf, correct):
    order = np.argsort(-np.asarray(conf), kind="stable")
    ok = np.asarray(correct, dtype=float)[order]
    acc = np.cumsum(ok) / np.arange(1, len(ok) + 1)
    idx = np.linspace(0, len(ok) - 1, 40).astype(int)
    return [(round((i + 1) / len(ok), 4), round(float(acc[i]), 4)) for i in idx]


def summary(name, pred, conf, gold, top3=None):
    correct = [p == g for p, g in zip(pred, gold)]
    out = {"method": name, "accuracy": round(float(np.mean(correct)), 4)}
    if top3 is not None:
        out["top3_accuracy"] = round(float(np.mean([g in t for t, g in zip(top3, gold)])), 4)
    for t in TARGETS:
        out[f"coverage_at_{int(t * 100)}"] = coverage_at(conf, correct, t)
    out["_curve"] = curve(conf, correct)
    return out


# ----------------------------------------------------------------------------------- routing
class Lookup:
    """'Route like the knowledge article says': the most common first team per value of one field."""

    def __init__(self, key, X, y):
        self.key, by = key, defaultdict(Counter)
        for f, t in zip(X, y):
            by[f[key]][t] += 1
        self.by, self.default = by, Counter(y).most_common(1)[0]
        self.n = len(y)

    def predict(self, f):
        c = self.by.get(f[self.key])
        if not c:
            return self.default[0], wilson_lb(self.default[1], self.n)
        t, k = c.most_common(1)[0]
        return t, wilson_lb(k, sum(c.values()))


class RuleRouter:
    """One readable decision tree over the ticket's fields; each leaf is a rule with a confidence."""

    def __init__(self, X, y, depth, min_leaf=20):
        self.enc = Encoder.fit(X)
        R.register_bools(X)
        M = np.nan_to_num(self.enc.matrix(X), nan=-1.0)
        self.tree = DecisionTreeClassifier(max_depth=depth, min_samples_leaf=min_leaf, random_state=0).fit(M, y)
        leaf = self.tree.apply(M)
        self.leaf = {}
        for node in np.unique(leaf):
            c = Counter(np.asarray(y)[leaf == node])
            t, k = c.most_common(1)[0]
            self.leaf[node] = (t, wilson_lb(k, sum(c.values())), sum(c.values()), k)
            self.top3 = getattr(self, "top3", {})
            self.top3[node] = [x for x, _ in c.most_common(3)]

    def predict_many(self, X):
        M = np.nan_to_num(self.enc.matrix(X), nan=-1.0)
        return [self.leaf[n][:2] for n in self.tree.apply(M)]

    def top3_many(self, X):
        M = np.nan_to_num(self.enc.matrix(X), nan=-1.0)
        return [self.top3[n] for n in self.tree.apply(M)]

    def rules(self, top=25):
        t = self.tree.tree_
        paths = {}

        def walk(node, path):
            if t.children_left[node] == -1:
                paths[node] = path
                return
            walk(t.children_left[node], path + [(t.feature[node], t.threshold[node], True)])
            walk(t.children_right[node], path + [(t.feature[node], t.threshold[node], False)])
        walk(0, [])
        rows = []
        for node, (team, conf, n, k) in self.leaf.items():
            rule = R.say(R.simplify([R.term_from_path(paths[node], self.enc)], self.enc), self.enc)
            rows.append({"team": team, "when": rule, "tickets": n, "agree": k, "confidence": round(conf, 3)})
        return sorted(rows, key=lambda r: -r["tickets"])[:top]


def routing(train, test, vocab, target="first_team"):
    top = {t for t, _ in Counter(getattr(i, target) for i in train).most_common(30)}
    lab = lambda i: getattr(i, target) if getattr(i, target) in top else "OTHER"  # noqa: E731
    Xtr, ytr = [vocab.fields(i) for i in train], [lab(i) for i in train]
    Xte, yte = [vocab.fields(i) for i in test], [lab(i) for i in test]

    cut = int(len(Xtr) * 0.8)
    val = {}
    for d in (6, 10, 14, 18, 24):
        m = RuleRouter(Xtr[:cut], ytr[:cut], d)
        val[d] = float(np.mean([p == g for (p, _), g in zip(m.predict_many(Xtr[cut:]), ytr[cut:])]))
    depth = max(val, key=lambda d: (round(val[d], 3), -d))

    res = []
    maj = Counter(ytr).most_common(3)
    res.append(summary("Most common team", [maj[0][0]] * len(yte), [0.0] * len(yte), yte, [[m for m, _ in maj]] * len(yte)))
    for key, name in (("km", "Knowledge article lookup"), ("service", "Service component lookup")):
        L = Lookup(key, Xtr, ytr)
        p = [L.predict(f) for f in Xte]
        res.append(summary(name, [a for a, _ in p], [c for _, c in p], yte))
    router = RuleRouter(Xtr, ytr, depth)
    p = router.predict_many(Xte)
    res.append(summary(f"Readable rules (ours, depth {depth})", [a for a, _ in p], [c for _, c in p], yte,
                       router.top3_many(Xte)))
    enc = Encoder.fit(Xtr)
    gb = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08, random_state=0)
    gb.fit(np.nan_to_num(enc.matrix(Xtr), nan=-1), ytr)
    pr = gb.predict_proba(np.nan_to_num(enc.matrix(Xte), nan=-1))
    top3 = [list(gb.classes_[np.argsort(-row)[:3]]) for row in pr]
    res.append(summary("Gradient boosting (black box)", list(gb.classes_[pr.argmax(1)]), list(pr.max(1)), yte, top3))

    # does relearning help as practice moves? frozen model vs one retrained before each month
    months = sorted({(i.opened.year, i.opened.month) for i in test})
    monthly = []
    for ym in months:
        idx = [k for k, i in enumerate(test) if (i.opened.year, i.opened.month) == ym]
        if len(idx) < 300:
            continue
        frozen = float(np.mean([p[k][0] == yte[k] for k in idx]))
        before = [k for k, i in enumerate(test) if (i.opened.year, i.opened.month) < ym]
        rr = RuleRouter(Xtr + [Xte[k] for k in before], ytr + [yte[k] for k in before], depth)
        pr2 = rr.predict_many([Xte[k] for k in idx])
        monthly.append({"month": f"{ym[0]}-{ym[1]:02d}", "tickets": len(idx), "frozen": round(frozen, 4),
                        "relearned": round(float(np.mean([a == yte[k] for (a, _), k in zip(pr2, idx)])), 4)})
    share_top = float(np.mean([y != "OTHER" for y in yte]))
    return {"target": target, "classes": len(set(ytr)), "test_share_in_top30": round(share_top, 4),
            "depth_validation": val, "depth": depth, "methods": res,
            "monthly": monthly, "rules": router.rules()}


# ----------------------------------------------------------------------------------- handling steps
def handling(train, test, vocab):
    t0 = train[0].opened
    mk = lambda i: Ticket(i.id, i.category, (i.opened - t0).days, vocab.fields(i), list(i.steps))  # noqa: E731
    Ttr, Tte = [mk(i) for i in train], [mk(i) for i in test]
    cats = [c for c, n in Counter(t.category for t in Ttr).items() if n >= 1000]
    Tte = [t for t in Tte if t.category in cats]
    rule_sets = {c: learn(Ttr, c, window=None, depth=5, min_leaf=25) for c in cats}
    freq = {c: [a for a in STEPS if np.mean([a in t.actions for t in Ttr if t.category == c]) >= 0.5] for c in cats}
    km = defaultdict(Counter)
    for t in Ttr:
        km[(t.category, t.fields["km"])][tuple(sorted(t.actions))] += 1

    res, per_step = [], {}
    gold = [tuple(sorted(t.actions)) for t in Tte]
    p_freq = [tuple(sorted(freq[t.category])) for t in Tte]
    res.append(summary("Most common steps, no conditions", p_freq, [0.0] * len(gold), gold))
    p_km = []
    for t in Tte:
        c = km.get((t.category, t.fields["km"]))
        p_km.append((c.most_common(1)[0][0], wilson_lb(c.most_common(1)[0][1], sum(c.values()))) if c else
                    (tuple(sorted(freq[t.category])), 0.0))
    res.append(summary("Knowledge article lookup", [a for a, _ in p_km], [c for _, c in p_km], gold))
    p = [rule_sets[t.category].apply(t.fields) for t in Tte]
    res.append(summary("Learned steps (ours)", [tuple(sorted(a)) for a, _, _ in p], [c for _, c, _ in p], gold))
    for a in STEPS:
        y = np.array([a in t.actions for t in Tte])
        yh = np.array([a in acts for acts, _, _ in p])
        tp, fp, fn = int((y & yh).sum()), int((~y & yh).sum()), int((y & ~yh).sum())
        per_step[a] = {"rate": round(float(y.mean()), 4), "precision": round(tp / max(1, tp + fp), 4),
                       "recall": round(tp / max(1, tp + fn), 4)}
    drift = {c: [{k: v for k, v in f.items() if k in ("action", "old_rule", "new_rule", "estimated_change_day",
                                                       "recent_error", "early_error")}
                 for f in detect(Ttr + Tte, c, min_rate=0.03, min_tickets=30)] for c in cats}
    procedures = {c: [{"step": s.action, "when": s.rule, "confidence": round(s.confidence, 3), "evidence": s.citations[:3]}
                      for s in rule_sets[c].steps] for c in cats}
    return {"categories": cats, "methods": res, "per_step": per_step, "drift": drift, "procedures": procedures,
            "day0": t0.date().isoformat()}


def figures(r):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, accent, mute, dark = "#1f2a44", "#3b6fe0", "#9aa3b2", "#e08a3b"
    m = r["routing"]["methods"]
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    ax.barh([x["method"] for x in m], [x["accuracy"] for x in m],
            color=[accent if "ours" in x["method"] else mute for x in m])
    for k, x in enumerate(m):
        ax.text(x["accuracy"] + 0.01, k, f"{x['accuracy']:.1%}", va="center", fontsize=9, color=ink)
    ax.set_xlim(0, 1)
    ax.set_xlabel("First team chosen correctly (later tickets)")
    ax.set_title("Rabobank service desk: who should get the ticket first")
    fig.tight_layout()
    fig.savefig(FIG / "real_routing.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4))
    for x, col in zip(m, [mute, dark, "#b9a3e0", accent, ink]):
        if x["method"] == "Most common team":
            continue
        c = x["_curve"]
        ax.plot([a for a, _ in c], [b for _, b in c], color=col, lw=2, label=x["method"])
    ax.axhline(0.95, color=mute, ls="--", lw=1)
    ax.set_xlabel("Tickets routed without a person (coverage)")
    ax.set_ylabel("Accuracy of routed tickets")
    ax.set_title("Route automatically only when sure")
    ax.legend(fontsize=8)
    ax.grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(FIG / "real_coverage.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 3.4))
    w = 0.2
    for k, (key, label) in enumerate((("routing", "first team"), ("resolving", "resolving team"))):
        mo = r[key]["monthly"]
        xs = np.arange(len(mo)) + (k - 0.5) * 2 * w
        ax.bar(xs - w / 2, [x["frozen"] for x in mo], w, color=mute if k == 0 else "#c9ced8",
               label=f"{label}: learned once")
        ax.bar(xs + w / 2, [x["relearned"] for x in mo], w, color=accent if k == 0 else "#8fb0f0",
               label=f"{label}: relearned before the month")
    ax.set_xticks(range(len(r["routing"]["monthly"])), [x["month"] for x in r["routing"]["monthly"]])
    ax.set_ylim(0, 0.75)
    ax.set_ylabel("Routing accuracy")
    ax.set_title("Relearning before each month (test period)")
    ax.legend(fontsize=7, loc="upper center", ncol=2)
    fig.tight_layout()
    fig.savefig(FIG / "real_monthly.png", dpi=160)
    plt.close(fig)


def rules_md(r):
    lines = ["# Learned routing rules: Rabobank service desk (BPI Challenge 2014)", "",
             "The 25 rules covering the most tickets. Learned from the earlier 80% of incidents; each rule shows "
             "how many training tickets it covers and how often the service desk did what it says.", "",
             "| First team | When | Tickets | Agree | Confidence |", "|---|---|---|---|---|"]
    for x in r["routing"]["rules"]:
        lines.append(f"| {x['team']} | {x['when']} | {x['tickets']} | {x['agree']} | {x['confidence']:.2f} |")
    lines += ["", "# Learned handling steps", ""]
    for c, steps in r["handling"]["procedures"].items():
        lines.append(f"## {c}")
        for s in steps:
            lines.append(f"- **{s['step'].replace('_', ' ')}** when *{s['when']}* (confidence {s['confidence']:.2f}; "
                         f"e.g. {', '.join(s['evidence'])})")
        lines.append("")
    return "\n".join(lines)


def main():
    t = time.time()
    incs = load(ROOT / "data/bpi2014")
    train, test = split(incs)
    vocab = Vocab(train)
    r = {"data": {"incidents": len(incs), "train": len(train), "test": len(test),
                  "train_period": [train[0].opened.date().isoformat(), train[-1].opened.date().isoformat()],
                  "test_period": [test[0].opened.date().isoformat(), test[-1].opened.date().isoformat()],
                  "teams": len({i.first_team for i in incs}),
                  "categories": dict(Counter(i.category for i in incs).most_common()),
                  "step_rates": {s: round(float(np.mean([s in i.steps for i in incs])), 4) for s in STEPS}}}
    r["routing"] = routing(train, test, vocab)
    r["resolving"] = routing(train, test, vocab, target="resolving_team")
    r["data"]["first_team_is_resolving_team"] = round(float(np.mean([i.first_team == i.resolving_team for i in incs])), 4)
    r["data"]["reassigned_tickets_first_ne_resolving"] = round(float(np.mean(
        [i.first_team != i.resolving_team for i in incs if "reassign" in i.steps])), 4)
    r["handling"] = handling(train, test, vocab)
    r["runtime_s"] = round(time.time() - t, 1)
    FIG.mkdir(parents=True, exist_ok=True)
    figures(r)
    (OUT / "real_routing_rules.md").write_text(rules_md(r))
    for part in ("routing", "resolving", "handling"):
        for x in r[part]["methods"]:
            x.pop("_curve", None)
    (OUT / "real_results.json").write_text(json.dumps(r, indent=1, default=str))
    print(json.dumps(r["data"], indent=1))
    for part in ("routing", "resolving", "handling"):
        for x in r[part]["methods"]:
            print(part, x)
    print("resolving monthly", r["resolving"]["monthly"], "top30 share", r["resolving"]["test_share_in_top30"])
    print("depth", r["routing"]["depth"], r["routing"]["depth_validation"])
    print("monthly", r["routing"]["monthly"])
    print("per step", r["handling"]["per_step"])
    print("drift", {c: [(f["action"], f.get("estimated_change_day")) for f in v] for c, v in r["handling"]["drift"].items()})
    print("runtime", r["runtime_s"])


if __name__ == "__main__":
    main()
