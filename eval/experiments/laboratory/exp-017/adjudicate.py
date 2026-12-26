"""Experiment 017: the reviewers' adjudication (2026-12-26), applied to the blind judges' scores.

    uv run python eval/experiments/laboratory/exp-017/adjudicate.py runs/eval-001

Reads ``runs/eval-001/scores.json`` (``score.py``'s output, the judges' own scores, which are kept unchanged) and
``adjudication.json`` (the decisions, their rationale, and the assessment of S10's additional findings).

**What it applies:**
- **S10:** each listed judge's S10-b is replaced by the adjudicated value. That judge's weighted score is recomputed:
  the mean of the components over 2, with equal weights, as both judges scored S10.
- **W3** (qwen3.6-35b-a3b, C): the session's correctness and grounding take the adjudicated values. Its component
  score is unchanged.

**Writes ``runs/eval-001/scores-adjudicated.json``:**
- per session: the original judges' entries, the adjudicated entries, the score and, for W3 and C8, the hybrid
  dimensions and answer quality (the rubric's weights);
- summaries by condition and by model, with and without gpt-oss-20b;
- the supplementary condition B view, without the three parser-cut answers.

The original end-to-end results stay canonical, and ``scores.json`` is never modified.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from statistics import mean
from typing import Any

HERE = Path(__file__).resolve().parent
WEIGHTS = {"correctness": 0.30, "completeness": 0.25, "grounding": 0.25, "reasoning": 0.15, "clarity": 0.05}
MODELS = ["qwen3.6-35b-a3b", "gpt-oss-20b", "gemma4-31b", "qwen3.8-27b"]
CUT = {"C8--qwen3.6-35b-a3b--B", "C8--qwen3.8-27b--B", "W3--qwen3.6-35b-a3b--B"}  # cut at the first ")"


def quality(hybrid: dict[str, float]) -> float:
    return round(sum(WEIGHTS[d] * hybrid[d] for d in WEIGHTS) / 4, 3)


def summary(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    answered = [s for s in sessions if s["answered"]]
    return {
        "sessions": len(sessions),
        "answered": len(answered),
        "answered_mean": round(mean(s["score"] for s in answered), 3) if answered else None,
        "end_to_end_mean": round(sum(s.get("score", 0.0) for s in sessions) / len(sessions), 3) if sessions else None,
    }


def adjudicate(scores: dict[str, Any], decisions: dict[str, Any]) -> dict[str, Any]:
    sessions = copy.deepcopy(scores["sessions"])
    for entry in sessions.values():
        entry["original_judges"] = copy.deepcopy(entry.get("judges"))
        entry["adjudicated"] = []
    for change in decisions["S10"]["applied"]:
        entry = sessions[change["session"]]
        judge = entry["judges"][change["judge"] - 1]
        if judge["components"][change["component"]] != change["original"]:
            raise SystemExit(f"{change['session']}: the judge's score is not the recorded original")
        judge["components"][change["component"]] = change["adjudicated"]
        judge["weighted_score"] = round(mean(judge["components"].values()) / 2, 4)
        entry["score"] = round(mean(float(j["weighted_score"]) for j in entry["judges"]), 3)
        entry["adjudicated"].append(change)
    w3 = decisions["W3"]
    entry = sessions[w3["session"]]
    for change in w3["applied"]:
        if sorted(j["hybrid"][change["dimension"]] for j in entry["judges"]) != sorted(change["original"]):
            raise SystemExit(f"{w3['session']}: the judges' {change['dimension']} is not the recorded original")
        entry["hybrid"][change["dimension"]] = change["adjudicated"]
        entry["adjudicated"].append(change)
    for entry in sessions.values():
        if entry.get("hybrid"):
            entry["quality"] = quality(entry["hybrid"])
    every = list(sessions.values())
    working = [s for s in every if s["model"] != "gpt-oss-20b"]
    return {
        "adjudication": "adjudication.json (2026-12-26); original judges' scores in scores.json, unchanged",
        "sessions": sessions,
        "by_condition": {c: summary([s for s in every if s["condition"] == c]) for c in "ABC"},
        "by_condition_without_gpt_oss": {c: summary([s for s in working if s["condition"] == c]) for c in "ABC"},
        "by_model": {m: summary([s for s in every if s["model"] == m]) for m in MODELS},
        "supplementary_B_without_parser_cut": {
            "label": "SUPPLEMENTARY, not canonical: condition B without the three answers cut at the first ')' by the "
            "vendored FINAL(...) parser (removed from the denominator, not rescored; their intended full answers were "
            "never judged). The original end-to-end results remain canonical.",
            "excluded": sorted(CUT),
            "all_models": summary([s for s in every if s["condition"] == "B" and s["id"] not in CUT]),
            "without_gpt_oss": summary([s for s in working if s["condition"] == "B" and s["id"] not in CUT]),
        },
    }


def main() -> None:
    out = HERE / sys.argv[1]
    scores = json.loads((out / "scores.json").read_text(encoding="utf-8"))
    for key, entry in scores["sessions"].items():
        entry["id"] = key
    decisions = json.loads((HERE / "adjudication.json").read_text(encoding="utf-8"))["decisions"]
    result = adjudicate(scores, decisions)
    (out / "scores-adjudicated.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    for question in ("S10", "S3", "W3", "C8"):
        print(question)
        for model in MODELS:
            cells = [result["sessions"][f"{question}--{model}--{c}"].get("score") for c in "ABC"]
            print("  ", model.ljust(18), "  ".join("  -  " if v is None else f"{v:.2f}" for v in cells))
    for name in ("by_condition", "by_condition_without_gpt_oss", "by_model", "supplementary_B_without_parser_cut"):
        print(name, json.dumps(result[name]))


if __name__ == "__main__":
    main()
