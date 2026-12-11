"""Render a logical table as a PDF with PyMuPDF (already a project dependency): a ruled grid drawn cell by cell.

Layout: heading, context paragraphs, caption (above or below), the table, notes, closing context, and a page number
in the footer (page furniture). Rows never split; rows joined by a row span are kept on one page. A table that does
not fit continues on the next page, repeating its header rows only when ``repeat_header`` is set. Text uses the
base-14 Helvetica fonts, so only Latin-1 characters are used anywhere in the dataset.

Returns the PDF bytes and a layout record: which pages the table is on and its box on each page (caption included,
notes excluded), used by the representations (page images) and the YADA-today reproduction.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pymupdf
from model import Cell, Table

MARGIN = 50.0
FONT, BOLD = "helv", "hebo"
GREY = (0.85, 0.85, 0.85)
PAD = 2.5
LINE = 1.25  # line height as a multiple of the font size


def _width(text: str, font: str, size: float) -> float:
    return float(pymupdf.get_text_length(text, fontname=font, fontsize=size))


def wrap(text: str, width: float, font: str, size: float) -> list[str]:
    if not text:
        return [""]
    words, lines, line = text.split(" "), [], ""
    for word in words:
        trial = f"{line} {word}" if line else word
        if _width(trial, font, size) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    lines.append(line)
    return lines


@dataclass
class Cursor:
    doc: pymupdf.Document
    width: float
    height: float
    page: pymupdf.Page | None = None
    y: float = 0.0
    pages: list[int] = field(default_factory=list)

    @property
    def bottom(self) -> float:
        return self.height - MARGIN - 20

    def new_page(self) -> None:
        self.page = self.doc.new_page(width=self.width, height=self.height)
        number = self.doc.page_count
        self.page.insert_text((self.width / 2 - 12, self.height - 28), f"Page {number}", fontname=FONT, fontsize=8)
        self.y = MARGIN

    def need(self, height: float) -> None:
        if self.page is None or self.y + height > self.bottom:
            self.new_page()

    def paragraph(self, text: str, size: float = 10, font: str = FONT, after: float = 6) -> pymupdf.Rect:
        lines = wrap(text, self.width - 2 * MARGIN, font, size)
        self.need(len(lines) * size * LINE)
        assert self.page is not None
        top = self.y
        for line in lines:
            self.y += size * LINE
            self.page.insert_text((MARGIN, self.y - size * 0.25), line, fontname=font, fontsize=size)
        rect = pymupdf.Rect(MARGIN, top, self.width - MARGIN, self.y)
        self.y += after
        return rect


def _cell_lines(cell: Cell, width: float, size: float, bold: bool) -> list[str]:
    return wrap(cell.text, width - 2 * PAD - (6 if cell.notes else 0), BOLD if bold else FONT, size)


def _col_widths(table: Table, usable: float, size: float) -> list[float]:
    widths = []
    grid = table.body_grid()
    hgrid = table.header_grid()
    for c, col in enumerate(table.columns):
        texts = [row[c][0].text for row in grid if row[c][0].colspan == 1]
        texts += [row[c][0].text for row in hgrid if row[c][0].colspan == 1]
        longest = max([_width(t, FONT, size) for t in texts if col.kind != "text" or len(t) < 25] + [20.0])
        if col.kind == "text":
            longest = max(longest, 150.0)
        widths.append(min(longest + 2 * PAD + 6, 220.0))
    total = sum(widths)
    scale = usable / total
    return [w * scale for w in widths]


def _row_heights(
    table: Table, rows_grid: list[list[Any]], widths: list[float], size: float, header: bool
) -> list[float]:
    heights = []
    for line in rows_grid:
        best = 1
        for c, (cell, anchor, _, _) in enumerate(line):
            if not anchor or cell.rowspan > 1:
                continue
            w = sum(widths[c : c + cell.colspan])
            best = max(best, len(_cell_lines(cell, w, size, header)))
        heights.append(best * size * LINE + 2 * PAD)
    # make sure row-spanning cells fit in the rows they span
    for r, line in enumerate(rows_grid):
        for c, (cell, anchor, _, _) in enumerate(line):
            if anchor and cell.rowspan > 1:
                w = sum(widths[c : c + cell.colspan])
                need = len(_cell_lines(cell, w, size, header)) * size * LINE + 2 * PAD
                have = sum(heights[r : r + cell.rowspan])
                if need > have:
                    heights[r + cell.rowspan - 1] += need - have
    return heights


def _draw_rows(
    page: pymupdf.Page,
    table: Table,
    rows_grid: list[list[Any]],
    roles: list[str],
    widths: list[float],
    heights: list[float],
    indices: list[int],
    top: float,
    size: float,
    header: bool,
) -> float:
    """Draw the rows ``indices`` (consecutive) starting at ``top``; return the new y."""
    xs = [MARGIN]
    for w in widths:
        xs.append(xs[-1] + w)
    ys = {indices[0]: top}
    for i in indices:
        ys[i + 1] = ys[i] + heights[i]
    shape = page.new_shape()
    for i in indices:
        for c, (cell, anchor, _ar, _ac) in enumerate(rows_grid[i]):
            if not anchor:
                continue
            last_row = min(i + cell.rowspan, indices[-1] + 1)
            rect = pymupdf.Rect(xs[c], ys[i], xs[c + cell.colspan], ys[last_row])
            shape.draw_rect(rect)
            shape.finish(color=(0, 0, 0), fill=GREY if header else None, width=0.5)
    shape.commit()
    for i in indices:
        for c, (cell, anchor, _, _) in enumerate(rows_grid[i]):
            if not anchor:
                continue
            bold = header or (roles[i] in ("group", "subtotal", "total") and c == 0) or cell.kind == "label"
            font = BOLD if bold else FONT
            w = sum(widths[c : c + cell.colspan])
            lines = _cell_lines(cell, w, size, bold)
            y = ys[i] + PAD
            right = cell.kind == "number" and not header
            for line in lines:
                y += size * LINE
                x = (
                    xs[c + cell.colspan] - PAD - _width(line, font, size) - (6 if cell.notes else 0)
                    if right
                    else (xs[c] + PAD)
                )
                page.insert_text((x, y - size * 0.3), line, fontname=font, fontsize=size)
                end_x = x + _width(line, font, size)
            if cell.notes:
                page.insert_text(
                    (end_x + 1, ys[i] + PAD + size * 0.75), ",".join(cell.notes), fontname=FONT, fontsize=size * 0.65
                )
    return ys[indices[-1] + 1]


def _blocks(table: Table) -> list[list[int]]:
    """Body rows grouped so rows joined by a row span stay together."""
    blocks: list[list[int]] = []
    r = 0
    while r < len(table.body_rows):
        end = r + max(cell.rowspan for cell in table.body_rows[r].cells)
        k = r
        while k < end:
            end = max(end, k + max(cell.rowspan for cell in table.body_rows[k].cells))
            k += 1
        blocks.append(list(range(r, end)))
        r = end
    return blocks


def render(table: Table) -> tuple[bytes, dict[str, Any]]:
    width, height = (842.0, 595.0) if table.landscape else (595.0, 842.0)
    doc = pymupdf.open()
    cur = Cursor(doc, width, height)
    cur.new_page()
    assert cur.page is not None
    cur.paragraph(table.heading, size=15, font=BOLD, after=8)
    for p in table.context_before:
        cur.paragraph(p)
    size = table.font_size
    widths = _col_widths(table, width - 2 * MARGIN, size)
    hgrid, bgrid = table.header_grid(), table.body_grid()
    hheights = _row_heights(table, hgrid, widths, size, True)
    bheights = _row_heights(table, bgrid, widths, size, False)
    hroles = ["header"] * len(hgrid)
    broles = [row.role for row in table.body_rows]
    header_h = sum(hheights)
    regions: dict[int, pymupdf.Rect] = {}

    def mark(rect: pymupdf.Rect) -> None:
        assert cur.page is not None
        n = cur.page.number
        regions[n] = regions[n] | rect if n in regions else pymupdf.Rect(rect)

    caption = table.caption
    cap_lines = wrap(caption or "", width - 2 * MARGIN, BOLD, 9)
    first_block = _blocks(table)[0]
    cur.need(
        (len(cap_lines) * 9 * LINE + 4 if caption and table.caption_position == "above" else 0)
        + header_h
        + sum(bheights[i] for i in first_block)
    )
    if caption and table.caption_position == "above":
        mark(cur.paragraph(caption, size=9, font=BOLD, after=3))

    def draw_header() -> None:
        assert cur.page is not None
        top = cur.y
        cur.y = _draw_rows(cur.page, table, hgrid, hroles, widths, hheights, list(range(len(hgrid))), top, size, True)
        mark(pymupdf.Rect(MARGIN, top, width - MARGIN, cur.y))

    draw_header()
    for block in _blocks(table):
        block_h = sum(bheights[i] for i in block)
        if cur.y + block_h > cur.bottom:
            cur.new_page()
            if table.repeat_header:
                draw_header()
        assert cur.page is not None
        top = cur.y
        cur.y = _draw_rows(cur.page, table, bgrid, broles, widths, bheights, block, top, size, False)
        mark(pymupdf.Rect(MARGIN, top, width - MARGIN, cur.y))
    cur.y += 4
    if caption and table.caption_position == "below":
        mark(cur.paragraph(caption, size=9, font=BOLD, after=3))
    for note in table.footnotes:
        cur.paragraph(f"{note.marker}  {note.text}" if note.marker else note.text, size=7.5, after=2)
    cur.y += 6
    for p in table.context_after:
        cur.paragraph(p)
    doc.set_metadata(
        {
            "title": caption or table.heading,
            "author": "YADA table-semantics generator",
            "creator": "YADA table-semantics generator",
            "producer": "PyMuPDF",
            "creationDate": "D:20260101000000Z",
            "modDate": "D:20260101000000Z",
        }
    )
    data = doc.tobytes(garbage=3, deflate=True, no_new_id=True)
    layout = {
        "page_size": [width, height],
        "page_count": doc.page_count,
        "table_pages": sorted(regions),
        "table_regions": {str(k): [round(v, 2) for v in regions[k]] for k in sorted(regions)},
    }
    doc.close()
    return data, layout
