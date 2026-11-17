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

Reading rules (from the ``yada_research`` scanner): tracked changes are read as
accepted (deleted text is ignored); for ``mc:AlternateContent`` the ``mc:Fallback``
is used and ``mc:Choice`` skipped.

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
from yada.providers.parsers.docx.styles import DocxStyles, W, outline_value

_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_PIC = "{http://schemas.openxmlformats.org/drawingml/2006/picture}pic"
_VML_IMAGE = "{urn:schemas-microsoft-com:vml}imagedata"

P, T, TBL, TXBX, P_PR = (f"{W}{n}" for n in ("p", "t", "tbl", "txbxContent", "pPr"))
P_STYLE, OUTLINE, NUM_PR, NUM_ID, R_PR = (f"{W}{n}" for n in ("pStyle", "outlineLvl", "numPr", "numId", "rPr"))
DEL, MOVE_FROM, SYM, OBJECT = (f"{W}{n}" for n in ("del", "moveFrom", "sym", "object"))
FLD_CHAR, INSTR_TEXT, FLD_SIMPLE = f"{W}fldChar", f"{W}instrText", f"{W}fldSimple"
SDT, DOC_PART_GALLERY = f"{W}sdt", f"{W}docPartGallery"
FOOTNOTE, ENDNOTE = f"{W}footnote", f"{W}endnote"
ALTERNATE, CHOICE = f"{_MC}AlternateContent", f"{_MC}Choice"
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
    index: int
    depth: int  # element-stack depth of the w:p
    top_level: bool  # in the document flow: not in a table or text box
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
    stack: list[str] = []
    paragraphs: list[_Paragraph] = []  # open w:p elements, outermost first
    fields: list[_Field] = []  # open complex/simple fields, across paragraphs
    toc_controls: list[bool] = []  # one per open w:sdt: is it a table-of-contents control?
    index = -1
    skip_depth: int | None = None  # stack depth of an mc:Choice being skipped
    tables = removed = 0
    table_start: int | None = None  # first paragraph index of the open top-level table
    in_text = in_instruction = False

    def location(start: int, end: int) -> dict[str, Any]:
        return {"part": part, "start_paragraph": start, "end_paragraph": end}

    def owner() -> _Paragraph | None:
        """The top-level paragraph whose content is being read (text boxes count towards their anchor)."""
        return paragraphs[0] if paragraphs and paragraphs[0].top_level else None

    def mark_toc() -> None:
        if (paragraph := owner()) is not None:
            paragraph.toc = True

    for event in events:
        if event.kind == "start":
            name, parent = event.name, (stack[-1] if stack else None)
            stack.append(name)
            if name == P:
                index += 1
            if skip_depth is not None:
                continue
            current = paragraphs[-1] if paragraphs else None
            if current is not None and len(stack) == current.depth + 2 and parent == P_PR:
                if name == P_STYLE:
                    current.style = event.attributes.get(f"{W}val") or None
                elif name == OUTLINE:
                    current.direct_level = outline_value(event.attributes.get(f"{W}val"), f"paragraph {current.index}")
            elif current is not None and len(stack) == current.depth + 3 and parent == NUM_PR and name == NUM_ID:
                current.numbered = event.attributes.get(f"{W}val", "0") != "0"

            if name == P:
                top_level = not paragraphs and tables == 0
                toc = any(f.toc for f in fields) or any(toc_controls)
                paragraphs.append(_Paragraph(index, len(stack), top_level, toc))
            elif name == CHOICE and parent == ALTERNATE:
                skip_depth = len(stack)  # use mc:Fallback, as the research scanner does by default
            elif name == TBL:
                if tables == 0 and not paragraphs:
                    table_start = index + 1
                tables += 1
            elif name in (DEL, MOVE_FROM) and parent != R_PR:
                removed += 1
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
            elif name == INSTR_TEXT:
                in_instruction = True
            elif name == FLD_SIMPLE:
                is_toc = bool(_TOC_INSTRUCTION.match(event.attributes.get(f"{W}instr", "")))
                fields.append(_Field(toc=is_toc))
                if is_toc:
                    mark_toc()
            elif (paragraph := owner()) is not None and removed == 0:
                if name == T:
                    in_text = True
                elif name == SYM or name in MATH:
                    paragraph.text = True
                elif name == GRAPHIC_DATA:
                    uri = event.attributes.get("uri", "")
                    paragraph.chart |= uri in _CHART_URIS
                    paragraph.picture |= uri in _PICTURE_URIS
                elif name in (_PIC, _VML_IMAGE, OBJECT):
                    paragraph.picture = True

        elif event.kind == "end":
            depth, name = len(stack), stack.pop()
            if skip_depth is not None:
                if depth == skip_depth:
                    skip_depth = None
                continue
            if name == T:
                in_text = False
            elif name == INSTR_TEXT:
                in_instruction = False
            elif name == P and paragraphs:
                paragraph = paragraphs.pop()
                if paragraph.top_level:
                    _add_paragraph(builder, paragraph, location(paragraph.index, index), styles)
            elif name == TBL:
                tables -= 1
                if tables == 0 and table_start is not None:
                    if table_start <= index:
                        builder.leaf(BlockType.TABLE, location(table_start, index))
                    table_start = None
            elif name in (DEL, MOVE_FROM) and (not stack or stack[-1] != R_PR):
                removed -= 1
            elif name == SDT and toc_controls:
                toc_controls.pop()
            elif name == FLD_SIMPLE and fields:
                fields.pop()

        elif event.kind == "text" and skip_depth is None:
            if in_text and removed == 0 and (paragraph := owner()) is not None and event.text.strip():
                paragraph.text = True
            elif in_instruction and fields:
                active = fields[-1]
                if len(active.instruction) < 16:
                    active.instruction += event.text
                    if _TOC_INSTRUCTION.match(active.instruction):
                        active.toc = True
                        mark_toc()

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
    depth, index = 0, -1  # raw paragraph indexes start at 0, as in the main document
    note: dict[str, Any] | None = None
    for event in events:
        if event.kind == "start":
            depth += 1
            if event.name == P:
                index += 1
            is_note = depth == 2 and event.name in (FOOTNOTE, ENDNOTE)
            if is_note and event.attributes.get(f"{W}type", "normal") not in _SEPARATOR_NOTES:
                note = {"part": part, "note_id": event.attributes.get(f"{W}id", ""), "start_paragraph": index + 1}
        elif event.kind == "end":
            if depth == 2 and note is not None:
                if index >= note["start_paragraph"]:
                    blocks.append(ParsedBlock(BlockType.FURNITURE, {**note, "end_paragraph": index}))
                note = None
            depth -= 1
    return blocks


def extract_part_block(events: Iterable[XmlEvent], part: str) -> ParsedBlock | None:
    """One ``furniture`` block for a header or footer part, if it has visible content."""
    count = 0
    content = in_text = False
    skip_depth: int | None = None
    removed = 0
    stack: list[str] = []
    for event in events:
        if event.kind == "start":
            stack.append(event.name)
            if event.name == P:
                count += 1
            if skip_depth is not None:
                continue
            if event.name == CHOICE:
                skip_depth = len(stack)
            elif event.name in (DEL, MOVE_FROM):
                removed += 1
            elif event.name == T:
                in_text = True
            elif removed == 0 and event.name in (_PIC, _VML_IMAGE, SYM, *MATH):
                content = True
        elif event.kind == "end":
            depth, name = len(stack), stack.pop()
            if skip_depth is not None:
                if depth == skip_depth:
                    skip_depth = None
                continue
            if name == T:
                in_text = False
            elif name in (DEL, MOVE_FROM):
                removed -= 1
        elif event.kind == "text" and in_text and removed == 0 and skip_depth is None and event.text.strip():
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
