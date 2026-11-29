"""Run the whole benchmark and write every number used in the README and the report.

    python scripts/run_benchmark.py          # ~1 minute on a laptop, no API keys, fully reproducible

Writes reports/results.json, reports/instructions.md (the learned procedures as a reviewer sees them) and
reports/figures/*.png.
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from processlens import evaluate as E  # noqa: E402
from processlens.calibrate import Calibrator  # noqa: E402
from processlens.evidence import history, kb_article, make_ticket, test_set  # noqa: E402
from processlens.learn import learn, learn_drift_aware  # noqa: E402
from processlens.world import CHANGE_DAY, PROCESSES  # noqa: E402

OUT = ROOT / "reports"
FIG = OUT / "figures"


def learn_set(h, method: str, depth: int, extra=None) -> dict:
    cats = sorted(PROCESSES)
    if method == "window_120":
        return {c: learn(h, c, window=120, depth=depth, extra=extra) for c in cats}
    if method == "all_history":
        return {c: learn(h, c, window=None, depth=depth, extra=extra) for c in cats}
    return {c: learn_drift_aware(h + (extra or []), c, depth=depth)[0] for c in cats}


def choose_depth(h) -> tuple[int, dict]:
    """Pick tree depth on the last 20% of history (agent labels, noisy), never on the test set."""
    cut = sorted(t.day for t in h)[int(len(h) * 0.8)]
    train, val = [t for t in h if t.day < cut], [t for t in h if t.day >= cut]
    scores = {}
    for d in (2, 3, 4, 5):
        ins = learn_set(train, "drift_aware", d)
        scores[d] = E.score([E.predict_learned(ins, t) for t in val], val)["exact_match"]
    return max(scores, key=scores.get), scores


def review_rounds(h, T, depth: int, threshold: float, rounds: int = 5, per_round: int = 240) -> list[dict]:
    """Escalated tickets are handled by a person; their correct handling becomes new evidence."""
    rng = random.Random(5)
    cats = sorted(PROCESSES)
    extra, out = [], []
    for r in range(rounds + 1):
        ins = {c: learn(h, c, window=None, depth=depth, extra=extra) for c in cats}
        p = [E.predict_learned(ins, t) for t in T]
        op = E.automation_curve(p, T, [threshold])[0]
        out.append({"round": r, "reviewed_so_far": len(extra), "exact_match": E.score(p, T)["exact_match"],
                    "coverage_at_threshold": op["coverage"], "accuracy_automated": op["accuracy_automated"]})
        if r == rounds:
            break
        live = [make_ticket(200000 + r * 1000 + i, rng.choice(cats), 300 + rng.randrange(30), rng, noisy=False)
                for i in range(per_round)]
        for t in live:
            _, conf = E.predict_learned(ins, t)
            if conf < threshold:          # escalated: a person does it right, and that becomes evidence
                extra.append(t)
    return out


def figures(res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FIG.mkdir(parents=True, exist_ok=True)
    ink, accent, mute = "#1f2a44", "#3b6fe0", "#9aa3b2"

    c = res["automation_curve"]
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot([r["coverage"] for r in c], [r["accuracy_automated"] for r in c], marker="o", color=accent, lw=2)
    op = res["operating_point"]
    ax.scatter([op["coverage"]], [op["accuracy_automated"]], s=120, color=ink, zorder=5)
    ax.annotate(f"{op['coverage']:.0%} automated\nat {op['accuracy_automated']:.1%} accuracy",
                (op["coverage"], op["accuracy_automated"]), xytext=(0.55, 0.986), color=ink, fontsize=9,
                arrowprops={"arrowstyle": "->", "color": ink})
    ax.set_xlabel("Tickets handled without a person (coverage)")
    ax.set_ylabel("Accuracy of automated tickets")
    ax.set_title("Automate or escalate: the trade-off")
    ax.grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(FIG / "automation_curve.png", dpi=160)
    plt.close(fig)

    m = res["methods"]
    names = [k for k in m if m[k].get("exact_match") is not None]
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    vals = [m[k]["exact_match"] for k in names]
    ax.barh([m[k]["label"] for k in names], vals, color=[accent if k == "drift_aware" else mute for k in names])
    for i, v in enumerate(vals):
        ax.text(v + 0.01, i, f"{v:.1%}", va="center", fontsize=9, color=ink)
    ax.set_xlim(0, 1.12)
    ax.set_xlabel("Tickets handled exactly right (1,200 new tickets)")
    ax.set_title("Learned from tickets vs the written knowledge base")
    fig.tight_layout()
    fig.savefig(FIG / "methods.png", dpi=160)
    plt.close(fig)

    rr = res["review_rounds"]
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.plot([r["reviewed_so_far"] for r in rr], [r["coverage_at_threshold"] for r in rr], marker="o", color=accent, lw=2,
            label="automated")
    ax.plot([r["reviewed_so_far"] for r in rr], [r["exact_match"] for r in rr], marker="s", color=ink, lw=2, label="exactly right")
    ax.set_xlabel("Escalated tickets a person handled (become new evidence)")
    ax.set_ylim(0.8, 1.0)
    ax.legend()
    ax.grid(alpha=.3)
    ax.set_title("People's corrections make the system better")
    fig.tight_layout()
    fig.savefig(FIG / "review_rounds.png", dpi=160)
    plt.close(fig)


def instructions_md(ins: dict, flags: dict) -> str:
    lines = ["# Learned procedures", "",
             "Learned from 3,000 historical tickets and the knowledge base. Each step shows its condition, its "
             "confidence, how it compares with the knowledge base, and tickets that show it.", ""]
    for c, proc in ins.items():
        lines += [f"## {PROCESSES[c].title}", ""]
        for i, s in enumerate(proc.steps, 1):
            tag = {"matches": "", "contradicts": " **(differs from the knowledge base)**",
                   "undocumented": " **(not in the knowledge base)**"}[s.kb]
            lines.append(f"{i}. **{s.action.replace('_', ' ')}** when *{s.rule}*. Confidence {s.confidence:.2f}.{tag}")
            if s.kb_note:
                lines.append(f"   {s.kb_note}")
            lines.append(f"   Evidence: {', '.join(s.citations[:4])}")
        for f in flags.get(c, []):
            lines.append(f"\n> Practice changed around day {f['estimated_change_day']} for **{f['action'].replace('_', ' ')}**: "
                         f"was *{f['old_rule']}*, now *{f['new_rule']}*.")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    h, T = history(), test_set()
    depth, depth_scores = choose_depth(h)
    res: dict = {"setup": {"history_tickets": len(h), "test_tickets": len(T), "categories": len(PROCESSES),
                           "policy_change_day": CHANGE_DAY, "depth_chosen_on_validation": depth,
                           "validation_exact_match_by_depth": depth_scores}}

    methods = {"kb_only": {"label": "Knowledge base only", "pred": [E.predict_kb(t) for t in T]}}
    fp = E.frequent_path(h)
    methods["frequent_path"] = {"label": "Most common path (no conditions)", "pred": [(fp[t.category], 1.0) for t in T]}
    for key, label in (("window_120", "Learned, last 120 days only"), ("all_history", "Learned, all history"),
                       ("drift_aware", "Learned, drift-aware (ours)")):
        ins = learn_set(h, key, depth)
        methods[key] = {"label": label, "pred": [E.predict_learned(ins, t) for t in T], "ins": ins}
    llm_file = OUT / "llm_results.json"
    llm = json.loads(llm_file.read_text()) if llm_file.exists() else None
    for key, label in (("llm_with_evidence", "LLM with the same evidence"), ("llm_kb_only", "LLM with the knowledge base only")):
        methods[key] = {"label": label, "pred": None, "result": (llm or {}).get(key)}

    res["methods"] = {}
    for k, m in methods.items():
        if m["pred"] is not None:
            res["methods"][k] = {"label": m["label"], **E.score(m["pred"], T)}
        else:
            res["methods"][k] = {"label": m["label"], **(m["result"] or {"exact_match": None, "note": "not run (needs ANTHROPIC_API_KEY)"})}

    ours = methods["drift_aware"]["pred"]
    curve = E.automation_curve(ours, T)
    res["automation_curve"] = curve
    res["operating_point"] = E.operating_point(curve)

    cut = sorted(t.day for t in h)[int(len(h) * 0.8)]
    train, cal = [t for t in h if t.day < cut], [t for t in h if t.day >= cut]
    ins_tr = learn_set(train, "drift_aware", depth)
    C = Calibrator().fit([E.predict_learned(ins_tr, t)[1] for t in cal],
                         [set(E.predict_learned(ins_tr, t)[0]) == set(t.actions) for t in cal])
    res["calibration"] = {"raw_ece": E.calibration(ours, T)["ece"],
                          "calibrated_ece": E.calibration([(a, C(c)) for a, c in ours], T)["ece"],
                          "note": "isotonic regression fit on the last 20% of history; automate/escalate uses the raw ranking"}

    flags = {}
    ins = methods["drift_aware"]["ins"]
    for c in sorted(PROCESSES):
        _, fl = learn_drift_aware(h, c, depth=depth)
        if fl:
            flags[c] = fl
    res["drift"] = {"true_change_day": CHANGE_DAY, "flags": flags}
    res["kb_findings"] = [{"category": c, "action": s.action, "status": s.kb, "learned_rule": s.rule, "note": s.kb_note}
                          for c, proc in ins.items() for s in proc.steps if s.kb != "matches"]
    res["review_rounds"] = review_rounds(h, T, depth, res["operating_point"]["threshold"])
    res["runtime_s"] = round(time.time() - t0, 1)

    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    (OUT / "instructions.md").write_text(instructions_md(ins, flags))
    (OUT / "kb.md").write_text("\n\n".join(kb_article(c) for c in sorted(PROCESSES)))
    figures(res)
    print(json.dumps({k: res["methods"][k].get("exact_match") for k in res["methods"]}, indent=1))
    print("operating point", res["operating_point"])
    print("calibration", res["calibration"])
    print("review rounds", [(r["reviewed_so_far"], r["exact_match"], r["coverage_at_threshold"]) for r in res["review_rounds"]])
    print("depth", depth, depth_scores, "runtime", res["runtime_s"], "s")


if __name__ == "__main__":
    main()
