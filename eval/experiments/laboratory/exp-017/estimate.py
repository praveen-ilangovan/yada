"""Experiment 017: the estimated runtime of the matrix, from measured local performance.

    uv run python eval/experiments/laboratory/exp-017/estimate.py

**qwen3.8-27b's session times per question, for conditions A and B (``BASE``); C is A times ``WEB``:**
- W3 is measured: Experiment 015 C (condition A), 1,755 s; Experiment 016's RLM session (condition B), 2,845 s.
- The register questions scale from Experiments 005 and 006 (qwen3.8-27b on the same register: 78 s for the ID
  sequence; 356 to 668 s for the open review), allowing for 100 responses and the larger instructions.
- The other questions are judged from their evidence (how many passages, how spread) against W3. These are
  assumptions, stated as such.

**Each model's time relative to qwen3.8-27b (``RATIO``):** measured over whole sessions on the same tasks
(Experiments 005 and 010 to 013, sums per model). It includes how the models behave (gemma4-31b tends to use its whole
budget; gpt-oss-20b often ends early on a malformed tool call), not only their speed.

**Overhead:** container start, the RLM context load, artefact archiving, and the replay of every root request to
verify truncation: 10% (Experiment 016: setup 1 to 2 s; replays mostly hit the prompt cache).

**Range:** 0.6x to 2x of the central figure. The upper end is an RLM that decomposes, as the paper describes: each
sub-call evicts the root's cached prompt, which must then be read again (Experiment 016's last iteration: 506 s).

Writes ``estimate.json``.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

BASE = {  # minutes, qwen3.8-27b: (A, B), with where the figure comes from
    "S10": (12, 15, "Exp 005/006: open review of the register, 356-668 s at up to 20 responses"),
    "S3": (5, 6, "Exp 005: 78 s for a whole-register computation, at most a few responses more"),
    "W3": (29, 47, "measured: Exp 015 C 1,755 s; Exp 016 RLM 2,845 s"),
    "C8": (8, 10, "assumed: one section, found by keyword"),
}
RATIO = {  # session time relative to qwen3.8-27b, measured (sums of whole sessions on the same tasks)
    "qwen3.6-35b-a3b": (0.25, "Exp 005 0.19, Exp 010 0.51, Exp 011 0.26, Exp 012 0.30, Exp 013 0.17"),
    "gpt-oss-20b": (
        0.30,
        "Exp 005 0.29, Exp 010 0.23, Exp 011 0.20, Exp 012 0.30; often ends early (malformed tool calls)",
    ),
    "gemma4-31b": (1.20, "Exp 005 0.89, Exp 010 2.26, Exp 011 2.08, Exp 012 1.19, Exp 013 0.71 (median 1.19)"),
    "qwen3.8-27b": (1.00, "the reference"),
}
OVERHEAD = 0.10
WEB = 1.25  # condition C against A: assumed (web calls, longer prompts with page text); nothing is measured
RANGE = (0.6, 2.0)


def main() -> None:
    questions = [q["id"] for q in json.loads((HERE / "questions.json").read_text(encoding="utf-8"))["questions"]]
    rows, total = [], 0.0
    for question in questions:
        a, b, source = BASE[question]
        c = a * WEB
        per_model = {m: round((a + b + c) * r * (1 + OVERHEAD), 1) for m, (r, _) in RATIO.items()}
        minutes = sum(per_model.values())
        total += minutes
        rows.append({"question": question, "qwen3.8_minutes": {"A": a, "B": b, "C": round(c, 1)}, "basis": source,
                     "minutes_by_model": per_model, "minutes": round(minutes, 1),
                     "cumulative_hours": round(total / 60, 2)})  # fmt: skip
    by_model = {m: round(sum(r["minutes_by_model"][m] for r in rows) / 60, 2) for m in RATIO}
    result = {
        "sessions": len(questions) * len(RATIO) * 3,
        "central_hours": round(total / 60, 1),
        "range_hours": [round(total / 60 * f, 1) for f in RANGE],
        "hours_by_model": by_model,
        "by_question": rows,
        "ratios": {m: {"ratio": r, "measured": s} for m, (r, s) in RATIO.items()},
        "overhead": OVERHEAD,
        "web_factor": WEB,
    }
    (HERE / "estimate.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: result[k] for k in ("sessions", "central_hours", "range_hours", "hours_by_model")}))
    for row in rows:
        print(f"{row['question']:4} {row['minutes']:6.0f} min  cumulative {row['cumulative_hours']:5.1f} h")


if __name__ == "__main__":
    main()
