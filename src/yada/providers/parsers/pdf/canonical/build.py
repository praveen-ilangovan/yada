"""Map the reconciled layout and the E+ sections to YADA's canonical block tree.

Reconciliation and E+ are used as they are; nothing here changes their decisions.

1. **Types.** Each final block's type maps to one canonical type (``BLOCK_TYPES``). Title blocks
   (``doc_title``, ``paragraph_title``) are not content: their headings are sections. Furniture
   (``FURNITURE_LABELS``) is left out of the tree altogether.
2. **Recovered headings.** An outline-recovered heading is a run of whole lines inside a ``text``
   block. The block is cut around it: the heading becomes the section, the text before it and
   after it become separate body blocks (whitespace at the cuts is dropped), so no source
   character is in two blocks.
3. **Reading order.** Sections and content blocks are ordered by their first source slice
   (source block, start offset); sections keep E+'s document order.
4. **Text-less visual blocks** (an image or chart region with no extractable text) have no place
   in the text's reading order. Each is put on its page before the first block that comes after
   it reading left to right, top to bottom: a block entirely to its right, or one overlapping it
   horizontally that starts at or below its top. With none, it goes after its page's last block.
5. **Tree.** A section's parent is its E+ parent. A content block belongs to the section of the
   last heading before it; before the first heading it is top level.
"""

from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from yada.models import BlockType
from yada.parsers import ParsedBlock
from yada.providers.parsers.pdf.canonical.models import (
    CanonicalNode,
    CanonicalPart,
    HeadingSplit,
    PdfDocumentTree,
    VisualPlacement,
)
from yada.providers.parsers.pdf.models import Box, PdfBlock, PdfSource
from yada.providers.parsers.pdf.reconciliation import (
    UNCLASSIFIED,
    FinalBlock,
    ReconciledLayout,
    SourcePart,
    TaggedBlock,
)
from yada.providers.parsers.pdf.reconciliation.association import rounded
from yada.providers.parsers.pdf.sections import OUTLINE_RECOVERY, PdfSections, Section

TITLE_LABELS = frozenset({"doc_title", "paragraph_title"})
"""Final types whose text is headings (E+ sections), never content."""

FURNITURE_LABELS = frozenset(
    {"header", "footer", "number", "footnote", "vision_footnote", "header_image", "footer_image", "seal", "aside_text"}
)
"""Final types left out of the tree: running heads and feet, page numbers, notes, margin text, seals."""

BLOCK_TYPES: dict[str, BlockType] = {
    "text": BlockType.BODY,
    "abstract": BlockType.BODY,
    "reference": BlockType.BODY,
    "reference_content": BlockType.BODY,
    "display_formula": BlockType.BODY,
    "inline_formula": BlockType.BODY,
    "formula_number": BlockType.BODY,
    "vertical_text": BlockType.BODY,
    "figure_title": BlockType.BODY,  # a caption composite grouping did not attach
    "algorithm": BlockType.BODY,  # in the corpus mostly abbreviation keys and prose, rarely code
    UNCLASSIFIED: BlockType.BODY,
    "content": BlockType.CONTENTS,
    "table": BlockType.TABLE,
    "image": BlockType.IMAGE,
    "chart": BlockType.CHART,
}
"""The canonical type of each content final type (PP-DocLayoutV3's labels and ``unclassified``)."""

_BOXED = frozenset({BlockType.TABLE, BlockType.IMAGE, BlockType.CHART})
"""Blocks shown by their own box, not their text parts' (a caption grouped with an image is inside its box)."""


