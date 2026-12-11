"""Candidate model inputs for Experiment 01: alternative ways of giving one table to a model.

EXPERIMENTAL INPUTS ONLY. None of these is a proposal for how YADA should store, embed or present tables.

Every representation is built from the logical ``Table`` (or, for ``yada_*``, from YADA's own extraction of the
rendered file), and declares which information elements (``model.ELEMENTS``) it carries: ``yes``, ``partial`` or
``no``. Comparing what a model recovers against what its input carried is how the experiment answers "what
information does a model require".
"""

from __future__ import annotations

import json
from html import escape
from typing import Any

from model import ELEMENTS, Table
from render_markdown import notes_lines, pipe_table

HEAD_ROWS, TAIL_ROWS, SAMPLE_ROWS, PROFILE_ROWS = 20, 5, 30, 5
LARGE = 30  # a table with more data rows than this gets distinct head/sample/profile variants


def carries(**kw: str) -> dict[str, str]:
    base = dict.fromkeys(ELEMENTS, "no")
    base.update(kw)
    return base


STRUCTURED = dict(
    cells="yes", column_headers="yes", header_hierarchy="yes", spans="yes", row_structure="yes", all_rows="yes"
)


# ---- context wrappers ------------------------------------------------------------------------------------------------


def caption_block(table: Table) -> str:
    lines = []
    if table.caption:
        lines.append(f"Caption ({table.caption_position} the table): {table.caption}")
    else:
        lines.append("Caption: (the table has no caption)")
    notes = notes_lines(table)
    if notes:
        lines.append("Notes under the table:")
        lines += [f"  {n}" for n in notes]
    return "\n".join(lines)


def context_block(table: Table) -> str:
    before = "\n\n".join(table.context_before)
    after = "\n\n".join(table.context_after)
    return f"Section heading: {table.heading}\n\nText before the table:\n{before}\n\nText after the table:\n{after}"


def wrap(table: Table, body: str, level: str) -> str:
    parts = []
    if level == "ctx":
        parts.append(context_block(table))
    if level in ("cap", "ctx"):
        parts.append(caption_block(table))
    parts.append("Table:\n" + body if level != "bare" else body)
    return "\n\n".join(parts) + "\n"


def level_carries(base: dict[str, str], level: str) -> dict[str, str]:
    out = dict(base)
    if level in ("cap", "ctx"):
        out["caption"] = "yes"
        out["footnotes"] = "yes"
    if level == "ctx":
        out["context"] = "yes"
    return out


# ---- table bodies ----------------------------------------------------------------------------------------------------


def plain_rows(table: Table) -> str:
    """Cell texts row by row, tab-separated; a spanned cell's text once, at its anchor. No structure marked."""
    lines = []
    for grid in (table.header_grid(), table.body_grid()):
        for row in grid:
            lines.append("\t".join(cell.display if anchor else "" for cell, anchor, _, _ in row).rstrip("\t"))
    return "\n".join(lines)


def html(table: Table, rows: list[int] | None = None, omitted_note: str | None = None) -> str:
    """HTML grid: thead/tbody, th with scope, colspan/rowspan, row roles as classes. ``rows`` selects body rows."""
    out = ["<table>", "<thead>"]
    for row in table.header_rows:
        cells = "".join(
            f'<th{_span(c.colspan, c.rowspan)} scope="{"colgroup" if c.colspan > 1 else "col"}">'
            f"{escape(c.display)}</th>"
            for c in row.cells
        )
        out.append(f"<tr>{cells}</tr>")
    out += ["</thead>", "<tbody>"]
    selected = range(len(table.body_rows)) if rows is None else rows
    previous = -1
    for r in selected:
        if omitted_note and previous >= 0 and r != previous + 1:
            out.append(f'<tr class="omitted"><td colspan="{table.n_cols}">[{r - previous - 1} rows omitted]</td></tr>')
        previous = r
        row = table.body_rows[r]
        cells = []
        for k, c in enumerate(row.cells):
            is_stub = k == 0 and (row.role != "body" or table.columns[0].role == "stub")
            tag = "th" if is_stub else "td"
            scope = ' scope="row"' if is_stub and row.role != "group" else (' scope="rowgroup"' if is_stub else "")
            cells.append(f"<{tag}{_span(c.colspan, c.rowspan)}{scope}>{escape(c.display)}</{tag}>")
        cls = f' class="{row.role}"' if row.role != "body" else ""
        out.append(f"<tr{cls}>{''.join(cells)}</tr>")
    out += ["</tbody>", "</table>"]
    if omitted_note:
        out.append(omitted_note)
    return "\n".join(out)


def _span(colspan: int, rowspan: int) -> str:
    return (f' colspan="{colspan}"' if colspan > 1 else "") + (f' rowspan="{rowspan}"' if rowspan > 1 else "")


