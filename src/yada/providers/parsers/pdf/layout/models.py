"""The PDF layout model: regions a layout model detected on rendered pages.

Layout output is evidence about what each visual region appears to be. It is kept separate
from source extraction (``PdfSource``): it never sees or changes the text layer. Labels are
the model's own, verbatim.
"""

from dataclasses import dataclass

from yada.providers.parsers.pdf.models import Box


@dataclass(frozen=True, slots=True)
class LayoutModelInfo:
    """Which model produced the regions, and how: enough to reproduce or compare a run."""

    name: str
    revision: str  # e.g. the Hugging Face commit of the weights
    settings: dict[str, object]  # inference settings passed to the model
    runtime: dict[str, str]  # versions of the libraries that ran it


@dataclass(frozen=True, slots=True)
class LayoutRegion:
    page: int  # 0-based page number
    index: int  # position in the model's output for the page
    label: str  # the model's label, verbatim (e.g. "doc_title", "text", "table")
    class_id: int
    score: float  # the model's confidence, 0-1
    order: int | None  # the model's reading-order position, when it gives one
    bbox: Box  # PDF points in the page's unrotated space: the same space as ``PdfSource`` blocks
    image_bbox: Box  # as the model returned it: pixels of the rendered page image


@dataclass(frozen=True, slots=True)
class LayoutPage:
    number: int  # 0-based
    width: float  # unrotated, in PDF points
    height: float
    rotation: int
    image_width: int  # pixels of the image the model saw
    image_height: int
    regions: tuple[LayoutRegion, ...]


@dataclass(frozen=True, slots=True)
class PdfLayout:
    sha256: str  # of the PDF bytes
    model: LayoutModelInfo
    zoom: float  # pages are rendered at this scale: 2.0 is 144 dpi
    renderer: str  # e.g. "PyMuPDF 2.1"
    pages: tuple[LayoutPage, ...]
