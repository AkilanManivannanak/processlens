"""Claude on the real Rabobank routing task, alone and checked by ProcessLens. Needs data/bpi2014/.

    export ANTHROPIC_API_KEY=...
    python scripts/run_llm_real.py              # 3 runs with claude-sonnet-5-5
    python scripts/run_llm_real.py --stand-in   # no API: checks the pipeline with the table rules

Writes reports/llm_real_results.json. Same tickets, same split and same coverage rule as scripts/run_real.py
(resolving team, 30 largest teams + OTHER, trained before 18 Feb 2014, tested on the 9,322 tickets after).
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from datetime import timedelta
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from run_real import RuleRouter, summary  # noqa: E402

from processlens import llm_routing as LR  # noqa: E402
from processlens.desk import ensure_data  # noqa: E402
from processlens.learn import Encoder  # noqa: E402
from processlens.realdata import Vocab, load, split  # noqa: E402

DEPTH = 18          # chosen on validation in scripts/run_real.py for the resolving team
WINDOWS = (None, 12, 6, 4)   # weeks of history to learn from; None = all


def evaluate(name, preds, gold, top3=None):
    out = summary(name, [p or "-" for p, _ in preds], [c for _, c in preds], gold, top3)
    out.pop("_curve", None)
    return out


def combine(a, b):
    return [x if x[1] >= y[1] else y for x, y in zip(a, b)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--stand-in", action="store_true", help="no API call: use the table rules in place of Claude's")
    a = ap.parse_args()
    t0 = time.time()
    incs = load(ensure_data(ROOT / "data" / "bpi2014"))
    train, test = split(incs)
    vocab = Vocab(train)
    top = {t for t, _ in Counter(i.resolving_team for i in train).most_common(30)}
    label = lambda i: i.resolving_team if i.resolving_team in top else "OTHER"  # noqa: E731
    labels = sorted(top) + ["OTHER"]
    Xte, gold = [vocab.fields(i) for i in test], [label(i) for i in test]

    # Only tickets already resolved when the test period starts count as training (no peeking at later closures).
    cut = test[0].opened
    known = [i for i in train if i.closed <= cut.strftime("%Y%m%d%H:%M:%S")]
    Xtr, ytr = [vocab.fields(i) for i in known], [label(i) for i in known]

    # The desk reorganised shortly before the test period. How much history to learn from is chosen on validation:
    # pretend the test starts two weeks earlier, learn from what was resolved by then, score the two weeks after.
    vcut = cut - timedelta(weeks=2)
    vtrain = [i for i in known if i.closed <= vcut.strftime("%Y%m%d%H:%M:%S")]
    vtest = [i for i in known if i.opened >= vcut]
    val = {}
    for w in WINDOWS:
        sub = [i for i in vtrain if w is None or i.opened >= vcut - timedelta(weeks=w)]
        m = RuleRouter([vocab.fields(i) for i in sub], [label(i) for i in sub], DEPTH)
        pv = m.predict_many([vocab.fields(i) for i in vtest])
        val[str(w or "all")] = round(float(np.mean([p == label(i) for (p, _), i in zip(pv, vtest)])), 4)
    best = max(WINDOWS, key=lambda w: val[str(w or "all")])
    recent = [i for i in known if best is None or i.opened >= cut - timedelta(weeks=best)]
    print(f"validation accuracy by weeks of history: {val} -> learn from {best or 'all'} weeks", flush=True)

    res = {}
    router_all = RuleRouter(Xtr, ytr, DEPTH)
    res["learner_all"] = evaluate("Readable rules, all history", router_all.predict_many(Xte), gold, router_all.top3_many(Xte))
    router = RuleRouter([vocab.fields(i) for i in recent], [label(i) for i in recent], DEPTH)
    learner = router.predict_many(Xte)
    res["learner"] = evaluate(f"Readable rules, last {best} weeks (drift-aware)", learner, gold, router.top3_many(Xte))
    for key, rows in (("gbm_all", known), ("gbm", recent)):
        enc = Encoder.fit([vocab.fields(i) for i in rows])
        gb = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08, random_state=0)
        gb.fit(np.nan_to_num(enc.matrix([vocab.fields(i) for i in rows]), nan=-1), [label(i) for i in rows])
        pr = gb.predict_proba(np.nan_to_num(enc.matrix(Xte), nan=-1))
        res[key] = evaluate("Gradient boosting, " + ("all history" if key == "gbm_all" else f"last {best} weeks"),
                            list(zip(gb.classes_[pr.argmax(1)], pr.max(1))), gold)
    train = recent if best else known      # the evidence Claude sees: the same tickets the learner uses
    table, refused = LR.compile_rules(LR.table_rules(train, vocab, label), set(labels))
    LR.check(table, train, vocab, label)
    tab = [LR.predict(table, f, "checked") for f in Xte]
    res["table"] = evaluate("Evidence table as rules (no LLM)", tab, gold)
    res["learner_table"] = evaluate("Learner + table rules (no LLM)", combine(learner, tab), gold)

    runs = []
    for k in range(a.runs):
        if a.stand_in:
            raw, usage = LR.table_rules(train, vocab, label)[:80], {"input_tokens": 0, "output_tokens": 0}
        else:
            out = LR.ask_claude(train, vocab, label, labels, model=a.model)
            raw, usage = out["rules"], out["usage"]
        rules, refused = LR.compile_rules(raw, set(labels))
        LR.check(rules, train, vocab, label)
        alone = [LR.predict(rules, f, "sure") for f in Xte]
        checked = [LR.predict(rules, f, "checked") for f in Xte]
        runs.append({
            "rules_written": len(raw), "rules_refused": refused, "usage": usage,
            "drifting_rules": sum(r["drift"] for r in rules),
            "tickets_matched": round(float(np.mean([p is not None for p, _ in alone])), 4),
            "claude_alone": evaluate("Claude alone (its own confidence)", alone, gold),
            "claude_checked": evaluate("Claude, checked by ProcessLens", checked, gold),
            "combined": evaluate("Learner + Claude, checked (combined)", combine(learner, checked), gold),
            "rules": LR.public(rules)})
        r = runs[-1]
        print(f"run {k + 1}: {len(raw)} rules, {refused} refused, matched {r['tickets_matched']:.1%} of tickets, "
              f"combined coverage@90 {r['combined']['coverage_at_90']:.1%}", flush=True)

    def mean(key, m):
        v = [r[key][m] for r in runs]
        return {"mean": round(float(np.mean(v)), 4), "min": round(float(min(v)), 4), "max": round(float(max(v)), 4)}

    metrics = ("accuracy", "coverage_at_95", "coverage_at_90", "coverage_at_80")
    summary_rows = [res[k] for k in ("learner_all", "gbm_all", "learner", "gbm", "table", "learner_table")]
    for key in ("claude_alone", "claude_checked", "combined"):
        summary_rows.append({"method": runs[0][key]["method"], **{m: mean(key, m) for m in metrics}})
    out = {"model": "stand-in (table rules)" if a.stand_in else a.model, "runs": len(runs), "tickets": len(test),
           "training_tickets_resolved_by_cut": len(known), "window_validation": val, "window_weeks": best,
           "summary": summary_rows, "runs_detail": runs, "runtime_s": round(time.time() - t0, 1)}
    name = "llm_real_standin.json" if a.stand_in else "llm_real_results.json"
    (ROOT / "reports" / name).write_text(LR.dumps(out))

    print(f"\n{'method':48s} {'accuracy':>9s} {'auto@95':>8s} {'auto@90':>8s} {'auto@80':>8s}")
    for row in summary_rows:
        v = [row[m]["mean"] if isinstance(row[m], dict) else row[m] for m in metrics]
        print(f"{row['method']:48s} " + " ".join(f"{x:8.1%}" for x in v))
    tok = sum(r["usage"]["input_tokens"] + r["usage"]["output_tokens"] for r in runs)
    print(f"\ntokens used: {tok:,} · wrote reports/{name}")


if __name__ == "__main__":
    main()
