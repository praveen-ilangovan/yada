"""Experiment 014's measures from the local traces, with Experiment 013's qwen3.8-27b session as condition A.

    uv run python eval/experiments/laboratory/exp-014/analyse.py runs/eval-001

**Writes ``summary.json``** (committed). For each condition, Experiment 013's measures (``../exp-013/analyse.py``:
counts, tokens, time, commands, the context summary, evidence acquisition), and:
- **``budget_mentions``:** the responses whose reasoning or text mentions the budget ("budget", "remaining", "responses
  left", "responses used", or "last response");
- **``empty_results``:** commands whose stdout was empty;
- **``longest_empty_run``:** the longest run of consecutive responses in which every command's stdout was empty or
  under 100 bytes. This approximates persistence with unsuccessful searches; it is checked by reading.

**Writes ``transcript.md``** (local only).
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("exp013_analyse", HERE.parent / "exp-013" / "analyse.py")
assert _spec and _spec.loader
exp013 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp013)

BASELINE = HERE.parent / "exp-013" / "runs" / "eval-001" / "runs.jsonl"
MENTION = re.compile(r"budget|remaining|responses? left|responses? used|last response", re.IGNORECASE)
SMALL = 100  # bytes of stdout below which a search is counted as unproductive


def behaviour(run: dict[str, Any]) -> dict[str, Any]:
    mentions = [s["number"] for s in run["steps"] if MENTION.search(f"{s['reasoning'] or ''} {s['text'] or ''}")]
    commands = [c for s in run["steps"] for c in s["commands"]]
    longest = current = 0
    for step in run["steps"]:
        unproductive = bool(step["commands"]) and all(c["stdout_bytes"] < SMALL for c in step["commands"])
        current = current + 1 if unproductive else 0
        longest = max(longest, current)
    return {
        "budget_mentions": mentions,
        "empty_results": sum(1 for c in commands if c["stdout_bytes"] == 0),
        "longest_empty_run": longest,
    }


def main() -> None:
    out = HERE / sys.argv[1]
    evidence = json.loads(exp013.GROUND_TRUTH.read_text(encoding="utf-8"))["evidence"]
    baseline = next(
        json.loads(line)
        for line in BASELINE.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["profile"] == "qwen3.8-27b"
    )
    baseline |= {"condition": "A", "max_steps": 20, "budget_disclosed": False}
    runs = [baseline] + [json.loads(line) for line in (out / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    summaries = []
    for run in runs:
        entry = {key: run[key] for key in ("condition", "max_steps", "budget_disclosed")}
        entry |= exp013.summary(run, evidence) | behaviour(run) | {"answer": run["answer"]}
        summaries.append(entry)
    (out / "summary.json").write_text(json.dumps(summaries, indent=1) + "\n")
    (out / "transcript.md").write_text(
        "\n\n".join(f"# Condition {r['condition']}\n\n" + exp013.transcript(r) for r in runs), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
