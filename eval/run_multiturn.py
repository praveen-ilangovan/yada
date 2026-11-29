"""Run a multi-turn session on the benchmark data, as a user would, and record everything it did.

Asks each of ``QUESTIONS`` in one session (``yada ask -c <literature>`` for the first, ``yada ask -s <session>`` for the
rest), resuming a paused turn up to ``--resumes`` times, and stops at a turn that does not finish. The model, curator
and limits come from the environment, as for ``run_benchmark.py`` (``YADA_LLM_PROFILE``, ``YADA_CURATOR_MODEL``...).

Writes to ``eval/corpus/benchmark/results/<run id>/``: ``turn<N>-answer.md`` (what ``yada ask`` printed for the turn),
``processes.json`` (each process's command, exit code, time, stdout and stderr, by turn) and ``session.json`` (the
session's whole event log, by turn).

    uv run python eval/run_multiturn.py --run-id ID --data-dir DIR [--resumes N]
"""

import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

RESULTS = Path(__file__).parent / "corpus" / "benchmark" / "results"
QUESTIONS = [
    "Trace Prince Andrei's changing view of life through the sky at Austerlitz, the two encounters with the oak, and "
    "his final illness.",
    "How does Pierre Bezukhov's search for the meaning of life compare with the arc of Prince Andrei you just traced? "
    "Point to where their views converge and where they diverge.",
    "Of the passages you cited earlier in this conversation, which most directly show how Andrei's final view of death "
    "differs from Pierre's conclusion? Quote them.",
]
"""Each turn builds on the last, so a 32K window overflows across turns (War and Peace, the literature collection)."""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--resumes", type=int, default=3)
    options = parser.parse_args()
    data = options.data_dir.expanduser().resolve()
    out = RESULTS / options.run_id
    out.mkdir(parents=True)
    collection = json.loads((data / "benchmark-state.json").read_text())["collections"]["literature"]
    env = {**os.environ, "YADA_DATA_DIR": str(data), "YADA_STORAGE_PROVIDER": "local", "PYTHONUNBUFFERED": "1"}

    def yada(*args: str) -> dict[str, Any]:
        started = time.monotonic()
        done = subprocess.run(["uv", "run", "yada", *args], env=env, capture_output=True, text=True)
        return {
            "command": ["yada", *args],
            "exit_code": done.returncode,
            "seconds": round(time.monotonic() - started, 1),
            "stdout": done.stdout,
            "stderr": done.stderr,
        }

    def paused(process: dict[str, Any]) -> bool:
        return bool(process["exit_code"] == 0 and process["stdout"].startswith("The investigation paused"))

    session: str | None = None
    turns = []
    for number, question in enumerate(QUESTIONS, 1):
        print(f"turn {number}: {question}", flush=True)
        first = yada("ask", "-c", collection, question) if session is None else yada("ask", "-s", session, question)
        processes = [first]
        if session is None:
            found = re.search(r"Session (\w+)", first["stderr"])
            session = found.group(1) if found else None
        while session and paused(processes[-1]) and len(processes) <= options.resumes:
            print("  paused: resuming", flush=True)
            processes.append(yada("ask", "-s", session))
        turns.append({"turn": number, "question": question, "processes": processes})
        (out / f"turn{number}-answer.md").write_text(processes[-1]["stdout"])
        seconds = sum(p["seconds"] for p in processes)
        print(f"  exit {processes[-1]['exit_code']}, {seconds:.0f}s, {len(processes)} process(es)", flush=True)
        if session is None or processes[-1]["exit_code"] != 0 or paused(processes[-1]):
            break
    (out / "processes.json").write_text(json.dumps(turns, indent=2, ensure_ascii=False) + "\n")
    if session is None:
        return

    os.environ.update({"YADA_DATA_DIR": str(data), "YADA_STORAGE_PROVIDER": "local"})
    from yada.agent.events import to_json
    from yada.ids import SessionId
    from yada.services.session_service import create_session_service
    from yada.settings import Settings

    history = create_session_service(Settings()).history(SessionId(session))
    record = {
        "session_id": session,
        "turns": [
            {
                "turn": t.number,
                "question": t.question,
                "state": t.state.value,
                "outcome": t.outcome.value if t.outcome else None,
                "events": [to_json(e) for e in t.events],
            }
            for t in history.turns
        ],
    }
    (out / "session.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    print(f"session {session}; results in {out}", flush=True)


if __name__ == "__main__":
    main()
