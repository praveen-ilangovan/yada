"""Step 1 (YADA's environment): the PGS table's source, as YADA's production parser and content reader give it.

Reuses validation 009's helpers (``parse``: YADA's DOCX parser and content reader, read-only; ``pick``: the table block
that holds the Experiment 02 reference table's cells), so the table is the same block validation 011 described.
Writes ``source/<ID>/table.xml`` (the block's ``w:tbl``, unchanged) and ``source/<ID>/source.json`` (where it came
from). Other Experiment 02 DOCX tables can be extracted as probes (``--probe``), into ``probes/source/<ID>/``.

Experiment 01's synthetic tables (``EXP01``) are taken from their logical table model instead
(``table-semantics/dataset/tables/<name>.json``, frozen, read-only), whose header rows are stated: copied unchanged to
``source/<ID>/table.json``, with the table's own caption and footnotes from its inventory in ``source.json``. Their
DOCX renderings do not mark header rows, so reading those would add a header-detection problem to the experiment.

Usage (from the repository root): uv run python eval/experiments/table-ter/extract.py [--probe ID ...]
"""

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parent
sys.path.insert(0, str(EXPERIMENTS / "table-descriptor-a1"))
sys.path.insert(0, str(EXPERIMENTS / "table-access-b1"))
sys.path.insert(0, str(EXPERIMENTS / "table-descriptor-a1" / "runs" / "validation-009"))
import b1  # noqa: E402  (EXP02_SOURCES)
import run as v9  # noqa: E402  (parse, pick)

ROOT = EXPERIMENTS.parents[1]
DATASET = EXPERIMENTS / "table-semantics" / "dataset"
EXP01 = {"T03": "t03_hierarchical_quarters", "T05": "t05_timetable_merged_nocaption"}


def exp01(tid: str, name: str, out: Path) -> None:
    table = (DATASET / "tables" / f"{name}.json").read_bytes()
    inventory = json.loads((DATASET / "inventories" / f"{name}.json").read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    (out / "table.json").write_bytes(table)
    info = {
        "id": tid,
        "experiment01_table": name,
        "logical_model": str((DATASET / "tables" / f"{name}.json").relative_to(ROOT)),
        "logical_model_sha256": hashlib.sha256(table).hexdigest(),
        "synthetic": True,
        "caption": inventory["caption"],
        "footnotes": inventory["footnotes"],
    }
    (out / "source.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False))


def extract(tid: str, out: Path) -> None:
    document = next(path for fmt, path, ids in b1.EXP02_SOURCES.values() if fmt == "docx" and tid in ids)
    blocks, _ = v9.parse(document, "docx")
    table = v9.pick(blocks, "docx", tid)
    xml = table["content"].encode("utf-8")
    out.mkdir(parents=True, exist_ok=True)
    (out / "table.xml").write_bytes(xml)
    info = {
        "id": tid,
        "document": str(document.relative_to(ROOT)),
        "document_sha256": hashlib.sha256(document.read_bytes()).hexdigest(),
        "block_index": table["index"],
        "source_location": table["loc"],
        "selection_match": table["match"],
        "table_xml_sha256": hashlib.sha256(xml).hexdigest(),
        "table_xml_bytes": len(xml),
    }
    (out / "source.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(info))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--probe"]:
        for tid in sys.argv[2:]:
            extract(tid, HERE / "probes" / "source" / tid)
    else:
        extract("PGS", HERE / "source" / "PGS")
        for tid, name in EXP01.items():
            exp01(tid, name, HERE / "source" / tid)
