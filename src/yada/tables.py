"""Table representations: what a table block's FEUs are made of, and the structure they may be split at.

A table block's canonical content (its stored content) is kept as it is; its FEUs hold a *representation* chosen per
format for discoverability (``TABLE-DISCOVERABILITY.md`` §1, §1.4):

- **Markdown:** the stored content itself, the pipe source. Its rows are its lines; the header line and the delimiter
  line are one group; cells are delimited by unescaped ``|``.
- **DOCX:** Docling's HTML of the table (``export_to_html``). Its rows are its top-level ``<tr>`` elements; rows
  connected by ``rowspan``, transitively, are one group; cells are its ``<td>``/``<th>`` elements. Row *n* of the HTML
  is the *n*th top-level ``w:tr`` of the stored ``w:tbl``, whose offsets are the row's provenance.
- **PDF:** the stored content, with no rows: reliable row boundaries are not available.

Offsets are of two kinds, and never mixed: ``TableRow.start``/``end`` and ``cuts`` index the representation text (what
is embedded), ``TableRow.source`` and ``TableRepresentation.source`` index the block's stored content (provenance).

Pure functions over text: nothing here converts documents or reads storage.
"""

import re
from dataclasses import dataclass

from yada.ids import BlockId

MARKDOWN = "markdown-source"
DOCX_HTML = "docling-html"
PDF_TEXT = "pdf-text"


@dataclass(frozen=True, slots=True)
class TableRow:
    """One row of a representation."""

    start: int
    end: int
    """The row's text in the representation: ``text[start:end]``."""
    cuts: tuple[int, ...]
    """Where the row may be cut between cells, in the representation's offsets, strictly between ``start`` and
    ``end``, in order."""
    source: tuple[int, int]
    """The row's range in the block's stored content."""


@dataclass(frozen=True, slots=True)
class TableRepresentation:
    """A table block's representation, and the structure its FEUs may be split at."""

    strategy: str
    """Which representation (``MARKDOWN``, ``DOCX_HTML``, ``PDF_TEXT``)."""
    text: str
    """The representation of the whole table."""
    source: tuple[int, int]
    """The whole table's range in the block's stored content."""
    rows: tuple[TableRow, ...] = ()
    """In order, contiguous; empty when the format has no reliable rows (the text is split as text)."""
    groups: tuple[tuple[int, int], ...] = ()
    """Rows kept together where possible, as ``(first, last)`` row indices, in order, covering every row once."""
    prefix: str = ""
    suffix: str = ""
    """Around the text of complete rows when they are not the whole table (``<table><tbody>`` ... for HTML)."""


class TableRepresentationError(ValueError):
    """The content is not a table this module can represent (e.g. its rows do not match its source's)."""


def _trimmed(text: str) -> tuple[int, int]:
    start, end = 0, len(text)
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


# --- PDF ----------------------------------------------------------------------------------------------------------


def pdf_table(content: str) -> TableRepresentation:
    """A PDF table block's representation: its stored content, without rows."""
    start, end = _trimmed(content)
    return TableRepresentation(PDF_TEXT, content[start:end], (start, end))


# --- Markdown -----------------------------------------------------------------------------------------------------

_DELIMITER_ROW = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")


def _unescaped_pipes(line: str) -> list[int]:
    """The positions of ``line``'s unescaped ``|`` (a backslash escapes the character after it)."""
    found, escaped = [], False
    for i, char in enumerate(line):
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == "|":
            found.append(i)
    return found


def markdown_table(content: str) -> TableRepresentation:
    """A Markdown table block's representation: its pipe source, one row per non-blank line, the header and delimiter
    lines one group, cells cut before each unescaped ``|`` that does not start or end the line. Raises
    ``TableRepresentationError`` if the second line is not a delimiter row."""
    start, end = _trimmed(content)
    text = content[start:end]
    rows: list[TableRow] = []
    position = 0  # in ``text``; ``start`` more in the stored content
    for line in text.split("\n"):
        line_start = position
        position += len(line) + 1
        a, b = _trimmed(line)
        if a == b:
            continue
        lo, hi = line_start + a, line_start + b
        cuts = tuple(line_start + i for i in _unescaped_pipes(line) if lo < line_start + i < hi - 1)
        rows.append(TableRow(lo, hi, cuts, (start + lo, start + hi)))
    if len(rows) < 2 or not _DELIMITER_ROW.match(text[rows[1].start : rows[1].end]):
        raise TableRepresentationError("not a Markdown table: no delimiter row after the header")
    groups = [(0, 1), *((i, i) for i in range(2, len(rows)))]
    return TableRepresentation(MARKDOWN, text, (start, end), tuple(rows), tuple(groups))