def build_document_tree(source: PdfSource, reconciled: ReconciledLayout, sections: PdfSections) -> PdfDocumentTree:
    """The canonical tree for one PDF."""
    recovered: dict[str, list[Section]] = defaultdict(list)
    titled: set[str] = set()
    for section in sections.sections:
        if section.heading.rule == OUTLINE_RECOVERY:
            recovered[section.heading.final_block].append(section)
        else:
            titled.add(section.heading.final_block)

    items = [_section_node(source, section) for section in sections.sections]
    excluded: list[str] = []
    without_text: list[str] = []
    splits: list[HeadingSplit] = []
    visuals: list[tuple[FinalBlock, BlockType]] = []
    for final in reconciled.blocks:
        if final.type in TITLE_LABELS:
            if final.id not in titled:
                without_text.append(final.id)
            continue
        if final.type in FURNITURE_LABELS:
            excluded.append(final.id)
            continue
        block_type = content_type(final.type)
        if not final.sources:
            visuals.append((final, block_type))
            continue
        headings = recovered.get(final.id, [])
        pieces = _pieces(source, final, headings)
        if headings:
            splits.append(
                HeadingSplit(
                    final.id,
                    final.page,
                    tuple(s.structural_id for s in headings),
                    tuple(s.heading.text for s in headings),
                    len(pieces),
                )
            )
        elif not pieces:
            without_text.append(final.id)
        for parts in pieces:
            node = CanonicalNode(block_type, final.type, final.id, parts[0].page, _union(parts), parts)
            node.extent = _extent(final)
            items.append(node)
    items.sort(key=_order)

    placed: list[tuple[CanonicalNode, str | None, int | None]] = []
    for final, block_type in visuals:
        node = CanonicalNode(block_type, final.type, final.id, final.page, final.bbox, (), extent=_extent(final))
        before, after_page = _place(items, node)
        placed.append((node, before, after_page))

    roots, section_of = _tree(items)
    return PdfDocumentTree(
        blocks=tuple(roots),
        excluded=tuple(excluded),
        without_text=tuple(without_text),
        heading_splits=tuple(splits),
        visuals=tuple(
            VisualPlacement(n.final_block, n.label, n.page, n.bbox, before, after_page, section_of[id(n)])
            for n, before, after_page in placed
        ),
        pymupdf_version=source.pymupdf_version,
        mupdf_version=source.mupdf_version,
    )


def content_type(label: str) -> BlockType:
    """The canonical type of a content final block; a label YADA does not know is an error."""
    try:
        return BLOCK_TYPES[label]
    except KeyError:
        raise ValueError(f"no canonical block type for the layout label {label!r}") from None


def to_parsed_blocks(tree: PdfDocumentTree) -> list[ParsedBlock]:
    """The tree as ``ParsedBlock``\\ s.

    A block's source location has:

    - ``start_page``, ``end_page``: the 0-based pages it covers (a section's include its descendants');
    - ``fragments``: what its text is made of, in order (none for a block without text), each
      ``[page, page_block, start, end]``: a ``[start, end)`` slice of the text of the PyMuPDF block
      numbered ``page_block`` on ``page`` (``PdfBlock.text``). A section's are its heading's. Its text
      is its fragments' text joined as the parser joins them: a heading's with single spaces (as E+
      joins a heading's units), any other block's with newlines (as reconciliation joins a block's
      parts);
    - ``pymupdf`` and, where known, ``mupdf``: the versions of the extraction the fragments index.
    """
    versions: dict[str, Any] = {"pymupdf": tree.pymupdf_version}
    if tree.mupdf_version is not None:
        versions["mupdf"] = tree.mupdf_version
    return [_parsed(node, versions) for node in tree.blocks]


def _parsed(node: CanonicalNode, versions: dict[str, Any]) -> ParsedBlock:
    children = [_parsed(child, versions) for child in node.children]
    pages = [part.page for part in node.parts] or [node.page]
    pages += [child.source_location[k] for child in children for k in ("start_page", "end_page")]
    location: dict[str, Any] = {
        "start_page": min(pages),
        "end_page": max(pages),
        "fragments": [[part.page, part.page_block, part.start, part.end] for part in node.parts],
        "regions": _regions(node),
        **versions,
    }
    return ParsedBlock(node.type, location, children)


def _regions(node: CanonicalNode) -> list[list[float]]:
    """Where the block is on its pages, as ``[page, x0, y0, x1, y1]``, the boxes the tree already has (ADR 0014): a
    table's, image's or chart's extent (``CanonicalNode.extent``: its layout region, or a composite's regions and text,
    its caption included); any other block's one box per text part (``CanonicalPart.bbox``, in the order of
    ``fragments``; a section's are its heading's)."""
    if node.type in _BOXED and node.extent is not None:
        return [[node.page, *node.extent]]
    if not node.parts:
        return [[node.page, *node.bbox]]
    return [[part.page, *part.bbox] for part in node.parts]


# ---- slices, cuts and boxes ----


def _section_node(source: PdfSource, section: Section) -> CanonicalNode:
    heading = section.heading
    if heading.rule == OUTLINE_RECOVERY:  # its unit's box is the whole text part's: use its lines' instead
        parts = tuple(_slice(source.blocks[u.block], u.start, u.end) for u in heading.units)
    else:
        parts = tuple(
            CanonicalPart(
                u.block, source.blocks[u.block].page, source.blocks[u.block].page_block, u.start, u.end, u.bbox
            )
            for u in heading.units
        )
    return CanonicalNode(
        BlockType.SECTION, heading.final_type, heading.final_block, heading.page, _union(parts), parts, section
    )


