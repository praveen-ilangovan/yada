"""Experiment 006: collection ``payments-r1000-with-context``, the r1000 register's table and its surrounding text.

    uv run python eval/experiments/laboratory/exp-006/build.py

**Files written** to ``laboratory/collections/payments-r1000-with-context/``:
- ``register.csv``: a byte-for-byte copy of Experiment 005's ``payments-r1000/register.csv``. That collection is only
  read, never modified.
- ``context.txt``: the document's text outside its table, from ``register.docx`` (the copy given to Codex), read
  with the standard library only:
  - every paragraph of the document body that is not inside the table, in document order, as plain text;
  - one paragraph per line, paragraphs separated by a blank line, ending with a newline;
  - nothing added, removed or reworded, and no markup.

The document has two such paragraphs, both before the table: its heading and one paragraph of introduction. It has
no headers, footers or text after the table.

**Validation, each through a route independent of the build:**
1. ``register.csv``:
   - its bytes equal Experiment 005's CSV (SHA-256 recorded in ``exp-005/conversion.json``);
   - read back with ``csv``, it equals the document's table read by python-docx, every cell.
2. ``context.txt``:
   - its paragraphs equal python-docx's paragraphs (which exclude table cells);
   - they equal the generator's own heading and ``context_before`` (``single-table/generate.py``);
   - every one of the document's ``w:t`` text runs lies in either the table or ``context.txt``, so no text is
     dropped.

Writes ``build.json``.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import shutil
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import docx

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "eval" / "experiments" / "single-table"
SOURCE = DATA / "data" / "r1000" / "register.docx"
CSV_SOURCE = ROOT / "laboratory" / "collections" / "payments-r1000" / "register.csv"
CONVERSION = ROOT / "eval" / "experiments" / "laboratory" / "exp-005" / "conversion.json"
TARGET = ROOT / "laboratory" / "collections" / "payments-r1000-with-context"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def paragraphs_outside_tables(path: Path) -> list[str]:
    """The text of each paragraph directly in the document body, in order: table cells excluded."""
    body = ElementTree.fromstring(zipfile.ZipFile(path).read("word/document.xml")).find(f"{W}body")
    assert body is not None
    return ["".join(t.text or "" for t in p.iter(f"{W}t")) for p in body.findall(f"{W}p")]


def all_runs(path: Path) -> list[str]:
    root = ElementTree.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
    return [t.text or "" for t in root.iter(f"{W}t")]


def generator_text() -> list[str]:
    spec = importlib.util.spec_from_file_location("single_table_generate", DATA / "generate.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    table = module.table([])
    return [table.heading, *table.context_before]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    register, context = TARGET / "register.csv", TARGET / "context.txt"
    shutil.copyfile(CSV_SOURCE, register)
    paragraphs = paragraphs_outside_tables(SOURCE)
    context.write_text("\n\n".join(paragraphs) + "\n", encoding="utf-8")

    document = docx.Document(str(SOURCE))
    with register.open(newline="", encoding="utf-8") as f:
        written = list(csv.reader(f))
    via_python_docx = [[cell.text for cell in row.cells] for row in document.tables[0].rows]
    read_back = context.read_text(encoding="utf-8").removesuffix("\n").split("\n\n")
    table_runs = {t.text or "" for t in ElementTree.fromstring(
        zipfile.ZipFile(SOURCE).read("word/document.xml")).iter(f"{W}tbl") for t in t.iter(f"{W}t")}  # fmt: skip
    checks = {
        "register.csv: bytes equal Experiment 005's CSV": register.read_bytes() == CSV_SOURCE.read_bytes(),
        "register.csv: SHA-256 equals the one recorded in exp-005/conversion.json": sha256(register)
        == json.loads(CONVERSION.read_text())["target_sha256"],
        "register.csv: equals the document's table read by python-docx": written == via_python_docx,
        "register.csv: rows (header included)": len(written),
        "register.csv: columns in every row": sorted({len(r) for r in written}),
        "context.txt: paragraphs": len(read_back),
        "context.txt: equals python-docx's paragraphs, in order": read_back == [p.text for p in document.paragraphs],
        "context.txt: equals the generator's heading and context_before": read_back == generator_text(),
        "context.txt: every text run outside the table is in it": all(
            r in table_runs or r in context.read_text(encoding="utf-8") for r in all_runs(SOURCE)
        ),
        "document: headers and footers hold no text": all(
            not p.text for s in document.sections for p in [*s.header.paragraphs, *s.footer.paragraphs]
        ),
        "payments-r1000: unchanged (SHA-256 as recorded)": sha256(CSV_SOURCE)
        == json.loads(CONVERSION.read_text())["target_sha256"],
        "payments-r1000: holds only register.csv": sorted(p.name for p in CSV_SOURCE.parent.iterdir())
        == ["register.csv"],
    }
    record = {
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": sha256(SOURCE),
        "collection": str(TARGET.relative_to(ROOT)),
        "files": {p.name: {"sha256": sha256(p), "bytes": p.stat().st_size} for p in (register, context)},
        "context_txt": read_back,
        "checks": checks,
    }
    (Path(__file__).parent / "build.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(record, indent=1, ensure_ascii=False))
    assert all(v for v in checks.values() if isinstance(v, bool))


if __name__ == "__main__":
    main()
