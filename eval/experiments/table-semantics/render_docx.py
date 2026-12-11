"""Render a logical table as a DOCX document, written directly as OOXML (no third-party library).

Structure: Heading 1, context paragraphs, a ``Caption``-style paragraph (with a ``SEQ Table`` field for "Table N"
labels), the ``w:tbl``, notes as ``TableNote``-style paragraphs, closing context. Merged cells use ``w:gridSpan`` and
``w:vMerge``; header rows carry ``w:tblHeader`` (repeat on each page) only when the table asks for it. Notes are
ordinary paragraphs under the table, as in most reports, not Word footnotes. Page breaks are left to the word
processor: how many pages a large table spans depends on the renderer.

The archive is deterministic: fixed member order, fixed timestamps, fixed document properties.
"""

from __future__ import annotations

import io
import zipfile
from xml.sax.saxutils import escape

from model import Cell, Table

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
FIXED_TIME = (2026, 1, 1, 0, 0, 0)

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml"
 ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml"
 ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
</Types>"""

ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1"
 Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
<Relationship Id="rId2"
 Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties"
 Target="docProps/core.xml"/>
</Relationships>"""

DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles"
 Target="styles.xml"/>
</Relationships>"""

STYLES = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="{W_NS}">
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>
<w:sz w:val="20"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="120"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>
<w:next w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="120"/><w:outlineLvl w:val="0"/></w:pPr>
<w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Caption"><w:name w:val="caption"/><w:basedOn w:val="Normal"/>
<w:next w:val="Normal"/><w:pPr><w:keepNext/></w:pPr><w:rPr><w:b/><w:sz w:val="18"/></w:rPr></w:style>
<w:style w:type="paragraph" w:customStyle="1" w:styleId="TableNote"><w:name w:val="Table Note"/>
<w:basedOn w:val="Normal"/><w:pPr><w:spacing w:after="40"/></w:pPr><w:rPr><w:sz w:val="16"/></w:rPr></w:style>
<w:style w:type="paragraph" w:customStyle="1" w:styleId="TableText"><w:name w:val="Table Text"/>
<w:basedOn w:val="Normal"/><w:pPr><w:spacing w:after="0"/></w:pPr></w:style>
<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:tblPr><w:tblBorders>
<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>
<w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>
<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>
<w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>
<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>
<w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/></w:tblBorders>
<w:tblCellMar><w:left w:w="57" w:type="dxa"/><w:right w:w="57" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>
</w:styles>"""


