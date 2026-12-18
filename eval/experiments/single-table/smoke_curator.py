"""Smoke test of the Responses API curator (decision of 2026-12-18) on a real curation input, with no investigator.

Replays the event log run-001's S5 session had when it was curated (its first 30 events, read from run-001's library
read-only) through ``curate`` with the curator run-002 uses (gpt-6-luna, reasoning low), the budget S5's curation had
(17,121 tokens), and the harness's token measure. Writes the call log and the outcome; prints a summary.

    uv run python eval/experiments/single-table/smoke_curator.py OUT_DIR [BUDGET]

A smaller BUDGET forces the condensation stage too.
"""

import dataclasses
import json
import sqlite3
import sys
import time
from pathlib import Path

from yada.agent import curator_for_profile
from yada.agent.curation import Curation, curate
from yada.agent.eventlog import event_log
from yada.agent.events import from_json
from yada.model_profile import CuratorProfile
from yada.settings import Settings
from yada.units import approximate_tokens

HERE = Path(__file__).resolve().parent
DB = HERE / "runs" / "run-001" / "libraries" / "r1000" / "yada.db"
S5 = "y4h7pdjpqdkfatp84qoyk"
BUDGET = 17_121  # S5's curation budget (run-001)


def main() -> None:
    out = Path(sys.argv[1])
    budget = int(sys.argv[2]) if len(sys.argv) > 2 else BUDGET
    out.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
    rows = db.execute(
        "select payload from session_events where session_id = ? and position < 30 order by position", (S5,)
    ).fetchall()
    events = [from_json(json.loads(p)) for (p,) in rows]
    question = json.loads(rows[0][0])["question"]
    profile = CuratorProfile(
        provider="openai_responses",
        name="gpt-6-luna",
        context_window=262_144,
        max_output_tokens=24_000,
        reasoning_effort="low",
        timeout_seconds=180,
    )
    settings = Settings()
    key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else None
    calls = out / "calls.jsonl"
    calls.unlink(missing_ok=True)
    curator = curator_for_profile(profile, key, calls)
    started = time.monotonic()
    outcome = curate(curator, question, event_log([events]), lambda _: budget, approximate_tokens, 8)
    seconds = round(time.monotonic() - started, 1)
    fields = {k: v for k, v in dataclasses.asdict(outcome).items() if k != "usage"}
    usage = outcome.usage
    record = {
        "question": question,
        "events": len(events),
        "budget": budget,
        "seconds": seconds,
        "revision": curator.revision(),
        "outcome": type(outcome).__name__,
        **fields,
        "usage": {"input": usage.input_tokens, "cached": usage.cached_input_tokens, "output": usage.output_tokens},
    }
    (out / "outcome.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in record.items() if k != "history"}, indent=1)[:2500])
    if isinstance(outcome, Curation):
        print("--- history (first 1500 chars) ---\n" + outcome.history[:1500])


if __name__ == "__main__":
    main()
