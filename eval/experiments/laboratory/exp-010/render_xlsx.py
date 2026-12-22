"""Experiment 010: the table-semantics t04 document as an XLSX workbook, with the standard library only.

    uv run python eval/experiments/laboratory/exp-010/render_xlsx.py OUT.xlsx

Builds the logical table from the table-semantics catalogue (seed 20261210, read-only import) and writes one
worksheet that keeps the source's logical structure, in the order the other renderers use:

- the heading, then the context paragraphs, one per row in column A;
- the caption (bold);
- the header row (bold, grey fill);
- the body rows: department group rows merged across all columns (bold), programme rows, subtotal and total rows
  (bold); numbers as numeric cells with the displayed format (``#,##0`` or ``0.0``); a footnote marker appended to
  its cell as ``[a]``, as the Markdown renderer does;
- the notes, then the closing context.

Text goes in a shared-strings table, as Excel writes it. Totals are values, not formulas. The output is deterministic
(fixed ZIP timestamps). Nothing here is shown to the models: it only prepares the document.
"""

# ruff: noqa: E501  (fixed OOXML package parts are kept on one line each, as Office writes them)
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

SEMANTICS = Path(__file__).resolve().parents[2] / "table-semantics"
sys.path.insert(0, str(SEMANTICS))

import catalogue  # noqa: E402
from model import Cell, Table  # noqa: E402

TABLE_ID = "t04_budget_groups_subtotals"
FIXED_TIME = (2026, 12, 10, 0, 0, 0)
MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

# cellXfs indexes (see STYLES)
PLAIN, BOLD, HEADER, INT, DEC, BOLD_INT, BOLD_DEC = range(7)

STYLES = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="{MAIN_NS}">
<numFmts count="1"><numFmt numFmtId="164" formatCode="0.0"/></numFmts>
<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>\
<fill><patternFill patternType="solid"><fgColor rgb="FFD9D9D9"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="7">\
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>\
<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>\
<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>\
<xf numFmtId="3" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>\
<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>\
<xf numFmtId="3" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>\
<xf numFmtId="164" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>\
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
</Types>"""

ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
</Relationships>"""

