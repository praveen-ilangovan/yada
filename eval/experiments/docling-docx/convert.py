"""Docling's DOCX converter (``DocumentConverter``, its MS Word backend) run directly on the original DOCX documents, in
this folder's isolated environment. Nothing from YADA is imported.

Documents: the Privacy Act (``eval/corpus/docx/files/document-004.docx``), the concrete appendices
(``document-006.docx``) and Experiment 01's twelve synthetic DOCX documents
(``table-semantics/dataset/documents/docx/``).

For each document, writes ``out/<doc>/``: Docling's own JSON (``document.json``) and Markdown export (``document.md``),
and per table its native exports: ``T<n>.html`` (``export_to_html``), ``T<n>.md`` (``export_to_markdown``),
``T<n>.csv`` (``export_to_dataframe``) and ``T<n>.triplets.txt`` (the triplet serializer Docling's chunkers use).

Comparison (``comparison.json``), per table, against references read from the same DOCX file (the ``w:tbl`` XML, read
here with the standard library) and, for the synthetic tables, Experiment 01's frozen dataset metadata
(``dataset.json``: the number of header rows each table was generated with; used only as ground truth):
- rows and grid columns; merged cells (``gridSpan`` and ``vMerge`` in the XML; ``row_span``/``col_span`` > 1 in
  Docling);
- **header rows**: the leading rows Docling marks ``column_header`` (every cell in the row), the rows the document
  marks ``w:tblHeader``, and the ground truth where there is one; rows Docling marks ``row_header``;
- **cell values**: each XML cell's text (``w:t``, whitespace collapsed) looked for among Docling's cells at the same
  grid position, and overall as a multiset.

Usage (from this folder): uv run python convert.py
"""

import importlib.metadata as md
import json
import re
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from docling.datamodel.base_models import InputFormat
from docling.document_converter import DocumentConverter
from docling_core.transforms.chunker.hierarchical_chunker import ChunkingDocSerializer
from docling_core.types.doc import TableItem

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATASET = ROOT / "eval/experiments/table-semantics/dataset"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
DOCS = {
    "privacy": ROOT / "eval/corpus/docx/files/document-004.docx",
    "concrete": ROOT / "eval/corpus/docx/files/document-006.docx",
    **{p.stem[:3] + "-docx": p for p in sorted((DATASET / "documents" / "docx").glob("*.docx"))},
}


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def xml_tables(path: Path) -> list[dict]:
    """Every top-level w:tbl in the body, in order: rows of (grid col, span, vmerge, text), header marks."""
    root = ET.fromstring(ZipFile(path).read("word/document.xml"))
    body = root.find(W + "body")
    out = []
    for tbl in body.iter(W + "tbl"):
        rows = []
        cells_out = []
        for r, tr in enumerate(tbl.findall(W + "tr")):
            col, row = 0, []
            for tc in tr.findall(W + "tc"):
                pr = tc.find(W + "tcPr")
                gs = pr.find(W + "gridSpan") if pr is not None else None
                span = int(gs.get(W + "val")) if gs is not None else 1
                vm = pr.find(W + "vMerge") if pr is not None else None
                cont = vm is not None and vm.get(W + "val") != "restart"
                text = squash(" ".join("".join(t.text or "" for t in p.iter(W + "t")) for p in tc.iter(W + "p")))
                row.append(
                    {
                        "col": col,
                        "span": span,
                        "vmerge": "continue" if cont else ("restart" if vm is not None else None),
                        "text": text,
                    }
                )
                if not cont:
                    cells_out.append({"row": r, "col": col, "text": text})
                col += span
            rows.append(row)
        out.append(
            {
                "rows": len(rows),
                "grid_cols": len(tbl.findall(f"{W}tblGrid/{W}gridCol")),
                "header_marked": [
                    r for r, tr in enumerate(tbl.findall(W + "tr")) if tr.find(f"{W}trPr/{W}tblHeader") is not None
                ],
                "col_spans": sum(1 for row in rows for c in row if c["span"] > 1),
                "vmerge_runs": sum(1 for row in rows for c in row if c["vmerge"] == "restart"),
                "cells": cells_out,
                "nested": tbl.find(f".//{W}tc//{W}tbl") is not None,
            }
        )
    return out


