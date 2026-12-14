"""Step 2 (this folder's isolated environment): deterministic table representations D and E, and Docling's own.

No model reads or rewrites any text: every line of every output is cell text, header text, or a fixed separator.

1. **Table model.** The table's ``w:tbl`` (``source/<ID>/table.xml``, from ``extract.py``) is read into Docling's
   source-independent table model (``docling_core`` ``TableData``/``TableCell``): one cell per ``w:tc``, ``gridSpan`` as
   ``col_span``, a ``vMerge`` run as one cell with ``row_span``, rows marked ``w:tblHeader`` as ``column_header``.
   A cell's text is its paragraphs' text, one paragraph per line (``w:t`` text; ``w:tab`` a space, ``w:br`` a line
   break; paragraphs without text left out). Docling's ``grid`` resolves the spans into a row x column grid.
2. **D, header-bound records** (``D.txt``): one record per body row, in order, records separated by a blank line.
   A column's header path is the text of each distinct header cell above it, top to bottom (a header cell's own
   paragraphs joined by " / "; levels by U+203A, a right-pointing angle quotation mark, between spaces). The path
   prefix that is one and the same header cell for every column (a header spanning the whole table) is written
   once, as the record's first line; then one line per
   column: "<rest of the path>: <value>". A value of several paragraphs starts on the next line, one paragraph per
   line, indented two spaces. A cell spanning several rows gives its value to each row it spans; one spanning
   several columns is written once, under its columns' paths joined by " + ". An empty cell is "(empty)".
3. **E, value statements** (``E.txt``): one statement per body cell outside the identifier column, row by row,
   separated by blank lines: "[<identifier header>: <identifier value>] <full header path> = <value>", values of
   several paragraphs as in D. The identifier column is the leftmost column whose body cells are all single, non-empty,
   unspanned and distinct (a deterministic rule; that the column *means* "identifier" is an assumption, recorded).
   Without one, the identifier is "[body row <n>]", flagged as positional.
4. **Docling's own** (``reference/``, for comparison, unchanged): its triplet serializer (the one its chunkers use),
   its DataFrame export as records, and its HTML export.
5. **Checks**: every header and body paragraph appears verbatim as a line or line ending in D and E.

A logical table model (``source/<ID>/table.json``: Experiment 01's ``header_rows``/``body_rows``, each cell with its
text, ``rowspan``, ``colspan`` and note markers) is read into the same ``TableData`` instead (``read_logical``):
cells placed left to right in the first free grid column, header rows as ``column_header``, a note marker appended
to its cell's text as " [<marker>]". Where the source gives a caption or footnotes (``source.json``), a second pair
is written to ``captioned/``: the caption, a blank line, D or E unchanged, a blank line, then each footnote as
"[<marker>] <text>". Whether table-level caption and notes belong in the representation is a decision under review.

Probes (``probes/source/<ID>/``: other tables, or synthetic ones, used only to see how the same rules behave
elsewhere) are written to ``probes/representations/<ID>/``.

Usage (from this folder): uv run python generate.py [ID ...]   (default: PGS)
"""

import hashlib
import importlib.metadata as md
import json
import platform
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from docling_core.transforms.chunker.hierarchical_chunker import ChunkingDocSerializer
from docling_core.types.doc import DoclingDocument, TableCell, TableData

HERE = Path(__file__).resolve().parent
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
PARA_SEP, LEVEL_SEP, SPAN_SEP = " / ", " \u203a ", " + "


def sha256(data: bytes | str) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


# --- 1. table model ------------------------------------------------------------------------------------------------


def paragraph_text(p: ET.Element) -> str:
    parts = []
    for node in p.iter():
        if node.tag == W + "t" and node.text:
            parts.append(node.text)
        elif node.tag == W + "tab":
            parts.append(" ")
        elif node.tag in (W + "br", W + "cr"):
            parts.append("\n")
    return "".join(parts).strip()