def cell_json(table: Table) -> str:
    """Every anchor cell with its position, spans, kind, value, header path and row path."""
    hpaths, rpaths = table.header_paths(), table.row_paths()
    cells: list[dict[str, Any]] = []
    for r, line in enumerate(table.body_grid()):
        for c, (cell, anchor, _, _) in enumerate(line):
            if not anchor:
                continue
            item: dict[str, Any] = {"row": r, "col": c, "text": cell.text, "kind": cell.kind}
            if cell.value is not None:
                item["value"] = cell.value
            if cell.colspan > 1 or cell.rowspan > 1:
                item["span"] = {"rows": cell.rowspan, "cols": cell.colspan}
                item["covers_columns"] = [" / ".join(hpaths[k]) for k in range(c, c + cell.colspan)]
            else:
                item["column"] = " / ".join(hpaths[c])
            if rpaths[r]:
                item["row_path"] = rpaths[r]
            if table.body_rows[r].role != "body":
                item["row_role"] = table.body_rows[r].role
            if cell.notes:
                item["notes"] = cell.notes
            cells.append(item)
    header_notes = {
        " / ".join(hpaths[c]): row[c][0].notes
        for row in table.header_grid()
        for c in range(table.n_cols)
        if row[c][1] and row[c][0].notes
    }
    doc: dict[str, Any] = {
        "columns": [
            {"index": c, "header_path": hpaths[c], "unit": col.unit, "kind": col.kind, "role": col.role}
            for c, col in enumerate(table.columns)
        ],
        "body_rows": len(table.body_rows),
        "cells": cells,
    }
    if header_notes:
        doc["header_notes"] = header_notes
    return json.dumps(doc, ensure_ascii=False, indent=1)


def records(table: Table) -> str:
    """One line per body row: 'row path: header path = value; ...', spanned values repeated into each covered row."""
    hpaths, rpaths = table.header_paths(), table.row_paths()
    lines = []
    for r, line in enumerate(table.body_grid()):
        role = table.body_rows[r].role
        if role == "group":
            lines.append(f"[group] {line[0][0].text}")
            continue
        fields = []
        for c, (cell, _anchor, _, _) in enumerate(line):
            if table.columns[c].role == "stub" or not cell.text:
                continue
            fields.append(f"{' > '.join(hpaths[c])} = {cell.display}")
        prefix = f"[{role}] " if role != "body" else ""
        lines.append(f"{prefix}{' > '.join(rpaths[r]) or f'Row {r + 1}'}: " + "; ".join(fields))
    return "\n".join(lines)


def _data_rows(table: Table) -> list[int]:
    return [r for r, row in enumerate(table.body_rows) if row.role == "body"]


def head_tail_rows(table: Table) -> list[int]:
    data = _data_rows(table)
    keep = set(data[:HEAD_ROWS] + data[-TAIL_ROWS:])
    keep |= {r for r, row in enumerate(table.body_rows) if row.role != "body"}
    return sorted(keep)


def sample_rows(table: Table) -> list[int]:
    data = _data_rows(table)
    if len(data) <= SAMPLE_ROWS:
        chosen = set(data)
    else:
        step = len(data) / SAMPLE_ROWS
        chosen = {data[int(i * step)] for i in range(SAMPLE_ROWS)}
    chosen |= {r for r, row in enumerate(table.body_rows) if row.role != "body"}
    return sorted(chosen)


def profile(table: Table) -> str:
    """Column profiles computed over every data row, plus the first rows as an HTML grid."""
    data = _data_rows(table)
    grid = table.body_grid()
    hpaths = table.header_paths()
    lines = [f"Data rows: {len(data)}; other rows: {len(table.body_rows) - len(data)} (groups, subtotals, totals).", ""]
    for c, col in enumerate(table.columns):
        cells = [grid[r][c][0] for r in data if grid[r][c][1]]
        vals = [x.value for x in cells if x.value is not None and col.kind == "number"]
        blanks = sum(1 for x in cells if not x.text)
        name = " / ".join(hpaths[c])
        if vals:
            fv = [float(v) for v in vals]
            mean = sum(fv) / len(fv)
            lines.append(
                f"- {name}: numeric, {len(vals)} values, min {min(fv):g}, max {max(fv):g}, mean {mean:.2f}, "
                f"sum {sum(fv):g}" + (f", {blanks} blank" if blanks else "")
            )
        else:
            counts: dict[str, int] = {}
            for x in cells:
                if x.text:
                    counts[x.text] = counts.get(x.text, 0) + 1
            top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:6]
            lines.append(
                f"- {name}: {len(counts)} distinct values; most common: "
                + ", ".join(f"{k} ({v})" for k, v in top)
                + (f"; {blanks} blank" if blanks else "")
            )
    first = data[:PROFILE_ROWS] + [r for r, row in enumerate(table.body_rows) if row.role != "body"]
    lines += ["", f"First {PROFILE_ROWS} data rows (and any group, subtotal or total rows):", ""]
    lines.append(html(table, sorted(set(first)), omitted_note=f"[{len(data)} data rows in all]"))
    return "\n".join(lines)


# ---- the catalogue of representations --------------------------------------------------------------------------------


