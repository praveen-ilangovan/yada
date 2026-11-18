"""The reconciled PDF model: PyMuPDF source text tagged with layout regions, then grouped.

Reconciliation never changes, adds or drops source text. Every tagged block's text is one or
more exact slices of PyMuPDF blocks (``SourcePart``), and every non-whitespace source character
is in exactly one final block. Labels are the layout model's, verbatim; ``"unclassified"`` means
no region.

Pages are 0-based, as in ``PdfSource``. Regions are named ``p<page + 1>r<index>`` (the research
naming), which ``region_id`` builds. Boxes are PDF points, rounded to 0.01 pt as the research
records them. Diagnostic evidence (caption decisions, links, near misses) is kept as plain
records in the research's shape: it explains a decision and is not used downstream.
"""

from dataclasses import dataclass, field
from typing import Any

from yada.providers.parsers.pdf.layout.models import LayoutRegion
from yada.providers.parsers.pdf.models import Box

UNCLASSIFIED = "unclassified"
"""The type of a tagged block whose text lies in no layout region."""

JOINER = "\n"
"""Joins the texts of merged parts and of composite members."""

LINE_SEPARATOR = " "
"""Joins a PyMuPDF block's lines (``PdfBlock.text``); removed where a block is split."""


def region_id(region: LayoutRegion) -> str:
    """The region's name: ``p<1-based page>r<index in the model's output>``."""
    return f"p{region.page + 1}r{region.index}"


@dataclass(frozen=True, slots=True)
class Flag:
    """An ambiguity or decision worth reviewing, e.g. ``unsplittable_multi_region``."""

    kind: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SourcePart:
    """A slice of one PyMuPDF block inside a reconciled block's text."""

    block: int  # PdfBlock.block
    page: int
    page_block: int
    lines: tuple[int, int] | None  # inclusive line range of a split fragment; None: the whole block
    source_offsets: tuple[int, int] | None  # [start, end) in the PdfBlock's text; None: the whole block
    reading_order: int
    bbox: Box
    offsets: tuple[int, int]  # [start, end) in the reconciled block's text
    tagged_block: str | None = None  # in a composite: the member it came from
    member_offsets: tuple[int, int] | None = None  # in a composite: [start, end) in that member's text


@dataclass(frozen=True, slots=True)
class TaggedBlock:
    """Consecutive source text in one layout region (or in none: ``unclassified``)."""

    id: str  # "tb0000", in position order
    position: int
    type: str  # the region's label, or UNCLASSIFIED
    text: str
    page: int
    bbox: Box
    region: LayoutRegion | None
    reading_order: tuple[int, int] | None  # first and last source block; None for a text-less visual block
    sources: tuple[SourcePart, ...]
    flags: tuple[Flag, ...]


@dataclass(frozen=True, slots=True)
class Fragment:
    lines: tuple[int, int]
    region: str  # region id
    offsets: tuple[int, int]  # in the source block's text
    separator_after: str | None  # the line separator removed between this fragment and the next


@dataclass(frozen=True, slots=True)
class Split:
    """A source block split at line boundaries between regions."""

    block: int
    fragments: tuple[Fragment, ...]


@dataclass(frozen=True, slots=True)
class TaggedLayout:
    blocks: tuple[TaggedBlock, ...]
    splits: tuple[Split, ...]
    unmatched_regions: tuple[LayoutRegion, ...]  # regions without text that are not visual: evidence only


@dataclass(frozen=True, slots=True)
class CompositeMember:
    tagged_block: str
    type: str
    region: str  # region id
    role: str  # "image", "table", "chart", "label" or "caption"
    reading_order: tuple[int, int] | None
    text_offsets: tuple[int, int]  # in the composite's text
    flags: tuple[Flag, ...]


@dataclass(frozen=True, slots=True)
class CompositeRegion:
    region: LayoutRegion
    role: str
    tagged_blocks: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CompositeBlock:
    """An image, table or chart with its labels and caption, as one block."""

    id: str  # "ia0001", "ta0001", "ca0001": per type, in document order
    position: int  # its first member's position
    type: str  # the primary regions' label: "image", "table" or "chart"
    text: str
    page: int
    bbox: Box
    reading_order: tuple[int, int] | None
    sources: tuple[SourcePart, ...]
    flags: tuple[Flag, ...]
    members: tuple[CompositeMember, ...]
    regions: tuple[CompositeRegion, ...]
    caption_region: str | None
    caption: str | None  # the caption region's text
    caption_tagged_blocks: tuple[str, ...]
    caption_decision: dict[str, Any] | None  # evidence
    links: tuple[dict[str, Any], ...]  # evidence: the adjacency links applied within the composite


FinalBlock = TaggedBlock | CompositeBlock


@dataclass(frozen=True, slots=True)
class ReconciledLayout:
    """Tagged blocks, and the final blocks after composite grouping, in position order."""

    tagged: TaggedLayout
    blocks: tuple[FinalBlock, ...]
    caption_conventions: dict[str, dict[str, Any]]  # per caption kind: sides counted and the convention
    caption_decisions: tuple[dict[str, Any], ...]  # evidence, one per numbered caption
    unresolved: dict[str, list[dict[str, Any]]]  # evidence: refused links, unresolved captions, ...
