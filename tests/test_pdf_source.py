"""PDF source extraction on small PDFs generated with PyMuPDF."""

import hashlib
import io
import re

import pymupdf
import pytest

from yada.parsers import ParseError
from yada.providers.parsers.pdf import PdfLimits, PdfSourceExtractor


def sample_pdf() -> bytes:
    document = pymupdf.open()
    first = document.new_page(width=595, height=842)
    first.insert_text((72, 90), "Results", fontname="hebo", fontsize=18)
    first.insert_text((72, 140), "Body text on\nthe first page.", fontname="helv", fontsize=11)
    first.insert_text((72, 190), "   ", fontname="helv", fontsize=11)  # whitespace only: not a block
    second = document.new_page(width=595, height=842)
    second.insert_text((72, 90), "More body text.", fontname="helv", fontsize=11, color=(1, 0, 0))
    document.set_page_labels([{"startpage": 0, "prefix": "p-", "style": "D", "firstpagenum": 1}])
    document.set_toc([[1, "Results", 1], [2, "Detail", 2]])
    data: bytes = document.tobytes()
    return data


def test_blocks_keep_order_pages_lines_spans_and_typography() -> None:
    data = sample_pdf()

    source = PdfSourceExtractor().extract(io.BytesIO(data))

    assert [(b.block, b.page, b.page_label, b.page_block, b.text) for b in source.blocks] == [
        (0, 0, "p-1", 0, "Results"),
        (1, 0, "p-1", 1, "Body text on the first page."),
        (2, 1, "p-2", 0, "More body text."),
    ]
    assert source.blocks[1].lines_text == ["Body text on", "the first page."]  # PyMuPDF's lines, joined by a space
    heading = source.blocks[0].lines[0].spans[0]
    assert (heading.font, heading.size, heading.style.bold, heading.chars) == ("Helvetica-Bold", 18.0, True, 7)
    assert source.blocks[2].lines[0].spans[0].colour == "#ff0000"
    x0, y0, x1, y1 = source.blocks[0].bbox
    assert 72 <= x0 < x1 <= 595 and 0 < y0 < y1 <= 100  # PDF points, origin at the top left
    assert [(p.number, p.label, p.text_blocks) for p in source.pages] == [(0, "p-1", 2), (1, "p-2", 1)]
    assert source.outline is not None
    assert [(o.level, o.title, o.page, o.page_label) for o in source.outline] == [
        (1, "Results", 0, "p-1"),
        (2, "Detail", 1, "p-2"),
    ]
    # Styles are ranked by characters; colour distinguishes the two body styles.
    assert [(c.id, c.style.font, c.style.colour, c.chars) for c in source.catalogue] == [
        ("st01", "Helvetica", "#000000", 23),
        ("st02", "Helvetica", "#ff0000", 13),
        ("st03", "Helvetica-Bold", "#000000", 7),
    ]
    assert source.sha256 == hashlib.sha256(data).hexdigest()
    assert source.pymupdf_version == pymupdf.VersionBind


def test_pdf_without_outline_reports_it_as_absent() -> None:
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Untitled")

    assert PdfSourceExtractor().extract(io.BytesIO(document.tobytes())).outline is None


def encrypted_pdf() -> bytes:
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Secret")
    data: bytes = document.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
    return data


@pytest.mark.parametrize(
    ("data", "limits", "message"),
    [
        (b"%PDF-1.7 truncated nonsense", None, "not a readable PDF"),
        (encrypted_pdf(), None, "encrypted"),
        (sample_pdf(), PdfLimits(max_bytes=1000, chunk_bytes=256), "exceeds 1,000 bytes"),
        (sample_pdf(), PdfLimits(max_pages=1), "2 pages; the limit is 1"),
    ],
    ids=["not-a-pdf", "encrypted", "too-many-bytes", "too-many-pages"],
)
def test_unreadable_or_oversized_pdf_is_a_parse_error(data: bytes, limits: PdfLimits | None, message: str) -> None:
    with pytest.raises(ParseError, match=message):
        PdfSourceExtractor(limits).extract(io.BytesIO(data))


def test_repaired_pdf_is_extracted_and_reported() -> None:
    damaged = re.sub(rb"startxref\s+\d+", b"startxref\n999999", sample_pdf())  # a wrong cross-reference offset

    source = PdfSourceExtractor().extract(io.BytesIO(damaged))

    assert source.repaired
    assert any("repair" in warning for warning in source.warnings)
    assert [block.text for block in source.blocks][:1] == ["Results"]


def test_mupdf_errors_are_captured_not_printed(monkeypatch: pytest.MonkeyPatch) -> None:
    printed = io.StringIO()
    monkeypatch.setattr(pymupdf, "_g_out_message", printed)  # where PyMuPDF prints "MuPDF error: ..." (stdout)
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Before")
    xref = page.get_contents()[0]
    document.update_stream(xref, document.xref_stream(xref) + b"\n( unterminated string")  # a content-stream error

    source = PdfSourceExtractor().extract(io.BytesIO(document.tobytes()))

    assert [block.text for block in source.blocks] == ["Before"]
    assert any("syntax error" in warning for warning in source.warnings)
    assert printed.getvalue() == ""  # data, not terminal output


def test_rotated_page_keeps_block_coordinates_and_size_unrotated() -> None:
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((50, 100), "Corner")
    upright = PdfSourceExtractor().extract(io.BytesIO(document.tobytes())).blocks[0].bbox
    page.set_rotation(90)

    source = PdfSourceExtractor().extract(io.BytesIO(document.tobytes()))

    assert (source.pages[0].width, source.pages[0].height, source.pages[0].rotation) == (600, 800, 90)
    assert source.blocks[0].bbox == upright
