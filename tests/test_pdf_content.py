"""PDF content: section headings' and body blocks' text, rebuilt from their fragments."""

import importlib.metadata
import io
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from sqlalchemy import Engine
from test_pdf_canonical import FixedModel

from yada.content import Content, ContentUnavailableError
from yada.ids import DocumentId
from yada.models import Block, BlockType, FileType, SourceType
from yada.providers.parsers.pdf import PdfParser, PdfSourceExtractor
from yada.providers.parsers.pdf.content import PdfContentReader
from yada.providers.parsers.pdf.extractor import MUPDF_VERSION, PYMUPDF_VERSION, page_blocks
from yada.providers.parsers.pdf.layout import DetectedRegion
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.services.document_service import DocumentService
from yada.services.navigation_service import NavigationService, PagesNotAvailableError


def two_pages() -> bytes:
    document = pymupdf.open()
    first = document.new_page(width=600, height=800)
    first.insert_text((72, 72), "Overview", fontsize=16)
    first.insert_text((72, 110), "A paragraph that continues", fontsize=10)
    second = document.new_page(width=600, height=800)
    second.insert_text((72, 72), "on the next page.", fontsize=10)
    return bytes(document.tobytes())


STUDY = [  # study.pdf's pages: a heading (or none) and a body paragraph
    ("Method", "The model is trained in two stages, the first of which"),
    (None, "lasts a week. Accuracy improves."),
    ("Limits", "Limits are discussed last."),
]


def study_pdf() -> bytes:
    """A PDF with extractable text: page 1 "Method" and a paragraph, page 2 a paragraph, page 3 "Limits" and one."""
    document = pymupdf.open()
    for heading, body in STUDY:
        page = document.new_page(width=600, height=800)
        if heading is not None:
            page.insert_text((72, 72), heading, fontsize=16)
        page.insert_text((72, 110), body, fontsize=10)
    return bytes(document.tobytes())


def block(block_type: BlockType, *fragments: list[int], **location: Any) -> Block:
    versions = {"pymupdf": PYMUPDF_VERSION, "mupdf": MUPDF_VERSION}
    location = {"start_page": 0, "end_page": 1, "fragments": list(fragments), **versions, **location}
    location = {key: value for key, value in location.items() if value is not None}
    return Block(document_id=DocumentId("d"), type=block_type, position=0, source_location=location)


def test_text_is_the_fragments_joined_as_reconciliation_joins_them() -> None:
    pdf = two_pages()
    texts = {(b.page, b.page_block): b.text for b in PdfSourceExtractor().extract(io.BytesIO(pdf)).blocks}
    (heading, paragraph, continued) = texts  # one PyMuPDF block each
    blocks = [
        block(BlockType.SECTION, [*heading, 0, 8], [*paragraph, 0, 1]),
        block(BlockType.BODY, [*paragraph, 2, 11], [*continued, 0, 17]),  # a slice, then a whole block
    ]

    contents = list(PdfContentReader().read(io.BytesIO(pdf), blocks))

    assert contents == [
        Content(blocks[0].id, "text/plain", "Overview A"),  # a heading's fragments: joined by spaces, as E+'s
        Content(blocks[1].id, "text/plain", "paragraph\non the next page."),  # others' by newlines
    ]


def test_only_the_pages_holding_fragments_are_extracted(monkeypatch: pytest.MonkeyPatch) -> None:
    extracted: list[int] = []

    def counting(page: pymupdf.Page, number: int, first: int) -> Any:
        extracted.append(number)
        return page_blocks(page, number, first)

    monkeypatch.setattr("yada.providers.parsers.pdf.content.page_blocks", counting)

    (content,) = PdfContentReader().read(io.BytesIO(two_pages()), [block(BlockType.BODY, [1, 0, 0, 2])])

    assert (content.data, extracted) == ("on", [1])


def test_a_block_without_text_has_empty_content() -> None:
    table = block(BlockType.TABLE)  # e.g. a table region with no extractable text: no fragments

    assert [c.data for c in PdfContentReader().read(io.BytesIO(two_pages()), [table])] == [""]


def test_the_recorded_versions_are_the_installed_library_and_the_loaded_mupdf() -> None:
    assert importlib.metadata.version("pymupdf") == PYMUPDF_VERSION  # the installed distribution
    assert MUPDF_VERSION is not None
    assert MUPDF_VERSION == pymupdf.mupdf.FZ_VERSION  # the C library actually loaded
    assert PdfSourceExtractor().extract(io.BytesIO(two_pages())).mupdf_version == MUPDF_VERSION


