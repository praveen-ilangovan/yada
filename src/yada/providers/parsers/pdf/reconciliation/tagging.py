"""MERGE / SPLIT / KEEP: tag PyMuPDF blocks with layout regions (research ``tag_blocks.py``).

1. A block's candidate regions are the regions containing at least one of its spans' centres,
   whatever share of the block's area they cover. A block with none falls back to the regions
   covering at least 10% of its area. Still none: one ``unclassified`` unit.
2. One candidate: the whole block is one unit in that region.
3. Several candidates: split at line boundaries if every non-empty line's spans fall in exactly
   one candidate (whitespace-only lines join the preceding run, or the following one at the
   start). Otherwise the block is kept whole in the candidate covering most of its area (ties:
   the lowest region index) and flagged ``unsplittable_multi_region``.
4. Units are visited in reading (extraction) order, fragments in line order; consecutive units
   in the same region merge into one tagged block. Nothing is reordered: a region whose units
   are not consecutive yields several tagged blocks, each flagged ``region_noncontiguous``.
5. A region with no text is not a content block. A visual one (image, chart, header_image,
   footer_image, seal) yields a text-less block, placed at the end of its page with no reading
   order position; any other is kept in ``unmatched_regions`` as evidence.

A split fragment is the exact substring of its block's text for its lines; the separator removed
between fragments is recorded on the split. Merged text joins the parts with ``JOINER``, and each
part's offsets in the merged text are recorded.
"""

from collections import Counter
from dataclasses import dataclass
from typing import Any

from yada.providers.parsers.pdf.layout.models import LayoutRegion, PdfLayout
from yada.providers.parsers.pdf.models import Box, PdfBlock, PdfSource
from yada.providers.parsers.pdf.reconciliation.association import (
    block_overlaps,
    overlap_fraction,
    rounded,
    span_regions,
)
from yada.providers.parsers.pdf.reconciliation.models import (
    JOINER,
    LINE_SEPARATOR,
    UNCLASSIFIED,
    Flag,
    Fragment,
    SourcePart,
    Split,
    TaggedBlock,
    TaggedLayout,
    region_id,
)

VISUAL_LABELS = ("image", "chart", "header_image", "footer_image", "seal")
_MIXED = "X"  # a line whose spans do not fall in exactly one candidate region


@dataclass(frozen=True, slots=True)
class _Unit:
    """A whole block or a split fragment, assigned to one region (or none)."""

    block: PdfBlock
    region: LayoutRegion | None
    lines: tuple[int, int] | None
    source_offsets: tuple[int, int] | None
    text: str
    bbox: Box
    flags: tuple[Flag, ...]


@dataclass(frozen=True, slots=True)
class _Candidate:
    region: LayoutRegion
    fraction: float


def tag_blocks(source: PdfSource, layout: PdfLayout) -> TaggedLayout:
    """Tag every source block with the layout regions it lies in."""
    if source.sha256 != layout.sha256:
        raise ValueError("the layout was detected on a different PDF")
    units: list[_Unit] = []
    splits: list[Split] = []
    for block in source.blocks:
        units.extend(_units(block, layout.pages[block.page].regions, splits))
    tagged = _merge(units)
    unmatched = _place_regions_without_text(tagged, layout)
    blocks = tuple(
        TaggedBlock(f"tb{i:04d}", i, t.type, t.text, t.page, t.bbox, t.region, t.reading_order, t.sources, t.flags)
        for i, t in enumerate(tagged)
    )
    return TaggedLayout(blocks, tuple(splits), tuple(unmatched))


def _units(block: PdfBlock, regions: tuple[LayoutRegion, ...], splits: list[Split]) -> list[_Unit]:
    bbox = rounded(block.bbox)

    def whole(region: LayoutRegion | None, flags: tuple[Flag, ...] = ()) -> list[_Unit]:
        return [_Unit(block, region, None, None, block.text, bbox, flags)]

    # rule 1: candidates from span evidence, else from area
    line_regions = [[span_regions(span, regions) for span in line.spans] for line in block.lines]
    from_spans = {r.index: r for line in line_regions for hits in line for r in hits}
    by_area = block_overlaps(bbox, regions)
    if from_spans:  # the area fraction is computed for candidates covering less than 10%
        overlaps = {o.region.index: o.fraction for o in by_area}
        candidates = [
            _Candidate(r, overlaps[i] if i in overlaps else overlap_fraction(bbox, rounded(r.bbox)))
            for i, r in sorted(from_spans.items())
        ]
    else:
        candidates = [_Candidate(o.region, o.fraction) for o in by_area]
    if not candidates:
        return whole(None)
    primary = min(candidates, key=lambda c: (-c.fraction, c.region.index))
    if len(candidates) == 1:  # rule 2
        flags = (Flag("partial_overlap", {"block_frac": primary.fraction}),) if primary.fraction < 0.5 else ()
        return whole(primary.region, flags)

    # rule 3: split at line boundaries, or keep whole
    candidate_ids = {c.region.index for c in candidates}
    per_line: list[int | str | None] = []
    for line in line_regions:
        sets = {tuple(sorted({r.index for r in hits} & candidate_ids)) for hits in line}
        only = next(iter(sets)) if len(sets) == 1 else ()
        per_line.append(None if not line else only[0] if len(only) == 1 else _MIXED)
    clean = _MIXED not in per_line and any(x is not None for x in per_line)
    runs = _runs(per_line) if clean else []
    names = [region_id(c.region) for c in candidates]
    fractions = {region_id(c.region): c.fraction for c in candidates}
    by_index = {c.region.index: c.region for c in candidates}
    if clean and len(runs) > 1:
        return _split(block, runs, by_index, names, fractions, splits)
    kind = "edge_overlap_resolved_by_spans" if clean else "unsplittable_multi_region"
    region = by_index[runs[0][0]] if clean else primary.region
    flag = Flag(
        kind,
        {
            "regions": names,
            "block_fracs": fractions,
            "assigned": region_id(region),
            "basis": "all lines' spans" if clean else "largest block_frac",
        },
    )
    return whole(region, (flag,))


