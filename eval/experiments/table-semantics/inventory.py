"""Ground-truth semantic inventories: what an accurate, semantically rich description of each table must contain.

Generic facts (subject, entities, shape, measures and units, header hierarchy, caption) are derived here from the
``Table``; table-specific facts (extremes, totals, trends, merges, notes, context, absences) are computed by each
builder in ``catalogue.py`` from the same values it renders. Fact ids are ``<table id>#<slug>``.
"""

from __future__ import annotations

from typing import Any

from model import Fact, Table

SCHEMA_VERSION = "1"


def generic_facts(table: Table) -> list[Fact]:
    facts = [
        Fact("subject", "subject", table.subject, ["cells", "column_headers"], source="derived"),
        Fact("entities", "entity", f"Each row describes one of the {table.entities}.", ["cells", "column_headers"]),
    ]
    data_rows = sum(1 for r in table.body_rows if r.role == "body")
    other = len(table.body_rows) - data_rows
    shape = f"The table has {data_rows} data rows" + (f" (plus {other} group, subtotal or total rows)" if other else "")
    shape += f" and {table.n_cols} columns."
    facts.append(
        Fact(
            "shape",
            "shape",
            shape,
            ["all_rows"],
            importance="detail",
            check={"type": "numbers", "values": [data_rows], "rel_tol": 0.0},
        )
    )
    measures = [c for c in table.columns if c.role == "measure"]
    units = sorted({c.unit for c in measures if c.unit})
    if measures:
        names = ", ".join(c.name for c in measures[:8]) + (" ..." if len(measures) > 8 else "")
        facts.append(
            Fact(
                "measures",
                "measure",
                f"Measures: {names}; units: {', '.join(units) if units else 'none stated'}.",
                ["column_headers"],
            )
        )
    dims = [c.name for c in table.columns if c.role in ("stub", "dimension")]
    facts.append(
        Fact(
            "dimensions",
            "dimension",
            f"Rows are identified by: {', '.join(dims)}.",
            ["column_headers", "row_structure"] if table.stub_count > 1 else ["column_headers"],
            importance="detail",
        )
    )
    if len(table.header_rows) > 1:
        groups: list[str] = []
        grid = table.header_grid()
        for r in range(len(grid) - 1):
            seen: set[int] = set()
            for c in range(table.n_cols):
                cell, anchor, _, _ = grid[r][c]
                if anchor and cell.colspan > 1 and id(cell) not in seen:
                    seen.add(id(cell))
                    children = []
                    for k in range(c, c + cell.colspan):
                        below = grid[r + 1][k][0]
                        if below.text and below.text not in children:
                            children.append(below.text)
                    groups.append(f"'{cell.text}' spans {', '.join(children)}")
        facts.append(
            Fact(
                "header_hierarchy",
                "header_hierarchy",
                f"The column header has {len(table.header_rows)} levels: " + "; ".join(groups) + ".",
                ["header_hierarchy"],
            )
        )
    if table.caption:
        facts.append(
            Fact(
                "caption",
                "caption",
                f"The caption reads: {table.caption}",
                ["caption"],
                source="caption",
                importance="detail",
            )
        )
    return facts


def build(table: Table) -> dict[str, Any]:
    facts = generic_facts(table) + table.facts
    slugs = [f.id for f in facts]
    if len(set(slugs)) != len(slugs):
        raise ValueError(f"{table.id}: duplicate fact ids {slugs}")
    out = []
    for f in facts:
        item = f.as_json()
        item["id"] = f"{table.id}#{f.id}"
        out.append(item)
    return {
        "schema_version": SCHEMA_VERSION,
        "table_id": table.id,
        "title": table.title,
        "subject": table.subject,
        "caption": table.caption,
        "caption_position": table.caption_position,
        "header_paths": table.header_paths(),
        "columns": [{"name": c.name, "kind": c.kind, "unit": c.unit, "role": c.role} for c in table.columns],
        "data_rows": sum(1 for r in table.body_rows if r.role == "body"),
        "footnotes": [{"marker": n.marker, "text": n.text} for n in table.footnotes],
        "context": {"heading": table.heading, "before": table.context_before, "after": table.context_after},
        "stresses": table.stresses,
        "markdown_losses": table.markdown_losses,
        "facts": out,
    }
