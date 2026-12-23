"""Experiment 016's measures from the local records of the RLM session.

    uv run python eval/experiments/laboratory/exp-016/analyse.py runs/eval-001

**Writes ``summary.json``** (committed). It holds no document text beyond the passages' IDs.
- **The run:** outcome, iterations, blocks (statuses), sub-calls (outcomes, prompt sizes, tokens, time), root
  tokens and occupancy, and time.
- **Evidence by reader:** for each W3 passage, the iterations in which it was:
  - in the REPL feedback the root saw (a block's formatted result, after the reference's 100,000-character cut);
  - in a sub-call's prompt (read by the sub-model);
  - in a sub-call's reply (relayed).
- **Coverage:** the share of ``context``, in 1,000-character windows, that appeared whole in at least one sub-call
  prompt.

**Writes ``transcript.md``** (local only): every iteration's response, reasoning, blocks, results and sub-calls.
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
_run_spec = importlib.util.spec_from_file_location("exp016_run", HERE / "run.py")
assert _run_spec and _run_spec.loader
exp016 = importlib.util.module_from_spec(_run_spec)
_run_spec.loader.exec_module(exp016)

CUT = 100_000  # the reference's add_execution_result_to_messages
WINDOW = 1_000


def coverage(context: str, prompts: list[str]) -> float:
    windows = [context[i : i + WINDOW] for i in range(0, len(context), WINDOW)]
    covered = sum(1 for w in windows if any(w in p for p in prompts))
    return covered / len(windows) if windows else 0.0


def main() -> None:
    out = HERE / sys.argv[1]
    run = json.loads((out / "runs.jsonl").read_text(encoding="utf-8").splitlines()[0])
    calls = [json.loads(line) for line in (out / "subcalls.jsonl").read_text(encoding="utf-8").splitlines()]
    calls = [c for c in calls if c["kind"] == "W3"]
    evidence = json.loads(exp013.GROUND_TRUTH.read_text(encoding="utf-8"))["evidence"]
    context = exp016.book_text()
    seen = {i["number"]: exp013.normal(" ".join(b["result"][:CUT] for b in i["blocks"])) for i in run["iterations"]}
    prompts = [(c["response"], exp013.normal(c.get("prompt") or "")) for c in calls]
    replies = [(c["response"], exp013.normal(c.get("reply") or "")) for c in calls]
    by_reader: dict[str, Any] = {}
    for item in evidence:
        quote = exp013.normal(item["quote"])
        by_reader[item["id"]] = {
            "seen_by_root": [n for n, text in seen.items() if quote in text],
            "read_by_submodel": sorted({n for n, text in prompts if quote in text}),
            "relayed_by_submodel": sorted({n for n, text in replies if quote in text}),
        }
    blocks = [b for i in run["iterations"] for b in i["blocks"]]
    summary = {
        "outcome": run["outcome"],
        "answer": run["answer"],
        "iterations": len(run["iterations"]),
        "blocks": len(blocks),
        "block_statuses": dict(Counter(b["status"] for b in blocks)),
        "block_errors": sum(1 for b in blocks if b["result"].startswith("Error executing code")),
        "final_var_missing": [i["number"] for i in run["iterations"] if i.get("final_var_missing")],
        "root_input_tokens": sum(i["input_tokens"] or 0 for i in run["iterations"]),
        "root_output_tokens": sum(i["output_tokens"] or 0 for i in run["iterations"]),
        "peak_root_prompt": max((r["input_tokens"] or 0 for r in run["context"]), default=None),
        "root_truncation": sorted({r["truncation"] for r in run["context"]}),
        "subcalls": {
            "calls": len(calls),
            "outcomes": dict(Counter(c["outcome"] for c in calls)),
            "prompt_chars": [c["prompt_chars"] for c in calls],
            "input_tokens": sum(c.get("input_tokens") or 0 for c in calls),
            "output_tokens": sum(c.get("output_tokens") or 0 for c in calls),
            "seconds": round(sum(c.get("seconds") or 0 for c in calls), 1),
            "empty_replies": sum(1 for c in calls if c["outcome"] == "ok" and not (c.get("reply") or "").strip()),
            "by_iteration": dict(Counter(c["response"] for c in calls)),
        },
        "coverage_of_context_by_subcalls": round(coverage(context, [c.get("prompt") or "" for c in calls]), 4),
        "seconds": round(run["seconds"], 1),
        "setup_seconds": round(run["setup_seconds"], 1),
        "restarts": run["restarts"],
        "evidence_by_reader": by_reader,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    lines = [f"# RLM session: {run['outcome']}", ""]
    for i in run["iterations"]:
        lines += [f"## Iteration {i['number']} ({i['stop']}, {i['seconds']:.0f} s, final={i['final']})", ""]
        if i.get("reasoning"):
            lines += ["**Reasoning:**", "", i["reasoning"].strip(), ""]
        lines += ["**Response:**", "", i["response"], ""]
        for n, b in enumerate(i["blocks"], 1):
            lines += [f"### Block {n}: {b['status']}, {b['seconds']:.0f} s, sub-calls {b['llm_queries']}", "",
                      "**Result (first 6,000 characters):**", "", "```text", b["result"][:6000], "```", ""]  # fmt: skip
    for c in calls:
        lines += [f"## Sub-call {c['number']} (iteration {c['response']}): {c['outcome']}, {c['prompt_chars']} chars, "
                  f"{c.get('seconds', 0):.0f} s", "", "**Prompt (first 2,000 characters):**", "", "```text",
                  (c.get("prompt") or "")[:2000], "```", "", "**Reply:**", "", "```text",
                  c.get("reply") or c.get("message") or "", "```", ""]  # fmt: skip
    lines += ["## Answer", "", str(run["answer"])]
    (out / "transcript.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
