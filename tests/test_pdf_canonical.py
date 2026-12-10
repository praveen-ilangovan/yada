"""The canonical PDF tree on hand-built pages: recovered headings, visual placement, types, the parser."""

import hashlib
import io
from typing import Any

import pymupdf
import pytest

from yada.models import BlockType
from yada.providers.parsers.pdf import PdfParser
from yada.providers.parsers.pdf.canonical import (
    CanonicalNode,
    PdfDocumentTree,
    build_document_tree,
    content_type,
    tree_failures,
    walk,
)
from yada.providers.parsers.pdf.extractor import MUPDF_VERSION, PYMUPDF_VERSION, PdfSourceExtractor
from yada.providers.parsers.pdf.layout import DetectedRegion, LayoutModelInfo, LayoutPage, LayoutRegion, PdfLayout
from yada.providers.parsers.pdf.layout.detector import Image, PdfLayoutDetector
from yada.providers.parsers.pdf.models import (
    Box,
    PdfBlock,
    PdfCatalogueStyle,
    PdfLine,
    PdfOutlineEntry,
    PdfPage,
    PdfSource,
    PdfSpan,
    PdfStyle,
)
from yada.providers.parsers.pdf.reconciliation import reconcile
from yada.providers.parsers.pdf.sections import discover_sections

INFO = LayoutModelInfo("stand-in", "r1", {}, {})


def line(text: str, y: float, size: float = 10.0, x: float = 60.0) -> PdfLine:
    style = PdfStyle("Serif", size, False, False, False, False, "#000000", "filled")
    box = (x, y, x + 6.0 * len(text), y + 10)
    span = PdfSpan(text, "Serif", size, 0, 16, "#000000", box, (x, y + 10), 1, style)
    return PdfLine(text, box, (1.0, 0.0), 0, (span,))


def block(number: int, *lines: PdfLine, page: int = 0) -> PdfBlock:
    box = (min(ln.bbox[0] for ln in lines), min(ln.bbox[1] for ln in lines),
           max(ln.bbox[2] for ln in lines), max(ln.bbox[3] for ln in lines))  # fmt: skip
    return PdfBlock(number, page, None, number, box, lines)


def region(index: int, label: str, box: Box, page: int = 0) -> LayoutRegion:
    return LayoutRegion(page, index, label, 0, 0.9, None, box, box)


def build(
    blocks: list[PdfBlock], pages: list[list[LayoutRegion]], outline: list[tuple[str, int]] | None = None
) -> tuple[PdfSource, PdfDocumentTree]:
    styles = {span.style for b in blocks for ln in b.lines for span in ln.spans}
    catalogue = tuple(PdfCatalogueStyle(f"st{i}", s, s.font, 1, 1, 1) for i, s in enumerate(sorted(styles, key=str)))
    entries = tuple(PdfOutlineEntry(1, title, page, None, None) for title, page in outline) if outline else None
    source = PdfSource(
        "sha", "test", {}, tuple(PdfPage(n, None, 640, 800, 0, 0, 0) for n in range(len(pages))), tuple(blocks),
        entries, catalogue, False, (),
    )  # fmt: skip
    layout = PdfLayout(
        "sha", INFO, 2.0, "test",
        tuple(LayoutPage(n, 640, 800, 0, 1280, 1600, tuple(rs)) for n, rs in enumerate(pages)),
    )  # fmt: skip
    reconciled = reconcile(source, layout)
    sections = discover_sections(source, reconciled)
    tree = build_document_tree(source, reconciled, sections)
    assert tree_failures(source, reconciled, sections, tree) == []
    return source, tree


def outline_of(source: PdfSource, tree: PdfDocumentTree) -> list[tuple[int, str, str]]:
    """``(depth, type, text)`` for every node, in document order."""
    depth: dict[int, int] = {}
    rows = []
    for node, parent in walk(tree.blocks):
        depth[id(node)] = depth[id(parent)] + 1 if parent else 0
        rows.append((depth[id(node)], node.type.value, _text(source, node)))
    return rows


def _text(source: PdfSource, node: CanonicalNode) -> str:
    return " | ".join(source.blocks[p.block].text[p.start : p.end] for p in node.parts)


