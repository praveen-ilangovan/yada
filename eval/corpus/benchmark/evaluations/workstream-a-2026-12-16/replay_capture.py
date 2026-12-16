"""Workstream A, retrieval unchanged: replay every recorded search and FEU listing of the given benchmark runs on one
library and write each response in full, so two captures (before and after a code change) can be compared.

Each recorded tool call is run again in order with its arguments, in a fresh toolbox on the question's collection (as
``eval/experiments/table-indexing/replay_searches.py``). Only ``search_collection`` and ``list_feus`` responses are
kept, with the FEUs each returned (``TurnRetrieval.record``). Nothing is written to the library.

    uv run python eval/corpus/benchmark/evaluations/workstream-a-2026-12-16/replay_capture.py \\
        DATA_DIR OUT.json RUN [RUN ...]
"""

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
RESULTS = ROOT / "eval/corpus/benchmark/results"
KEPT = ("search_collection", "list_feus")


def main() -> None:
    from yada.agent import toolboxes
    from yada.agent.refs import References
    from yada.agent.retrieved import TurnRetrieval
    from yada.investigation import create_investigation_memory
    from yada.llm import ToolCall
    from yada.settings import Settings

    data_dir, out, runs = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    settings = Settings(_env_file=None, data_dir=data_dir)
    collections = dict(sqlite3.connect(data_dir / "yada.db").execute("select name, id from collections"))
    captured: list = []
    original = TurnRetrieval.record

    def record(self, document_id, unit_ids):
        captured.extend(unit_ids)
        return original(self, document_id, unit_ids)

    TurnRetrieval.record = record
    calls = {}
    try:
        for run in runs:
            summary = json.loads((RESULTS / run / "run.json").read_text())
            for question, recorded in summary["questions"].items():
                session = json.loads((RESULTS / run / question / "session.json").read_text())
                box = toolboxes(settings)(collections[recorded["collection"]])
                refs, notes, retrieved = References(), create_investigation_memory(settings), TurnRetrieval()
                for i, call in enumerate(session["tool_calls"]):
                    captured.clear()
                    result = box.run(ToolCall(f"c{i}", call["name"], call["arguments"]), refs, notes, retrieved)
                    if call["name"] in KEPT:
                        key = f"{run} {question} {i}"
                        calls[key] = {"name": call["name"], "units": list(captured), "content": result.content}
    finally:
        TurnRetrieval.record = original
    out.write_text(json.dumps(calls, indent=1, ensure_ascii=False) + "\n")
    print(len(calls), "search and list_feus calls captured")


if __name__ == "__main__":
    main()
