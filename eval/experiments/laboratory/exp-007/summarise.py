"""Summaries of an Experiment 007 evaluation (``<out>/runs.jsonl``), per condition.

    uv run python eval/experiments/laboratory/exp-007/summarise.py runs/eval-001

Experiment 004's per-run summary and transcript, plus:
- ``condition``;
- separate planning, investigation and combined metrics (responses, tokens, time);
- the plan, unmodified.

Writes ``<out>/summary.json``, ``<out>/transcript.md`` and ``<out>/plans.md``. The plans file holds each plan's text and
reasoning in full, as returned. Nothing is judged here.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("exp004_summarise", HERE.parent / "exp-004" / "summarise.py")
assert _spec and _spec.loader
exp004 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp004)


def _sum(*values: int | None) -> int | None:
    present = [v for v in values if v is not None]
    return sum(present) if present else None


def summary(run: dict[str, Any]) -> dict[str, Any]:
    base = exp004.summary(run)
    plan = run.get("plan")
    planning = None
    if plan:
        planning = {
            "stop": plan["stop"],
            "input_tokens": plan["usage"]["input_tokens"],
            "output_tokens": plan["usage"]["output_tokens"],
            "seconds": round(plan["model_seconds"], 1),
        }
    investigation = {
        "responses": base["responses"],
        "input_tokens": base["input_tokens"],
        "output_tokens": base["output_tokens"],
        "seconds": base["seconds"],
    }
    combined = {
        "responses": base["responses"] + (1 if plan else 0),
        "input_tokens": _sum(base["input_tokens"], planning["input_tokens"] if planning else None),
        "output_tokens": _sum(base["output_tokens"], planning["output_tokens"] if planning else None),
        "seconds": round(base["seconds"] + (plan["model_seconds"] if plan else 0.0), 1),
    }
    return {
        "condition": run["condition"],
        **base,
        "planning": planning,
        "investigation": investigation,
        "combined": combined,
    }


def plans(runs: list[dict[str, Any]]) -> str:
    lines = ["# Experiment 007 plans, unmodified", ""]
    for run in runs:
        if not run.get("plan"):
            continue
        plan = run["plan"]
        lines += [
            f"## {exp004.profile(run)}",
            "",
            f"stop: {plan['stop']} · {plan['model_seconds']:.1f} s · "
            f"{plan['usage']['input_tokens']} input, {plan['usage']['output_tokens']} output tokens",
            "",
            "### Plan",
            "",
            plan["text"] or "(empty)",
            "",
            "### Reasoning",
            "",
            plan["reasoning"] or "(none returned)",
            "",
            "---",
            "",
        ]
    return "\n".join(lines)


def main() -> None:
    folder = HERE / sys.argv[1]
    runs = [json.loads(line) for line in (folder / "runs.jsonl").read_text().splitlines() if line.strip()]
    summaries = [summary(r) for r in runs]
    (folder / "summary.json").write_text(json.dumps(summaries, indent=1) + "\n")
    (folder / "transcript.md").write_text(
        "# Experiment 007 transcripts\n\n"
        + "\n".join(f"**Condition: {r['condition']}**\n\n" + exp004.transcript(r) for r in runs)
    )
    (folder / "plans.md").write_text(plans(runs))
    for s in summaries:
        print(
            f"{s['profile']:16} {s['condition']:9} {s['outcome']:10} investigation {s['investigation']}"
            f" planning {s['planning']}"
        )


if __name__ == "__main__":
    main()
