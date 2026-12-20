"""Experiment 005: the r1000 register's table, from the DOCX shared with Codex, as a CSV collection.

    uv run python eval/experiments/laboratory/exp-005/convert.py

**Conversion:**
- Reads ``eval/experiments/single-table/data/r1000/register.docx`` (SHA-256 ``cd16adc6…5a50``, byte-identical to the
  copy given to Codex) with the standard library only.
- Writes its one table to ``laboratory/collections/payments-r1000/register.csv``: every row, header included, in
  document order, with each cell's text exactly as in the document.
- Nothing is cleaned, normalised or corrected.
- The text outside the table (the title, and a paragraph stating the £10,000 approval rule) is not part of the CSV.

**Validation, through two routes independent of the conversion:**
1. ``python-docx``, already installed, reads the same table.
2. The generator's ``records.csv``. It holds the underlying values (ISO dates, amounts without a thousands
   separator), while the document shows ``01/04/2024`` and ``3,661.25``. So it is compared by value: each document
   date and amount is converted *for the comparison only*, and every other cell must be identical.

The CSV read back with ``csv`` must equal the document's table, and python-docx's reading of it, exactly: row count,
column count and every cell. It must equal ``records.csv`` value for value.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import docx

ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / "eval" / "experiments" / "single-table" / "data" / "r1000" / "register.docx"
RECORDS = SOURCE.with_name("records.csv")
TARGET = ROOT / "laboratory" / "collections" / "payments-r1000" / "register.csv"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def table_from_xml(path: Path) -> list[list[str]]:
    """The document's one table: each cell's text, its runs joined, from ``word/document.xml``."""
    root = ElementTree.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
    tables = list(root.iter(f"{W}tbl"))
    assert len(tables) == 1, f"expected one table, found {len(tables)}"
    return [
        ["".join(t.text or "" for t in cell.iter(f"{W}t")) for cell in row.iter(f"{W}tc")]
        for row in tables[0].iter(f"{W}tr")
    ]


def as_value(column: str, text: str) -> str:
    """A document cell as ``records.csv`` writes it: for comparison only, never written to the collection."""
    if column == "Payment date":
        return dt.datetime.strptime(text, "%d/%m/%Y").date().isoformat()
    if column == "Amount (£)":
        return text.replace(",", "")
    return text


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    rows = table_from_xml(SOURCE)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    with TARGET.open("w", newline="", encoding="utf-8") as out:
        csv.writer(out, lineterminator="\n").writerows(rows)

    with TARGET.open(newline="", encoding="utf-8") as back:
        written = list(csv.reader(back))
    via_python_docx = [[cell.text for cell in row.cells] for row in docx.Document(str(SOURCE)).tables[0].rows]
    with RECORDS.open(newline="", encoding="utf-8") as generated:
        via_records = list(csv.reader(generated))

    by_value = [written[0]] + [[as_value(c, v) for c, v in zip(written[0], row, strict=True)] for row in written[1:]]
    checks = {
        "rows (header included)": len(written),
        "columns in every row": sorted({len(r) for r in written}),
        "the CSV read back equals the document's table": written == rows,
        "python-docx reads the same table": via_python_docx == written,
        "the generator's records.csv is the same table, value for value": via_records == by_value,
        "cells differing from python-docx": sum(
            a != b for r, s in zip(written, via_python_docx, strict=True) for a, b in zip(r, s, strict=True)
        ),
        "cells differing from records.csv by value": sum(
            a != b for r, s in zip(by_value, via_records, strict=True) for a, b in zip(r, s, strict=True)
        ),
        "cells whose text differs from records.csv (dates and separated amounts)": sum(
            a != b for r, s in zip(written, via_records, strict=True) for a, b in zip(r, s, strict=True)
        ),
    }
    record = {
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": sha256(SOURCE),
        "target": str(TARGET.relative_to(ROOT)),
        "target_sha256": sha256(TARGET),
        "target_bytes": TARGET.stat().st_size,
        "header": written[0],
        "checks": checks,
    }
    (Path(__file__).parent / "conversion.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(record, indent=1, ensure_ascii=False))
    assert checks["the CSV read back equals the document's table"]
    assert checks["python-docx reads the same table"]
    assert checks["the generator's records.csv is the same table, value for value"]


if __name__ == "__main__":
    main()
