"""E+ section discovery and hierarchy for PDF (frozen architecture, §4.4-§4.5; ADR 0004).

``discover_sections(source, reconciled)`` finds headings in the reconciled layout (title
blocks, split by Rule 1 and sized by Rule 2, plus outline-guided recovery) and nests them by
font size. It reproduces the validated research (``layout_direct.py`` in ``Eplus`` mode,
``match.py`` and ``hierarchy.py``) exactly. The result is in memory only: it is not yet mapped
to YADA's blocks, and content blocks are not yet assigned to sections.
"""

from yada.providers.parsers.pdf.models import PdfSource
from yada.providers.parsers.pdf.reconciliation import ReconciledLayout
from yada.providers.parsers.pdf.sections.discovery import normalise, recover_from_outline, title_headings
from yada.providers.parsers.pdf.sections.hierarchy import build_hierarchy, hierarchy_failures
from yada.providers.parsers.pdf.sections.models import (
    BOOKMARK,
    OUTLINE_RECOVERY,
    TITLE_BLOCK,
    Heading,
    HeadingUnit,
    MixedSize,
    OutlineMatch,
    OutlineRecovery,
    PdfSections,
    Section,
    TextOccurrence,
    TitleSplit,
)


def discover_sections(source: PdfSource, reconciled: ReconciledLayout) -> PdfSections:
    """Headings from title blocks and the PDF outline, nested by font size."""
    titles = title_headings(source, reconciled)
    headings = list(titles.headings)
    recovery = recover_from_outline(source, reconciled, headings)
    return PdfSections(
        sections=tuple(build_hierarchy(headings, source.outline)),
        recovery=tuple(recovery),
        title_blocks=titles.title_blocks,
        title_blocks_without_text=titles.without_text,
        splits=tuple(titles.splits),
        kept_together=tuple(titles.kept_together),
        mixed_sizes=tuple(titles.mixed_sizes),
    )


__all__ = [
    "BOOKMARK",
    "OUTLINE_RECOVERY",
    "TITLE_BLOCK",
    "Heading",
    "HeadingUnit",
    "MixedSize",
    "OutlineMatch",
    "OutlineRecovery",
    "PdfSections",
    "Section",
    "TextOccurrence",
    "TitleSplit",
    "discover_sections",
    "hierarchy_failures",
    "normalise",
]
