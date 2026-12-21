"""Trace index for the familiarisation analysis: where key events occur in the existing traces. Reads only.

    uv run python eval/experiments/laboratory/analysis-familiarisation-001/extract.py

For each session, it writes, in conversation order, the locations (``familiarisation[i]``, ``plan``, ``steps[i]``) of:
- the first read of ``context.txt``;
- each reasoning or reply that mentions the £10,000 rule, or the absence of an approval column;
- each reasoning or reply that considers amounts below the threshold or split payments;
- the first command testing a near-threshold band or a multi-day window;
- the first command output listing the four Inglemere amounts.

The patterns are deliberately simple, so their matches were each read in context. Known false positives, "split"
for awk field splitting or date parsing and "FY window" for a date label, are excluded.

Writes ``events.json`` next to this file. No model is run and no trace is changed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
SESSIONS = {
    "C1": ("exp-008/runs/eval-001/runs.jsonl", 3),
    "C2": ("exp-008/runs/eval-001/runs.jsonl", 6),
    "C3": ("exp-008/runs/eval-001/runs.jsonl", 9),
    "D1": ("exp-009/runs/eval-001/runs.jsonl", 1),
    "D2": ("exp-009/runs/eval-001/runs.jsonl", 2),
    "D3": ("exp-009/runs/eval-001/runs.jsonl", 3),
    "E7": ("exp-007/runs/eval-001/runs.jsonl", 7),  # Experiment 007, qwen3.8-27b baseline (no familiarisation)
}
RULE = re.compile(r"£?10,000|10000|\b10k\b|threshold|director|approval", re.I)
NO_APPROVAL_COLUMN = re.compile(
    r"no (approval|approver|director)[- ]?\w* (column|field|record)|approval column|approver column", re.I
)
BELOW = re.compile(
    r"split (purchase|payment|invoice|order)s?|(?<!was )splitting(?! dd)|split to|split just|just (below|under)"
    r"|below (the )?(£?10|threshold)|under (the )?threshold|under £?10[,k]|near.?threshold|9,?000|9500"
    r"|avoid(ing)? (the )?(director|approval|threshold|rule)|evad|circumvent",
    re.I,
)
BAND = re.compile(r"9000|9_000|9500|>= ?9\d\d\d")
WINDOW = re.compile(r"\.days\b|timedelta|days apart")
INGLEMERE_AMOUNTS = re.compile(r"9,?517\.33|9,?660\.47|9,?897\.56|9,?843\.85")


def responses(run: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    seq = [(f"familiarisation[{i}]", s) for i, s in enumerate(run.get("familiarisation") or [])]
    if run.get("plan"):
        seq.append(("plan", run["plan"]))
    return seq + [(f"steps[{i}]", s) for i, s in enumerate(run["steps"])]


def index(run: dict[str, Any]) -> dict[str, Any]:
    events: dict[str, Any] = {"rule": [], "no_approval_column": [], "below_or_split": []}
    for loc, step in responses(run):
        said = (step.get("reasoning") or "") + "\n" + (step.get("text") or "")
        for key, pattern in (("rule", RULE), ("no_approval_column", NO_APPROVAL_COLUMN), ("below_or_split", BELOW)):
            if pattern.search(said):
                events[key].append(loc)
        for c, command in enumerate(step.get("commands", [])):
            text = command["arguments"].get("command", "")
            where = f"{loc}.commands[{c}]"
            if "context.txt" in text:
                events.setdefault("first_context_read", where)
            if BAND.search(text):
                events.setdefault("first_band_command", where)
            if WINDOW.search(text) and re.search(r"10000|10_000", text):
                events.setdefault("first_window_command", where)
            if "Inglemere" in command["result"] and len(set(INGLEMERE_AMOUNTS.findall(command["result"]))) >= 3:
                events.setdefault("first_inglemere_output", f"{where}.result")
    events["familiarisation_responses"] = len(run.get("familiarisation") or [])
    events["familiarisation_ended"] = run.get("familiarisation_ended")
    events["investigation_responses"] = len(run["steps"])
    events["outcome"] = run["outcome"]
    return events


def main() -> None:
    out = {}
    for name, (path, line) in SESSIONS.items():
        run = json.loads((LAB / path).read_text().splitlines()[line - 1])
        out[name] = {"source": f"eval/experiments/laboratory/{path}, line {line}", **index(run)}
    (HERE / "events.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
