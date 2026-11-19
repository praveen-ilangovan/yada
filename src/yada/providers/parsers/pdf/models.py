"""The PDF source model: what PyMuPDF finds in a PDF, before any interpretation.

All values are plain, immutable data. Coordinates are PDF points in the page's
*unrotated* space with the origin at the top left, exactly as MuPDF extracts text;
``PdfPage.rotation`` says how a viewer turns the page.
"""

from dataclasses import dataclass

Box = tuple[float, float, float, float]
"""``(x0, y0, x1, y1)`` in PDF points."""


@dataclass(frozen=True, slots=True)
class PdfStyle:
    """A span's typography, keyed as the research typography catalogue keys it."""

    font: str
    size: float  # rounded to 0.01 pt
    bold: bool  # span flag 16, a bold font-name token, or MuPDF character flag 8
    italic: bool  # span flag 2, or an italic/oblique font-name token
    mono: bool  # span flag 8, or a monospace font-name token
    superscript: bool  # span flag 1
    colour: str  # sRGB hex, e.g. "#000000"
    render: str  # "filled", "stroked", "filled+stroked", or "invisible" (e.g. an OCR layer)


@dataclass(frozen=True, slots=True)
class PdfSpan:
    """A run of identical font attributes within a line."""

    text: str  # verbatim, including surrounding whitespace
    font: str
    size: float
    flags: int  # PyMuPDF span flags
    char_flags: int  # MuPDF character flags
    colour: str
    bbox: Box
    origin: tuple[float, float]
    chars: int  # non-whitespace characters
    style: PdfStyle


@dataclass(frozen=True, slots=True)
class PdfLine:
    """One of PyMuPDF's lines, unchanged. Only spans with non-whitespace text are kept."""

    text: str  # all of the line's spans, stripped
    bbox: Box
    direction: tuple[float, float]  # (1, 0): horizontal, left to right
    writing_mode: int  # 0 horizontal, 1 vertical
    spans: tuple[PdfSpan, ...]


@dataclass(frozen=True, slots=True)
class PdfBlock:
    """One PyMuPDF native text block, with its lines unmerged."""

    block: int  # document-wide id, equal to reading (extraction) order
    page: int  # 0-based page number
    page_label: str | None
    page_block: int  # PyMuPDF's native block number on the page (image blocks are numbered too)
    bbox: Box  # the union of the lines' boxes
    lines: tuple[PdfLine, ...]

    @property
    def lines_text(self) -> list[str]:
        return [line.text for line in self.lines]

    @property
    def text(self) -> str:
        """The lines' text joined by single spaces (no de-hyphenation or other repair)."""
        return " ".join(line.text for line in self.lines)


@dataclass(frozen=True, slots=True)
class PdfPage:
    number: int  # 0-based
    label: str | None
    width: float  # unrotated, in the coordinate space of the page's blocks
    height: float
    rotation: int  # degrees clockwise a viewer turns the page: 0, 90, 180 or 270
    text_blocks: int
    image_blocks: int  # counted, not extracted


@dataclass(frozen=True, slots=True)
class PdfOutlineEntry:
    level: int  # 1-based
    title: str  # verbatim
    page: int  # 0-based; -1 when the entry has no destination page
    page_label: str | None
    point: tuple[float, float] | None  # destination point, when the PDF gives one


@dataclass(frozen=True, slots=True)
class PdfCatalogueStyle:
    id: str  # "st01" is the style with the most characters
    style: PdfStyle
    family: str
    chars: int
    spans: int
    pages: int


@dataclass(frozen=True, slots=True)
class PdfSource:
    """Everything source extraction found in one PDF."""

    sha256: str  # of the PDF bytes
    pymupdf_version: str
    metadata: dict[str, str]  # the PDF's document information (title, producer, ...), non-empty values only
    pages: tuple[PdfPage, ...]
    blocks: tuple[PdfBlock, ...]  # in reading (extraction) order across the document
    outline: tuple[PdfOutlineEntry, ...] | None  # None when the PDF has no outline
    catalogue: tuple[PdfCatalogueStyle, ...]  # by characters, most first
    repaired: bool  # MuPDF had to repair the file's structure to open it
    warnings: tuple[str, ...]  # MuPDF's warnings while reading, in order
    mupdf_version: str | None = None  # of the MuPDF library that extracted, where PyMuPDF reports it
