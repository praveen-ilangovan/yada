"""Where PDF blocks are on their pages (``regions`` in ``source_location``): the boxes the canonical tree already has,
kept, never computed anew. Points in the page's unrotated space, the origin at the top left of its CropBox, y down
(ADR 0014). Each fixture is drawn with PyMuPDF and parsed by the whole pipeline, its layout regions given."""

import io
import json
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from test_pdf_canonical import FixedModel

from yada.models import BlockType
from yada.parsers import ParsedBlock
from yada.providers.parsers.pdf import PdfParser
from yada.providers.parsers.pdf.layout import DetectedRegion

ZOOM = 2  # the layout model's render scale: its boxes are in pixels at twice the page's points


def parse(document: pymupdf.Document, regions: list[DetectedRegion]) -> list[ParsedBlock]:
    parsed = PdfParser(FixedModel(regions)).parse(io.BytesIO(document.tobytes()))
    return [found for block in parsed.blocks for found in _flat(block)]


def _flat(block: ParsedBlock) -> list[ParsedBlock]:
    return [block, *(found for child in block.children for found in _flat(child))]


def detected(label: str, page: pymupdf.Page, rect: pymupdf.Rect) -> DetectedRegion:
    """A layout region covering ``rect`` (unrotated points) as the model sees the rendered page: rotated, in pixels."""
    shown = rect * page.rotation_matrix * ZOOM
    return DetectedRegion(0, label, 0.9, (shown.x0, shown.y0, shown.x1, shown.y1))


def extracted(document: pymupdf.Document, page: int = 0) -> list[list[float]]:
    """PyMuPDF's text blocks' boxes on ``page``, as it extracts them (unrotated, from the CropBox's top left)."""
    reopened = pymupdf.open("pdf", document.tobytes())
    blocks: list[dict[str, Any]] = reopened[page].get_text("dict")["blocks"]
    return [[round(value, 2) for value in block["bbox"]] for block in blocks if block["type"] == 0]


def regions_of(blocks: list[ParsedBlock], block_type: BlockType) -> list[list[list[float]]]:
    return [block.source_location["regions"] for block in blocks if block.type is block_type]


def test_a_text_block_keeps_its_parts_boxes_and_a_section_its_headings_alone() -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((72, 72), "Overview", fontsize=16)
    page.insert_text((72, 110), "Body text.", fontsize=10)
    title, body = extracted(document)

    blocks = parse(
        document,
        [
            detected("paragraph_title", page, pymupdf.Rect(60, 50, 400, 80)),
            detected("text", page, pymupdf.Rect(60, 95, 400, 118)),
        ],
    )

    assert regions_of(blocks, BlockType.SECTION) == [[[0, *title]]]  # its heading, not the body under it
    assert regions_of(blocks, BlockType.BODY) == [[[0, *body]]]
    assert all(len(b.source_location["regions"]) == len(b.source_location["fragments"]) for b in blocks)


def test_two_columns_keep_a_box_each_never_one_across_both() -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_textbox(pymupdf.Rect(60, 90, 280, 130), "Left column text,\non two lines.", fontsize=10)
    page.insert_textbox(pymupdf.Rect(330, 90, 550, 130), "Right column text,\non two lines.", fontsize=10)
    left, right = extracted(document)

    blocks = parse(
        document,
        [
            detected("text", page, pymupdf.Rect(50, 85, 290, 135)),
            detected("text", page, pymupdf.Rect(320, 85, 560, 135)),
        ],
    )

    assert sorted(regions_of(blocks, BlockType.BODY)) == [[[0, *left]], [[0, *right]]]
    assert all(region[3] < 300 for region in regions_of(blocks, BlockType.BODY)[0])  # within its column


@pytest.mark.parametrize("rotation", [90, 270])
def test_a_rotated_pages_blocks_keep_their_unrotated_boxes(rotation: int) -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((72, 110), "Body text on a turned page.", fontsize=10)
    page.set_rotation(rotation)
    (body,) = extracted(document)

    blocks = parse(document, [detected("text", page, pymupdf.Rect(60, 95, 400, 118))])

    assert regions_of(blocks, BlockType.BODY) == [[[0, *body]]]
    assert body[0] == pytest.approx(72, abs=1)  # unrotated: where it was written, not where it is shown


