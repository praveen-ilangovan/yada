"""Reconciliation of PDF source text with layout regions (frozen architecture, §4.3).

``reconcile(source, layout)`` tags every PyMuPDF block with the layout regions its text lies in
(MERGE / SPLIT / KEEP), then groups tagged blocks into composite image, table and chart blocks.
It reproduces the validated research workflow (``tag_blocks.py`` and ``composite_blocks.py``)
exactly. The result is in memory only: it is not yet mapped to YADA's blocks or sections.
"""

from yada.providers.parsers.pdf.layout.models import PdfLayout
from yada.providers.parsers.pdf.models import PdfSource
from yada.providers.parsers.pdf.reconciliation.composites import group_composites
from yada.providers.parsers.pdf.reconciliation.models import (
    JOINER,
    LINE_SEPARATOR,
    UNCLASSIFIED,
    CompositeBlock,
    CompositeMember,
    CompositeRegion,
    FinalBlock,
    Flag,
    Fragment,
    ReconciledLayout,
    SourcePart,
    Split,
    TaggedBlock,
    TaggedLayout,
    region_id,
)
from yada.providers.parsers.pdf.reconciliation.tagging import tag_blocks
from yada.providers.parsers.pdf.reconciliation.validation import reconciliation_failures


def reconcile(source: PdfSource, layout: PdfLayout) -> ReconciledLayout:
    """Tag the source blocks with the layout's regions, then group composites."""
    return group_composites(tag_blocks(source, layout))


__all__ = [
    "JOINER",
    "LINE_SEPARATOR",
    "UNCLASSIFIED",
    "CompositeBlock",
    "CompositeMember",
    "CompositeRegion",
    "FinalBlock",
    "Flag",
    "Fragment",
    "ReconciledLayout",
    "SourcePart",
    "Split",
    "TaggedBlock",
    "TaggedLayout",
    "reconcile",
    "reconciliation_failures",
    "region_id",
    "tag_blocks",
]
