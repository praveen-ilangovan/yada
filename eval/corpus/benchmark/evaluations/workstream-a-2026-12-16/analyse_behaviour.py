"""Workstream A: how investigators used the changed tools, in benchmark runs before and after the change.

For each run's sessions (``results/<run>/<question>/session.json``), every tool call is resolved through the session's
own key log (each tool result's ``changes.refs``, which records what each key names: a document, a block or an FEU).
Counted per run:

- tool calls by tool, and failed calls;
- ``navigate_document`` calls, those started from an FEU key (navigation recovery), and what the next call did: a
  ``navigate_document`` from the block the recovery showed, another call, or nothing;
- ``read_document`` and ``read_section`` calls started from an FEU key, and the ``read_document`` reads that entered
  their first block part-way (their first block's part line starting past character 0).

    uv run python eval/corpus/benchmark/evaluations/workstream-a-2026-12-16/analyse_behaviour.py OUT.json RUN [RUN ...]
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
RESULTS = ROOT / "eval/corpus/benchmark/results"
RECOVERY = re.compile(r"^error: (S\d+) is an FEU, a unit of discovery")
PART = re.compile(r"^\s*\[S\d+\] \w+.*\(part: characters (\d+)-")


def calls_of(session: dict) -> list[dict]:
    """The session's tool calls in order, each with its name, arguments, result, failure and what its start key
    named when it was called."""
    refs: dict[str, dict] = {}
    started: dict[str, dict] = {}
    calls = []
    for event in session.get("events") or []:
        if event.get("type") == "tool_started" and "call" in event:
            started[event["call"]["id"]] = event["call"]
        if event.get("type") == "tool_finished":
            call = started.get(event.get("call_id"), {})
            arguments = call.get("arguments") or {}
            start = str(arguments.get("start") or arguments.get("section") or "").strip("[] ")
            calls.append(
                {
                    "name": call.get("name"),
                    "arguments": arguments,
                    "content": event.get("content") or "",
                    "failed": bool(event.get("failed")),
                    "start_entity": (refs.get(start) or {}).get("entity"),
                }
            )
        for ref in (event.get("changes") or {}).get("refs") or []:
            refs[ref["key"]] = ref
    return calls


def measure(run: str) -> dict:
    summary = json.loads((RESULTS / run / "run.json").read_text())
    tools: Counter = Counter()
    out = {
        "sessions": 0,
        "tool_calls": 0,
        "failed_calls": 0,
        "navigate_document": 0,
        "navigate_from_feu": 0,
        "after_recovery": Counter(),
        "read_document_from_feu": 0,
        "read_document_entered_part_way": 0,
        "read_section_from_feu": 0,
        "recoveries": [],
    }
    for question in summary["questions"]:
        path = RESULTS / run / question / "session.json"
        if not path.exists():
            continue
        calls = calls_of(json.loads(path.read_text()))
        out["sessions"] += 1
        for i, call in enumerate(calls):
            tools[call["name"]] += 1
            out["tool_calls"] += 1
            out["failed_calls"] += call["failed"]
            if call["name"] == "navigate_document":
                out["navigate_document"] += 1
                match = RECOVERY.match(call["content"])
                if match or call["start_entity"] == "unit":
                    out["navigate_from_feu"] += 1
                    shown = re.search(r"^\[([SH]\d+)\]", call["content"].split("\n", 1)[-1], re.M)
                    following = calls[i + 1] if i + 1 < len(calls) else None
                    if following is None:
                        what = "nothing"
                    elif (
                        following["name"] == "navigate_document"
                        and shown
                        and (str(following["arguments"].get("start", "")).strip("[] ") == shown.group(1))
                    ):
                        what = "navigated from the block shown"
                    else:
                        what = f"then {following['name']}"
                    out["after_recovery"][what] += 1
                    out["recoveries"].append(
                        {"question": question, "arguments": call["arguments"], "next": what, "recovered": bool(match)}
                    )
            if call["start_entity"] == "unit" and call["name"] == "read_document":
                out["read_document_from_feu"] += 1
                first = next((PART.match(line) for line in call["content"].splitlines() if PART.match(line)), None)
                out["read_document_entered_part_way"] += bool(first and int(first.group(1)) > 0)
            if call["start_entity"] == "unit" and call["name"] == "read_section":
                out["read_section_from_feu"] += 1
    out["tools"] = dict(tools.most_common())
    out["after_recovery"] = dict(out["after_recovery"])
    return out


def main() -> None:
    out, runs = Path(sys.argv[1]), sys.argv[2:]
    measured = {run: measure(run) for run in runs}
    out.write_text(json.dumps(measured, indent=1) + "\n")
    for run, m in measured.items():
        print(
            run,
            {k: m[k] for k in m if k not in ("tools", "recoveries")},
        )


if __name__ == "__main__":
    main()
