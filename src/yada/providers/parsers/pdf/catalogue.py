"""The typography catalogue: a document's distinct span styles and how much text each carries.

Ported from the ``yada_research`` font-style catalogue (its counts only; no samples or facets).
"""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable

from yada.providers.parsers.pdf.models import PdfBlock, PdfCatalogueStyle, PdfStyle

_SUBSET_PREFIX = re.compile(r"^[A-Z]{6}\+")


def family_of(font: str) -> str:
    """The font's family: no subset prefix, cut at the first "-" or ",", without a trailing "MT".

    ``TimesNewRomanPSMT`` and ``TimesNewRomanPS-BoldMT`` are both ``TimesNewRomanPS``.
    """
    name = _SUBSET_PREFIX.sub("", font)
    name = re.split(r"[-,]", name, maxsplit=1)[0]
    return re.sub(r"MT$", "", name) or font


def build_catalogue(blocks: Iterable[PdfBlock]) -> tuple[PdfCatalogueStyle, ...]:
    """Styles ranked by non-whitespace characters (ties by style key), with span and page counts."""
    chars: Counter[PdfStyle] = Counter()
    spans: Counter[PdfStyle] = Counter()
    pages: dict[PdfStyle, set[int]] = defaultdict(set)
    for block in blocks:
        for line in block.lines:
            for span in line.spans:
                chars[span.style] += span.chars
                spans[span.style] += 1
                pages[span.style].add(block.page)
    ranked = sorted(chars, key=lambda style: (-chars[style], _key(style)))
    return tuple(
        PdfCatalogueStyle(f"st{rank:02d}", style, family_of(style.font), chars[style], spans[style], len(pages[style]))
        for rank, style in enumerate(ranked, 1)
    )


def _key(style: PdfStyle) -> tuple[str, float, bool, bool, bool, bool, str, str]:
    return (style.font, style.size, style.bold, style.italic, style.mono, style.superscript, style.colour, style.render)
