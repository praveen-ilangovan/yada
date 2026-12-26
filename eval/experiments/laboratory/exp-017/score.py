"""Experiment 017: the two blind judges' scores, unblinded and combined (see ``judge.md``).

    uv run python eval/experiments/laboratory/exp-017/score.py runs/eval-001

Reads ``blind/judgements/<question>-judge{1,2}.json`` and ``blind/key.json``. For each session:
- each judge's components, weighted score and (W3, C8) hybrid dimensions; the session's score is the two judges' mean;
- **disagreements:** any component or hybrid dimension on which the judges differ by more than 1 point, for the
  reviewers to adjudicate (``judge.md`` step 5); a label one judge scored and the other did not is also listed;
- a missing answer is unanswered (no score), and counts 0 in the end-to-end mean.

Writes ``scores.json`` (per session, per question/model/condition summaries, agreement and the disagreements) and
prints the tables.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

HERE = Path(__file__).resolve().parent
QUESTIONS = ["S10", "S3", "W3", "C8"]
MODELS = ["qwen3.6-35b-a3b", "gpt-oss-20b", "gemma4-31b", "qwen3.8-27b"]
CONDITIONS = ["A", "B", "C"]
HYBRID = ["correctness", "completeness", "grounding", "reasoning", "clarity"]


def load(path: Path) -> dict[str, dict[str, Any]]:
    return {entry["label"]: entry for entry in json.loads(path.read_text(encoding="utf-8"))}


def main() -> None:
    out = HERE / sys.argv[1]
    blind = out / "blind"
    key: dict[str, str] = json.loads((blind / "key.json").read_text(encoding="utf-8"))
    answers = {a["id"]: a for a in map(json.loads, (out / "answers.jsonl").read_text(encoding="utf-8").splitlines())}
    judges = {q: [load(blind / "judgements" / f"{q}-judge{n}.json") for n in (1, 2)] for q in QUESTIONS}
    sessions: dict[str, dict[str, Any]] = {}
    disagreements: list[dict[str, Any]] = []
    agreement: dict[str, list[int]] = defaultdict(list)  # absolute differences, per measure kind
    for label, session in sorted(key.items(), key=lambda item: item[1]):
        question, model, condition = session.split("--")
        answered = bool((answers[session].get("answer") or "").strip())
        entry: dict[str, Any] = {"label": label, "question": question, "model": model, "condition": condition,
                                 "answered": answered}  # fmt: skip
        found = [j.get(label) for j in judges[question]]
        scored = [f for f in found if f is not None and not f.get("no_answer")]
        if answered and len(scored) != 2:
            disagreements.append({"session": session, "label": label, "issue": "scored by one judge only"})
        if answered and scored:
            entry["judges"] = [{k: f.get(k) for k in ("components", "weighted_score", "hybrid")} for f in scored]
            entry["score"] = round(mean(float(f["weighted_score"]) for f in scored), 3)
            if all(f.get("hybrid") for f in scored):
                entry["hybrid"] = {d: mean(f["hybrid"][d] for f in scored) for d in HYBRID}
            if len(scored) == 2:
                first, second = scored
                for name in sorted(set(first["components"]) | set(second["components"])):
                    a, b = first["components"].get(name), second["components"].get(name)
                    if a is None or b is None:
                        continue
                    agreement["components"].append(abs(a - b))
                    if abs(a - b) > 1:
                        disagreements.append({"session": session, "label": label, "measure": name, "judge1": a,
                                              "judge2": b})  # fmt: skip
                for dimension in HYBRID if first.get("hybrid") and second.get("hybrid") else []:
                    a, b = first["hybrid"][dimension], second["hybrid"][dimension]
                    agreement["hybrid"].append(abs(a - b))
                    if abs(a - b) > 1:
                        disagreements.append({"session": session, "label": label, "measure": dimension,
                                              "judge1": a, "judge2": b})  # fmt: skip
        sessions[session] = entry

    def summary(select: Any) -> dict[str, Any]:
        chosen = [s for s in sessions.values() if select(s)]
        answered = [s for s in chosen if s["answered"]]
        return {
            "sessions": len(chosen),
            "answered": len(answered),
            "answered_mean": round(mean(s["score"] for s in answered), 3) if answered else None,
            "end_to_end_mean": round(sum(s.get("score", 0.0) for s in chosen) / len(chosen), 3) if chosen else None,
        }

    by_condition = {c: summary(lambda s, c=c: s["condition"] == c) for c in CONDITIONS}
    by_model = {m: summary(lambda s, m=m: s["model"] == m) for m in MODELS}
    by_condition_without_gpt_oss = {
        c: summary(lambda s, c=c: s["condition"] == c and s["model"] != "gpt-oss-20b") for c in CONDITIONS
    }
    agree = {
        kind: {"pairs": len(diffs), "exact": sum(d == 0 for d in diffs), "within_1": sum(d <= 1 for d in diffs)}
        for kind, diffs in agreement.items()
    }
    result = {"sessions": sessions, "by_condition": by_condition, "by_model": by_model,
              "by_condition_without_gpt_oss": by_condition_without_gpt_oss, "agreement": agree,
              "disagreements": disagreements}  # fmt: skip
    (out / "scores.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")

    for question in QUESTIONS:
        print(f"\n{question}  (score: mean of two judges; - = no answer)")
        print("model".ljust(18) + "".join(c.rjust(8) for c in CONDITIONS))
        for model in MODELS:
            cells = [sessions[f"{question}--{model}--{c}"].get("score") for c in CONDITIONS]
            print(model.ljust(18) + "".join(("-" if v is None else f"{v:.2f}").rjust(8) for v in cells))
    print("\nby condition:", json.dumps(by_condition))
    print("by condition, without gpt-oss-20b:", json.dumps(by_condition_without_gpt_oss))
    print("by model:", json.dumps(by_model))
    print("agreement:", json.dumps(agree))
    print("disagreements (> 1 point):", json.dumps(disagreements, indent=1))


if __name__ == "__main__":
    main()