def read_wtbl(xml: str) -> tuple[TableData, dict]:
    """The table as Docling's TableData, and facts about the reading (for the record)."""
    prefixes = sorted(
        set(re.findall(r"</?([A-Za-z][\w.-]*):", xml)) | set(re.findall(r"\s([A-Za-z][\w.-]*):[\w.-]+=", xml))
    )
    declared = " ".join(
        f'xmlns:{p}="{W[1:-1] if p == "w" else "urn:ter:" + p}"' for p in prefixes if p not in ("xml", "xmlns")
    )
    tbl = ET.fromstring(f"<root {declared}>{xml}</root>").find(W + "tbl")
    if tbl is None:
        raise ValueError("no w:tbl")
    if tbl.find(f".//{W}tc//{W}tbl") is not None:
        raise ValueError("nested tables are not handled")
    num_cols = len(tbl.findall(f"{W}tblGrid/{W}gridCol"))
    cells: list[dict] = []
    open_vmerge: dict[int, dict] = {}  # grid column -> the cell a vMerge run started
    trs = tbl.findall(W + "tr")
    for r, tr in enumerate(trs):
        header = tr.find(f"{W}trPr/{W}tblHeader") is not None
        col = 0
        for tc in tr.findall(W + "tc"):
            pr = tc.find(W + "tcPr")
            span_el = pr.find(W + "gridSpan") if pr is not None else None
            span = int(span_el.get(W + "val")) if span_el is not None else 1
            vm = pr.find(W + "vMerge") if pr is not None else None
            if vm is not None and vm.get(W + "val") != "restart" and col in open_vmerge:
                open_vmerge[col]["end_row"] = r + 1  # continuation: the run's cell grows by a row
            else:
                paras = [t for t in (paragraph_text(p) for p in tc.findall(W + "p")) if t]
                cell = {"row": r, "end_row": r + 1, "col": col, "span": span, "paras": paras, "header": header}
                cells.append(cell)
                if vm is not None:
                    open_vmerge[col] = cell
                else:
                    open_vmerge.pop(col, None)
            col += span
    data = TableData(
        num_rows=len(trs),
        num_cols=num_cols,
        table_cells=[
            TableCell(
                text="\n".join(c["paras"]),
                row_span=c["end_row"] - c["row"],
                col_span=c["span"],
                start_row_offset_idx=c["row"],
                end_row_offset_idx=c["end_row"],
                start_col_offset_idx=c["col"],
                end_col_offset_idx=c["col"] + c["span"],
                column_header=c["header"],
            )
            for c in cells
        ],
    )
    facts = {
        "rows": len(trs),
        "grid_columns": num_cols,
        "cells": len(cells),
        "header_rows_marked": [r for r, tr in enumerate(trs) if tr.find(f"{W}trPr/{W}tblHeader") is not None],
        "column_spans": [(c["row"], c["col"], c["span"]) for c in cells if c["span"] > 1],
        "row_spans": [(c["row"], c["col"], c["end_row"] - c["row"]) for c in cells if c["end_row"] - c["row"] > 1],
        "multi_paragraph_cells": [(c["row"], c["col"], len(c["paras"])) for c in cells if len(c["paras"]) > 1],
        "empty_cells": [(c["row"], c["col"]) for c in cells if not c["paras"]],
        "row_header_marked": False,  # WordprocessingML has no per-cell row-header flag; tblLook firstColumn is styling
    }
    return data, facts


def read_logical(table: dict) -> tuple[TableData, dict]:
    """A logical table model (Experiment 01's tables/<name>.json) as Docling's TableData, and facts about it."""
    rows = table["header_rows"] + table["body_rows"]
    taken: set[tuple[int, int]] = set()
    cells: list[dict] = []
    for r, row in enumerate(rows):
        col = 0
        for c in row["cells"]:
            while (r, col) in taken:
                col += 1
            rs, cs = c.get("rowspan", 1), c.get("colspan", 1)
            text = c["text"] + "".join(f" [{m}]" for m in c.get("notes", []))
            cells.append({"row": r, "end_row": r + rs, "col": col, "span": cs, "text": text, "role": row["role"]})
            taken |= {(r + i, col + j) for i in range(rs) for j in range(cs)}
            col += cs
    num_cols = max(c for _, c in taken) + 1
    data = TableData(
        num_rows=len(rows),
        num_cols=num_cols,
        table_cells=[
            TableCell(
                text=c["text"],
                row_span=c["end_row"] - c["row"],
                col_span=c["span"],
                start_row_offset_idx=c["row"],
                end_row_offset_idx=c["end_row"],
                start_col_offset_idx=c["col"],
                end_col_offset_idx=c["col"] + c["span"],
                column_header=c["role"] == "header",
            )
            for c in cells
        ],
    )
    facts = {
        "rows": len(rows),
        "grid_columns": num_cols,
        "cells": len(cells),
        "header_rows_marked": [r for r, row in enumerate(rows) if row["role"] == "header"],
        "row_roles": sorted({row["role"] for row in rows}),
        "column_spans": [(c["row"], c["col"], c["span"]) for c in cells if c["span"] > 1],
        "row_spans": [(c["row"], c["col"], c["end_row"] - c["row"]) for c in cells if c["end_row"] - c["row"] > 1],
        "multi_paragraph_cells": [],
        "empty_cells": [(c["row"], c["col"]) for c in cells if not c["text"]],
        "row_header_marked": False,
    }
    return data, facts


