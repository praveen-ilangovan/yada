"""Summaries of an Experiment 008 evaluation (``<out>/runs.jsonl``): per-stage metrics and full transcripts.

    uv run python eval/experiments/laboratory/exp-008/summarise.py runs/eval-001

Writes:
- ``<out>/summary.json``: per run, its condition and round, outcome, and responses, tokens and time for each stage
  (familiarisation, planning, investigation) and combined, plus the commands of each stage and the plan's steps;
- ``<out>/transcript.md``: every run's familiarisation (each command and its result, abridged), its plan (in full) and
  its investigation (as in Experiment 004's transcripts), then the answer;
- ``<out>/plans.md``: every plan, its steps and reasoning, unmodified, and any planning-stage failure in full.

Nothing is judged here: the checks proposed, executed and unplanned, and the answers' accuracy, are judged by reading.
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


def _tokens(steps: list[dict[str, Any]], key: str) -> int:
    return sum(s["usage"][key] or 0 for s in steps)


def _stage(steps: list[dict[str, Any]], seconds: float) -> dict[str, Any]:
    return {
        "responses": len(steps),
        "input_tokens": _tokens(steps, "input_tokens"),
        "output_tokens": _tokens(steps, "output_tokens"),
        "seconds": round(seconds, 1),
    }


def _commands(steps: list[dict[str, Any]]) -> list[str]:
    return [c["arguments"].get("command", c["arguments"]) for s in steps for c in s["commands"]]


def summary(run: dict[str, Any]) -> dict[str, Any]:
    familiarisation = run["familiarisation"]
    plan = [run["plan"]] if run["plan"] else []
    stages = {
        "familiarisation": _stage(familiarisation, run["familiarisation_seconds"]),
        "planning": _stage(plan, plan[0]["model_seconds"] if plan else 0.0),
        "investigation": _stage(run["steps"], run["seconds"]),
    }
    combined = {k: sum(v[k] for v in stages.values()) for k in ("responses", "input_tokens", "output_tokens")}
    combined["seconds"] = round(sum(v["seconds"] for v in stages.values()), 1)
    base = exp004.summary(run)
    return {
        "condition": run["condition"],
        "round": run["round"],
        "outcome": run["outcome"],
        "familiarisation_ended": run["familiarisation_ended"],
        **{name: stage for name, stage in stages.items()},
        "combined": combined,
        "investigation_tool_calls": base["tool_calls"],
        "investigation_nonzero_exits": base["nonzero_exits"],
        "investigation_cut_output": base["cut_output"],
        "familiarisation_commands": _commands(familiarisation),
        "plan_steps": run["plan_steps"],
        "investigation_commands": base["commands"],
        "answer": run["answer"],
    }


def _abridged(text: str, limit: int = 600) -> str:
    return text if len(text) <= limit else text[:limit] + " […]"


def transcript(run: dict[str, Any]) -> str:
    lines = [f"# Run {run['condition']}{run['round']} · {run['outcome']}", ""]
    if run["familiarisation"]:
        lines += [f"## Familiarisation (ended: {run['familiarisation_ended']})", ""]
        for step in run["familiarisation"]:
            lines.append(f"**Response {step['number']}** ({step['stop']}, {step['model_seconds']:.1f} s)")
            if step["text"]:
                lines.append(f"text: {step['text'].strip()}")
            for c in step["commands"]:
                lines += ["```", f"$ {c['arguments'].get('command', c['arguments'])}", _abridged(c["result"]), "```"]
            lines.append("")
    if run["plan"]:
        plan = run["plan"]
        lines += [f"## Plan ({plan['stop']}, {plan['model_seconds']:.1f} s)", "", "```", plan["text"], "```", ""]
        if plan["tool_calls"]:
            lines += ["Tool calls in the plan reply:", "```", json.dumps(plan["tool_calls"], indent=1), "```", ""]
    lines.append("## Investigation")
    lines.append(exp004.transcript(run).split("\n", 4)[4])  # Experiment 004's, without its heading and question
    return "\n".join(lines)


def plans(runs: list[dict[str, Any]]) -> str:
    lines = ["# Experiment 008 plans, unmodified", ""]
    for run in runs:
        if not run["plan"]:
            continue
        plan = run["plan"]
        lines += [f"## {run['condition']}{run['round']} · {run['outcome']}", ""]
        if run["plan_steps"]:
            lines += [f"{i}. {s}" for i, s in enumerate(run["plan_steps"], 1)] + [""]
        lines += ["### Reply as returned", "", "```", plan["text"] or "(empty)", "```", ""]
        if plan["tool_calls"]:
            lines += ["### Tool calls in the reply", "", "```", json.dumps(plan["tool_calls"], indent=1), "```", ""]
        lines += ["### Reasoning", "", plan["reasoning"] or "(none returned)", "", "---", ""]
    return "\n".join(lines)


def main() -> None:
    folder = HERE / sys.argv[1]
    runs = [json.loads(line) for line in (folder / "runs.jsonl").read_text().splitlines() if line.strip()]
    summaries = [summary(r) for r in runs]
    (folder / "summary.json").write_text(json.dumps(summaries, indent=1, ensure_ascii=False) + "\n")
    (folder / "transcript.md").write_text("\n".join(transcript(r) for r in runs))
    (folder / "plans.md").write_text(plans(runs))
    for s in summaries:
        print(
            f"{s['condition']}{s['round']} {s['outcome'][:60]:60} fam {s['familiarisation']['responses']}"
            f" plan {len(s['plan_steps']) if s['plan_steps'] else '-'} inv {s['investigation']['responses']}"
            f" combined {s['combined']}"
        )


if __name__ == "__main__":
    main()