# --- DOCX ---------------------------------------------------------------------------------------------------------

_HTML_PREFIX = "<table><tbody>"
_HTML_SUFFIX = "</tbody></table>"
_HTML_TAG = re.compile(r"<(/?)(table|tr|td|th)\b([^>]*)>")
_ROWSPAN = re.compile(r'\browspan="(\d+)"')
_W_TAG = re.compile(r"<(/?)w:(tbl|tr)\b[^>]*?(/?)>")


def docx_rows(xml: str) -> list[tuple[int, int]]:
    """The ranges of the top-level ``w:tr`` elements of a stored ``w:tbl`` (rows of nested tables are not counted)."""
    depth, rows, start = 0, [], 0
    for match in _W_TAG.finditer(xml):
        closing, tag, empty = match.groups()
        if tag == "tbl":
            if closing:
                depth -= 1
            elif not empty:
                depth += 1
        elif depth == 1 and not empty:
            if closing:
                rows.append((start, match.end()))
            else:
                start = match.start()
    return rows


def docx_table(html: str, xml: str) -> TableRepresentation:
    """A DOCX table block's representation: Docling's ``html`` of the table, with ``xml``, the block's stored ``w:tbl``,
    for provenance. Raises ``TableRepresentationError`` if the HTML is not one flat ``<table><tbody>`` of rows, or its
    rows are not as many as the stored table's."""
    text = html.strip()
    if not (text.startswith(_HTML_PREFIX) and text.endswith(_HTML_SUFFIX)):
        raise TableRepresentationError("not a Docling table: no <table><tbody> around the rows")
    spans: list[tuple[int, int, list[int], list[int]]] = []  # row start, end, cell starts, cell rowspans
    row: tuple[int, list[int], list[int]] | None = None
    for match in _HTML_TAG.finditer(text, len(_HTML_PREFIX), len(text) - len(_HTML_SUFFIX)):
        closing, tag, attributes = match.groups()
        if tag == "table":
            raise TableRepresentationError("nested tables are not represented")
        if tag == "tr" and not closing:
            if row is not None:
                raise TableRepresentationError("a row inside a row")
            row = (match.start(), [], [])
        elif tag == "tr":
            if row is None:
                raise TableRepresentationError("a row closed that was not open")
            spans.append((row[0], match.end(), row[1], row[2]))
            row = None
        elif not closing:
            if row is None:
                raise TableRepresentationError("a cell outside a row")
            row[1].append(match.start())
            rowspan = _ROWSPAN.search(attributes)
            row[2].append(int(rowspan.group(1)) if rowspan else 1)
    if row is not None or not spans:
        raise TableRepresentationError("no complete rows")
    if text[len(_HTML_PREFIX) : spans[0][0]].strip() or text[spans[-1][1] : len(text) - len(_HTML_SUFFIX)].strip():
        raise TableRepresentationError("content outside the rows")
    sources = docx_rows(xml)
    if len(sources) != len(spans):
        raise TableRepresentationError(f"{len(spans)} HTML rows, but {len(sources)} rows in the stored table")
    rows = tuple(
        TableRow(start, end, tuple(cells[1:]), source)
        for (start, end, cells, _), source in zip(spans, sources, strict=True)
    )
    reach = [i + max(rowspans, default=1) - 1 for i, (_, _, _, rowspans) in enumerate(spans)]
    groups: list[tuple[int, int]] = []
    first, last = 0, reach[0]
    for i in range(1, len(rows)):
        if i <= last:
            last = max(last, reach[i])
        else:
            groups.append((first, last))
            first, last = i, reach[i]
    groups.append((first, min(last, len(rows) - 1)))
    begin, finish = _trimmed(xml)
    return TableRepresentation(
        DOCX_HTML, text, (begin, finish), rows, tuple(groups), prefix=_HTML_PREFIX, suffix=_HTML_SUFFIX
    )


