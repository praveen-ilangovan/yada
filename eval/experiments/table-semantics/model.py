"""The logical table: the one source of truth every rendering, inventory and representation is derived from.

A ``Table`` holds header rows and body rows of anchor cells (HTML-style: a spanned cell appears once, at its
top-left position, with ``colspan``/``rowspan``; covered positions are absent).
``grid()`` expands it to a full rectangle so every renderer sees the same positions,
and computes each leaf column's header path and each body row's row path.

Experimental code for Experiment 01 (table semantics). Not a proposal for a production table representation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

CellKind = Literal["number", "category", "text", "empty", "label", "date"]
RowRole = Literal["header", "body", "group", "subtotal", "total"]

# The information elements a fact may need and a representation may carry (see PLAN.md, "Information elements").
ELEMENTS = (
    "cells",  # the cell values themselves
    "column_headers",  # the leaf column headers (with any units written in them)
    "header_hierarchy",  # spanning parent headers above the leaf headers
    "spans",  # merged body cells (row and column spans) and what they cover
    "row_structure",  # row roles: group headers, subtotals, totals; stub/row-label columns
    "caption",  # the table's caption or label
    "footnotes",  # notes, footnote markers' meanings, source line under the table
    "context",  # the surrounding document text (heading, paragraphs before and after)
    "all_rows",  # every body row (facts computed over the whole table)
)


@dataclass
class Cell:
    text: str
    kind: CellKind = "category"
    value: float | int | None = None  # numeric value, when the cell is a number
    colspan: int = 1
    rowspan: int = 1
    notes: list[str] = field(default_factory=list)  # footnote markers attached to this cell, e.g. ["a"]

    @property
    def display(self) -> str:
        """The text as rendered, with any footnote markers appended as superscript-like suffixes."""
        if not self.notes:
            return self.text
        return f"{self.text} [{','.join(self.notes)}]" if self.text else f"[{','.join(self.notes)}]"


@dataclass
class Row:
    cells: list[Cell]
    role: RowRole = "body"


@dataclass
class Column:
    """A leaf column: what it measures, so representations and inventories can state it."""

    name: str  # the leaf header text
    kind: CellKind
    unit: str | None = None  # the unit, if any (also written in the header text where the table writes it)
    role: Literal["stub", "dimension", "measure", "attribute"] = "measure"


@dataclass
class Footnote:
    marker: str  # "a", "1", "*", or "" for an unmarked note (e.g. a source line)
    text: str


@dataclass
class Fact:
    """One item of the ground-truth semantic inventory (schema: schema/inventory.schema.json)."""

    id: str
    category: str
    statement: str
    requires: list[str]
    importance: Literal["core", "detail"] = "core"
    polarity: Literal["present", "absent"] = "present"
    check: dict[str, Any] | None = None  # optional deterministic check (see score.py)
    source: Literal["table", "caption", "footnotes", "context", "derived"] = "table"

    def as_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "category": self.category,
            "statement": self.statement,
            "importance": self.importance,
            "polarity": self.polarity,
            "source": self.source,
            "requires": sorted(self.requires, key=ELEMENTS.index),
        }
        if self.check is not None:
            out["check"] = self.check
        return out


@dataclass
class Table:
    id: str
    title: str  # a short name for the dataset inventory (not rendered)
    subject: str  # one sentence: what the table is about and for (ground truth)
    heading: str  # the document heading above the context
    header_rows: list[Row]
    body_rows: list[Row]
    columns: list[Column]
    caption_label: str | None = None  # "Table 3", "Exhibit C", or None for no caption
    caption_text: str | None = None
    caption_position: Literal["above", "below", "none"] = "above"
    footnotes: list[Footnote] = field(default_factory=list)
    context_before: list[str] = field(default_factory=list)
    context_after: list[str] = field(default_factory=list)
    repeat_header: bool = False  # DOCX w:tblHeader on header rows; PDF repeats header rows on every page
    landscape: bool = False
    font_size: float = 8.5
    stresses: list[str] = field(default_factory=list)
    markdown_losses: list[str] = field(default_factory=list)
    entities: str = ""  # what one body row is about
    facts: list[Fact] = field(default_factory=list)

    # ---- derived -------------------------------------------------------------------------------------------------

    @property
    def n_cols(self) -> int:
        return len(self.columns)

    @property
    def caption(self) -> str | None:
        if self.caption_position == "none" or not (self.caption_label or self.caption_text):
            return None
        if self.caption_label and self.caption_text:
            sep = ": " if not self.caption_label.startswith("Table") else ". "
            return f"{self.caption_label}{sep}{self.caption_text}"
        return self.caption_label or self.caption_text

    @property
    def stub_count(self) -> int:
        return sum(1 for c in self.columns if c.role == "stub")

    def grid(self, rows: list[Row]) -> list[list[tuple[Cell, bool, int, int]]]:
        """Expand ``rows`` to a rectangle: each position is (anchor cell, is_anchor, anchor_row, anchor_col)."""
        n = self.n_cols
        out: list[list[tuple[Cell, bool, int, int] | None]] = [[None] * n for _ in rows]
        for r, row in enumerate(rows):
            c = 0
            for cell in row.cells:
                while c < n and out[r][c] is not None:
                    c += 1
                if c >= n:
                    raise ValueError(f"{self.id}: row {r} has too many cells")
                for dr in range(cell.rowspan):
                    for dc in range(cell.colspan):
                        if r + dr >= len(rows) or c + dc >= n:
                            raise ValueError(f"{self.id}: span overflows at row {r}, col {c}")
                        if out[r + dr][c + dc] is not None:
                            raise ValueError(f"{self.id}: overlapping spans at row {r + dr}, col {c + dc}")
                        out[r + dr][c + dc] = (cell, dr == 0 and dc == 0, r, c)
                c += cell.colspan
        for r, line in enumerate(out):
            if any(p is None for p in line):
                raise ValueError(f"{self.id}: row {r} does not fill {n} columns")
        return out  # type: ignore[return-value]

    def header_grid(self) -> list[list[tuple[Cell, bool, int, int]]]:
        return self.grid(self.header_rows)

    def body_grid(self) -> list[list[tuple[Cell, bool, int, int]]]:
        return self.grid(self.body_rows)

    def header_paths(self) -> list[list[str]]:
        """Each leaf column's header path, top to bottom, with repeated (spanned) labels collapsed."""
        grid = self.header_grid()
        paths: list[list[str]] = []
        for c in range(self.n_cols):
            path: list[str] = []
            last: int | None = None
            for r in range(len(grid)):
                cell = grid[r][c][0]
                key = id(cell)
                if key != last and cell.text:
                    path.append(cell.text)
                last = key
            paths.append(path)
        return paths

    def row_paths(self) -> list[list[str]]:
        """Each body row's row-label path: the current group header (if any), then the stub cells' texts."""
        grid = self.body_grid()
        paths: list[list[str]] = []
        group: str | None = None
        for r, row in enumerate(self.body_rows):
            if row.role == "group":
                group = row.cells[0].text
                paths.append([group])
                continue
            path = [group] if group else []
            seen: set[int] = set()
            for c in range(self.n_cols):
                if self.columns[c].role != "stub":
                    continue
                cell = grid[r][c][0]
                if cell.text and id(cell) not in seen:
                    path.append(cell.text)
                seen.add(id(cell))
            paths.append(path)
        return paths

    def body_values(self, column: int, roles: tuple[str, ...] = ("body",)) -> list[tuple[int, Cell]]:
        """(row index, anchor cell) for a column's anchored cells in rows of the given roles."""
        grid = self.body_grid()
        return [
            (r, grid[r][column][0]) for r, row in enumerate(self.body_rows) if row.role in roles and grid[r][column][1]
        ]

    def has_spans(self, where: Literal["header", "body"]) -> bool:
        rows = self.header_rows if where == "header" else self.body_rows
        return any(cell.colspan > 1 or cell.rowspan > 1 for row in rows for cell in row.cells if row.role != "group")

    def summary(self) -> dict[str, Any]:
        """The dataset inventory row for this table."""
        return {
            "id": self.id,
            "title": self.title,
            "header_rows": len(self.header_rows),
            "body_rows": len(self.body_rows),
            "data_rows": sum(1 for r in self.body_rows if r.role == "body"),
            "columns": self.n_cols,
            "caption": self.caption,
            "caption_position": self.caption_position,
            "footnotes": len(self.footnotes),
            "repeat_header": self.repeat_header,
            "landscape": self.landscape,
            "stresses": self.stresses,
            "markdown_losses": self.markdown_losses,
            "facts": len(self.facts),
        }


# ---- small helpers for builders --------------------------------------------------------------------------------------


def num(value: float | int, decimals: int = 0, *, thousands: bool = True) -> Cell:
    """A numeric cell, formatted with fixed decimals (and thousands separators)."""
    if decimals == 0:
        whole = round(value)
        text = f"{whole:,}" if thousands else str(whole)
        return Cell(text, "number", whole)
    rounded = round(float(value), decimals)
    text = f"{rounded:,.{decimals}f}" if thousands else f"{rounded:.{decimals}f}"
    return Cell(text, "number", rounded)


def cat(text: str, **kw: Any) -> Cell:
    return Cell(text, "category", **kw)


def lab(text: str, **kw: Any) -> Cell:
    return Cell(text, "label", **kw)


def txt(text: str, **kw: Any) -> Cell:
    return Cell(text, "text", **kw)


def empty(**kw: Any) -> Cell:
    return Cell("", "empty", **kw)


def fmt(value: float | int, decimals: int = 0) -> str:
    """Format a number as the tables do, for fact statements."""
    if decimals == 0:
        return f"{round(value):,}"
    return f"{round(float(value), decimals):,.{decimals}f}"
