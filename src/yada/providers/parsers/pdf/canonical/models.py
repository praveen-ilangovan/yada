"""The PDF document tree in YADA's canonical block types, before it becomes ``ParsedBlock``\\ s.

Each node keeps the exact source slices it covers (``CanonicalPart``), so the tree can be
checked against the reconciled layout and the E+ sections it came from. Pages are 0-based and
offsets are ``[start, end)`` in ``PdfBlock.text``, as in ``PdfSource``. How a node's location is
stored on a ``Block`` is not designed yet: ``source_location`` is a provisional page range.
"""

from dataclasses import dataclass, field

from yada.models import BlockType
from yada.providers.parsers.pdf.models import Box
from yada.providers.parsers.pdf.sections import Section


@dataclass(frozen=True, slots=True)
class CanonicalPart:
    """An exact slice of one PyMuPDF block."""

    block: int  # PdfBlock.block
    page: int
    page_block: int  # PdfBlock.page_block: the block's native number on its page
    start: int  # [start, end) in PdfBlock.text
    end: int
    bbox: Box


@dataclass(slots=True)
class CanonicalNode:
    """A block of the document tree: a section (its heading in ``parts``) or a content block."""

    type: BlockType
    label: str  # the final block's type (the layout label, or "image", "table", "chart" for a composite)
    final_block: str  # the reconciled final block it comes from (for a recovered heading, its text block)
    page: int
    bbox: Box
    parts: tuple[CanonicalPart, ...]  # empty for a text-less visual block
    section: Section | None = None  # the E+ section, for a section node
    children: list["CanonicalNode"] = field(default_factory=list)
    extent: Box | None = None
    """Where the final block it comes from is on its page, as reconciliation has it, kept for showing a table, image or
    chart (its regions): a composite's box (its regions and text, its caption included), or a tagged block's layout
    region's (a text-less visual's box is its region's); ``None`` for a section. ``bbox`` places and orders blocks."""

    @property
    def key(self) -> tuple[int, int] | None:
        """Its place in reading order: the first part's (source block, start); None without text."""
        return (self.parts[0].block, self.parts[0].start) if self.parts else None


@dataclass(frozen=True, slots=True)
class HeadingSplit:
    """A text block that outline-recovered headings were taken out of (evidence)."""

    final_block: str
    page: int
    sections: tuple[str, ...]  # the headings' structural ids
    headings: tuple[str, ...]  # the headings' texts
    pieces: int  # body blocks left around the headings (0 when the headings were the whole block)


@dataclass(frozen=True, slots=True)
class VisualPlacement:
    """Where a text-less visual block was placed (evidence)."""

    final_block: str
    label: str
    page: int
    bbox: Box
    before: str | None  # the final block or section it was placed before; None: after everything on its page
    after_page: int | None  # without other blocks on its page: placed after this earlier page's blocks
    section: str | None  # the structural id of the section it belongs to; None: top level


@dataclass(frozen=True, slots=True)
class PdfDocumentTree:
    """The canonical tree, with what was left out and the decisions taken to build it."""

    blocks: tuple[CanonicalNode, ...]  # top-level, in document order
    excluded: tuple[str, ...]  # final blocks left out as furniture
    without_text: tuple[str, ...]  # final title or content blocks with only whitespace
    heading_splits: tuple[HeadingSplit, ...]
    visuals: tuple[VisualPlacement, ...]
    pymupdf_version: str  # of the extraction the parts index
    mupdf_version: str | None  # likewise (MuPDF does the extraction), where known