# --- shared: header paths --------------------------------------------------------------------------------------------


def key(cell: TableCell) -> tuple[int, int]:
    return cell.start_row_offset_idx, cell.start_col_offset_idx


def label(cell: TableCell) -> str:
    return PARA_SEP.join(cell.text.split("\n"))


def structure(data: TableData) -> dict:
    grid = data.grid
    n_head = 0
    while n_head < data.num_rows and all(c.column_header for c in grid[n_head]):
        n_head += 1
    paths: list[list[TableCell]] = []
    for j in range(data.num_cols):
        path: list[TableCell] = []
        for i in range(n_head):
            cell = grid[i][j]
            if cell.text and (not path or key(path[-1]) != key(cell)):
                path.append(cell)
        paths.append(path)
    common = 0  # levels that are the same header cell in every column
    while all(len(p) > common for p in paths) and len({key(p[common]) for p in paths}) == 1:
        common += 1
    body = list(range(n_head, data.num_rows))
    ident = None
    for j in range(data.num_cols):
        cells = [grid[r][j] for r in body]
        texts = [c.text for c in cells]
        unspanned = all(c.row_span == 1 and c.col_span == 1 for c in cells)
        if unspanned and all(texts) and len(set(texts)) == len(texts) and "\n" not in "".join(texts):
            ident = j
            break
    return {"grid": grid, "header_rows": n_head, "paths": paths, "common": common, "body": body, "identifier": ident}


def value_lines(head: str, cell_text: str) -> list[str]:
    if not cell_text:
        return [f"{head}(empty)"]
    paras = cell_text.split("\n")
    if len(paras) == 1:
        return [f"{head}{paras[0]}"]
    return [head.rstrip(), *[f"  {p}" for p in paras]]


def path_text(cells: list[TableCell]) -> str:
    return LEVEL_SEP.join(label(c) for c in cells)


# --- 2. D -------------------------------------------------------------------------------------------------------


def representation_d(s: dict, num_cols: int) -> str:
    grid, paths, common = s["grid"], s["paths"], s["common"]
    prefix = path_text(paths[0][:common]) if common else ""
    records = []
    for r in s["body"]:
        lines = [prefix] if prefix else []
        j = 0
        while j < num_cols:
            cell = grid[r][j]
            cols = range(j, min(cell.end_col_offset_idx, num_cols)) if cell.col_span > 1 else range(j, j + 1)
            rel = [path_text(paths[c][common:]) or f"column {c + 1}" for c in cols]
            name = SPAN_SEP.join(dict.fromkeys(rel))
            lines += value_lines(f"{name}: ", cell.text)
            j = cols[-1] + 1
        records.append("\n".join(lines))
    return "\n\n".join(records) + "\n"


# --- 3. E -------------------------------------------------------------------------------------------------------


def representation_e(s: dict, num_cols: int) -> str:
    grid, paths, ident = s["grid"], s["paths"], s["identifier"]
    statements = []
    for n, r in enumerate(s["body"], start=1):
        if ident is not None:
            id_name = path_text(paths[ident][s["common"] :]) or f"column {ident + 1}"
            rid = f"[{id_name}: {grid[r][ident].text}]"
        else:
            rid = f"[body row {n}]"
        j = 0
        while j < num_cols:
            cell = grid[r][j]
            cols = range(j, min(cell.end_col_offset_idx, num_cols)) if cell.col_span > 1 else range(j, j + 1)
            if j != ident:
                full = SPAN_SEP.join(dict.fromkeys(path_text(paths[c]) or f"column {c + 1}" for c in cols))
                statements.append("\n".join(value_lines(f"{rid} {full} = ", cell.text)))
            j = cols[-1] + 1
    return "\n\n".join(statements) + "\n"


