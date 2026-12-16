"""Read-only probe: run investigator tool calls through YADA's production toolbox on a copy of a library and write
each response exactly as the investigator would receive it.

    uv run python eval/experiments/table-indexing/audit/probe.py DATA_DIR SCRIPT.json OUT.md

Run on a copy of a run-001 library (runs/run-001/libraries/baseline/<A, B-md, B-docx, B-pdf>): nothing is written to
it, but a copy keeps the evidence untouched.

SCRIPT.json: [{"title": str, "name": tool, "arguments": {...}}]; an argument value "{unit:ID}", "{block:ID}",
"{section:ID}" or "{doc:ID}" is replaced by the key the session has given that entity so far.
"""

import json
import re
import sqlite3
import sys
from pathlib import Path

from yada.agent import toolboxes
from yada.agent.refs import References, RefKind
from yada.agent.retrieved import TurnRetrieval
from yada.investigation import create_investigation_memory
from yada.llm import ToolCall
from yada.settings import Settings

KINDS = {"unit": RefKind.PASSAGE, "block": RefKind.PASSAGE, "section": RefKind.SECTION, "doc": RefKind.DOCUMENT}


def main() -> None:
    data_dir, script, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3])
    settings = Settings(_env_file=None, data_dir=data_dir)
    (collection,) = [r[0] for r in sqlite3.connect(data_dir / "yada.db").execute("select id from collections")]
    box = toolboxes(settings)(collection)
    db = sqlite3.connect(data_dir / "yada.db")
    tables = {r[0] for r in db.execute("select id from blocks where type = 'table'")}
    in_table = {uid: json.loads(spans)[0][0] in tables for uid, spans in db.execute("select id, spans from units")}
    captured: list = []
    original = TurnRetrieval.record

    def record(self, document_id, unit_ids):
        captured.extend(unit_ids)
        return original(self, document_id, unit_ids)

    TurnRetrieval.record = record
    last = {"table": None}
    refs, notes, retrieved = References(), create_investigation_memory(settings), TurnRetrieval()

    def resolve(value):
        if value == "{last_table_feu}":
            if last["table"] is None:
                raise SystemExit("no table FEU in the last search")
            return refs.key_of(RefKind.PASSAGE, last["table"])
        if isinstance(value, str):
            m = re.fullmatch(r"\{(unit|block|section|doc):(\w+)\}", value)
            if m:
                key = refs.key_of(KINDS[m.group(1)], m.group(2))
                if key is None:
                    raise SystemExit(f"no key yet for {value}")
                return key
        return value

    lines = []
    for i, step in enumerate(script):
        arguments = {k: resolve(v) for k, v in step["arguments"].items()}
        captured.clear()
        result = box.run(ToolCall(f"c{i}", step["name"], arguments), refs, notes, retrieved)
        hits = [u for u in captured if in_table.get(u)]
        if step["name"] in ("search_collection", "list_feus"):
            last["table"] = hits[0] if hits else None
        lines += [f"### {step['title']}", "", f"`{step['name']}` `{json.dumps(arguments, ensure_ascii=False)}`", ""]
        lines += ["```text", result.content, "```", ""]
    out.write_text("\n".join(lines))
    print(out, len(script), "calls")


if __name__ == "__main__":
    main()
