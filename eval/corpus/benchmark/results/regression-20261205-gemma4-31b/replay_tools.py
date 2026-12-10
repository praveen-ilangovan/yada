"""Replay recorded tool calls with the current code and compare each result with the one recorded (2026-12-05).

For each run and question, the session's tool calls are run again, in order and with the same arguments, in a fresh
toolbox on the question's collection, so result keys (S#, D#, H#) are assigned as they were. Each result's text is
compared with the recorded one. Run against a copy of the benchmark library (it writes nothing to it):

    YADA_DATA_DIR=<copy> YADA_LLM_PROFILE=gemma4-31b uv run python \
        eval/corpus/benchmark/results/regression-20261205-gemma4-31b/replay_tools.py RUN [RUN ...]
"""

import json
import sqlite3
import sys
from pathlib import Path

from yada.agent import toolboxes
from yada.agent.refs import References
from yada.agent.retrieved import TurnRetrieval
from yada.investigation import create_investigation_memory
from yada.llm import ToolCall
from yada.settings import Settings

RESULTS = Path(__file__).resolve().parent.parent
settings = Settings()
collections = dict(
    sqlite3.connect(settings.database_url.removeprefix("sqlite:///")).execute("select name, id from collections")
)
report = {}
for run in sys.argv[1:]:
    summary = json.loads((RESULTS / run / "run.json").read_text())
    for question, recorded in summary["questions"].items():
        session = json.loads((RESULTS / run / question / "session.json").read_text())
        box = toolboxes(settings)(collections[recorded["collection"]])
        refs, notes, retrieved = References(), create_investigation_memory(settings), TurnRetrieval()
        identical = sum(
            box.run(ToolCall(f"c{i}", call["name"], call["arguments"]), refs, notes, retrieved).content
            == call["result"]
            for i, call in enumerate(session["tool_calls"])
        )
        report[f"{run} {question}"] = {"tool_calls": len(session["tool_calls"]), "identical": identical}
print(json.dumps(report, indent=1))
