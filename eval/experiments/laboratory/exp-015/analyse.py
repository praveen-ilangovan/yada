"""Experiment 015's measures from the local traces, with Experiment 014's condition C as arm A (the baseline).

    uv run python eval/experiments/laboratory/exp-015/analyse.py runs/eval-001

**Writes ``summary.json``** (committed). For each arm, Experiment 013's measures (``../exp-013/analyse.py``: counts,
tokens, time, commands, the context summary and evidence acquisition), plus:
- **uptake:**
  - calls per tool;
  - ``python`` statuses;
  - when the skill was first read (a ``bash`` command naming ``/skills``);
- **``llm_query``:**
  - calls, outcomes, prompt sizes, and input and output tokens;
  - the most calls made by one ``python`` execution;
  - time;
- **evidence by reader:** for each W3 passage, the responses in which:
  - it was shown to the investigator (a tool result, ``acquired``, as in Experiment 013);
  - it was in an ``llm_query`` prompt (read by the sub-model);
  - it was in an ``llm_query`` reply (relayed by the sub-model).

**Writes ``transcript.md``** (local only): each arm's responses, commands, results, ``llm_query`` calls and answer.

**Inputs:** the prompts and replies from ``subcalls.jsonl`` (local only); the committed summary keeps response numbers
and IDs, not text.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("exp013_analyse", HERE.parent / "exp-013" / "analyse.py")
assert _spec and _spec.loader
exp013 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp013)

BASELINE = HERE.parent / "exp-014" / "runs" / "eval-001" / "runs.jsonl"


def by_reader(subcalls: list[dict[str, Any]], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for item in evidence:
        quote = exp013.normal(item["quote"])
        read = [c["response"] for c in subcalls if quote in exp013.normal(c.get("prompt") or "")]
        relayed = [c["response"] for c in subcalls if quote in exp013.normal(c.get("reply") or "")]
        found[item["id"]] = {"read_by_submodel": sorted(set(read)), "relayed_by_submodel": sorted(set(relayed))}
    return found


def summary(run: dict[str, Any], subcalls: list[dict[str, Any]], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    commands = [c for s in run["steps"] for c in s["commands"]]
    skill_read = [s["number"] for s in run["steps"] for c in s["commands"]
                  if c.get("tool", "bash") == "bash" and "/skills" in str(c["arguments"].get("command"))]  # fmt: skip
    per_execution = Counter(c["execution"] for c in subcalls)
    entry = {key: run.get(key) for key in ("arm", "max_steps", "skills", "kernel_restarts", "python_seconds")}
    entry |= exp013.summary(run, evidence)
    entry |= {
        "tool_calls_by_tool": dict(Counter(c.get("tool", "bash") for c in commands)),
        "python_statuses": dict(Counter(c.get("status") for c in commands if c.get("tool") == "python")),
        "skill_first_read": skill_read[0] if skill_read else None,
        "llm_query": {
            "calls": len(subcalls),
            "outcomes": dict(Counter(c["outcome"] for c in subcalls)),
            "prompt_chars": [c["prompt_chars"] for c in subcalls],
            "input_tokens": sum(c.get("input_tokens") or 0 for c in subcalls),
            "output_tokens": sum(c.get("output_tokens") or 0 for c in subcalls),
            "seconds": round(sum(c.get("seconds") or 0 for c in subcalls), 1),
            "most_in_one_execution": max(per_execution.values(), default=0),
            "responses": sorted({c["response"] for c in subcalls}),
        },
        "evidence_by_reader": by_reader(subcalls, evidence),
        "answer": run.get("answer"),
    }
    return entry


def transcript(run: dict[str, Any], subcalls: list[dict[str, Any]]) -> str:
    text = exp013.transcript(run)
    calls = ["", "## llm_query calls", ""]
    for c in subcalls:
        calls += [f"### Call {c['number']} (response {c['response']}, execution {c['execution']}): {c['outcome']}, "
                  f"{c['prompt_chars']} characters, {c.get('seconds', 0):.0f} s", "", "**Prompt (first 3,000 "
                  "characters):**", "", "```text", (c.get("prompt") or "")[:3000], "```", "", "**Reply:**", "",
                  "```text", c.get("reply") or c.get("message") or "", "```", ""]  # fmt: skip
    return text + "\n".join(calls)


def main() -> None:
    out = HERE / sys.argv[1]
    evidence = json.loads(exp013.GROUND_TRUTH.read_text(encoding="utf-8"))["evidence"]
    baseline = next(
        json.loads(line)
        for line in BASELINE.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["condition"] == "C"
    )
    baseline |= {"arm": "A", "skills": [], "kernel_restarts": None, "python_seconds": None}
    runs = [baseline] + [json.loads(line) for line in (out / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    subcalls_path = out / "subcalls.jsonl"
    all_calls = [json.loads(line) for line in subcalls_path.read_text(encoding="utf-8").splitlines()]
    summaries, transcripts = [], []
    for run in runs:
        calls = [c for c in all_calls if c["arm"] == run["arm"]]
        summaries.append(summary(run, calls, evidence))
        transcripts.append(f"# Arm {run['arm']}\n\n" + transcript(run, calls))
    (out / "summary.json").write_text(json.dumps(summaries, indent=1) + "\n")
    (out / "transcript.md").write_text("\n\n".join(transcripts), encoding="utf-8")


if __name__ == "__main__":
    main()