def _runs(per_line: list[int | str | None]) -> list[tuple[int, int, int]]:
    """``(region index, first line, last line)`` runs; whitespace-only lines join a neighbour."""
    filled: list[int | str | None] = []
    last: int | str | None = None
    for x in per_line:
        last = x if x is not None else last
        filled.append(last)
    first = next(x for x in filled if x is not None)
    runs: list[list[Any]] = []
    for i, x in enumerate(x if x is not None else first for x in filled):
        if runs and runs[-1][0] == x:
            runs[-1][2] = i
        else:
            runs.append([x, i, i])
    return [(int(r), a, z) for r, a, z in runs]


def _split(
    block: PdfBlock,
    runs: list[tuple[int, int, int]],
    regions: dict[int, LayoutRegion],
    names: list[str],
    fractions: dict[str, float],
    splits: list[Split],
) -> list[_Unit]:
    lines_text = block.lines_text
    flag = Flag("split_by_line_evidence", {"regions": names, "block_fracs": fractions})
    units, fragments, position = [], [], 0
    for k, (index, first, last) in enumerate(runs):
        text = LINE_SEPARATOR.join(lines_text[first : last + 1])
        offsets = (position, position + len(text))
        boxes = [rounded(span.bbox) for line in block.lines[first : last + 1] for span in line.spans]
        region = regions[index]
        units.append(_Unit(block, region, (first, last), offsets, text, _union(boxes), (flag,)))
        position += len(text)
        separator = None
        if k < len(runs) - 1:
            separator = LINE_SEPARATOR
            position += len(separator)
        fragments.append(Fragment((first, last), region_id(region), offsets, separator))
    splits.append(Split(block.block, tuple(fragments)))
    return units


@dataclass(slots=True)
class _Tagged:
    type: str
    text: str
    page: int
    bbox: Box
    region: LayoutRegion | None
    reading_order: tuple[int, int] | None
    sources: tuple[SourcePart, ...]
    flags: tuple[Flag, ...]


def _merge(units: list[_Unit]) -> list[_Tagged]:
    """Rule 4: consecutive units in the same region become one tagged block."""
    groups: list[list[_Unit]] = []
    for unit in units:
        if groups and unit.region is not None and groups[-1][0].region == unit.region:
            groups[-1].append(unit)
        else:
            groups.append([unit])
    pieces = Counter(region_id(g[0].region) for g in groups if g[0].region is not None)
    tagged = []
    for group in groups:
        region = group[0].region
        parts, text = [], ""
        for k, unit in enumerate(group):
            if k:
                text += JOINER
            start = len(text)
            text += unit.text
            b = unit.block
            parts.append(
                SourcePart(
                    b.block, b.page, b.page_block, unit.lines, unit.source_offsets, b.block, unit.bbox,
                    (start, len(text)),
                )
            )  # fmt: skip
        flags = [flag for unit in group for flag in unit.flags]
        if region is not None and (n := pieces[region_id(region)]) > 1:
            flags.append(Flag("region_noncontiguous", {"region": region_id(region), "pieces": n}))
        if region is None:
            flags.append(Flag(UNCLASSIFIED))
        tagged.append(
            _Tagged(
                region.label if region else UNCLASSIFIED,
                text,
                group[0].block.page,
                _union([unit.bbox for unit in group]),
                region,
                (group[0].block.block, group[-1].block.block),
                tuple(parts),
                tuple(flags),
            )
        )
    return tagged


def _place_regions_without_text(tagged: list[_Tagged], layout: PdfLayout) -> list[LayoutRegion]:
    """Rule 5: visual regions without text become text-less blocks at the end of their page."""
    used = {(t.region.page, t.region.index) for t in tagged if t.region is not None}
    unmatched = []
    for page in layout.pages:
        for region in page.regions:
            if (region.page, region.index) in used:
                continue
            if region.label not in VISUAL_LABELS:
                unmatched.append(region)
                continue
            # after the last block on this page or an earlier one (at the start if there is none)
            before = [i for i, t in enumerate(tagged) if t.page <= region.page]
            tagged.insert(
                max(before) + 1 if before else 0,
                _Tagged(
                    region.label, "", region.page, rounded(region.bbox), region, None, (),
                    (Flag("no_extractable_text", {"placement": "end_of_page"}),),
                ),
            )  # fmt: skip
    return unmatched


def _union(boxes: list[Box]) -> Box:
    return rounded(
        (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        )
    )
