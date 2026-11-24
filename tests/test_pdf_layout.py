"""PDF layout detection with a stand-in model: rendering, coordinates and the model interface."""

import hashlib
import io
import warnings
from pathlib import Path

import numpy as np
import pymupdf
import pytest

from yada.providers.parsers.pdf import PdfSourceExtractor
from yada.providers.parsers.pdf.layout import (
    DetectedRegion,
    LayoutModelInfo,
    LayoutUnavailableError,
    PdfLayoutDetector,
    PPDocLayoutV3,
)
from yada.providers.parsers.pdf.layout.detector import Image
from yada.providers.parsers.pdf.layout.paddle import without_ccache_warning

INFO = LayoutModelInfo(name="stand-in", revision="r1", settings={"threshold": 0.3}, runtime={"stand-in": "1"})


class FixedModel:
    """Returns the same regions for every page, and records the images it was given."""

    def __init__(self, regions: list[DetectedRegion]) -> None:
        self.regions = regions
        self.images: list[Image] = []

    @property
    def info(self) -> LayoutModelInfo:
        return INFO

    def detect(self, image: Image) -> list[DetectedRegion]:
        self.images.append(image)
        return self.regions


class InkModel:
    """Finds the box around everything that is not white: a region wherever something is drawn."""

    @property
    def info(self) -> LayoutModelInfo:
        return INFO

    def detect(self, image: Image) -> list[DetectedRegion]:
        rows, columns = np.nonzero(image.min(axis=2) < 128)
        box = (float(columns.min()), float(rows.min()), float(columns.max() + 1), float(rows.max() + 1))
        return [DetectedRegion(class_id=22, label="text", score=1.0, box=box)]


def pdf(pages: int = 2) -> bytes:
    document = pymupdf.open()
    for _ in range(pages):
        document.new_page(width=600, height=800).insert_text((72, 100), "Region")
    data: bytes = document.tobytes()
    return data


def test_regions_keep_model_output_and_map_to_pdf_points() -> None:
    data = pdf()
    model = FixedModel(
        [
            DetectedRegion(class_id=6, label="doc_title", score=0.91, box=(100.0, 50.0, 500.0, 90.0), order=1),
            DetectedRegion(class_id=13, label="header_image", score=0.42, box=(0.0, 0.0, 30.0, 30.0)),
        ]
    )

    layout = PdfLayoutDetector(model).detect(io.BytesIO(data))

    assert [(p.number, p.width, p.height, p.image_width, p.image_height) for p in layout.pages] == [
        (0, 600, 800, 1200, 1600),  # rendered at 2x
        (1, 600, 800, 1200, 1600),
    ]
    title, image = layout.pages[1].regions
    assert (title.page, title.index, title.label, title.class_id, title.score, title.order) == (
        1, 0, "doc_title", 6, 0.91, 1
    )  # fmt: skip
    assert title.image_bbox == (100.0, 50.0, 500.0, 90.0)
    assert title.bbox == (50.0, 25.0, 250.0, 45.0)  # pixels / 2 = PDF points
    assert (image.index, image.order) == (1, None)
    assert (layout.model, layout.zoom, layout.sha256) == (INFO, 2.0, hashlib.sha256(data).hexdigest())


def test_model_sees_each_page_as_an_rgb_image() -> None:
    document = pymupdf.open()
    document.new_page(width=600, height=800).draw_rect(pymupdf.Rect(0, 0, 100, 100), fill=(1, 0, 0))
    model = FixedModel([])

    PdfLayoutDetector(model).detect(io.BytesIO(document.tobytes()))

    (image,) = model.images
    assert image.shape == (1600, 1200, 3) and image.dtype == np.uint8
    assert tuple(image[10, 10]) == (255, 0, 0)  # red stays red: channels are RGB


def test_regions_on_a_rotated_page_share_the_source_blocks_space() -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((72, 100), "Region", fontsize=20)
    page.set_rotation(90)
    data = document.tobytes()

    layout = PdfLayoutDetector(InkModel()).detect(io.BytesIO(data))
    source = PdfSourceExtractor().extract(io.BytesIO(data))

    (region,) = layout.pages[0].regions
    assert (layout.pages[0].image_width, layout.pages[0].image_height) == (1600, 1200)  # the page as viewed
    x0, y0, x1, y1 = region.bbox  # the ink, mapped back to the unrotated page
    bx0, by0, bx1, by1 = source.blocks[0].bbox  # PyMuPDF's text block, which includes line spacing
    assert bx0 - 1 <= x0 < x1 <= bx1 + 1 and by0 - 1 <= y0 < y1 <= by1 + 1


def test_missing_model_weights_are_reported_clearly(tmp_path: Path) -> None:
    with pytest.raises(LayoutUnavailableError, match=r"missing inference\.json, inference\.pdiparams"):
        PPDocLayoutV3(tmp_path)


PADDLE_EXTENSIONS = "paddle.utils.cpp_extension.extension_utils"
CCACHE = "No ccache found. Please be aware that recompiling all source files may be required."


def warn(message: str, category: type[Warning] = UserWarning, module: str = PADDLE_EXTENSIONS) -> None:
    """A warning as if issued by ``module`` (as Paddle issues it while the model loads)."""
    warnings.warn_explicit(message, category, filename=f"{module.replace('.', '/')}.py", lineno=712, module=module)


def test_only_paddles_ccache_warning_is_silenced_while_the_model_loads() -> None:
    with warnings.catch_warnings(record=True) as shown:
        warnings.simplefilter("always")
        with without_ccache_warning():
            warn(CCACHE)  # silenced
            warn(CCACHE, module="somewhere.else")  # the same words from elsewhere: shown
            warn("Another Paddle warning")  # another warning from the same module: shown
            warn(CCACHE, category=DeprecationWarning)  # another category: shown
        warn(CCACHE)  # after loading: shown again

    assert [(w.category, str(w.message)[:15]) for w in shown] == [
        (UserWarning, "No ccache found"),
        (UserWarning, "Another Paddle "),
        (DeprecationWarning, "No ccache found"),
        (UserWarning, "No ccache found"),
    ]