# --- 5. checks ----------------------------------------------------------------------------------------------------


def check(data: TableData, text: str, name: str) -> list[str]:
    lines = [ln.strip() for ln in text.splitlines()]
    missing = []
    for cell in data.table_cells:
        for para in cell.text.split("\n"):
            if para and not any(ln == para or ln.endswith(para) or para in ln for ln in lines):
                missing.append(f"{name}: r{cell.start_row_offset_idx}c{cell.start_col_offset_idx}: {para[:60]}")
    return missing


# --- main -------------------------------------------------------------------------------------------------------


def main(ids: list[str]) -> None:
    versions = {p: md.version(p) for p in ("docling-core", "pandas", "pydantic")}
    for tid in ids:
        base = HERE / "probes" if (HERE / "probes" / "source" / tid).exists() else HERE
        src = base / "source" / tid
        source_file = src / "table.xml" if (src / "table.xml").exists() else src / "table.json"
        source_bytes = source_file.read_bytes()
        if source_file.suffix == ".xml":
            data, facts = read_wtbl(source_bytes.decode("utf-8"))
        else:
            data, facts = read_logical(json.loads(source_bytes))
        source_info = json.loads((src / "source.json").read_text(encoding="utf-8"))
        s = structure(data)
        out = base / "representations" / tid
        (out / "reference").mkdir(parents=True, exist_ok=True)
        d_text = representation_d(s, data.num_cols)
        e_text = representation_e(s, data.num_cols)
        (out / "D.txt").write_text(d_text, encoding="utf-8")
        (out / "E.txt").write_text(e_text, encoding="utf-8")
        captioned = {}
        if source_info.get("caption") or source_info.get("footnotes"):
            head = f"{source_info['caption']}\n\n" if source_info.get("caption") else ""
            notes = "".join(f"[{n['marker']}] {n['text']}\n" for n in source_info.get("footnotes", []))
            tail = f"\n{notes}" if notes else ""
            captioned = {"captioned/D.txt": head + d_text + tail, "captioned/E.txt": head + e_text + tail}
            (out / "captioned").mkdir(exist_ok=True)
            for name, text in captioned.items():
                (out / name).write_text(text, encoding="utf-8")

        doc = DoclingDocument(name=tid)
        item = doc.add_table(data=data)
        refs = {
            "docling-triplet.txt": ChunkingDocSerializer(doc=doc).serialize(item=item).text + "\n",
            "docling-records.json": json.dumps(
                item.export_to_dataframe(doc=doc).to_dict(orient="records"), ensure_ascii=False, indent=1
            )
            + "\n",
            "docling-table.html": item.export_to_html(doc=doc) + "\n",
            "docling-tabledata.json": data.model_dump_json(indent=1) + "\n",
        }
        for name, text in refs.items():
            (out / "reference" / name).write_text(text, encoding="utf-8")

        missing = check(data, d_text, "D") + check(data, e_text, "E")
        ident = s["identifier"]
        record = {
            "id": tid,
            "source": source_info,
            "source_file": source_file.name,
            "source_sha256": sha256(source_bytes),
            "reading": facts,
            "structure": {
                "header_rows": s["header_rows"],
                "header_paths": [[label(c) for c in p] for p in s["paths"]],
                "levels_common_to_all_columns": s["common"],
                "identifier_column": ident,
                "identifier_rule": "leftmost column whose body cells are single, non-empty, unspanned and distinct",
                "identifier_is_assumption": True,
            },
            "separators": {
                "cell_paragraphs_in_headers": PARA_SEP,
                "header_levels": LEVEL_SEP,
                "spanned_columns": SPAN_SEP,
            },
            "checks": {"paragraphs_missing": missing},
            "outputs_sha256": {
                "D.txt": sha256(d_text),
                "E.txt": sha256(e_text),
                **{k: sha256(v) for k, v in captioned.items()},
                **{f"reference/{k}": sha256(v) for k, v in refs.items()},
            },
            "environment": {"python": platform.python_version(), **versions},
            "script_sha256": sha256(Path(__file__).read_bytes()),
        }
        (out / "run.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({"id": tid, "missing": missing, **record["outputs_sha256"]}, ensure_ascii=False))
        if missing:
            sys.exit("paragraphs missing from a representation")


if __name__ == "__main__":
    main(sys.argv[1:] or ["PGS"])