def test_a_recovered_heading_is_cut_out_of_its_text_block() -> None:
    blocks = [
        block(0, line("Intro text.", 50)),
        block(1, line("More intro.", 70), line("Scope", 82, size=12.0), line("This Act applies.", 94)),
    ]
    source, tree = build(blocks, [[region(0, "text", (50, 45, 590, 110))]], outline=[("Scope", 0)])

    assert outline_of(source, tree) == [
        (0, "body", "Intro text. | More intro."),  # before the heading: top level, both source blocks
        (0, "section", "Scope"),
        (1, "body", "This Act applies."),
    ]
    assert [(s.final_block, s.pieces) for s in tree.heading_splits] == [("tb0000", 2)]


def test_text_less_visuals_are_placed_left_to_right_top_to_bottom() -> None:
    blocks = [
        block(0, line("Methods", 60, size=14.0)),
        block(1, line("Left column text", 100)),
        block(2, line("Right column top", 60, x=330)),
        block(3, line("Right column more", 300, x=330)),
    ]
    page = [
        region(0, "paragraph_title", (50, 55, 300, 75)),
        region(1, "text", (50, 95, 300, 115)),
        region(2, "text", (320, 55, 590, 75)),
        region(3, "text", (320, 295, 590, 315)),
        region(4, "image", (50, 10, 590, 40)),  # full width, above everything
        region(5, "image", (50, 400, 300, 500)),  # bottom of the left column
        region(6, "image", (320, 600, 590, 700)),  # bottom of the right column
    ]
    source, tree = build(blocks, [page, [region(0, "image", (50, 50, 300, 300), page=1)]])

    assert [(d, t, text or "image") for d, t, text in outline_of(source, tree)] == [
        (0, "image", "image"),  # before the heading below it: top level
        (0, "section", "Methods"),
        (1, "body", "Left column text"),
        (1, "image", "image"),  # the right column comes after it
        (1, "body", "Right column top"),
        (1, "body", "Right column more"),
        (1, "image", "image"),  # nothing after it on the page
        (1, "image", "image"),  # a page without text: after the previous page
    ]
    assert [(v.before, v.after_page, v.section) for v in tree.visuals] == [
        ("section 1", None, None), ("tb0002", None, "1"), (None, None, "1"), (None, 0, "1"),
    ]  # fmt: skip


def test_final_blocks_map_to_canonical_types_and_furniture_is_left_out() -> None:
    labels = ["header", "doc_title", "content", "text", "table", "footnote", "number"]
    blocks = [block(i, line(f"Block {i}", 50 + 40 * i, size=14.0 if i == 1 else 10.0)) for i in range(len(labels))]
    regions = [region(i, label, (50, 45 + 40 * i, 590, 65 + 40 * i)) for i, label in enumerate(labels)]
    source, tree = build(blocks, [regions])

    assert outline_of(source, tree) == [
        (0, "section", "Block 1"),
        (1, "contents", "Block 2"),
        (1, "body", "Block 3"),
        (1, "table", "Block 4"),
    ]
    assert len(tree.excluded) == 3
    with pytest.raises(ValueError, match="no canonical block type"):
        content_type("marginalia")


class FixedModel:
    """Returns the same regions (in image pixels, at zoom 2) for every page."""

    def __init__(self, regions: list[DetectedRegion]) -> None:
        self.regions = regions

    @property
    def info(self) -> LayoutModelInfo:
        return INFO

    def detect(self, image: Image) -> list[DetectedRegion]:
        return self.regions


def test_the_parser_runs_the_whole_pipeline() -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((72, 72), "Overview", fontsize=16)
    page.insert_text((72, 110), "Body text.", fontsize=10)
    page.insert_text((72, 780), "Page 1", fontsize=8)
    regions = [
        DetectedRegion(17, "paragraph_title", 0.9, (120, 100, 800, 160)),
        DetectedRegion(22, "text", 0.9, (120, 196, 800, 240)),
        DetectedRegion(8, "footer", 0.9, (120, 1536, 800, 1580)),
    ]

    parsed = PdfParser(FixedModel(regions)).parse(io.BytesIO(document.tobytes()))

    assert parsed.metadata == {"format": "PDF 1.7"}  # PyMuPDF's: no document information, but its format
    (section,) = parsed.blocks
    # "Overview": characters [0, 8) of the first PyMuPDF block on page 0
    versions = {"pymupdf": PYMUPDF_VERSION, "mupdf": MUPDF_VERSION}
    # ... on the page where PyMuPDF found it (its box, points from the top left)
    boxes = [[0, 72.0, 54.8, 138.67, 76.78]]
    location = {"start_page": 0, "end_page": 0, "fragments": [[0, 0, 0, 8]], "regions": boxes, **versions}
    assert (section.type, section.source_location) == (BlockType.SECTION, location)
    assert [child.type for child in section.children] == [BlockType.BODY]  # the footer is left out


