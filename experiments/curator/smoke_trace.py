"""The AL-01 curator smoke test's investigation, as a readable trace: every model call (its actual prompt size, as
the provider reported it), tool call and result, every curation (with the context it was needed for and what it
made), and how the turn ended. Reads the session's event log from the benchmark database.

Usage: uv run python experiments/curator/smoke_trace.py SESSION_ID > trace.md
"""

import json
import sqlite3
import sys
from pathlib import Path

from yada.agent.events import (
    CallBudgeted,
    Curated,
    CurationFailed,
    Finalising,
    ModelResponded,
    ToolFinished,
    TurnFinished,
    TurnPaused,
    from_json,
)

DB = Path.home() / ".local/share/yada-benchmark/yada.db"


def main() -> None:
    session = sys.argv[1]
    with sqlite3.connect(DB) as db:
        rows = db.execute(
            "select position, payload from session_events where session_id = ? order by position", (session,)
        ).fetchall()
    events = [from_json(json.loads(p)) for _, p in rows]
    print(f"# Smoke test trace: session {session}\n")
    print(f"Question: {events[0].question}\n")  # type: ignore[union-attr]
    step = 0
    budget = None
    names: dict[str, str] = {}
    for event in events[1:]:
        if isinstance(event, CallBudgeted):
            budget = event.prompt_tokens
        elif isinstance(event, ModelResponded):
            step += 1
            usage = event.usage
            print(f"## Step {step}: prompt {usage.input_tokens} tokens (budget {budget}), output {usage.output_tokens}")
            if event.message.content.strip():
                print(f"\nSays: {event.message.content.strip()[:600]}")
            for c in event.message.tool_calls:
                names[c.id] = c.name
                print(f"\n- call `{c.name}` `{json.dumps(c.arguments, ensure_ascii=False)}`")
            print()
        elif isinstance(event, ToolFinished):
            first = event.content.splitlines()[0][:160] if event.content else ""
            if event.read is not None:
                first = f"read {event.read.result} characters {event.read.start}-{event.read.end}"
            shown = f", shown {event.shown} of {len(event.content)} chars" if event.shown is not None else ""
            print(f"  - result ({names.get(event.call_id, '?')}{shown}, share {event.share}): {first}")
        elif isinstance(event, Curated):
            print(f"\n### Curation (before step {step + 1})\n")
            print(f"- context needed before curating: {event.context_tokens} tokens (estimated, budget {budget})")
            print(f"- curator: {event.model}, {event.selection_steps} selection step(s); {event.entries} log entries")
            print(f"- selected {len(event.references)}: {', '.join(event.references)}")
            print(
                f"- selected content {event.selected_tokens} tokens; curation budget {event.budget}; "
                f"{'condensed ' + str(event.condensed) + 'x' if event.condensed else 'unchanged'} -> "
                f"{event.history_tokens} tokens; replaces the turn's first {event.covers} messages"
            )
            print(f"- unknown references: {list(event.unknown) or 'none'}")
            print(f"- selection {event.select_seconds}s, condensation {event.condense_seconds}s\n")
        elif isinstance(event, CurationFailed):
            print(f"\n### Curation FAILED (before step {step + 1}): {event.reason}\n")
            print(
                f"- context needed: {event.context_tokens} tokens; {event.entries} log entries; "
                f"{event.selection_steps} selection step(s), {event.select_seconds}s + {event.condense_seconds}s"
            )
            print("- fell back to compaction for this call\n")
        elif isinstance(event, Finalising):
            print("\n_Replied without a tool: asked to submit._\n")
        elif isinstance(event, TurnPaused):
            print(f"\n**Paused: {event.outcome.value}**\n")
        elif isinstance(event, TurnFinished):
            print(f"\n## Finished: {event.outcome.value}\n\n{event.answer}\n")
            print(f"Citations: {', '.join(event.citations)}; problems: {list(event.problems) or 'none'}")


if __name__ == "__main__":
    main()
