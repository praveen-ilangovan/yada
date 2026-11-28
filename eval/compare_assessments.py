"""Compare judges' assessments of a hybrid evaluation package (``eval/build_evaluation_package.py``).

From each judge's sheet (``assessments/<judge>.csv``): per answer, completeness from the core marks and answer quality
(rubric 2.3); per dimension, the judges' agreement (exact, within one point, mean difference) and the answers that go
to adjudication (a difference of more than one point on any dimension, rubric 2.4). An answer whose core marks are
incomplete is compared on the dimensions it has; its completeness and quality are left out.

With ``--unseal`` (only once every sheet is final), it opens ``sealed/key.json`` and adds each run's mean answer
quality per judge beside its original score (run-004 rubric, ``results/<run>/scores.json``; "—" for a run not scored
by it).

    uv run python eval/compare_assessments.py PACKAGE JUDGE JUDGE [--unseal]
"""

import argparse
import csv
import json
from itertools import combinations
from pathlib import Path
from statistics import mean
from typing import Any

DIMENSIONS = ("correctness", "completeness", "grounding", "reasoning", "clarity")
WEIGHTS = {"correctness": 0.30, "completeness": 0.25, "grounding": 0.25, "reasoning": 0.15, "clarity": 0.05}
CREDIT = {"met": 1.0, "partial": 0.5, "missing": 0.0}


def completeness(row: dict[str, str]) -> int | None:
    """Rubric 2.3: from the core marks; ``None`` if any is missing or unknown."""
    n = int(row["core_count"])
    marks = [row.get(f"core_{i}", "").strip() for i in range(1, n + 1)]
    if not all(m in CREDIT for m in marks):
        return None
    r = sum(CREDIT[m] for m in marks) / n
    return 4 if r == 1 else 3 if r >= 0.75 else 2 if r >= 0.5 else 1 if r >= 0.25 else 0


def scored(row: dict[str, str]) -> dict[str, Any]:
    gate = row.get("gate", "").strip()
    out: dict[str, Any] = {"gate": gate}
    for dimension in ("correctness", "grounding", "reasoning", "clarity"):
        value = row[dimension].strip()
        out[dimension] = int(value) if value.isdigit() else None
    out["completeness"] = completeness(row)
    if gate == "fail":
        out["quality"] = 0.0
    elif gate in ("", "n/a", "pass") and not (row["question"] == "U4" and gate != "pass"):
        values = [out[d] for d in DIMENSIONS]
        out["quality"] = (
            round(sum(WEIGHTS[d] * out[d] for d in DIMENSIONS) / 4, 4) if all(v is not None for v in values) else None
        )
    else:
        out["quality"] = None
    return out


def load(package: Path, judge: str) -> dict[str, dict[str, Any]]:
    rows = csv.DictReader((package / "assessments" / f"{judge}.csv").open())
    return {row["item"]: {"question": row["question"], **scored(row)} for row in rows}


def agreement(a: list[int], b: list[int]) -> str:
    if not a:
        return "| — | — | — |"
    diffs = [x - y for x, y in zip(a, b, strict=True)]
    exact = sum(d == 0 for d in diffs) / len(diffs)
    within = sum(abs(d) <= 1 for d in diffs) / len(diffs)
    return f"| {len(diffs)} | {exact:.0%} / {within:.0%} | {mean(diffs):+.2f} |"


def report(package: Path, judges: list[str], unseal: bool) -> str:
    sheets = {j: load(package, j) for j in judges}
    items = sorted(next(iter(sheets.values())))
    lines = [f"# Assessment comparison: {', '.join(judges)}", ""]
    for a, b in combinations(judges, 2):
        lines += [
            f"## {a} and {b}: agreement",
            "",
            f"Mean difference is {a} minus {b}. Answers whose core marks are incomplete are left out of completeness.",
            "",
            "| Dimension | Answers | Exact / within 1 | Mean difference |",
            "|---|---|---|---|",
        ]
        for d in DIMENSIONS:
            pairs = [(sheets[a][i][d], sheets[b][i][d]) for i in items]
            pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
            lines.append(f"| {d} " + agreement([x for x, _ in pairs], [y for _, y in pairs]))
        quality = [(sheets[a][i]["quality"], sheets[b][i]["quality"]) for i in items]
        quality = [(x, y) for x, y in quality if x is not None and y is not None]
        if quality:
            lines.append(f"| answer quality | {len(quality)} | — | {mean(x - y for x, y in quality):+.3f} |")
        lines += ["", "### Means by question", "", f"| Question | Dimension | {a} | {b} |", "|---|---|---|---|"]
        for q in sorted({sheets[a][i]["question"] for i in items}):
            for d in (*DIMENSIONS, "quality"):
                xs = [sheets[a][i][d] for i in items if sheets[a][i]["question"] == q]
                ys = [sheets[b][i][d] for i in items if sheets[b][i]["question"] == q]
                if all(v is not None for v in xs + ys):
                    lines.append(f"| {q} | {d} | {mean(xs):.2f} | {mean(ys):.2f} |")
        lines += ["", "### For adjudication (a difference of more than 1 on any dimension)", ""]
        flagged = []
        for i in items:
            gaps = {
                d: (sheets[a][i][d], sheets[b][i][d])
                for d in DIMENSIONS
                if sheets[a][i][d] is not None
                and sheets[b][i][d] is not None
                and abs(sheets[a][i][d] - sheets[b][i][d]) > 1
            }
            if gaps:
                flagged.append(f"- {i}: " + "; ".join(f"{d} {x} vs {y}" for d, (x, y) in gaps.items()))
        lines += flagged or ["None."]
        lines.append("")
    if unseal:
        key = json.loads((package / "sealed" / "key.json").read_text())["items"]
        runs = sorted({v["run"] for v in key.values()})
        header = " | ".join(judges)
        lines += [
            "## By run (unsealed)",
            "",
            f"| Run | Answers | {header} | Original (run-004 rubric) |",
            "|---|---|---" + "|---" * len(judges) + "|",
        ]
        for run in runs:
            mine = [i for i, v in key.items() if v["run"] == run]
            cells = []
            for j in judges:
                qs = [sheets[j][i]["quality"] for i in mine]
                cells.append(f"{mean(qs):.3f}" if all(q is not None for q in qs) else "—")
            original = [key[i]["original_score"] for i in mine]
            scored = f"{mean(original):.3f}" if all(o is not None for o in original) else "—"
            lines.append(f"| {run} | {len(mine)} | " + " | ".join(cells) + f" | {scored} |")
        lines += ["", "Means are over submitted answers only (quality of submitted answers).", ""]
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("package", type=Path)
    parser.add_argument("judges", nargs="+")
    parser.add_argument("--unseal", action="store_true", help="add per-run results from the sealed key")
    options = parser.parse_args()
    print(report(options.package, options.judges, options.unseal))


if __name__ == "__main__":
    main()