def truth() -> dict[str, int]:
    d = json.loads((DATASET / "dataset.json").read_text())
    return {t["id"][:3] + "-docx": t["header_rows"] for t in d["tables"]}


def docling_table(doc, item: TableItem) -> dict:
    data = item.data
    grid = data.grid
    lead = 0
    while lead < data.num_rows and all(c.column_header for c in grid[lead]):
        lead += 1
    return {
        "rows": data.num_rows,
        "cols": data.num_cols,
        "leading_column_header_rows": lead,
        "rows_with_any_column_header": sorted({c.start_row_offset_idx for c in data.table_cells if c.column_header}),
        "row_header_cells": sum(1 for c in data.table_cells if c.row_header),
        "col_spans": sum(1 for c in data.table_cells if c.col_span > 1),
        "row_spans": sum(1 for c in data.table_cells if c.row_span > 1),
        "cells": [
            {
                "row": c.start_row_offset_idx,
                "col": c.start_col_offset_idx,
                "text": squash(c.text),
                "rs": c.row_span,
                "cs": c.col_span,
            }
            for c in data.table_cells
        ],
    }


def compare(x: dict, d: dict) -> dict:
    at = {(c["row"], c["col"]): c["text"] for c in d["cells"]}
    same_pos = sum(1 for c in x["cells"] if at.get((c["row"], c["col"])) == c["text"])
    xs = Counter(c["text"] for c in x["cells"] if c["text"])
    ds = Counter(c["text"] for c in d["cells"] if c["text"])
    missing = list((xs - ds).elements())
    extra = list((ds - xs).elements())
    return {
        "xml_cells": len(x["cells"]),
        "same_text_same_position": same_pos,
        "nonempty_texts_missing_in_docling": len(missing),
        "nonempty_texts_extra_in_docling": len(extra),
        "missing_examples": missing[:5],
        "extra_examples": extra[:5],
    }


def main() -> None:
    converter = DocumentConverter(allowed_formats=[InputFormat.DOCX])
    gt = truth()
    report = {"versions": {p: md.version(p) for p in ("docling", "docling-core", "python-docx")}, "documents": {}}
    for name, path in DOCS.items():
        result = converter.convert(path)
        doc = result.document
        out = HERE / "out" / name
        out.mkdir(parents=True, exist_ok=True)
        (out / "document.json").write_text(json.dumps(doc.export_to_dict(), ensure_ascii=False, indent=1) + "\n")
        (out / "document.md").write_text(doc.export_to_markdown() + "\n")
        xml = xml_tables(path)
        tables = [it for it, _ in doc.iterate_items() if isinstance(it, TableItem)]
        entries = []
        for n, item in enumerate(tables, 1):
            (out / f"T{n}.html").write_text(item.export_to_html(doc=doc) + "\n")
            (out / f"T{n}.md").write_text(item.export_to_markdown(doc=doc) + "\n")
            item.export_to_dataframe(doc=doc).to_csv(out / f"T{n}.csv", index=False)
            (out / f"T{n}.triplets.txt").write_text(ChunkingDocSerializer(doc=doc).serialize(item=item).text + "\n")
            d = docling_table(doc, item)
            e = {"table": n, "docling": {k: v for k, v in d.items() if k != "cells"}}
            if n <= len(xml):
                x = xml[n - 1]
                e["xml"] = {k: v for k, v in x.items() if k != "cells"}
                e["cells"] = compare(x, d)
            if name in gt:
                e["true_header_rows"] = gt[name]
            entries.append(e)
        report["documents"][name] = {"xml_tables": len(xml), "docling_tables": len(tables), "tables": entries}
        print(name, len(xml), "xml tables;", len(tables), "docling tables", flush=True)
    (HERE / "comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