def build(table: Table, yada: dict[str, dict[str, Any] | None]) -> list[dict[str, Any]]:
    """All representations of one table: id, file extension, content, carried elements and a note."""
    reps: list[dict[str, Any]] = []
    n_data = len(_data_rows(table))

    def add(rep_id: str, ext: str, content: str, carried: dict[str, str], note: str, **extra: Any) -> None:
        reps.append({"id": rep_id, "ext": ext, "content": content, "carries": carried, "note": note, **extra})

    # YADA today, per format
    for fmt in ("md", "docx", "pdf"):
        info = yada.get(fmt)
        if info is None:
            continue
        tables = info["tables"]
        if fmt == "pdf":
            parts = [
                f"--- TABLE block {i + 1} of {len(tables)} (pages {t['pages'][0] + 1}-{t['pages'][1] + 1}) ---\n"
                f"{t['content']}"
                for i, t in enumerate(tables)
            ]
            text = "\n".join(parts)
            add(
                "yada_pdf",
                "txt",
                text,
                YADA_CARRIES["pdf"],
                "PDF parser + content reader: flat text of every TABLE block found (one block per page).",
                yada_blocks=len(tables),
            )
            if len(tables) > 1:
                add(
                    "yada_pdf.first_block",
                    "txt",
                    tables[0]["content"],
                    {**YADA_CARRIES["pdf"], "all_rows": "no"},
                    "Only the first TABLE block: what a reader sees from one block of a continued table.",
                    yada_blocks=1,
                )
        else:
            text = "\n".join(t["content"] for t in tables)
            add(
                f"yada_{fmt}",
                "xml" if fmt == "docx" else "md",
                text,
                YADA_CARRIES[fmt],
                f"{fmt.upper()} parser + content reader: the TABLE block's content as the agent receives it.",
                yada_blocks=len(tables),
            )

    add(
        "plain_rows",
        "txt",
        plain_rows(table) + "\n",
        carries(
            cells="yes",
            column_headers="yes",
            header_hierarchy="partial",
            spans="partial",
            row_structure="partial",
            all_rows="yes",
        ),
        "Tab-separated cell text, header rows first; spans and row roles unmarked.",
    )
    md_body = "\n".join(pipe_table(table))
    html_body = html(table)
    for level in ("bare", "cap", "ctx"):
        add(
            f"markdown.{level}",
            "md",
            wrap(table, md_body, level),
            level_carries(
                carries(
                    cells="yes",
                    column_headers="yes",
                    header_hierarchy="partial",
                    spans="partial",
                    row_structure="partial",
                    all_rows="yes",
                ),
                level,
            ),
            "GFM pipe grid: header levels flattened into one row, spans written once.",
        )
        add(
            f"html.{level}",
            "html",
            wrap(table, html_body, level),
            level_carries(dict(STRUCTURED), level),
            "HTML grid with thead/tbody, th scope, colspan/rowspan and row-role classes.",
        )
        add(
            f"cell_json.{level}",
            "txt",
            wrap(table, cell_json(table), level),
            level_carries(dict(STRUCTURED), level),
            "Cell-level JSON: each cell with header path, row path, spans, kind and parsed value.",
        )
        add(
            f"records.{level}",
            "txt",
            wrap(table, records(table), level),
            level_carries(dict(STRUCTURED, spans="partial"), level),
            "One line per row: full header path = value; spanned values "
            "repeated into each covered row (the span itself is not marked).",
        )
    large = n_data > LARGE
    ht = head_tail_rows(table)
    add(
        "html.cap.head_tail",
        "html",
        wrap(table, html(table, ht, omitted_note=f"[{n_data} data rows in all]"), "cap"),
        level_carries(dict(STRUCTURED, all_rows="no" if large else "yes"), "cap"),
        f"First {HEAD_ROWS} and last {TAIL_ROWS} data rows plus group/total rows, with the row count.",
        same_as="html.cap" if not large else None,
    )
    sr = sample_rows(table)
    add(
        "html.cap.sample",
        "html",
        wrap(table, html(table, sr, omitted_note=f"[{n_data} data rows in all]"), "cap"),
        level_carries(dict(STRUCTURED, all_rows="no" if large else "yes"), "cap"),
        f"{SAMPLE_ROWS} evenly spaced data rows plus group/total rows, with the row count.",
        same_as="html.cap" if not large else None,
    )
    add(
        "profile.cap",
        "txt",
        wrap(table, profile(table), "cap"),
        level_carries(dict(STRUCTURED, cells="partial", all_rows="partial"), "cap"),
        "Column profiles over all rows (type, range, mean, sum, top values) plus the first rows.",
    )
    return reps


# What YADA's current extraction carries, per format (from docs/table-extraction-findings.md and the dataset's own
# yada_blocks.json; 'partial' where the information is present but not marked as such).
YADA_CARRIES = {
    "md": carries(
        cells="yes",
        column_headers="yes",
        header_hierarchy="partial",
        spans="partial",
        row_structure="partial",
        all_rows="yes",
    ),
    "docx": carries(
        cells="yes",
        column_headers="yes",
        header_hierarchy="yes",
        spans="yes",
        row_structure="partial",
        footnotes="partial",
        all_rows="yes",
    ),
    "pdf": carries(
        cells="yes",
        column_headers="partial",
        header_hierarchy="no",
        spans="no",
        row_structure="partial",
        caption="partial",
        all_rows="yes",
    ),
}