def _pieces(source: PdfSource, final: FinalBlock, headings: list[Section]) -> list[tuple[CanonicalPart, ...]]:
    """The final block's text as body pieces: one, or the pieces left around recovered headings."""
    cuts = sorted((s.heading.block, s.heading.start, s.heading.end) for s in headings)
    found = 0
    pieces: list[list[CanonicalPart]] = [[]]
    for part in final.sources:
        block = source.blocks[part.block]
        start, end = _range(part, block)
        for cut_block, cut_start, cut_end in cuts:
            if cut_block == part.block and start <= cut_start and cut_end <= end:
                pieces[-1].extend(_trimmed(block, part, start, cut_start))
                pieces.append([])
                start = cut_end
                found += 1
        pieces[-1].extend(_trimmed(block, part, start, end))
    if found != len(cuts):
        raise ValueError(f"{final.id}: a recovered heading is not inside the block's text")
    return [tuple(piece) for piece in pieces if piece]


def _range(part: SourcePart, block: PdfBlock) -> tuple[int, int]:
    return part.source_offsets or (0, len(block.text))


def _trimmed(block: PdfBlock, part: SourcePart, start: int, end: int) -> list[CanonicalPart]:
    """``[start, end)`` of the part without whitespace at either end; nothing if only whitespace is left."""
    start, end = _stripped(block.text, start, end)
    if start == end:
        return []
    if (start, end) == _stripped(block.text, *_range(part, block)):  # the whole part: keep its box
        return [CanonicalPart(block.block, block.page, block.page_block, start, end, part.bbox)]
    return [_slice(block, start, end)]


def _stripped(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _slice(block: PdfBlock, start: int, end: int) -> CanonicalPart:
    """``[start, end)`` of the block, boxed by the lines it touches."""
    boxes, position = [], 0
    for line in block.lines:
        line_end = position + len(line.text)
        if position < end and start < line_end:
            boxes.append(line.bbox)
        position = line_end + 1  # the single space joining lines
    return CanonicalPart(block.block, block.page, block.page_block, start, end, _box(boxes))


def _extent(final: FinalBlock) -> Box:
    """Where ``final`` is on its page, as reconciliation has it: a tagged block's layout region (rounded as tagging
    rounds every box), or else its box (a composite's covers its regions and text)."""
    if isinstance(final, TaggedBlock) and final.region is not None:
        return rounded(final.region.bbox)
    return final.bbox


def _union(parts: Iterable[CanonicalPart]) -> Box:
    return _box([part.bbox for part in parts])


def _box(boxes: list[Box]) -> Box:
    return rounded(
        (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    )


def _order(node: CanonicalNode) -> tuple[int, int, int, int]:
    """Reading order; sections first on a tie, in E+'s order (a tie means the same slice: it never happens)."""
    block, start = node.key or (0, 0)
    return (block, start, 0, node.section.order) if node.section else (block, start, 1, 0)


# ---- text-less visual blocks ----


def _place(items: list[CanonicalNode], visual: CanonicalNode) -> tuple[str | None, int | None]:
    """Insert ``visual`` into ``items``; returns what it was placed before, or the page it follows."""
    on_page = [i for i, item in enumerate(items) if item.page == visual.page]
    anchor = next((i for i in on_page if _follows(visual.bbox, items[i].bbox)), None)
    if anchor is not None:
        items.insert(anchor, visual)
        return name(items[anchor + 1]), None
    if on_page:
        items.insert(on_page[-1] + 1, visual)
        return None, None
    index = next((i for i, item in enumerate(items) if item.page > visual.page), len(items))
    items.insert(index, visual)
    return None, items[index - 1].page if index else None


def _follows(visual: Box, other: Box) -> bool:
    """Whether ``other`` comes after ``visual`` reading left to right, top to bottom."""
    to_the_right = other[0] >= visual[2]
    overlapping = min(visual[2], other[2]) > max(visual[0], other[0])
    return to_the_right or (overlapping and other[1] >= visual[1])


def name(node: CanonicalNode) -> str:
    """How a node is named in evidence: ``section <structural id>``, or its final block."""
    return f"section {node.section.structural_id}" if node.section else node.final_block


# ---- the tree ----


def _tree(items: list[CanonicalNode]) -> tuple[list[CanonicalNode], dict[int, str | None]]:
    """Top-level nodes, and the structural id of each content node's section (by ``id(node)``)."""
    roots: list[CanonicalNode] = []
    sections: dict[str, CanonicalNode] = {}
    section_of: dict[int, str | None] = {}
    current: CanonicalNode | None = None
    for node in items:
        if node.section is not None:
            parent = sections[node.section.parent] if node.section.parent else None
            (parent.children if parent else roots).append(node)
            sections[node.section.structural_id] = node
            current = node
        else:
            (current.children if current else roots).append(node)
            section_of[id(node)] = current.section.structural_id if current and current.section else None
    return roots, section_of
