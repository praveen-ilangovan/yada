"""Experiment 013's measures from the local traces (``<out>/runs.jsonl``), written for review.

    uv run python eval/experiments/laboratory/exp-013/analyse.py runs/eval-001

**Writes:**
- **``summary.json``** (committed): for each session,
  - the outcome and the counts: responses, tool calls, nonzero exits, timeouts, cut outputs;
  - tokens and time;
  - the commands as run;
  - the workspace files' names and sizes;
  - the context summary;
  - for each W3 evidence passage, whether the session *acquired* it: its quotation appears in a tool result as shown
    to the model.

  It holds no document text beyond the ground truth's own short quotations (by ID).
- **``transcript.md``** (local only, ``.gitignore``): each response's text, commands, results and the answer, for
  reading.

**How the quotations are matched:**
- **In both the quotation and the result:**
  - Unicode compatibility forms (the PDF's ligatures) are unfolded;
  - case is folded;
  - apostrophes are made plain, and double quotes removed;
  - line-break hyphens are joined;
  - dashes and whitespace become one space.
- **Acquired:** the whole quotation is found.
- **Partial:** at least one run of 6 consecutive words of it is found.

Matches are checked by reading; this script only finds them.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
QUOTES = str.maketrans({chr(0x2018): "'", chr(0x2019): "'", chr(0x201C): '"', chr(0x201D): '"'})
DASHES = "[" + chr(0x2013) + chr(0x2014) + r"\-]+"
GROUND_TRUTH = HERE.parents[3] / "eval" / "corpus" / "benchmark" / "ground_truth" / "W3.json"


def normal(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(QUOTES)  # NFKC: ligatures such as "fi" become letters
    text = re.sub(r"-\s*\n\s*", "", text)  # a word hyphenated across lines
    text = re.sub(DASHES, " ", text)
    text = re.sub(r"[^\w' ]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def windows(words: list[str], size: int = 6) -> list[str]:
    return [" ".join(words[i : i + size]) for i in range(max(1, len(words) - size + 1))]


def acquisition(run: dict[str, Any], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    results = [
        (step["number"], index, normal(command["result"]))
        for step in run["steps"]
        for index, command in enumerate(step["commands"], 1)
    ]
    found: dict[str, Any] = {}
    for item in evidence:
        quote = normal(item["quote"])
        full = [f"[{n}.{i}]" for n, i, text in results if quote in text]
        parts = windows(quote.split())
        partial = [f"[{n}.{i}]" for n, i, text in results if quote not in text and any(p in text for p in parts)]
        found[item["id"]] = {"acquired": full, "partial": partial}
    return found


def summary(run: dict[str, Any], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    commands = [c for s in run["steps"] for c in s["commands"]]
    usage = run["usage"]
    return {
        "profile": run["profile"],
        "outcome": run["outcome"],
        "responses": len(run["steps"]),
        "tool_calls": sum(len(s["tool_calls"]) for s in run["steps"]),
        "commands_run": sum(1 for c in commands if c["exit_code"] is not None),
        "nonzero_exits": sum(1 for c in commands if c["exit_code"] not in (None, 0)),
        "timeouts": sum(1 for c in commands if c["timed_out"]),
        "cut_outputs": sum(1 for c in commands if c["stdout_bytes"] > 16_384 or c["stderr_bytes"] > 16_384),
        "input_tokens": usage["input_tokens"],
        "output_tokens": usage["output_tokens"],
        "cached_input_tokens": usage.get("cached_input_tokens"),
        "seconds": round(run["seconds"], 1),
        "commands": [
            {
                "at": f"[{s['number']}.{i}]",
                "command": c["arguments"].get("command"),
                "exit_code": c["exit_code"],
                "seconds": c["seconds"],
                "stdout_bytes": c["stdout_bytes"],
                "stderr_bytes": c["stderr_bytes"],
                "timed_out": c["timed_out"],
            }
            for s in run["steps"]
            for i, c in enumerate(s["commands"], 1)
        ],
        "artefacts": run["artefacts"],
        "context": run["context"]["summary"],
        "evidence": acquisition(run, evidence),
        "answer_characters": len(run["answer"] or ""),
    }


def transcript(run: dict[str, Any]) -> str:
    lines = [f"# {run['profile']}: {run['outcome']}", ""]
    for step in run["steps"]:
        lines += [f"## Response {step['number']} ({step['stop']})", ""]
        if step["reasoning"]:
            lines += ["**Reasoning:**", "", step["reasoning"].strip(), ""]
        if step["text"]:
            lines += ["**Text:**", "", step["text"].strip(), ""]
        for i, command in enumerate(step["commands"], 1):
            lines += [f"### [{step['number']}.{i}]", "", "```bash", str(command["arguments"].get("command")), "```",
                      "", "```text", command["result"], "```", ""]  # fmt: skip
    lines += ["## Answer", "", run["answer"] or "(none)", ""]
    return "\n".join(lines)


def main() -> None:
    out = HERE / sys.argv[1]
    evidence = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))["evidence"]
    runs = [json.loads(line) for line in (out / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    (out / "summary.json").write_text(json.dumps([summary(r, evidence) for r in runs], indent=1) + "\n")
    (out / "transcript.md").write_text("\n\n".join(transcript(r) for r in runs), encoding="utf-8")


if __name__ == "__main__":
    main()
