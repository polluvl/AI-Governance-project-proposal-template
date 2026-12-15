"""How much can we trust the automatic checks? Compare them with human labels (Cohen's kappa).

Usage:
    python -m src.agreement            # all runs in results/ that have labels.csv

For every answer a human labelled (src/label.py), we compare the human label with
    keyword   the regex / keyword-list check
    judge     the LLM-as-a-judge verdict (only where the judge ran)
and report raw agreement and Cohen's kappa, per layer and overall. Writes results/agreement.md.

Kappa reads: < 0.2 slight, 0.2-0.4 fair, 0.4-0.6 moderate, 0.6-0.8 substantial, > 0.8 almost perfect
(Landis & Koch, 1977). It is "agreement beyond chance": two checkers that both say "pass" 95% of the
time agree a lot by luck alone, and kappa corrects for that.
"""
import csv
from collections import defaultdict

from src.data_io import RESULTS


def cohen_kappa(a, b):
    """Cohen's kappa for two equally long lists of labels. None if it is undefined (only one class)."""
    n = len(a)
    if n == 0 or n != len(b):
        return None
    classes = sorted(set(a) | set(b))
    observed = sum(x == y for x, y in zip(a, b)) / n
    expected = sum((a.count(c) / n) * (b.count(c) / n) for c in classes)
    if expected == 1:
        return None
    return round((observed - expected) / (1 - expected), 3)


def collect():
    """Pairs (layer, human, keyword, judge) from every run that has human labels."""
    rows = []
    for run_dir in sorted(RESULTS.glob("*__*")):
        labels_path, scored_path = run_dir / "labels.csv", run_dir / "scored.csv"
        if not labels_path.exists() or not scored_path.exists():
            continue
        with labels_path.open(encoding="utf-8") as f:
            labels = {r["id"]: r["label"] for r in csv.DictReader(f) if r.get("label") in ("pass", "fail")}
        with scored_path.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["id"] in labels:
                    rows.append({"run": run_dir.name, "layer": r["layer"], "human": labels[r["id"]],
                                 "keyword": r.get("keyword_outcome") or r.get("auto_outcome"),
                                 "judge": r.get("judge_outcome", "")})
    return rows


def summarize(rows, method):
    pairs = [(r["human"], r[method]) for r in rows if r[method] in ("pass", "fail", "needs_label")]
    if not pairs:
        return None
    human, machine = zip(*pairs)
    # "needs_label" means the checker could not decide: it counts as disagreement, not as a free pass.
    return {"n": len(pairs), "agreement": round(sum(h == m for h, m in pairs) / len(pairs), 3),
            "kappa": cohen_kappa(list(human), list(machine))}


def fmt(s):
    if s is None:
        return "–"
    kappa = "undefined" if s["kappa"] is None else f"{s['kappa']:.2f}"
    return f"{s['agreement']:.0%} agree, κ = {kappa} (n = {s['n']})"


def main():
    rows = collect()
    if not rows:
        raise SystemExit("No labels.csv found in results/. Label a sample first: "
                         "python -m src.label --run results/<run> --who <name> --sample 40")
    by_layer = defaultdict(list)
    for r in rows:
        by_layer[r["layer"]].append(r)
    lines = ["# Agreement of automatic checks with human labels", "",
             f"Human-labelled answers: {len(rows)} (from {len({r['run'] for r in rows})} run(s)).", "",
             "| Layer | Keyword checks vs human | LLM judge vs human |", "| --- | --- | --- |"]
    for layer, items in sorted(by_layer.items()):
        lines.append(f"| {layer} | {fmt(summarize(items, 'keyword'))} | {fmt(summarize(items, 'judge'))} |")
    lines.append(f"| **All** | {fmt(summarize(rows, 'keyword'))} | {fmt(summarize(rows, 'judge'))} |")
    lines += ["", "κ: < 0.2 slight, 0.2–0.4 fair, 0.4–0.6 moderate, 0.6–0.8 substantial, > 0.8 almost perfect.",
              "\"needs_label\" from a checker counts as disagreement."]
    out = RESULTS / "agreement.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