WORKBOOK_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>
</Relationships>"""


def _column(index: int) -> str:
    return "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[index]


class Sheet:
    """Rows of cells, a shared-strings table and merged ranges."""

    def __init__(self) -> None:
        self.rows: list[str] = []
        self.strings: list[str] = []
        self.index: dict[str, int] = {}
        self.merges: list[str] = []

    def string(self, text: str) -> int:
        if text not in self.index:
            self.index[text] = len(self.strings)
            self.strings.append(text)
        return self.index[text]

    def add(self, cells: list[str]) -> int:
        number = len(self.rows) + 1
        self.rows.append(f'<row r="{number}">{"".join(cells)}</row>')
        return number

    def text(self, ref: str, text: str, style: int = PLAIN) -> str:
        return f'<c r="{ref}" t="s" s="{style}"><v>{self.string(text)}</v></c>'

    @staticmethod
    def number(ref: str, value: float, style: int) -> str:
        shown = repr(float(value)) if isinstance(value, float) and not float(value).is_integer() else str(int(value))
        return f'<c r="{ref}" s="{style}"><v>{shown}</v></c>'

    @staticmethod
    def blank(ref: str, style: int) -> str:
        return f'<c r="{ref}" s="{style}"/>'

    def line(self, text: str, style: int = PLAIN) -> None:
        number = len(self.rows) + 1
        self.add([self.text(f"A{number}", text, style)])


def _cell(sheet: Sheet, ref: str, cell: Cell, bold: bool) -> str:
    if cell.kind == "number" and cell.value is not None:
        decimal = "." in cell.text
        style = (BOLD_DEC if decimal else BOLD_INT) if bold else (DEC if decimal else INT)
        return sheet.number(ref, cell.value, style)
    text = cell.display
    if not text:
        return sheet.blank(ref, BOLD if bold else PLAIN)
    return sheet.text(ref, text, BOLD if bold else PLAIN)


def render(table: Table) -> bytes:
    sheet = Sheet()
    sheet.line(table.heading, BOLD)
    for paragraph in table.context_before:
        sheet.line(paragraph)
    if table.caption and table.caption_position == "above":
        sheet.line(table.caption, BOLD)
    for row_number, line in enumerate(table.header_grid()):
        number = len(sheet.rows) + 1
        cells = []
        for c, (cell, anchor, _, _) in enumerate(line):
            ref = f"{_column(c)}{number}"
            cells.append(sheet.text(ref, cell.display, HEADER) if anchor and cell.text else sheet.blank(ref, HEADER))
        sheet.add(cells)
        del row_number
    grid = table.body_grid()
    last = _column(table.n_cols - 1)
    for r, row in enumerate(table.body_rows):
        number = len(sheet.rows) + 1
        bold = row.role in ("group", "subtotal", "total") or any(cell.kind == "label" for cell in row.cells)
        cells = []
        for c, (cell, anchor, ar, ac) in enumerate(grid[r]):
            ref = f"{_column(c)}{number}"
            if anchor:
                cells.append(_cell(sheet, ref, cell, bold))
            else:
                cells.append(sheet.blank(ref, BOLD if bold else PLAIN))
            if anchor and cell.colspan > 1:
                sheet.merges.append(f"{ref}:{_column(c + cell.colspan - 1)}{number + cell.rowspan - 1}")
            del ar, ac
        sheet.add(cells)
        if row.role == "group" and not any(m.startswith(f"A{number}:") for m in sheet.merges):
            sheet.merges.append(f"A{number}:{last}{number}")
    if table.caption and table.caption_position == "below":
        sheet.line(table.caption, BOLD)
    for note in table.footnotes:
        sheet.line(f"[{note.marker}] {note.text}" if note.marker else note.text)
    for paragraph in table.context_after:
        sheet.line(paragraph)

    cols = '<col min="1" max="1" width="42" customWidth="1"/>' + "".join(
        f'<col min="{i}" max="{i}" width="18" customWidth="1"/>' for i in range(2, table.n_cols + 1)
    )
    merges = (
        f'<mergeCells count="{len(sheet.merges)}">'
        + "".join(f'<mergeCell ref="{m}"/>' for m in sheet.merges)
        + "</mergeCells>"
        if sheet.merges
        else ""
    )
    worksheet = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet xmlns="{MAIN_NS}" xmlns:r="{REL_NS}">'
        f'<dimension ref="A1:{last}{len(sheet.rows)}"/><cols>{cols}</cols>'
        f"<sheetData>{''.join(sheet.rows)}</sheetData>{merges}</worksheet>"
    )
    shared = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<sst xmlns="{MAIN_NS}" '
        f'count="{len(sheet.strings)}" uniqueCount="{len(sheet.strings)}">'
        + "".join(f'<si><t xml:space="preserve">{escape(s)}</t></si>' for s in sheet.strings)
        + "</sst>"
    )
    workbook = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook xmlns="{MAIN_NS}" xmlns:r="{REL_NS}">'
        f'<sheets><sheet name="{escape(table.caption_label or "Sheet1")}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    core = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<cp:coreProperties '
        'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>'
        f"{escape(table.caption or table.heading)}</dc:title></cp:coreProperties>"
    )
    parts = [
        ("[Content_Types].xml", CONTENT_TYPES),
        ("_rels/.rels", ROOT_RELS),
        ("docProps/core.xml", core),
        ("xl/workbook.xml", workbook),
        ("xl/_rels/workbook.xml.rels", WORKBOOK_RELS),
        ("xl/styles.xml", STYLES),
        ("xl/sharedStrings.xml", shared),
        ("xl/worksheets/sheet1.xml", worksheet),
    ]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in parts:
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, text.encode("utf-8"))
    return buffer.getvalue()


def main() -> None:
    out = Path(sys.argv[1])
    table = next(t for t in catalogue.build_all(catalogue.MASTER_SEED) if t.id == TABLE_ID)
    out.write_bytes(render(table))
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