def _core(title: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
 xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<dc:title>{escape(title)}</dc:title><dc:creator>YADA table-semantics generator</dc:creator>
<dcterms:created xsi:type="dcterms:W3CDTF">2026-01-01T00:00:00Z</dcterms:created>
<dcterms:modified xsi:type="dcterms:W3CDTF">2026-01-01T00:00:00Z</dcterms:modified>
</cp:coreProperties>"""


def _run(text: str, *, bold: bool = False, sup: bool = False, size: int | None = None) -> str:
    props = ""
    if bold or sup or size:
        props = "<w:rPr>" + ("<w:b/>" if bold else "") + ('<w:vertAlign w:val="superscript"/>' if sup else "")
        props += (f'<w:sz w:val="{size}"/>' if size else "") + "</w:rPr>"
    return f'<w:r>{props}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _para(inner: str, style: str | None = None, align: str | None = None) -> str:
    ppr = ""
    if style or align:
        ppr = "<w:pPr>" + (f'<w:pStyle w:val="{style}"/>' if style else "")
        ppr += (f'<w:jc w:val="{align}"/>' if align else "") + "</w:pPr>"
    return f"<w:p>{ppr}{inner}</w:p>"


def _caption(table: Table) -> str:
    label, text = table.caption_label, table.caption_text
    if label and label.startswith("Table ") and label[6:].isdigit():
        inner = _run("Table ") + (f'<w:fldSimple w:instr=" SEQ Table \\* ARABIC ">{_run(label[6:])}</w:fldSimple>')
        inner += _run(f". {text}" if text else "")
        return _para(inner, "Caption")
    return _para(_run(table.caption or ""), "Caption")


def _cell_xml(
    cell: Cell | None, width: int, *, header: bool, gridspan: int, vmerge: str | None, size: int, numeric: bool
) -> str:
    tcpr = f'<w:tcW w:w="{width}" w:type="dxa"/>'
    if gridspan > 1:
        tcpr += f'<w:gridSpan w:val="{gridspan}"/>'
    if vmerge == "restart":
        tcpr += '<w:vMerge w:val="restart"/>'
    elif vmerge == "continue":
        tcpr += "<w:vMerge/>"
    if header:
        tcpr += '<w:shd w:val="clear" w:color="auto" w:fill="D9D9D9"/>'
    inner = ""
    if cell is not None and vmerge != "continue":
        inner = _run(cell.text, bold=header or cell.kind == "label", size=size) if cell.text else ""
        for marker in cell.notes:
            inner += _run(marker, sup=True, size=size)
    align = "right" if numeric and not header and cell is not None and cell.kind == "number" else None
    return f"<w:tc><w:tcPr>{tcpr}</w:tcPr>{_para(inner, 'TableText', align)}</w:tc>"


def _rows_xml(table: Table, header: bool, widths: list[int], size: int) -> str:
    rows = table.header_rows if header else table.body_rows
    grid = table.grid(rows)
    out = []
    for r, line in enumerate(grid):
        trpr = "<w:cantSplit/>" + ("<w:tblHeader/>" if header and table.repeat_header else "")
        cells = []
        c = 0
        while c < table.n_cols:
            cell, is_anchor, _ar, _ac = line[c]
            span = cell.colspan
            width = sum(widths[c : c + span])
            vmerge = None
            if cell.rowspan > 1:
                vmerge = "restart" if is_anchor else "continue"
            elif not is_anchor:  # covered by a column span only: handled by gridSpan
                c += 1
                continue
            role_bold = header or (rows[r].role in ("group", "subtotal", "total") and c == 0)
            cells.append(
                _cell_xml(
                    cell,
                    width,
                    header=role_bold if not header else True,
                    gridspan=span,
                    vmerge=vmerge,
                    size=size,
                    numeric=table.columns[c].kind == "number",
                )
            )
            c += span
        out.append(f"<w:tr><w:trPr>{trpr}</w:trPr>{''.join(cells)}</w:tr>")
    return "".join(out)


def _widths(table: Table, usable: int) -> list[int]:
    weights = []
    grid = table.body_grid()
    for c, col in enumerate(table.columns):
        longest = max([len(col.name) // 2, 4] + [len(row[c][0].text) for row in grid if row[c][0].colspan == 1])
        weights.append(min(longest, 60 if col.kind == "text" else 24))
    total = sum(weights)
    return [max(400, usable * w // total) for w in weights]


def table_xml(table: Table, usable: int) -> str:
    widths = _widths(table, usable)
    size = max(12, round(table.font_size * 2))
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    tblpr = (
        '<w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="0" w:type="auto"/>'
        '<w:tblLayout w:type="fixed"/><w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="1" '
        'w:lastColumn="0" w:noHBand="0" w:noVBand="1"/></w:tblPr>'
    )
    return (
        f"<w:tbl>{tblpr}<w:tblGrid>{grid}</w:tblGrid>"
        f"{_rows_xml(table, True, widths, size)}{_rows_xml(table, False, widths, size)}</w:tbl>"
    )


def render(table: Table) -> bytes:
    if table.landscape:
        page = '<w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>'
        usable = 16838 - 2 * 1134
    else:
        page = '<w:pgSz w:w="11906" w:h="16838"/>'
        usable = 11906 - 2 * 1134
    body = [_para(_run(table.heading), "Heading1")]
    body += [_para(_run(p)) for p in table.context_before]
    if table.caption and table.caption_position == "above":
        body.append(_caption(table))
    body.append(table_xml(table, usable))
    if table.caption and table.caption_position == "below":
        body.append(_caption(table))
    for note in table.footnotes:
        inner = (_run(note.marker, sup=True) + _run(" ")) if note.marker else ""
        body.append(_para(inner + _run(note.text), "TableNote"))
    body += [_para(_run(p)) for p in table.context_after]
    sect = (
        f'<w:sectPr>{page}<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" '
        'w:footer="567" w:gutter="0"/></w:sectPr>'
    )
    document = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document xmlns:w="{W_NS}" '
        f'xmlns:r="{R_NS}"><w:body>{"".join(body)}{sect}</w:body></w:document>'
    )
    parts = [
        ("[Content_Types].xml", CONTENT_TYPES),
        ("_rels/.rels", ROOT_RELS),
        ("docProps/core.xml", _core(table.caption or table.heading)),
        ("word/_rels/document.xml.rels", DOC_RELS),
        ("word/document.xml", document),
        ("word/styles.xml", STYLES),
    ]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in parts:
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, text.encode("utf-8"))
    return buffer.getvalue()
