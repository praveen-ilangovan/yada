"""Discovery 002 audit, step 1 (any Python 3, standard library only; reads the corpus, writes nothing but its output).

Profiles every ``w:tbl`` in the evaluation corpus's DOCX files: rows, grid columns, rows marked ``w:tblHeader``,
``gridSpan``/``vMerge`` counts, nested tables, words, share of numeric cells, multi-paragraph cells, and the nearest
paragraph before the table (style and text). Output: ``corpus_tables.json`` next to this file.

Usage (from the repository root): python3 eval/experiments/table-ter/discovery-002/audit/corpus_tables.py
"""

import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
CORPUS = HERE.parents[3] / "corpus" / "docx" / "files"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def text(e: ET.Element) -> str:
    return "".join(t.text or "" for t in e.iter(W + "t"))


def style(p: ET.Element) -> str:
    s = p.find(f"{W}pPr/{W}pStyle")
    return s.get(W + "val", "") if s is not None else ""


def before(kids: list[ET.Element], i: int) -> list[str]:
    for k in range(i - 1, -1, -1):
        if kids[k].tag == W + "tbl":
            return ["<table>", ""]
        if kids[k].tag == W + "p" and text(kids[k]).strip():
            return [style(kids[k]), text(kids[k]).strip()[:120]]
    return ["", ""]


def main() -> None:
    out = []
    for f in sorted(CORPUS.glob("*.docx")):
        kids = list(ET.fromstring(zipfile.ZipFile(f).read("word/document.xml")).find(W + "body"))
        n = 0
        for i, el in enumerate(kids):
            if el.tag != W + "tbl":
                continue
            n += 1
            rows = el.findall(W + "tr")
            cells = [tc for r in rows for tc in r.findall(W + "tc")]
            texts = [text(tc).strip() for tc in cells]
            filled = [t for t in texts if t]
            numeric = sum(1 for t in filled if re.fullmatch(r"[-+]?[\d.,]+%?", t.replace(" ", "")))
            out.append(
                {
                    "document": f.stem,
                    "table": n,
                    "rows": len(rows),
                    "grid_columns": len(el.findall(f"{W}tblGrid/{W}gridCol")),
                    "rows_marked_header": sum(1 for r in rows if r.find(f"{W}trPr/{W}tblHeader") is not None),
                    "grid_spans": len(el.findall(f".//{W}gridSpan")),
                    "vmerges": len(el.findall(f".//{W}vMerge")),
                    "nested_tables": len(el.findall(f".//{W}tc//{W}tbl")),
                    "words": sum(len(t.split()) for t in texts),
                    "numeric_share": round(numeric / max(1, len(filled)), 2),
                    "multi_paragraph_cells": sum(
                        1 for tc in cells if len([p for p in tc.findall(W + "p") if text(p).strip()]) > 1
                    ),
                    "empty_cell_share": round(1 - len(filled) / max(1, len(texts)), 2),
                    "first_cells": " | ".join(texts[:4])[:120],
                    "paragraph_before": before(kids, i),
                }
            )
    (HERE / "corpus_tables.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(out)} tables")


if __name__ == "__main__":
    main()
