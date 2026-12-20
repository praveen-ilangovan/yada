"""Summaries of an Experiment 004 evaluation's traces (``<out>/runs.jsonl``): the numbers in its REPORT.md.

    uv run python eval/experiments/laboratory/exp-004/summarise.py runs/eval-001

Writes ``<out>/summary.json`` and ``<out>/transcript.md``. The JSON has one entry per run: outcome, model responses,
tool calls, calls that ran no command, nonzero exits, timeouts, cut output, tokens, time and the answer. The transcript
gives each run's commands, results (abridged) and answer, for judging against ``expected.json``. Correctness is judged
by reading, not computed here.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent


def profile(run: dict[str, Any]) -> str:
    """The profile's name: a garden name as given, or a profile file's stem."""
    given: str = run["profile"]
    return Path(given).stem if given.endswith(".toml") else given


def summary(run: dict[str, Any]) -> dict[str, Any]:
    commands = [c for s in run["steps"] for c in s["commands"]]
    return {
        "profile": profile(run),
        "model": run["model"].get("name"),
        "question": run["question_id"],
        "outcome": run["outcome"],
        "responses": len(run["steps"]),
        "tool_calls": len(commands),
        "calls_without_a_command": sum(c["exit_code"] is None for c in commands),
        "nonzero_exits": sum(c["exit_code"] not in (None, 0) for c in commands),
        "timeouts": sum(c["timed_out"] for c in commands),
        "cut_output": sum(c["stdout_bytes"] > 16_384 or c["stderr_bytes"] > 16_384 for c in commands),
        "input_tokens": run["usage"]["input_tokens"],
        "output_tokens": run["usage"]["output_tokens"],
        "cached_input_tokens": run["usage"]["cached_input_tokens"],
        "seconds": round(run["seconds"], 1),
        "commands": [c["arguments"].get("command", c["arguments"]) for c in commands],
        "answer": run["answer"],
    }


def transcript(run: dict[str, Any]) -> str:
    lines = [
        f"## {profile(run)} · {run['question_id']} · {run['outcome']}",
        "",
        f"> {run['question']}",
        "",
    ]
    for step in run["steps"]:
        lines.append(f"**Response {step['number']}** ({step['stop']}, {step['model_seconds']:.1f} s)")
        if step["text"] and step["commands"]:
            lines.append(f"text: {step['text'].strip()[:400]}")
        for c in step["commands"]:
            shown = c["result"] if len(c["result"]) <= 600 else c["result"][:600] + " […]"
            lines += ["```", f"$ {c['arguments'].get('command', c['arguments'])}", shown, "```"]
        lines.append("")
    lines += ["**Answer:**", "", (run["answer"] or "(none)").strip(), "", "---", ""]
    return "\n".join(lines)


def main() -> None:
    folder = HERE / sys.argv[1]
    runs = [json.loads(line) for line in (folder / "runs.jsonl").read_text().splitlines() if line.strip()]
    summaries = [summary(r) for r in runs]
    (folder / "summary.json").write_text(json.dumps(summaries, indent=1) + "\n")
    (folder / "transcript.md").write_text("# Experiment 004 transcripts\n\n" + "\n".join(transcript(r) for r in runs))
    for s in summaries:
        print(
            f"{s['profile']:22} {s['question']} {s['outcome']:10} responses {s['responses']:2}"
            f" calls {s['tool_calls']:2} no-cmd {s['calls_without_a_command']} nonzero {s['nonzero_exits']}"
            f" tokens {s['input_tokens']}/{s['output_tokens']} {s['seconds']:6.1f} s"
        )


if __name__ == "__main__":
    main()