@pytest.mark.parametrize(
    ("located", "message"),
    [
        (block(BlockType.BODY, fragments=None), "no text fragments"),  # parsed before fragments were recorded
        (block(BlockType.BODY, [0, 0, 0]), "no text fragments"),
        (block(BlockType.BODY, [0, 0, 0, 99]), "does not fit"),  # beyond the block's text
        (block(BlockType.BODY, [0, 7, 0, 1]), "does not fit"),  # no such block on the page
        (block(BlockType.BODY, [5, 0, 0, 1]), "beyond the PDF"),
        (block(BlockType.BODY, [0, 0, 0, 1], pymupdf="1.0"), "parsed with PyMuPDF 1.0, but this is"),
        (block(BlockType.BODY, [0, 0, 0, 1], pymupdf=None), r"parsed with PyMuPDF \(unrecorded\)"),
        (block(BlockType.BODY, [0, 0, 0, 1], mupdf="1.0.0"), "parsed with MuPDF 1.0.0, but this is"),
    ],
    ids=[
        "none",
        "malformed",
        "past-the-text",
        "no-such-block",
        "no-such-page",
        "other-pymupdf",
        "unrecorded",
        "other-mupdf",
    ],
)
def test_a_location_that_does_not_fit_the_document_is_reported(located: Block, message: str) -> None:
    with pytest.raises(ContentUnavailableError, match=message):
        PdfContentReader().read(io.BytesIO(two_pages()), [located])


def test_get_content_of_a_pdf_section_is_its_heading_and_body_text(engine: Engine, tmp_path: Path) -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((72, 72), "Overview", fontsize=16)
    page.insert_text((72, 110), "Body text.", fontsize=10)
    page.insert_text((72, 780), "Page 1", fontsize=8)
    source = tmp_path / "report.pdf"
    source.write_bytes(document.tobytes())
    regions = [
        DetectedRegion(17, "paragraph_title", 0.9, (120, 100, 800, 160)),
        DetectedRegion(22, "text", 0.9, (120, 196, 800, 240)),
        DetectedRegion(8, "footer", 0.9, (120, 1536, 800, 1580)),
    ]
    service = DocumentService(
        DocumentRepository(engine),
        BlockRepository(engine),
        LocalDocumentStorage(tmp_path / "documents"),
        lambda file_type: PdfParser(FixedModel(regions)) if file_type is FileType.PDF else pytest.fail(),
    )
    document_id = service.ingest(str(source), SourceType.FILE)
    (section, _body) = service.parse(document_id)

    contents = list(service.get_content(section.id))

    assert [(c.media_type, c.data) for c in contents] == [
        ("text/plain", "Overview"),
        ("text/plain", "Body text."),  # the footer is furniture: not in the tree, so not in the content
    ]


def test_a_pdfs_page_count_is_stored_and_bounds_its_pages_blank_trailing_ones_included(
    engine: Engine, tmp_path: Path
) -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((72, 72), "Overview", fontsize=16)
    page.insert_text((72, 110), "Body text.", fontsize=10)
    document.new_page(width=600, height=800).draw_rect(pymupdf.Rect(50, 50, 550, 750))  # a border: no content
    document.new_page(width=600, height=800)  # a trailing blank page
    source = tmp_path / "report.pdf"
    source.write_bytes(document.tobytes())
    regions = [
        DetectedRegion(17, "paragraph_title", 0.9, (120, 100, 800, 160)),
        DetectedRegion(22, "text", 0.9, (120, 196, 800, 240)),
    ]
    documents = DocumentService(
        DocumentRepository(engine),
        BlockRepository(engine),
        LocalDocumentStorage(tmp_path / "documents"),
        lambda file_type: PdfParser(FixedModel(regions)),
    )
    document_id = documents.ingest(str(source), SourceType.FILE)
    documents.parse(document_id)
    navigation = NavigationService(documents, BlockRepository(engine))

    assert documents.get_document(document_id).page_count == 3  # not 1: the last page with a block
    assert [b.type for b in navigation.blocks_on_page(document_id, 0)] == [BlockType.SECTION, BlockType.BODY]
    assert navigation.blocks_on_page(document_id, 1) == []  # no content: a page all the same
    assert navigation.blocks_on_page(document_id, 2) == []  # blank, and last
    with pytest.raises(PagesNotAvailableError, match="pages 0 to 2, not 3"):
        navigation.blocks_on_page(document_id, 3)
