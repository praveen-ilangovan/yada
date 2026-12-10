"""Layout detection over a PDF: render each page with PyMuPDF and ask a layout model for regions.

Rendering follows the research workflow: ``page.get_pixmap(matrix=Matrix(zoom, zoom),
alpha=False)``, RGB, at zoom 2 (144 dpi). The model's pixel boxes are mapped back to PDF
points (divided by the zoom) and then into the page's *unrotated* space, so regions share
the coordinate space of ``PdfSource`` blocks on every page, rotated or not.

The model is any ``LayoutModel``; ``paddle.PPDocLayoutV3`` is the production one. The PDF is
opened through ``document.open_pdf`` (limits, ``ParseError``, captured MuPDF warnings).
"""

import hashlib
from dataclasses import dataclass
from typing import BinaryIO, Protocol

import numpy as np
import numpy.typing as npt
import pymupdf

from yada.progress import Progress, ProgressEvent, Stage, no_progress
from yada.providers.parsers.pdf.document import PdfLimits, open_pdf, read_pdf
from yada.providers.parsers.pdf.layout.models import LayoutModelInfo, LayoutPage, LayoutRegion, PdfLayout
from yada.providers.parsers.pdf.models import Box

RESEARCH_ZOOM = 2.0
"""The render scale the layout model was validated at (frozen architecture, §4.2)."""

Image = npt.NDArray[np.uint8]
"""A page image: ``height x width x 3`` RGB."""


@dataclass(frozen=True, slots=True)
class DetectedRegion:
    """One region as a layout model reports it, in image pixels."""

    class_id: int
    label: str
    score: float
    box: Box
    order: int | None = None


class LayoutModel(Protocol):
    """A layout model: regions for one RGB page image, in the model's output order."""

    @property
    def info(self) -> LayoutModelInfo: ...

    def detect(self, image: Image) -> list[DetectedRegion]: ...


class PdfLayoutDetector:
    """Detects layout regions on every page of a PDF."""

    def __init__(self, model: LayoutModel, *, zoom: float = RESEARCH_ZOOM, limits: PdfLimits | None = None) -> None:
        self._model = model
        self._zoom = zoom
        self._limits = limits or PdfLimits()

    def detect(self, stream: BinaryIO, progress: Progress = no_progress, sha256: str | None = None) -> PdfLayout:
        """Every page's regions; reports ``ANALYSE_LAYOUT`` to ``progress`` page by page. ``sha256``: the PDF bytes'
        SHA-256 (hex), when the caller has computed it from exactly the bytes ``stream`` gives (``PdfParser`` hashes
        once for the extraction and the layout); otherwise computed here."""
        data = read_pdf(stream, self._limits)
        pages = []
        with open_pdf(data, self._limits) as (document, _warnings):
            total = document.page_count
            progress(ProgressEvent(Stage.ANALYSE_LAYOUT, 0, total))
            for number in range(total):
                pages.append(self._page(document[number]))
                progress(ProgressEvent(Stage.ANALYSE_LAYOUT, number + 1, total))
        progress(ProgressEvent(Stage.ANALYSE_LAYOUT, total, total, finished=True))
        return PdfLayout(
            sha256=sha256 or hashlib.sha256(data).hexdigest(),
            model=self._model.info,
            zoom=self._zoom,
            renderer=f"PyMuPDF {pymupdf.VersionBind}",
            pages=tuple(pages),
        )

    def _page(self, page: pymupdf.Page) -> LayoutPage:
        image = render(page, self._zoom)
        to_pdf = pymupdf.Matrix(1 / self._zoom, 1 / self._zoom) * page.derotation_matrix
        regions = tuple(
            LayoutRegion(
                page=page.number,
                index=index,
                label=region.label,
                class_id=region.class_id,
                score=region.score,
                order=region.order,
                bbox=_transform(region.box, to_pdf),
                image_bbox=region.box,
            )
            for index, region in enumerate(self._model.detect(image))
        )
        unrotated = page.cropbox
        height, width = image.shape[:2]
        return LayoutPage(page.number, unrotated.width, unrotated.height, page.rotation, width, height, regions)


def render(page: pymupdf.Page, zoom: float) -> Image:
    """The page as the viewer shows it (rotation applied), RGB, at ``zoom`` x 72 dpi."""
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False, colorspace=pymupdf.csRGB)
    image: Image = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(pixmap.height, pixmap.width, 3)
    return image


def _transform(box: Box, matrix: pymupdf.Matrix) -> Box:
    rect = (pymupdf.Rect(box) * matrix).normalize()
    return (float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1))
