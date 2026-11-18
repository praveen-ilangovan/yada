"""Where source text lies among layout regions (research ``corpus_typography.py``).

- **Spans:** a span belongs to every region whose box contains the centre of the span's box
  (edges included).
- **Blocks:** the share of a block's area inside each region, rounded to 0.001; only regions
  covering at least 10% are kept.

Block boxes are taken rounded to 0.01 pt, as the research recorded them.
"""

from dataclasses import dataclass

from yada.providers.parsers.pdf.layout.models import LayoutRegion
from yada.providers.parsers.pdf.models import Box, PdfSpan

MIN_BLOCK_FRACTION = 0.10


@dataclass(frozen=True, slots=True)
class RegionOverlap:
    region: LayoutRegion
    fraction: float  # of the block's area, rounded to 0.001


def rounded(box: Box) -> Box:
    x0, y0, x1, y1 = (round(value, 2) for value in box)
    return (x0, y0, x1, y1)


def area(box: Box) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def span_regions(span: PdfSpan, regions: tuple[LayoutRegion, ...]) -> tuple[LayoutRegion, ...]:
    """The regions containing the span's centre, in the model's order."""
    x, y = (span.bbox[0] + span.bbox[2]) / 2, (span.bbox[1] + span.bbox[3]) / 2
    return tuple(r for r in regions if r.bbox[0] <= x <= r.bbox[2] and r.bbox[1] <= y <= r.bbox[3])


def block_overlaps(bbox: Box, regions: tuple[LayoutRegion, ...]) -> tuple[RegionOverlap, ...]:
    """The regions covering at least 10% of the block's area, in the model's order."""
    total = area(bbox)
    if not total:
        return ()
    overlaps = (RegionOverlap(r, round(_intersection(bbox, r.bbox) / total, 3)) for r in regions)
    return tuple(o for o in overlaps if o.fraction >= MIN_BLOCK_FRACTION)


def overlap_fraction(bbox: Box, region_bbox: Box) -> float:
    """The share of ``bbox`` covered by ``region_bbox``, rounded to 0.001 (0 for an empty box)."""
    total = area(bbox)
    return round(_intersection(bbox, region_bbox) / total, 3) if total else 0.0


def _intersection(a: Box, b: Box) -> float:
    return area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))
