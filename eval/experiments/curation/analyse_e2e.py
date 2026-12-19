"""Focused end-to-end evaluation (condensation A against assembly B): the deterministic measures of every session.

    uv run python eval/experiments/curation/analyse_e2e.py RUN_ID

Per session, from its exported ``session.json``, ``limits.json`` and ``curator-calls.jsonl``:

- **Outcome:** answered or paused, citation validation, the answer.
- **Curation:** curations, selection failures (``curation_failed``), for assembled views the events shown and listed.
- **After the first curation:** investigator calls, tool calls (domain tools and event tools apart), tokens.
- **Evidence re-acquisition:** register rows (a payment ID with its amount) shown before the first curation and
  shown again after it, by a domain tool (re-acquired from the document) or by ``read_event`` (retrieved from the
  session's history).
- **Directory use (B):** ``read_event`` calls on an event the latest assembled view listed in its directory; whether
  each succeeded, and whether the investigation went on afterwards (a later model call). The same is counted for A
  against the events its latest condensed view was drawn from.
- **Totals:** tokens, wall clock and cost (``limits.json``).

Writes ``runs/<run>/facts.json`` and prints a table.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import assemble as exp  # noqa: E402  (records, rows_in)

from yada.agent.eventlog import EVENT_TOOLS, READ_EVENT, EventLog, log_events  # noqa: E402
from yada.agent.events import from_json  # noqa: E402

AMOUNTS = {v: exp.records(v) for v in ("r200", "r1000")}


def facts(folder: Path, variant: str) -> dict[str, Any]:
    limits = json.loads((folder / "limits.json").read_text())
    out: dict[str, Any] = {"limits": limits}
    path = folder / "session.json"
    if not path.exists():
        return out
    session = json.loads(path.read_text())
    raw = session["events"]
    events = [from_json(e) for e in raw]
    log = EventLog(log_events([events]))
    amounts = AMOUNTS[variant]
    calls: dict[str, dict[str, Any]] = {}
    first = next((i for i, e in enumerate(raw) if e["type"] == "curated"), None)
    seen_before: set[str] = set()
    after = {"model_calls": 0, "tool_calls": 0, "event_tool_calls": 0, "input": 0, "cached": 0, "output": 0}
    reacquired: set[str] = set()
    retrieved: set[str] = set()
    latest: dict[str, Any] | None = None
    reads: list[dict[str, Any]] = []
    curations = []
    for i, e in enumerate(raw):
        kind = e["type"]
        key = f"E{i + 1}"
        if kind == "curated":
            latest = e
            curations.append(
                {
                    "at": key,
                    "assembled": bool(e.get("assembled")),
                    "selected": len(e["references"]),
                    "omitted": len(e.get("omitted", [])),
                    "history_tokens": e["history_tokens"],
                    "budget": e["budget"],
                    "condensed": e["condensed"],
                }
            )
            continue
        if kind == "tool_started":
            calls[e["call"]["id"]] = e["call"]
        is_after = first is not None and i > first
        if kind == "model_responded" and is_after:
            after["model_calls"] += 1
            for name in ("input", "cached", "output"):
                after[name] += e["usage"].get(name) or 0
        if kind == "tool_started" and is_after:
            after["event_tool_calls" if e["call"]["name"] in EVENT_TOOLS else "tool_calls"] += 1
        if kind != "tool_finished":
            continue
        call = calls.get(e["call_id"], {})
        name = call.get("name", "")
        text = log.by_key[key].text
        if e.get("read"):
            target = e["read"]["event"]
            text = log.part(from_json(e).read) if target in log.by_key else text  # type: ignore[union-attr]
        rows = exp.rows_in(text, amounts)
        if not is_after:
            seen_before |= rows
            continue
        if name == READ_EVENT:
            retrieved |= rows & seen_before
            target = (call.get("arguments") or {}).get("event", "")
            target = str(target).strip("[]").upper()
            listed = set(latest.get("omitted", [])) if latest and latest.get("assembled") else set()
            drawn = set(latest["references"]) if latest else set()
            later = any(r["type"] == "model_responded" for r in raw[i + 1 :])
            reads.append(
                {
                    "at": key,
                    "event": target,
                    "in_directory": target in listed,
                    "in_drawn_from": target in drawn,
                    "failed": e["failed"],
                    "rows": len(rows),
                    "continued": later,
                }
            )
        elif name not in EVENT_TOOLS:
            reacquired |= rows & seen_before
    out |= {
        "outcome": session["outcome"],
        "validation": session["validation"],
        "answer": session["answer"],
        "model_calls": session["model_calls"],
        "tool_calls": len(session["tool_calls"]) if isinstance(session["tool_calls"], list) else session["tool_calls"],
        "curations": curations,
        "selection_failures": sum(1 for e in raw if e["type"] == "curation_failed"),
        "first_curation": f"E{first + 1}" if first is not None else None,
        "after_first_curation": after,
        "rows_before_first_curation": len(seen_before),
        "rows_reacquired_by_tools": len(reacquired),
        "rows_retrieved_by_read_event": len(retrieved),
        "read_event_calls": reads,
    }
    return out


def main() -> None:
    run = HERE / "runs" / sys.argv[1]
    found: dict[str, Any] = {}
    for limits in sorted(run.glob("[AB]/rep*/*/S*/limits.json")):
        folder = limits.parent
        condition, rep, variant, scenario = folder.relative_to(run).parts
        found[f"{condition}/{rep}/{variant}/{scenario}"] = facts(folder, variant)
    (run / "facts.json").write_text(json.dumps(found, indent=1, ensure_ascii=False) + "\n")
    head = (
        f"{'session':22} {'outcome':10} {'cur':>3} {'fail':>4} {'calls>':>6} {'tools>':>6} {'evt>':>4} "
        f"{'in>k':>6} {'reacq':>5} {'retr':>4} {'dirRd':>5} {'s':>6} {'$':>6}"
    )
    print(head)
    for name, f in found.items():
        if "outcome" not in f:
            print(f"{name:22} {f['limits'].get('limit')}")
            continue
        a = f["after_first_curation"]
        print(
            f"{name:22} {f['outcome']:10} {len(f['curations']):>3} {f['selection_failures']:>4} {a['model_calls']:>6} "
            f"{a['tool_calls']:>6} {a['event_tool_calls']:>4} {a['input'] / 1000:>6.1f} "
            f"{f['rows_reacquired_by_tools']:>5} {f['rows_retrieved_by_read_event']:>4} "
            f"{sum(r['in_directory'] for r in f['read_event_calls']):>5} {f['limits']['seconds']:>6} "
            f"{f['limits']['cost_usd']['total']:>6.3f}"
        )


if __name__ == "__main__":
    main()
