"""Analyse a hybrid evaluation once every sheet is final: unseal the key and compare the judges with each other and
with the runs' original scores. Prints JSON (the comparison report is written from it).

Per answer and judge: the five dimensions and answer quality (rubric 2.3). Per run: completion rate, quality of
submitted answers, end-to-end quality (an unsubmitted question counts 0) and the original score (run-004 rubric, the
mean over its five questions; ``null`` for a run not scored by it, which has no ``scores.json``, and then no run's
original scores enter the rank correlations). Agreement per pair of judges and dimension (exact, within 1, mean
difference), Spearman correlation of answer quality, and run rankings. ``--exclude JUDGE:DIMENSION:ITEM,...`` drops
scores from a judge's sheet for a sensitivity analysis: an answer missing a dimension is scored on the others, their
weights rescaled.

    uv run python eval/analyse_hybrid_evaluation.py PACKAGE JUDGE [JUDGE ...] [--exclude ...]
"""

import argparse
import csv
import json
from itertools import combinations
from pathlib import Path
from statistics import mean
from typing import Any

BENCHMARK = Path(__file__).resolve().parent / "corpus" / "benchmark"
DIMENSIONS = ("correctness", "completeness", "grounding", "reasoning", "clarity")
WEIGHTS = {"correctness": 0.30, "completeness": 0.25, "grounding": 0.25, "reasoning": 0.15, "clarity": 0.05}
CREDIT = {"met": 1.0, "partial": 0.5, "missing": 0.0}
QUESTIONS = ("W3", "R4", "M4", "X3", "U4")
"""The questions of packages built before the package named them (``sealed/key.json``'s ``questions``)."""


def completeness(row: dict[str, str]) -> int:
    n = int(row["core_count"])
    r = sum(CREDIT[row[f"core_{i}"].strip()] for i in range(1, n + 1)) / n
    return 4 if r == 1 else 3 if r >= 0.75 else 2 if r >= 0.5 else 1 if r >= 0.25 else 0


def quality(scores: dict[str, int | None], gate: str) -> float:
    if gate == "fail":
        return 0.0
    present = {d: s for d, s in scores.items() if s is not None}
    weight = sum(WEIGHTS[d] for d in present)
    return sum(WEIGHTS[d] * s for d, s in present.items()) / (4 * weight)


def load(package: Path, judge: str, excluded: set[tuple[str, str]]) -> dict[str, dict[str, Any]]:
    out = {}
    for row in csv.DictReader((package / "assessments" / f"{judge}.csv").open()):
        scores: dict[str, int | None] = {d: int(row[d]) for d in ("correctness", "grounding", "reasoning", "clarity")}
        scores["completeness"] = completeness(row)
        for dimension, item in excluded:
            if item == row["item"]:
                scores[dimension] = None
        out[row["item"]] = {"scores": scores, "quality": quality(scores, row["gate"]), "question": row["question"]}
    return out


def _mean(values: list[int | None]) -> float | None:
    """The mean of the scores present; ``None`` when every one is excluded."""
    present = [v for v in values if v is not None]
    return mean(present) if present else None


def ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    result = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            result[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return result


def spearman(a: list[float], b: list[float]) -> float:
    ra, rb = ranks(a), ranks(b)
    ma, mb = mean(ra), mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb, strict=True))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else float("nan")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("package", type=Path)
    parser.add_argument("judges", nargs="+")
    parser.add_argument("--exclude", default="", help="JUDGE:DIMENSION:ITEM,...")
    options = parser.parse_args()
    excluded: dict[str, set[tuple[str, str]]] = {}
    for entry in filter(None, options.exclude.split(",")):
        judge, dimension, item = entry.split(":")
        excluded.setdefault(judge, set()).add((dimension, item))

    sealed = json.loads((options.package / "sealed" / "key.json").read_text())
    key = sealed["items"]
    questions = tuple(sealed.get("questions", QUESTIONS))
    sheets = {j: load(options.package, j, excluded.get(j, set())) for j in options.judges}
    items = sorted(key)
    runs = sorted({v["run"] for v in key.values()})

    per_run: dict[str, Any] = {}
    for run in runs:
        summary = json.loads((BENCHMARK / "results" / run / "run.json").read_text())
        scored = BENCHMARK / "results" / run / "scores.json"  # run-004 rubric scores: only the runs scored by it
        original = json.loads(scored.read_text())["questions"] if scored.exists() else None
        mine = {key[i]["question"]: i for i in items if key[i]["run"] == run}
        model = next(key[i]["model"] for i in mine.values()).split("@")[0]
        entry: dict[str, Any] = {
            "model": model,
            "submitted": len(mine),
            "unsubmitted": [q for q in questions if q not in mine],
            "statuses": {q: summary["questions"].get(q, {}).get("status") for q in questions},
            "original": {q: original[q]["score"] for q in questions if q in original} if original is not None else None,
        }
        entry["original_mean"] = mean(entry["original"].values()) if entry["original"] is not None else None
        for j in options.judges:
            per_q = {q: (sheets[j][mine[q]]["quality"] if q in mine else None) for q in questions}
            submitted = [v for v in per_q.values() if v is not None]
            entry[j] = {
                "per_question": per_q,
                "submitted_mean": mean(submitted),
                "end_to_end": sum(submitted) / len(questions),
                "dimensions": {d: _mean([sheets[j][mine[q]]["scores"][d] for q in mine]) for d in DIMENSIONS},
            }
        entry["judges_mean_end_to_end"] = mean(entry[j]["end_to_end"] for j in options.judges)
        entry["judges_mean_submitted"] = mean(entry[j]["submitted_mean"] for j in options.judges)
        per_run[run] = entry

    agreement: dict[str, Any] = {}
    for a, b in combinations(options.judges, 2):
        pair: dict[str, Any] = {}
        for d in DIMENSIONS:
            pairs = [(sheets[a][i]["scores"][d], sheets[b][i]["scores"][d]) for i in items]
            pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
            diffs = [x - y for x, y in pairs]
            pair[d] = {
                "n": len(diffs),
                "exact": sum(x == 0 for x in diffs) / len(diffs),
                "within_1": sum(abs(x) <= 1 for x in diffs) / len(diffs),
                "mean_diff": mean(diffs),
            }
        qa = [sheets[a][i]["quality"] for i in items]
        qb = [sheets[b][i]["quality"] for i in items]
        pair["quality"] = {
            "spearman": spearman(qa, qb),
            "mean_abs_diff": mean(abs(x - y) for x, y in zip(qa, qb, strict=True)),
            "mean_diff": mean(x - y for x, y in zip(qa, qb, strict=True)),
        }
        pair["adjudication"] = [
            {
                "item": i,
                "gaps": {
                    d: [sheets[a][i]["scores"][d], sheets[b][i]["scores"][d]]
                    for d in DIMENSIONS
                    if None not in (sheets[a][i]["scores"][d], sheets[b][i]["scores"][d])
                    and abs(sheets[a][i]["scores"][d] - sheets[b][i]["scores"][d]) > 1
                },
            }
            for i in items
        ]
        pair["adjudication"] = [x for x in pair["adjudication"] if x["gaps"]]
        agreement[f"{a}~{b}"] = pair

    originals = [per_run[r]["original_mean"] for r in runs]
    end_to_end = {"original": originals} if None not in originals else {}
    for j in options.judges:
        end_to_end[j] = [per_run[r][j]["end_to_end"] for r in runs]
    rank_corr = {f"{a}~{b}": spearman(end_to_end[a], end_to_end[b]) for a, b in combinations(list(end_to_end), 2)}

    per_question = {
        q: {j: mean(sheets[j][i]["quality"] for i in items if key[i]["question"] == q) for j in options.judges}
        for q in questions
    }
    per_dimension = {
        j: {d: mean(s["scores"][d] for s in sheets[j].values() if s["scores"][d] is not None) for d in DIMENSIONS}
        for j in options.judges
    }
    items_out = {
        i: {
            "run": key[i]["run"],
            "original": key[i]["original_score"],
            **{j: {"quality": sheets[j][i]["quality"], **sheets[j][i]["scores"]} for j in options.judges},
        }
        for i in items
    }
    print(
        json.dumps(
            {
                "runs": per_run,
                "agreement": agreement,
                "run_rank_correlation": rank_corr,
                "per_question": per_question,
                "per_dimension": per_dimension,
                "items": items_out,
                "excluded": {j: sorted(f"{d}:{i}" for d, i in v) for j, v in excluded.items()},
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
