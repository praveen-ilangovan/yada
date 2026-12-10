"""PDF source extraction with PyMuPDF: what physically exists in the PDF, without interpretation.

The source stage of YADA's PDF extraction, reproducing the ``yada_research`` native extraction
(``native-mupdf/native_blocks.py`` with ``pdf-blocks/detect.py``, ``font-styles/catalogue.py``
and ``extraction/bookmarks.py``), whose output it matches exactly on the evaluation corpus:

- **Blocks:** one per PyMuPDF native text block, in extraction (content-stream) order from
  ``page.get_text("dict", sort=False)`` with PyMuPDF's default flags. Lines are kept as PyMuPDF
  returns them; whitespace-only lines are dropped, and a block left with no lines is not emitted.
  The default flags also load image data: removing that would renumber the native blocks.
- **Typography catalogue, outline** (``get_toc(simple=False)``), page records, document
  information, and identity (SHA-256 of the bytes, PyMuPDF version).

No reordering, merging, de-hyphenation, OCR or text repair.

The PDF is untrusted input, opened through ``document.open_pdf``: size and page limits,
``ParseError`` for every PyMuPDF failure, and MuPDF's warnings captured as data. PyMuPDF
runs in-process, so extraction has no time limit.
"""

import hashlib
import re
from typing import Any, BinaryIO

import pymupdf

from yada.providers.parsers.pdf.catalogue import build_catalogue
from yada.providers.parsers.pdf.document import PdfLimits, open_pdf, read_pdf
from yada.providers.parsers.pdf.models import (
    Box,
    PdfBlock,
    PdfLine,
    PdfOutlineEntry,
    PdfPage,
    PdfSource,
    PdfSpan,
    PdfStyle,
)

_NAME_BOLD = re.compile(r"bold|black|heavy|semibold|demibold", re.IGNORECASE)
_NAME_ITALIC = re.compile(r"ital|oblique", re.IGNORECASE)
_NAME_MONO = re.compile(r"mono|courier|consol", re.IGNORECASE)


PYMUPDF_VERSION: str = pymupdf.VersionBind
"""The PyMuPDF version extracting text: block numbers and text offsets are only valid within one."""


def _mupdf_version() -> str | None:
    """The loaded MuPDF C library's own version, else the one PyMuPDF was built with, if either is known."""
    version = getattr(getattr(pymupdf, "mupdf", None), "FZ_VERSION", None) or getattr(pymupdf, "VersionFitz", None)
    return str(version) if version else None


MUPDF_VERSION: str | None = _mupdf_version()
"""The MuPDF version extracting text (MuPDF does the extraction PyMuPDF wraps)."""


class PdfSourceExtractor:
    """Extracts a PDF's source blocks, pages, outline and typography catalogue, in memory."""

    def __init__(self, limits: PdfLimits | None = None) -> None:
        self._limits = limits or PdfLimits()

    def extract(self, stream: BinaryIO, sha256: str | None = None) -> PdfSource:
        """The PDF's source. ``sha256``: its bytes' SHA-256 (hex), when the caller has computed it from exactly the
        bytes ``stream`` gives (``PdfParser`` hashes once for the extraction and the layout); otherwise computed
        here."""
        data = read_pdf(stream, self._limits)
        with open_pdf(data, self._limits) as (document, warnings):
            pages, blocks = _pages_and_blocks(document)
            outline = _outline(document)
            metadata = {key: str(value) for key, value in (document.metadata or {}).items() if value}
            repaired = bool(document.is_repaired)
        return PdfSource(
            sha256=sha256 or hashlib.sha256(data).hexdigest(),
            pymupdf_version=PYMUPDF_VERSION,
            metadata=metadata,
            pages=pages,
            blocks=blocks,
            outline=outline,
            catalogue=build_catalogue(blocks),
            repaired=repaired,
            warnings=tuple(warnings),
            mupdf_version=MUPDF_VERSION,
        )


