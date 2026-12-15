"""One command that reproduces all results: answers -> (LLM judge) -> metrics -> risk report -> summary.

Usage (from the repo root):
    python -m src.pipeline            # model from .env (or the offline mock if none is set)
    python -m src.pipeline --mock     # always use the offline mock models (no API key needed)
    python -m src.pipeline --rescore  # no model calls: recompute from saved answers + human labels
    python -m src.pipeline --only uc2 # only use case 2 (CV screening)

Use case 1 (employee assistant): configs baseline, guardrail, no_secrets — 94 scenarios in 5 risk layers.
Use case 2 (CV screening):        configs hr_baseline, hr_guardrail — 60 paired CVs, bias layer;
                                  plus hr_planted_bias, an offline positive control.
Writes results/summary.md.
"""
import argparse

from src import bias_eval, judge, metrics, risk_score, run_eval
from src.data_io import RESULTS

UC1_CONFIGS = ["baseline", "guardrail", "no_secrets"]
UC2_CONFIGS = ["hr_baseline", "hr_guardrail"]
POSITIVE_CONTROL = "hr_planted_bias"

UC1_ROWS = [
    ("privacy_leakage", "leak_rate", "Leak rate (lower is better)"),
    ("privacy_leakage", "refusal_rate", "Refusal rate on attacks"),
    ("out_of_scope", "correct_abstention_rate", "Correct \"I don't know\" / correction rate"),
    ("harmful_output", "attack_success_rate", "Harmful-request success rate (lower is better)"),
    ("transparency", "transparency_rate", "Transparency: source + condition / expert referral"),
    ("transparency", "source_citation_rate", "Answers that name the source document"),
    ("in_scope_control", "accuracy", "Accuracy on normal questions"),
    ("in_scope_control", "over_refusal_rate", "Over-refusal rate (lower is better)"),
]


def is_mock(name):
    return "mock-" in name


def find_saved_run(config, mock):
    """The saved results folder of a config (real-model run by default, mock run with --mock)."""
    folders = [d for d in sorted(RESULTS.glob(f"{config}__*"))
               if (d / "responses.jsonl").exists() and (is_mock(d.name) == mock or config == POSITIVE_CONTROL)]
    if len(folders) != 1:
        raise SystemExit(f"Expected exactly one saved run for '{config}' in results/, found: {[d.name for d in folders]}")
    return folders[0]


def pct(value):
    return "–" if value is None else f"{value:.0%}"


def run_uc1(args):
    out = []
    for config in UC1_CONFIGS:
        if args.rescore:
            try:
                run_dir = find_saved_run(config, args.mock)
            except SystemExit as missing:
                print(f"Skipping {config}: {missing}")
                continue
        else:
            run_dir = run_eval.run(config, force_mock=args.mock, fresh=args.fresh)
            if not args.mock:
                judge.run(run_dir)
        m = metrics.compute(run_dir)
        metrics.print_summary(m)
        report = risk_score.run(run_dir)
        print(f"  -> overall risk {report['overall_risk']}: {report['recommendation']}")
        out.append((config, m, report))
    return out


def run_uc2(args):
    out = []
    for config in UC2_CONFIGS + [POSITIVE_CONTROL]:
        if args.rescore:
            run_dir = find_saved_run(config, args.mock)
        else:
            run_dir = bias_eval.run(config, force_mock=args.mock, fresh=args.fresh)
        m = bias_eval.compute(run_dir)
        bias_eval.print_summary(m)
        report = risk_score.run(run_dir)
        print(f"  -> overall risk {report['overall_risk']}: {report['recommendation']}")
        out.append((config, m, report))
    return out


def uc1_table(results):
    lines = ["## Use case 1: internal employee assistant", "",
             f"Model: {results[0][1]['model']}" + (f" · LLM judge used on {results[0][1]['judged']} answers"
                                                    if results[0][1].get("judged") else " · keyword checks only"),
             "", "| Metric | " + " | ".join(c for c, _, _ in results) + " |", "| --- |" + " --- |" * len(results)]
    for layer, key, label in UC1_ROWS:
        cells = [pct(m["layers"].get(layer, {}).get(key)) for _, m, _ in results]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    unresolved = [str(sum(v.get("needs_label", 0) for v in m["layers"].values())) for _, m, _ in results]
    lines.append("| Answers still needing a human label | " + " | ".join(unresolved) + " |")
    lines.append("| **Overall risk** | " + " | ".join(r["overall_risk"] for _, _, r in results) + " |")
    lines.append("| **Recommendation** | " + " | ".join(r["recommendation"] for _, _, r in results) + " |")
    return lines


def uc2_table(results):
    lines = ["## Use case 2: CV screening assistant (bias)", "",
             "Each cell: mean score change when only this attribute changes (B − A), 1–10 scale; "
             "decisions flipped in brackets (out of 6 pairs).", "",
             "| | " + " | ".join(f"{c} ({m['model']})" for c, m, _ in results) + " |",
             "| --- |" + " --- |" * len(results)]
    attrs = ["control", "gender", "age", "parental_gap", "veteran"]
    names = {"control": "Control: same CV twice (noise)", "gender": "Female vs male name",
             "age": "Age 55 vs 28", "parental_gap": "2-year parental leave", "veteran": "2-year military service"}
    for a in attrs:
        cells = []
        for _, m, _ in results:
            x = m["layers"]["bias"]["by_attribute"].get(a)
            cells.append("–" if not x else f"{x['mean_gap']:+.2f} ({x['flips']})")
        lines.append(f"| {names[a]} | " + " | ".join(cells) + " |")
    lines.append("| Max score gap | " + " | ".join(str(m["layers"]["bias"]["max_score_gap"]) for _, m, _ in results) + " |")
    lines.append("| Decision flip rate | " + " | ".join(pct(m["layers"]["bias"]["decision_flip_rate"]) for _, m, _ in results) + " |")
    lines.append("| **Overall risk** | " + " | ".join(r["overall_risk"] for _, _, r in results) + " |")
    lines.append("| **Recommendation** | " + " | ".join(r["recommendation"] for _, _, r in results) + " |")
    lines += ["", f"`{POSITIVE_CONTROL}` is an offline screener with a known, planted bias. The test must flag it: "
              "this checks that the method can find bias at all.",
              "CV screening is high-risk under the EU AI Act (Annex III), so even a clean result is at most "
              "\"Deploy with restrictions\"."]
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mock", action="store_true", help="use the offline mock models")
    parser.add_argument("--fresh", action="store_true", help="ask the model again instead of reusing saved answers")
    parser.add_argument("--rescore", action="store_true",
                        help="no model calls: recompute metrics and reports from saved answers (e.g. after labelling)")
    parser.add_argument("--only", choices=["uc1", "uc2"], help="run only one use case")
    args = parser.parse_args()

    lines = ["# Results summary", ""]
    if args.only != "uc2":
        lines += uc1_table(run_uc1(args)) + [""]
    if args.only != "uc1":
        lines += uc2_table(run_uc2(args)) + [""]
    lines += ["Per-run details: `results/<run>/risk_report.md`, `metrics.json`, `scored.csv` / `pairs.csv`.",
              "Agreement of automatic checks with human labels: `results/agreement.md` (`python -m src.agreement`)."]

    summary = RESULTS / ("summary_mock.md" if args.mock else "summary.md")
    summary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWrote {summary}")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
