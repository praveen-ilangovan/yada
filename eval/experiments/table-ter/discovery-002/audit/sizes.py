"""Discovery 002 audit, step 2 (this folder's isolated environment): how the approved D/E rules read each candidate.

Builds D and E **in memory only** with ``generate.py``'s unchanged functions, to record, per candidate table, the
header rows the rules detect, the identifier column E would use, and an estimated token size. Nothing is written
except ``sizes.json`` next to this file; no representation file, embedding or model call is made.

Token estimate: qwen3-embedding splits digits one per token, so ``digits + other characters / 4``, times 1.3. On
discovery-001's eight measured files the unscaled estimate was 0.87-1.32 times the measured count, so x1.3 is a rough
upper bound, not a measurement. Fit is to be measured with Ollama at freeze, after approval.

Markdown has no reader under the approved rules. Real Markdown tables are read here by a minimal pipe-table parse (the
first row as the header, cells verbatim) only to size them; whether such a reader is adopted is a decision for review.

Usage (from ``eval/experiments/table-ter``): uv run python discovery-002/audit/sizes.py
"""

import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
TER = HERE.parents[1]
sys.path.insert(0, str(TER))

import generate as g  # noqa: E402
from docling_core.types.doc import TableCell, TableData  # noqa: E402

EVAL = TER.parents[1]
ET.register_namespace("w", g.W[1:-1])
DOCX = {
    "document-004": range(1, 11),
    "document-003": range(1, 8),
    "document-006": [1, 4, 8, 10],
    "document-001": [1, 12, 13],
    "document-005": [1, 2],
}


def estimate(t: str) -> int:
    digits = len(re.findall(r"\d", t))
    return round((digits + (len(t) - digits) / 4) * 1.3)


def profile(name: str, data: TableData) -> dict:
    s = g.structure(data)
    d = g.representation_d(s, data.num_cols)
    e = g.representation_e(s, data.num_cols)
    ident = s["identifier"]
    return {
        "table": name,
        "rows": data.num_rows,
        "columns": data.num_cols,
        "header_rows_detected": s["header_rows"],
        "identifier": "positional" if ident is None else (g.path_text(s["paths"][ident]) or f"column {ident + 1}"),
        "D_tokens_est": estimate(d),
        "E_tokens_est": estimate(e),
        "fits_2048_est": max(estimate(d), estimate(e)) <= 2048,
    }


def pipe_tables(path: Path) -> list[tuple[int, list[str]]]:
    lines = path.read_text().split("\n")
    out, i = [], 0
    while i < len(lines) - 1:
        if lines[i].strip().startswith("|") and re.match(r"^\s*\|?\s*:?-{3,}", lines[i + 1]):
            j, rows = i + 2, [lines[i]]
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(lines[j])
                j += 1
            out.append((i + 1, rows))
            i = j
        else:
            i += 1
    return out


def md_table(rows: list[str]) -> TableData:
    cells = [[c.strip() for c in re.split(r"(?<!\\)\|", r.strip().strip("|"))] for r in rows]
    n = max(len(c) for c in cells)
    return TableData(
        num_rows=len(cells),
        num_cols=n,
        table_cells=[
            TableCell(
                text=row[j] if j < len(row) else "",
                start_row_offset_idx=r,
                end_row_offset_idx=r + 1,
                start_col_offset_idx=j,
                end_col_offset_idx=j + 1,
                column_header=r == 0,
            )
            for r, row in enumerate(cells)
            for j in range(n)
        ],
    )


def main() -> None:
    out = []
    for doc, picks in DOCX.items():
        body = ET.fromstring(zipfile.ZipFile(EVAL / "corpus/docx/files" / f"{doc}.docx").read("word/document.xml"))
        tables = [e for e in body.find(g.W + "body") if e.tag == g.W + "tbl"]
        for i in picks:
            data, _ = g.read_wtbl(ET.tostring(tables[i - 1], encoding="unicode"))
            out.append(profile(f"{doc} table {i}", data))
    for p in sorted((EVAL / "experiments/table-semantics/dataset/tables").glob("*.json")):
        data, _ = g.read_logical(json.loads(p.read_text()))
        out.append(profile(p.stem, data))
    for doc in ("document-004", "document-005"):
        for line, rows in pipe_tables(EVAL / "corpus/markdown/files" / f"{doc}.md"):
            out.append(profile(f"markdown {doc} line {line}", md_table(rows)))
    (HERE / "sizes.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for o in out:
        print(o)


if __name__ == "__main__":
    main()