def test_an_offset_cropbox_puts_the_origin_at_its_top_left() -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((150, 200), "Body text in a cropped page.", fontsize=10)
    written = extracted(document)[0]
    page.set_cropbox(pymupdf.Rect(50, 100, 550, 700))
    (body,) = extracted(document)

    blocks = parse(document, [detected("text", page, pymupdf.Rect(80, 80, 450, 120))])

    assert regions_of(blocks, BlockType.BODY) == [[[0, *body]]]
    assert (body[0], body[1]) == pytest.approx((written[0] - 50, written[1] - 100), abs=0.01)


def _picture(page: pymupdf.Page, rect: pymupdf.Rect) -> None:
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
    pixmap.clear_with(128)
    page.insert_image(rect, pixmap=pixmap)


def test_an_image_without_text_keeps_its_layout_region() -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    _picture(page, pymupdf.Rect(100, 100, 300, 250))

    blocks = parse(document, [detected("image", page, pymupdf.Rect(100, 100, 300, 250))])

    assert regions_of(blocks, BlockType.IMAGE) == [[[0, 100.0, 100.0, 300.0, 250.0]]]
    assert [b.source_location["fragments"] for b in blocks if b.type is BlockType.IMAGE] == [[]]


def test_an_image_with_its_caption_and_a_table_keep_their_own_boxes() -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    _picture(page, pymupdf.Rect(100, 100, 300, 250))
    page.insert_text((100, 270), "Figure 1: A grey square.", fontsize=9)
    page.insert_text((100, 400), "Name    Value", fontsize=10)
    page.insert_text((100, 415), "Alpha   1", fontsize=10)

    blocks = parse(
        document,
        [
            detected("image", page, pymupdf.Rect(100, 100, 300, 250)),
            detected("figure_title", page, pymupdf.Rect(95, 258, 320, 275)),
            detected("table", page, pymupdf.Rect(95, 388, 320, 420)),
        ],
    )

    (image,) = regions_of(blocks, BlockType.IMAGE)
    (table,) = regions_of(blocks, BlockType.TABLE)
    assert len(image) == 1 and len(table) == 1  # one box each, not one per text part
    x0, y0, _x1, y1 = image[0][1:]
    assert (x0, y0) == pytest.approx((95, 100), abs=1) and y1 >= 270  # the picture and its caption
    assert table[0][1:] == pytest.approx([95, 388, 320, 420], abs=1)


def heading_and_body_pdf() -> tuple[bytes, list[DetectedRegion]]:
    """A one-page PDF with a heading and a paragraph, and the layout regions that find them (for other tests)."""
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((72, 72), "Overview", fontsize=16)
    page.insert_text((72, 110), "Body text.", fontsize=10)
    regions = [
        detected("paragraph_title", page, pymupdf.Rect(60, 50, 400, 80)),
        detected("text", page, pymupdf.Rect(60, 95, 400, 118)),
    ]
    return document.tobytes(), regions


FIXTURE = Path(__file__).parent / "fixtures" / "pdf-regions"


def test_the_shared_fixtures_regions_are_where_the_viewer_expects_them() -> None:
    """The regions the app's viewer is checked against (expected.json) are the ones the parser stores: on pages turned
    0, 90, 180 and 270 degrees, and on one whose CropBox is offset unevenly."""
    expected = json.loads((FIXTURE / "expected.json").read_text())["pages"]
    everywhere = [DetectedRegion(0, "text", 0.9, (0, 0, 2000, 2000))]  # every page's text, however it is turned

    with (FIXTURE / "rotated-and-cropped.pdf").open("rb") as stream:
        blocks = [found for block in PdfParser(FixedModel(everywhere)).parse(stream).blocks for found in _flat(block)]

    first: dict[int, list[float]] = {}
    for block in blocks:
        for region in block.source_location["regions"]:
            first.setdefault(int(region[0]), region)
    assert [first[page["page"]] for page in expected] == [page["region"] for page in expected]
