"""Experiment 018: the two blind judges' scores on the pooled packages, unblinded and combined (Experiment 017's
``judge.md``).

    uv run python eval/experiments/laboratory/exp-018/score.py runs/eval-001

Reads ``blind/judgements/<question>-judge{1,2}.json`` and ``blind/key.json`` (label to ``"017/<session>"`` or
``"018/<session>"``). For each answer:
- each judge's components, weighted score and (W3, C8) hybrid dimensions;
- the answer's score, the judges' mean;
- **disagreements:** a component or hybrid dimension on which the judges differ by more than 1 point, for the
  reviewers (``judge.md`` step 5);
- a missing answer is unanswered (no score), and counts 0 in the end-to-end mean.

Experiment 017's original scores (its own ``scores.json``) are not changed. These are fresh judgements of its
condition C answers, made in the same packages as Experiment 018's, so the two can be compared under the same judges.

Writes ``scores.json`` and prints, per question, the six answers' scores by experiment and model.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

HERE = Path(__file__).resolve().parent
EXP017 = HERE.parent / "exp-017"
QUESTIONS = ["S10", "S3", "W3", "C8"]
HYBRID = ["correctness", "completeness", "grounding", "reasoning", "clarity"]


def load(path: Path) -> dict[str, dict[str, Any]]:
    return {entry["label"]: entry for entry in json.loads(path.read_text(encoding="utf-8"))}


def answered_sessions(out: Path) -> dict[str, bool]:
    answered: dict[str, bool] = {}
    for experiment, path in (("018", out / "answers.jsonl"), ("017", EXP017 / "runs" / "eval-001" / "answers.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            answered[f"{experiment}/{row['id']}"] = bool((row.get("answer") or "").strip())
    return answered


def combine(blind: Path, answered: dict[str, bool]) -> dict[str, Any]:
    key: dict[str, str] = json.loads((blind / "key.json").read_text(encoding="utf-8"))
    judges = {q: [load(blind / "judgements" / f"{q}-judge{n}.json") for n in (1, 2)] for q in QUESTIONS}
    sessions: dict[str, dict[str, Any]] = {}
    disagreements: list[dict[str, Any]] = []
    agreement: dict[str, list[int]] = defaultdict(list)
    for label, source in sorted(key.items(), key=lambda item: item[1]):
        experiment, session = source.split("/", 1)
        question, model, condition = session.split("--")
        entry: dict[str, Any] = {
            "label": label,
            "experiment": experiment,
            "question": question,
            "model": model,
            "condition": condition,
            "answered": answered[source],
        }
        scored = [f for f in (j.get(label) for j in judges[question]) if f is not None and not f.get("no_answer")]
        if entry["answered"] and len(scored) != 2:
            disagreements.append({"answer": source, "label": label, "issue": "scored by one judge only"})
        if entry["answered"] and scored:
            entry["judges"] = [{k: f.get(k) for k in ("components", "weighted_score", "hybrid")} for f in scored]
            entry["score"] = round(mean(float(f["weighted_score"]) for f in scored), 3)
            if all(f.get("hybrid") for f in scored):
                entry["hybrid"] = {d: mean(f["hybrid"][d] for f in scored) for d in HYBRID}
            if len(scored) == 2:
                first, second = scored
                pairs = [
                    (n, first["components"].get(n), second["components"].get(n))
                    for n in sorted(set(first["components"]) | set(second["components"]))
                ]
                if first.get("hybrid") and second.get("hybrid"):
                    pairs += [(d, first["hybrid"][d], second["hybrid"][d]) for d in HYBRID]
                for name, a, b in pairs:
                    if a is None or b is None:
                        continue
                    agreement["hybrid" if name in HYBRID else "components"].append(abs(a - b))
                    if abs(a - b) > 1:
                        disagreements.append(
                            {"answer": source, "label": label, "measure": name, "judge1": a, "judge2": b}
                        )
        sessions[source] = entry
    agree = {
        kind: {"pairs": len(d), "exact": sum(x == 0 for x in d), "within_1": sum(x <= 1 for x in d)}
        for kind, d in agreement.items()
    }
    return {"answers": sessions, "agreement": agree, "disagreements": disagreements}


def main() -> None:
    out = HERE / sys.argv[1]
    blind = Path(sys.argv[sys.argv.index("--blind") + 1]) if "--blind" in sys.argv else out / "blind"
    result = combine(blind, answered_sessions(out))
    (blind.parent / "scores.json" if "--blind" in sys.argv else out / "scores.json").write_text(
        json.dumps(result, indent=1) + "\n", encoding="utf-8"
    )
    for question in QUESTIONS:
        print(question)
        for _, entry in sorted(result["answers"].items()):
            if entry["question"] == question:
                score = entry.get("score")
                print(f"   {entry['experiment']} {entry['model']:18} {'-' if score is None else f'{score:.2f}'}")
    print("agreement:", json.dumps(result["agreement"]))
    print("disagreements (> 1 point):", json.dumps(result["disagreements"], indent=1))


if __name__ == "__main__":
    main()