# --- outcomes -----------------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TableOutcome:
    """What indexing one table block did: indexed with ``units`` FEUs, or not indexed (``units`` 0) for ``reason``."""

    block_id: BlockId
    strategy: str | None
    """The representation used or attempted; ``None`` when none applies."""
    units: int
    reason: str | None = None
    """Why the table is not indexed; ``None`` when it is."""


# --- DOCX association -----------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TableGrid:
    """A table's grid: its size, and the text of each cell at the grid position where it starts."""

    rows: int
    cols: int
    cells: dict[tuple[int, int], str]


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_grid(data: bytes, namespaces: dict[str, str], encoding: str | None) -> TableGrid:
    """The grid of a stored ``w:tbl`` (a block's content, cut from its part with the ``namespaces`` in scope): top-level
    rows, ``w:tblGrid`` columns, and each cell's text at its start (``w:gridBefore`` and ``w:gridSpan`` advance the
    column; a ``w:vMerge`` continuation is not a cell). Text is ``w:t``, with ``w:tab`` and ``w:br`` as whitespace and
    ``w:noBreakHyphen`` as ``-``, whitespace collapsed. Raises ``ParseError`` if the content is malformed."""
    from yada.providers.parsers.docx.package import iter_fragment_xml  # the parser's secure XML reading

    depth, rows, cols = 0, 0, 0
    cells: dict[tuple[int, int], str] = {}
    column, cell, span, before, merged = 0, None, 1, 0, False
    text: list[str] = []
    in_text = False
    for event in iter_fragment_xml(data, namespaces, encoding):
        name = event.name
        if event.kind == "start":
            if name == f"{_W}tbl":
                depth += 1
            elif depth != 1:
                continue
            elif name == f"{_W}gridCol":
                cols += 1
            elif name == f"{_W}tr":
                column, before = 0, 0
            elif name == f"{_W}gridBefore" and cell is None:
                before = int(event.attributes.get(f"{_W}val", "0"))
                column = before
            elif name == f"{_W}tc":
                cell, span, merged, text = (rows, column), 1, False, []
            elif name == f"{_W}gridSpan" and cell is not None:
                span = int(event.attributes.get(f"{_W}val", "1"))
            elif name == f"{_W}vMerge" and cell is not None:
                merged = event.attributes.get(f"{_W}val", "continue") != "restart"
            elif name == f"{_W}t" and cell is not None:
                in_text = True
            elif name in (f"{_W}tab", f"{_W}br", f"{_W}cr") and cell is not None:
                text.append(" ")
            elif name == f"{_W}noBreakHyphen" and cell is not None:
                text.append("-")
            elif name == f"{_W}p" and cell is not None:
                text.append(" ")
        elif event.kind == "text":
            if depth == 1 and in_text:
                text.append(event.text)
        elif name == f"{_W}tbl":
            depth -= 1
        elif depth != 1:
            continue
        elif name == f"{_W}t":
            in_text = False
        elif name == f"{_W}tc" and cell is not None:
            if not merged:
                cells[cell] = " ".join("".join(text).split())
            column += span
            cell = None
        elif name == f"{_W}tr":
            rows += 1
    return TableGrid(rows, cols, cells)


def _comparable(text: str) -> str:
    """Cell text as association compares it: no whitespace (DOCX and Docling space line breaks, tabs and paragraphs
    differently), soft hyphens dropped, non-breaking hyphens as ``-``."""
    return "".join(text.replace("\u00ad", "").replace("\u2011", "-").split())


def association_problem(converted: TableGrid, canonical: TableGrid) -> str | None:
    """Why ``converted`` (Docling's table) is not verified as ``canonical`` (the stored table), or ``None`` if it is:
    the same rows and grid columns, and the same text (``_comparable``) in every cell at the same grid position."""
    if (converted.rows, converted.cols) != (canonical.rows, canonical.cols):
        return f"{converted.rows}x{converted.cols} converted, but {canonical.rows}x{canonical.cols} in the stored table"
    mine = {at: _comparable(t) for at, t in converted.cells.items()}
    theirs = {at: _comparable(t) for at, t in canonical.cells.items()}
    differ = sorted(at for at in mine.keys() | theirs.keys() if mine.get(at, "") != theirs.get(at, ""))
    if differ:
        row, col = differ[0]
        return f"{len(differ)} cell(s) differ from the stored table, first at row {row + 1}, column {col + 1}"
    return None
