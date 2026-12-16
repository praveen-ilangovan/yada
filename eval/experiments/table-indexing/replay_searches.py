"""Do the new table FEUs displace text FEUs in the agent's searches? Replay the recorded tool calls of benchmark runs on
two libraries and compare which FEUs the searches return.

For each run and question, every recorded tool call is run again in order with its arguments, in a fresh toolbox on the
question's collection (as ``results/regression-20261205-gemma4-31b/replay_tools.py`` does), once on the benchmark
library as it was (old index: no table FEUs) and once on the re-ingested copy (new index). The FEUs each search
(``search_collection``, ``list_feus``) returns are captured from ``TurnRetrieval.record`` and compared by text (IDs
differ between the libraries): table FEUs that appear, and text FEUs that the old index returned and the new one does
not (displaced). Nothing is written to either library.

Limitation: keys (``D#``, ``H#``, ``S#``) are assigned as results arrive, so where an earlier result differs, a later
call's scope argument may name another section; such calls are counted (``scoped_after_difference``).

    uv run python eval/experiments/table-indexing/replay_searches.py OLD_DATA_DIR NEW_DATA_DIR OUT.json RUN [RUN ...]
"""

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "eval/corpus/benchmark/results"
SEARCHES = ("search_collection", "list_feus")


def replay(data_dir: Path, runs: list[str]) -> dict:
    from yada.agent import toolboxes
    from yada.agent.refs import References
    from yada.agent.retrieved import TurnRetrieval
    from yada.investigation import create_investigation_memory
    from yada.llm import ToolCall
    from yada.settings import Settings

    settings = Settings(_env_file=None, data_dir=data_dir)
    db = sqlite3.connect(data_dir / "yada.db")
    collections = dict(db.execute("select name, id from collections"))
    tables = {r[0] for r in db.execute("select id from blocks where type = 'table'")}
    units = {
        uid: (text, json.loads(spans)[0][0] in tables)
        for uid, text, spans in db.execute("select id, text, spans from units")
    }
    captured: list = []
    original = TurnRetrieval.record

    def record(self, document_id, unit_ids):
        captured.extend(unit_ids)
        return original(self, document_id, unit_ids)

    TurnRetrieval.record = record
    out = {}
    try:
        for run in runs:
            summary = json.loads((RESULTS / run / "run.json").read_text())
            for question, recorded in summary["questions"].items():
                session = json.loads((RESULTS / run / question / "session.json").read_text())
                box = toolboxes(settings)(collections[recorded["collection"]])
                refs, notes, retrieved = References(), create_investigation_memory(settings), TurnRetrieval()
                calls = []
                for i, call in enumerate(session["tool_calls"]):
                    captured.clear()
                    content = box.run(
                        ToolCall(f"c{i}", call["name"], call["arguments"]), refs, notes, retrieved
                    ).content
                    calls.append(
                        {
                            "name": call["name"],
                            "scoped": any(k in call["arguments"] for k in ("document", "section", "scope")),
                            "same_text_as_recorded": content == call["result"],
                            "feus": [units[u] for u in captured] if call["name"] in SEARCHES else None,
                        }
                    )
                out[f"{run} {question}"] = calls
    finally:
        TurnRetrieval.record = original
    return out


def main() -> None:
    old_dir, new_dir, out_path, *runs = sys.argv[1:]
    old, new = replay(Path(old_dir), runs), replay(Path(new_dir), runs)
    report, totals = (
        {},
        {
            "searches": 0,
            "returned_old": 0,
            "returned_new": 0,
            "table_feus_new": 0,
            "displaced": 0,
            "searches_with_table_feus": 0,
            "searches_with_displacement": 0,
            "scoped_after_difference": 0,
        },
    )
    for key in old:
        rows, differed = [], False
        for a, b in zip(old[key], new[key], strict=True):
            if a["feus"] is None:
                continue
            old_texts = [t for t, _ in a["feus"]]
            new_texts = [t for t, _ in b["feus"]]
            table = sum(1 for _, is_table in b["feus"] if is_table)
            displaced = [t for t in old_texts if t not in new_texts]
            if a["scoped"] and differed:
                totals["scoped_after_difference"] += 1
            differed = differed or old_texts != new_texts
            totals["searches"] += 1
            totals["returned_old"] += len(old_texts)
            totals["returned_new"] += len(new_texts)
            totals["table_feus_new"] += table
            totals["displaced"] += len(displaced)
            totals["searches_with_table_feus"] += table > 0
            totals["searches_with_displacement"] += bool(displaced)
            rows.append(
                {"name": a["name"], "table_feus_new": table, "displaced": len(displaced), "returned": len(new_texts)}
            )
        report[key] = rows
    Path(out_path).write_text(json.dumps({"totals": totals, "calls": report}, indent=1) + "\n")
    print(json.dumps(totals, indent=1))


if __name__ == "__main__":
    main()