def test_the_parser_counts_every_page_blank_and_content_free_ones_too() -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((72, 72), "Overview", fontsize=16)
    page.insert_text((72, 110), "Body text.", fontsize=10)
    document.new_page(width=600, height=800).draw_rect(pymupdf.Rect(50, 50, 550, 750))  # a border: no content
    document.new_page(width=600, height=800)  # a trailing blank page
    regions = [
        DetectedRegion(17, "paragraph_title", 0.9, (120, 100, 800, 160)),
        DetectedRegion(22, "text", 0.9, (120, 196, 800, 240)),
    ]

    parsed = PdfParser(FixedModel(regions)).parse(io.BytesIO(document.tobytes()))

    assert parsed.pages == 3  # the PDF's own count: no block is on pages 2 and 3
    assert max(block.source_location["end_page"] for block in parsed.blocks) == 0


def test_the_parser_gives_the_document_information_as_pymupdf_reads_it() -> None:
    document = pymupdf.open()
    document.new_page(width=600, height=800)
    document.set_metadata({"title": "Report", "author": "A. Author", "creationDate": "D:20240105100000+02'00'"})
    info = document.xref_get_key(-1, "Info")[1]
    document.xref_set_key(int(info.split()[0]), "Department", "(Legal)")  # a custom entry, which PyMuPDF does not read
    data = document.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner")  # opens without a password

    parsed = PdfParser(FixedModel([])).parse(io.BytesIO(data))

    # PyMuPDF's names (creationDate, not CreationDate), its format and encryption, values as written; empty ones and
    # custom entries are not read
    assert parsed.metadata == {
        "format": "PDF 1.7",
        "title": "Report",
        "author": "A. Author",
        "creationDate": "D:20240105100000+02'00'",
        "encryption": "Standard V5 R6 256-bit AES",
    }


def test_the_parser_records_its_rules_extraction_and_layout_model() -> None:
    document = pymupdf.open()
    document.new_page(width=600, height=800)

    parsed = PdfParser(FixedModel([])).parse(io.BytesIO(document.tobytes()))

    assert parsed.provenance == {
        "parser": "pdf",
        "rules": "0.1",
        "libraries": {"pymupdf": PYMUPDF_VERSION, "mupdf": MUPDF_VERSION},
        "layout_model": {"name": "stand-in", "revision": "r1", "settings": {}, "runtime": {}},  # LayoutModelInfo
    }


def test_the_parser_hashes_the_pdf_once_for_the_extraction_and_the_layout(monkeypatch: pytest.MonkeyPatch) -> None:
    document = pymupdf.open()
    document.new_page(width=600, height=800).insert_text((72, 72), "Overview", fontsize=16)
    data = document.tobytes()
    hashed: list[int] = []
    sha256 = hashlib.sha256

    def counted(content: bytes = b"") -> Any:
        hashed.append(len(content))
        return sha256(content)

    monkeypatch.setattr(hashlib, "sha256", counted)
    parsed = PdfParser(FixedModel([DetectedRegion(17, "paragraph_title", 0.9, (120, 100, 800, 160))])).parse(
        io.BytesIO(data)
    )

    assert hashed == [len(data)]  # once, not once each
    assert parsed.blocks  # the extraction and the layout were paired (tag_blocks compares their hashes)


def test_the_extractor_and_detector_called_alone_hash_what_they_read() -> None:
    document = pymupdf.open()
    document.new_page(width=600, height=800)
    data = document.tobytes()
    expected = hashlib.sha256(data).hexdigest()

    assert PdfSourceExtractor().extract(io.BytesIO(data)).sha256 == expected
    assert PdfLayoutDetector(FixedModel([])).detect(io.BytesIO(data)).sha256 == expected
