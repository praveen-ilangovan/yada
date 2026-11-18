"""The PDF section model: headings found by E+ section discovery, and their hierarchy.

A heading is one or more slices of PyMuPDF source blocks (``HeadingUnit``). Its text is never
edited: it is the units' texts joined by one space. Pages are 0-based, as in ``PdfSource``.
Identifiers follow the research (``p1:b<block>`` for a heading that is a whole source block,
``p2b:<unit id>`` otherwise; ``bm<index>`` for outline entries) so results can be compared.
"""

from dataclasses import dataclass

from yada.providers.parsers.pdf.models import Box

TITLE_BLOCK = "layout_title"
OUTLINE_RECOVERY = "outline_recovery"
BOOKMARK = "bookmark"


@dataclass(frozen=True, slots=True)
class HeadingUnit:
    block: int  # PdfBlock.block
    start: int  # [start, end) in the source block's text
    end: int
    bbox: Box  # the box of the final block's source part it came from


@dataclass(frozen=True, slots=True)
class Heading:
    """A section heading: a title block (or part of one), or an outline-recovered line run."""

    units: tuple[HeadingUnit, ...]
    text: str  # the units' texts joined by one space
    normalised_text: str
    size: float  # the largest span size, 0.1 pt
    family: str | None  # the font family of the heading's first span
    page: int
    page_label: str | None
    rule: str  # TITLE_BLOCK or OUTLINE_RECOVERY
    final_block: str  # the final reconciled block it was found in
    final_type: str
    whole_block: bool  # exactly one whole source block
    unit_id: str  # "b<block>" for a whole block, else "b<block>:t<final block>:<part>" or "b<block>:r<start>"
    part: int | None = None  # which part of a title block split by Rule 1
    bookmark: str | None = None  # the outline entry an outline-recovered heading was found for
    lines: tuple[int, int] | None = None  # an outline-recovered heading's lines in its source block

    @property
    def block(self) -> int:
        return self.units[0].block

    @property
    def start(self) -> int:
        return self.units[0].start

    @property
    def end(self) -> int:
        return self.units[0].end

    @property
    def section_id(self) -> str:
        return f"p1:b{self.block}" if self.whole_block else f"p2b:{self.unit_id}"


@dataclass(frozen=True, slots=True)
class OutlineMatch:
    """An outline entry whose normalised title equals the heading's normalised text (information only)."""

    bookmark: str  # "bm<index>"
    title: str  # verbatim
    level: int
    page: int


@dataclass(frozen=True, slots=True)
class Section:
    heading: Heading
    order: int  # document order
    structural_id: str  # "1", "1.2", ...: numbers the constructed tree, not the PDF's own numbering
    parent: str | None  # the parent's structural id; None at the root
    depth: int  # 1 at the root
    children: tuple[str, ...]
    outline: tuple[OutlineMatch, ...]

    @property
    def source(self) -> str:
        """How the section was found: ``bookmark`` when it matches an outline entry, else its rule."""
        return BOOKMARK if self.outline else self.heading.rule


@dataclass(frozen=True, slots=True)
class TextOccurrence:
    page: int
    block: int
    final_block: str
    size: float


@dataclass(frozen=True, slots=True)
class OutlineRecovery:
    """What outline-guided recovery decided for one outline entry."""

    bookmark: str
    title: str  # normalised
    page: int  # the entry's destination page (0-based; -1 without one)
    level: int
    status: str  # already_a_title_block, recovered, ambiguous_on_page, off_page_only, unmatched,
    # or overlaps_existing_candidate
    text_occurrences: tuple[TextOccurrence, ...] = ()
    other_types: tuple[str, ...] = ()  # final types of occurrences outside `text` blocks


@dataclass(frozen=True, slots=True)
class TitleSplit:
    """A title block made of several source blocks: split by Rule 1, or kept together."""

    final_block: str
    page: int
    source_blocks: tuple[int, ...]
    source_sizes: tuple[float, ...]
    parts: int
    text: str  # the first 140 characters


@dataclass(frozen=True, slots=True)
class MixedSize:
    """A heading with several span sizes, given the largest (Rule 2)."""

    final_block: str
    page: int
    sizes: tuple[float, ...]
    size: float
    text: str  # the first 120 characters


@dataclass(frozen=True, slots=True)
class PdfSections:
    """Sections in document order, with the evidence of how they were found."""

    sections: tuple[Section, ...]
    recovery: tuple[OutlineRecovery, ...]  # one per outline entry, in outline order
    title_blocks: int
    title_blocks_without_text: int
    splits: tuple[TitleSplit, ...]  # Rule 1 split the block
    kept_together: tuple[TitleSplit, ...]  # several source blocks of one size: one heading
    mixed_sizes: tuple[MixedSize, ...]