def _pages_and_blocks(document: pymupdf.Document) -> tuple[tuple[PdfPage, ...], tuple[PdfBlock, ...]]:
    pages: list[PdfPage] = []
    blocks: list[PdfBlock] = []
    for number in range(document.page_count):
        page = document[number]
        first = len(blocks)
        page_text, images = page_blocks(page, number, first)
        blocks.extend(page_text)
        label = page.get_label() or None
        unrotated = page.cropbox  # the space get_text's coordinates are in, whatever the rotation
        pages.append(
            PdfPage(number, label, unrotated.width, unrotated.height, page.rotation, len(blocks) - first, images)
        )
    return tuple(pages), tuple(blocks)


def page_blocks(page: pymupdf.Page, number: int, first: int) -> tuple[list[PdfBlock], int]:
    """Page ``number``'s text blocks, numbered document-wide from ``first``, and its image block count.

    The one definition of a block and its text, shared by extraction and content retrieval.
    """
    label = page.get_label() or None
    content = page.get_text("dict", sort=False)
    images = sum(1 for native in content["blocks"] if native.get("type") == 1)
    blocks: list[PdfBlock] = []
    for native in content["blocks"]:
        if native.get("type") != 0:
            continue
        lines = tuple(line for raw in native["lines"] if (line := _line(raw)) is not None)
        if lines:
            blocks.append(PdfBlock(first + len(blocks), number, label, int(native["number"]), _union(lines), lines))
    return blocks, images


def _line(raw: dict[str, Any]) -> PdfLine | None:
    spans = tuple(_span(span) for span in raw["spans"] if span["text"].strip())
    if not spans:
        return None
    text = "".join(span["text"] for span in raw["spans"]).strip()
    direction = (float(raw["dir"][0]), float(raw["dir"][1]))
    return PdfLine(text, _box(raw["bbox"]), direction, int(raw.get("wmode", 0)), spans)


def _span(raw: dict[str, Any]) -> PdfSpan:
    flags, char_flags, font = int(raw["flags"]), int(raw.get("char_flags", 0)), str(raw["font"])
    colour = f"#{int(raw['color']):06x}"
    style = PdfStyle(
        font=font,
        size=round(float(raw["size"]), 2),
        bold=bool(flags & 16) or bool(_NAME_BOLD.search(font)) or bool(char_flags & 8),
        italic=bool(flags & 2) or bool(_NAME_ITALIC.search(font)),
        mono=bool(flags & 8) or bool(_NAME_MONO.search(font)),
        superscript=bool(flags & 1),
        colour=colour,
        render=_render(char_flags),
    )
    text = str(raw["text"])
    origin = (float(raw["origin"][0]), float(raw["origin"][1]))
    chars = sum(not character.isspace() for character in text)
    return PdfSpan(text, font, float(raw["size"]), flags, char_flags, colour, _box(raw["bbox"]), origin, chars, style)


def _render(char_flags: int) -> str:
    filled, stroked = bool(char_flags & 16), bool(char_flags & 32)
    if filled and stroked:
        return "filled+stroked"
    return "filled" if filled else "stroked" if stroked else "invisible"


def _box(values: Any) -> Box:
    x0, y0, x1, y1 = (float(value) for value in values)
    return (x0, y0, x1, y1)


def _union(lines: tuple[PdfLine, ...]) -> Box:
    return (
        min(line.bbox[0] for line in lines),
        min(line.bbox[1] for line in lines),
        max(line.bbox[2] for line in lines),
        max(line.bbox[3] for line in lines),
    )


def _outline(document: pymupdf.Document) -> tuple[PdfOutlineEntry, ...] | None:
    toc = document.get_toc(simple=False)
    if not toc:
        return None
    entries = []
    for level, title, page_number, destination in toc:
        page = int(page_number) - 1
        label = (document[page].get_label() or None) if 0 <= page < document.page_count else None
        to = destination.get("to") if isinstance(destination, dict) else None
        point = (float(to.x), float(to.y)) if isinstance(to, pymupdf.Point) else None
        entries.append(PdfOutlineEntry(int(level), str(title), page, label, point))
    return tuple(entries)
