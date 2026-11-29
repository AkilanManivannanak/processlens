"""Optional: compare a large language model with the learner on the same benchmark.

    ANTHROPIC_API_KEY=... python scripts/run_llm.py [--model claude-sonnet-4-5] [--seeds 3]

Two settings per category: the model sees the knowledge base only, or the knowledge base plus 80 historical
tickets. Its conditions run through the same sandboxed rule checker, its citations are checked against the
tickets it was shown, and it is scored on the same 1,200 test tickets. Writes reports/llm_results.json, which
run_benchmark.py picks up. Costs well under a dollar per seed.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from processlens import evaluate as E  # noqa: E402
from processlens.evidence import history, test_set  # noqa: E402
from processlens.llm import apply_llm, learn_llm  # noqa: E402
from processlens.world import PROCESSES  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-sonnet-4-5")
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()
    h, T = history(), test_set()
    out = {}
    for key, use in (("llm_with_evidence", True), ("llm_kb_only", False)):
        runs, verified, given, refused, tokens = [], 0, 0, 0, 0
        for seed in range(a.seeds if use else 1):
            learned = {c: learn_llm(h, c, PROCESSES[c].title, model=a.model, seed=seed, use_evidence=use)
                       for c in PROCESSES}
            pred = [apply_llm(learned[t.category], t.fields) for t in T]
            runs.append(E.score(pred, T))
            for L in learned.values():
                tokens += L["usage"]["input_tokens"] + L["usage"]["output_tokens"]
                for s in L["steps"]:
                    refused += s.get("fn") is None
                    given += s.get("citations_given", 0)
                    verified += s.get("citations_verified", 0)
        em = [r["exact_match"] for r in runs]
        out[key] = {"exact_match": round(statistics.mean(em), 4),
                    "exact_match_range": [min(em), max(em)], "seeds": len(runs), "model": a.model,
                    "action_f1": round(statistics.mean(r["action_f1"] for r in runs), 4),
                    "by_category": runs[-1]["by_category"], "rules_refused_by_checker": refused,
                    "citations_verified": f"{verified} of {given}", "tokens": tokens}
        print(key, out[key]["exact_match"], out[key]["citations_verified"])
    (ROOT / "reports" / "llm_results.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
