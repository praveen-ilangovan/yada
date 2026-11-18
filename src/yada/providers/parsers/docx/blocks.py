"""DOCX content as YADA's canonical blocks.

Main document (``word/document.xml``), in document order:

- A paragraph whose effective outline level is 0-8 (see ``styles``) starts a
  ``section`` holding everything up to the next heading of the same or a higher
  level; deeper headings nest inside it, and skipped levels nest directly.
- A paragraph with visible text (or an equation) is a ``body`` block. Consecutive
  numbered paragraphs (direct ``w:numPr``) are one ``body`` block, like a Markdown list.
- A paragraph whose only content is pictures is an ``image`` block; one holding a
  chart drawing is a ``chart`` block.
- A top-level table is one ``table`` block (nested tables and any headings inside included).
- A table of contents (a ``TOC`` field, or a content control in the "Table of
  Contents" gallery) is one ``contents`` block.
- Empty paragraphs are not content. A text box belongs to the paragraph anchoring it.

Then, as top-level ``furniture`` blocks: each footnote, each endnote (in their
parts' order), and each non-empty header and footer part.

Every part is read through ``reading.PartReader``, whose rules content retrieval shares:
tracked changes read as accepted, ``mc:Fallback`` used and ``mc:Choice`` skipped, raw
paragraph indexes, and a text box's content belonging to the paragraph anchoring it.

Source locations name the part and an inclusive range of raw paragraph indexes:
every ``<w:p>`` start tag in the part counts, including paragraphs in tables,
text boxes and skipped branches. ``{"part": "word/document.xml",
"start_paragraph": 12, "end_paragraph": 14}``; sections add ``heading_paragraph``,
notes add ``note_id``.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from yada.models import BlockType
from yada.parsers import ParsedBlock
from yada.providers.parsers.docx.package import XmlEvent
from yada.providers.parsers.docx.reading import TBL, OpenParagraph, P, PartReader
from yada.providers.parsers.docx.styles import DocxStyles, W, outline_value

_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_PIC = "{http://schemas.openxmlformats.org/drawingml/2006/picture}pic"
_VML_IMAGE = "{urn:schemas-microsoft-com:vml}imagedata"

T, P_PR, SYM, OBJECT = (f"{W}{n}" for n in ("t", "pPr", "sym", "object"))
P_STYLE, OUTLINE, NUM_PR, NUM_ID = (f"{W}{n}" for n in ("pStyle", "outlineLvl", "numPr", "numId"))
FLD_CHAR, INSTR_TEXT, FLD_SIMPLE = f"{W}fldChar", f"{W}instrText", f"{W}fldSimple"
SDT, DOC_PART_GALLERY = f"{W}sdt", f"{W}docPartGallery"
FOOTNOTE, ENDNOTE = f"{W}footnote", f"{W}endnote"
MATH = (f"{_M}oMath", f"{_M}oMathPara")
GRAPHIC_DATA = f"{_A}graphicData"
_CHART_URIS = {
    "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "http://schemas.microsoft.com/office/drawing/2014/chartex",
}
_PICTURE_URIS = {
    "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "http://schemas.openxmlformats.org/drawingml/2006/diagram",  # SmartArt, shown as a picture
}
_SEPARATOR_NOTES = {"separator", "continuationSeparator", "continuationNotice"}
_TOC_INSTRUCTION = re.compile(r"\s*TOC\b", re.IGNORECASE)


@dataclass(slots=True)
class _Paragraph:
    """What a top-level paragraph holds, as far as choosing its block goes."""

    toc: bool
    style: str | None = None
    direct_level: int | None = None
    numbered: bool = False
    text: bool = False
    picture: bool = False
    chart: bool = False


@dataclass(slots=True)
class _Field:
    toc: bool = False
    instruction: str = ""


@dataclass(slots=True)
class _Builder:
    """Assembles blocks in order: sections by level, and runs of list or TOC paragraphs as one block."""

    blocks: list[ParsedBlock] = field(default_factory=list)
    sections: list[tuple[int, ParsedBlock]] = field(default_factory=list)  # (outline level, section)
    group: tuple[str, ParsedBlock] | None = None  # the open list/TOC block, extended by consecutive paragraphs

    def _container(self) -> list[ParsedBlock]:
        return self.sections[-1][1].children if self.sections else self.blocks

    def section(self, level: int, location: dict[str, Any]) -> None:
        self.group = None
        while self.sections and self.sections[-1][0] >= level:
            self.sections.pop()
        section = ParsedBlock(BlockType.SECTION, {**location, "heading_paragraph": location["start_paragraph"]})
        self._container().append(section)
        self.sections.append((level, section))

    def leaf(self, block_type: BlockType, location: dict[str, Any], group: str | None = None) -> None:
        if group is not None and self.group is not None and self.group[0] == group:
            self.group[1].source_location["end_paragraph"] = location["end_paragraph"]
            return
        block = ParsedBlock(block_type, location)
        self._container().append(block)
        self.group = (group, block) if group is not None else None


def extract_document_blocks(events: Iterable[XmlEvent], part: str, styles: DocxStyles) -> list[ParsedBlock]:
    """Blocks of the main document part, from its XML events."""
    builder = _Builder()
    found: dict[int, _Paragraph] = {}  # what each open top-level paragraph holds, by raw index
    fields: list[_Field] = []  # open complex/simple fields, across paragraphs
    toc_controls: list[bool] = []  # one per open w:sdt: is it a table-of-contents control?
    table_start: int | None = None  # first paragraph index of the open top-level table

    def location(start: int, end: int) -> dict[str, Any]:
        return {"part": part, "start_paragraph": start, "end_paragraph": end}

    def mark_toc(owner: OpenParagraph | None) -> None:
        if owner is not None:
            found[owner.index].toc = True

    reader = PartReader(events)
    for event in reader:
        name, owner = reader.element, reader.owner
        if event.kind == "start":
            current = reader.paragraph
            # A top-level paragraph's own properties: w:p/w:pPr/<property>, w:p/w:pPr/w:numPr/w:numId.
            properties = found.get(current.index) if current is not None and current.top_level else None
            if properties is not None and current is not None:
                level = reader.depth - current.depth
                if level == 2 and reader.parent == P_PR and name == P_STYLE:
                    properties.style = event.attributes.get(f"{W}val") or None
                elif level == 2 and reader.parent == P_PR and name == OUTLINE:
                    where = f"paragraph {current.index}"
                    properties.direct_level = outline_value(event.attributes.get(f"{W}val"), where)
                elif level == 3 and reader.parent == NUM_PR and name == NUM_ID:
                    properties.numbered = event.attributes.get(f"{W}val", "0") != "0"

            if name == P:
                if current is not None and current.top_level:
                    found[current.index] = _Paragraph(toc=any(f.toc for f in fields) or any(toc_controls))
            elif name == TBL:
                if reader.tables == 1 and not reader.paragraphs:
                    table_start = reader.index + 1
            elif name == SDT:
                toc_controls.append(False)
            elif name == DOC_PART_GALLERY and toc_controls:
                if event.attributes.get(f"{W}val", "").lower() == "table of contents":
                    toc_controls[-1] = True
            elif name == FLD_CHAR:
                kind = event.attributes.get(f"{W}fldCharType")
                if kind == "begin":
                    fields.append(_Field())
                elif kind == "end" and fields:
                    fields.pop()
            elif name == FLD_SIMPLE:
                is_toc = bool(_TOC_INSTRUCTION.match(event.attributes.get(f"{W}instr", "")))
                fields.append(_Field(toc=is_toc))
                if is_toc:
                    mark_toc(owner)
            elif owner is not None and not reader.removed:
                paragraph = found[owner.index]
                if name == SYM or name in MATH:
                    paragraph.text = True
                elif name == GRAPHIC_DATA:
                    uri = event.attributes.get("uri", "")
                    paragraph.chart |= uri in _CHART_URIS
                    paragraph.picture |= uri in _PICTURE_URIS
                elif name in (_PIC, _VML_IMAGE, OBJECT):
                    paragraph.picture = True

        elif event.kind == "end":
            closing = reader.paragraph
            if name == P and closing is not None and closing.top_level:
                _add_paragraph(builder, found.pop(closing.index), location(closing.index, reader.index), styles)
            elif name == TBL:
                if reader.tables == 1 and table_start is not None:
                    if table_start <= reader.index:
                        builder.leaf(BlockType.TABLE, location(table_start, reader.index))
                    table_start = None
            elif name == SDT and toc_controls:
                toc_controls.pop()
            elif name == FLD_SIMPLE and fields:
                fields.pop()

        elif name == T:
            if owner is not None and not reader.removed and event.text.strip():
                found[owner.index].text = True
        elif name == INSTR_TEXT and fields:
            active = fields[-1]
            if len(active.instruction) < 16:
                active.instruction += event.text
                if _TOC_INSTRUCTION.match(active.instruction):
                    active.toc = True
                    mark_toc(owner)

    for block in builder.blocks:
        _extend_sections(block)
    return builder.blocks


def _add_paragraph(builder: _Builder, paragraph: _Paragraph, location: dict[str, Any], styles: DocxStyles) -> None:
    level = styles.outline_level(paragraph.style, paragraph.direct_level)
    if level is not None:
        builder.section(level, location)
    elif paragraph.toc:
        builder.leaf(BlockType.CONTENTS, location, group="toc")
    elif paragraph.chart:
        builder.leaf(BlockType.CHART, location)
    elif paragraph.picture and not paragraph.text:
        builder.leaf(BlockType.IMAGE, location)
    elif paragraph.text:
        builder.leaf(BlockType.BODY, location, group="list" if paragraph.numbered else None)
    # Otherwise the paragraph is empty: not content, and it does not interrupt a list or TOC.


def extract_note_blocks(events: Iterable[XmlEvent], part: str) -> list[ParsedBlock]:
    """One ``furniture`` block per footnote or endnote in a notes part (separators excluded)."""
    blocks: list[ParsedBlock] = []
    note: dict[str, Any] | None = None
    reader = PartReader(events)
    for event in reader:
        if event.kind == "start" and reader.depth == 2 and reader.element in (FOOTNOTE, ENDNOTE):
            if event.attributes.get(f"{W}type", "normal") not in _SEPARATOR_NOTES:
                note = {
                    "part": part,
                    "note_id": event.attributes.get(f"{W}id", ""),
                    "start_paragraph": reader.index + 1,
                }
        elif event.kind == "end" and reader.depth == 2 and note is not None:
            if reader.index >= note["start_paragraph"]:
                blocks.append(ParsedBlock(BlockType.FURNITURE, {**note, "end_paragraph": reader.index}))
            note = None
    return blocks


def extract_part_block(events: Iterable[XmlEvent], part: str) -> ParsedBlock | None:
    """One ``furniture`` block for a header or footer part, if it has visible content."""
    content = False
    count = 0
    reader = PartReader(events)
    for event in reader:
        count = reader.index + 1
        if reader.removed:
            continue
        if (event.kind == "start" and reader.element in (_PIC, _VML_IMAGE, SYM, *MATH)) or (
            event.kind == "text" and reader.element == T and event.text.strip()
        ):
            content = True
    if not content or count == 0:
        return None
    return ParsedBlock(BlockType.FURNITURE, {"part": part, "start_paragraph": 0, "end_paragraph": count - 1})


def _extend_sections(block: ParsedBlock) -> None:
    """Make each section's range end with its last descendant."""
    for child in block.children:
        _extend_sections(child)
    if block.type is BlockType.SECTION and block.children:
        last = max(child.source_location["end_paragraph"] for child in block.children)
        block.source_location["end_paragraph"] = max(block.source_location["end_paragraph"], last)
