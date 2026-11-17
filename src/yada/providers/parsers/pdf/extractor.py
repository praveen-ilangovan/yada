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

The PDF is untrusted input. Its size and page count are limited before any page is read;
every PyMuPDF failure becomes a ``ParseError``; MuPDF's warnings are captured as data rather
than printed. PyMuPDF runs in-process, so extraction has no time limit, and its warning
settings are process-wide: run one extraction at a time per process.
"""

import hashlib
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, BinaryIO

import pymupdf

from yada.parsers import ParseError
from yada.providers.parsers.pdf.catalogue import build_catalogue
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

_MiB = 1024 * 1024
_NAME_BOLD = re.compile(r"bold|black|heavy|semibold|demibold", re.IGNORECASE)
_NAME_ITALIC = re.compile(r"ital|oblique", re.IGNORECASE)
_NAME_MONO = re.compile(r"mono|courier|consol", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class PdfLimits:
    """Limits on untrusted PDFs, checked before any page is read.

    Defaults are generous for real documents (the largest corpus PDF is 6 MB and 492 pages).
    """

    max_bytes: int = 512 * _MiB
    max_pages: int = 20_000
    chunk_bytes: int = _MiB


class PdfSourceExtractor:
    """Extracts a PDF's source blocks, pages, outline and typography catalogue, in memory."""

    def __init__(self, limits: PdfLimits | None = None) -> None:
        self._limits = limits or PdfLimits()

    def extract(self, stream: BinaryIO) -> PdfSource:
        data = self._read(stream)
        with _captured_warnings() as warnings:
            try:
                document = pymupdf.open(stream=data, filetype="pdf")
            except (RuntimeError, ValueError) as error:  # PyMuPDF's FileDataError is a RuntimeError
                raise ParseError(f"not a readable PDF: {error}") from error
            with document:
                if document.needs_pass:
                    raise ParseError("the PDF is encrypted and needs a password")
                if document.page_count > self._limits.max_pages:
                    raise ParseError(
                        f"the PDF has {document.page_count:,} pages; the limit is {self._limits.max_pages:,}"
                    )
                try:
                    pages, blocks = _pages_and_blocks(document)
                    outline = _outline(document)
                except (RuntimeError, ValueError) as error:
                    raise ParseError(f"the PDF could not be read: {error}") from error
                metadata = {key: str(value) for key, value in (document.metadata or {}).items() if value}
                repaired = bool(document.is_repaired)
        return PdfSource(
            sha256=hashlib.sha256(data).hexdigest(),
            pymupdf_version=pymupdf.VersionBind,
            metadata=metadata,
            pages=pages,
            blocks=blocks,
            outline=outline,
            catalogue=build_catalogue(blocks),
            repaired=repaired,
            warnings=tuple(warnings),
        )

    def _read(self, stream: BinaryIO) -> bytes:
        """The whole PDF (PyMuPDF needs it in memory), read in chunks against ``max_bytes``."""
        chunks: list[bytes] = []
        size = 0
        while chunk := stream.read(self._limits.chunk_bytes):
            size += len(chunk)
            if size > self._limits.max_bytes:
                raise ParseError(f"the PDF exceeds {self._limits.max_bytes:,} bytes")
            chunks.append(chunk)
        return b"".join(chunks)


@contextmanager
def _captured_warnings() -> Iterator[list[str]]:
    """Collect MuPDF's warnings and errors instead of printing them, restoring the previous settings."""
    tools = pymupdf.TOOLS
    show_errors, show_warnings = tools.mupdf_display_errors(), tools.mupdf_display_warnings()
    tools.mupdf_display_errors(False)
    tools.mupdf_display_warnings(False)
    tools.reset_mupdf_warnings()
    collected: list[str] = []
    try:
        yield collected
    finally:
        collected.extend(line for line in tools.mupdf_warnings().splitlines() if line)
        tools.reset_mupdf_warnings()
        tools.mupdf_display_errors(show_errors)
        tools.mupdf_display_warnings(show_warnings)


def _pages_and_blocks(document: pymupdf.Document) -> tuple[tuple[PdfPage, ...], tuple[PdfBlock, ...]]:
    pages: list[PdfPage] = []
    blocks: list[PdfBlock] = []
    for number in range(document.page_count):
        page = document[number]
        label = page.get_label() or None
        content = page.get_text("dict", sort=False)
        images = sum(1 for native in content["blocks"] if native.get("type") == 1)
        first = len(blocks)
        for native in content["blocks"]:
            if native.get("type") != 0:
                continue
            lines = tuple(line for raw in native["lines"] if (line := _line(raw)) is not None)
            if lines:
                blocks.append(PdfBlock(len(blocks), number, label, int(native["number"]), _union(lines), lines))
        unrotated = page.cropbox  # the space get_text's coordinates are in, whatever the rotation
        pages.append(
            PdfPage(number, label, unrotated.width, unrotated.height, page.rotation, len(blocks) - first, images)
        )
    return tuple(pages), tuple(blocks)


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
