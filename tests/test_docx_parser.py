"""DOCX block extraction and package safety, on small synthetic packages."""

import io
from typing import Any

import pytest
from docx_samples import NAMESPACES, docx, p

from yada.parsers import ParsedBlock, ParseError
from yada.providers.parsers.docx import DocxParser
from yada.providers.parsers.docx.package import PackageLimits


def outline(blocks: list[ParsedBlock]) -> list[tuple[Any, ...]]:
    """Blocks as (type, part file, start, end, children)."""
    return [
        (
            block.type.value,
            block.source_location["part"].rsplit("/", 1)[-1],
            block.source_location["start_paragraph"],
            block.source_location["end_paragraph"],
            outline(block.children),
        )
        for block in blocks
    ]


def test_docx_is_extracted_into_ordered_nested_blocks() -> None:
    parsed = DocxParser().parse(docx())

    doc = "document.xml"
    assert outline(parsed.blocks) == [
        ("body", doc, 0, 0, []),
        (
            "section", doc, 1, 10,
            [
                ("body", doc, 2, 2, []),
                ("body", doc, 3, 4, []),  # consecutive numbered paragraphs: one list
                (
                    "section", doc, 6, 10,
                    [("image", doc, 7, 7, []), ("chart", doc, 8, 8, []), ("table", doc, 9, 10, [])],  # heading in table
                ),
            ],
        ),
        (
            "section", doc, 11, 17,
            [
                ("body", doc, 13, 13, []),  # TOC Heading: level 9 stops inheritance; 12 (deleted text) skipped
                ("contents", doc, 14, 15, []),  # table of contents
                ("image", doc, 16, 16, []),
                ("body", doc, 17, 17, []),  # equation
            ],
        ),
        ("furniture", "footnotes.xml", 2, 2, []),  # separators excluded
        ("furniture", "header1.xml", 0, 0, []),
    ]  # fmt: skip
    assert parsed.blocks[3].source_location["note_id"] == "1"
    assert parsed.blocks[1].source_location["heading_paragraph"] == 1


class Unseekable(io.RawIOBase):
    def __init__(self, data: bytes) -> None:
        self._data = io.BytesIO(data)

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int:
        chunk = self._data.read(len(buffer))
        buffer[: len(chunk)] = chunk
        return len(chunk)


def test_unseekable_stream_is_parsed_like_a_file() -> None:
    streamed = DocxParser().parse(io.BufferedReader(Unseekable(docx().getvalue())))

    assert outline(streamed.blocks) == outline(DocxParser().parse(docx()).blocks)


@pytest.mark.parametrize(
    ("package", "limits", "message"),
    [
        (io.BytesIO(b"PK\x03\x04 not really a zip"), None, "not a valid DOCX"),
        (docx(document=f"<!DOCTYPE w:document><w:document {NAMESPACES}><w:body/></w:document>"), None, "DOCTYPE"),
        (docx(root_target="../outside.xml"), None, "escapes the package root"),
        (
            docx(p("x" * 5000)),
            PackageLimits(max_small_part_bytes=1500, max_part_bytes=3000, max_total_bytes=20_000),
            "exceeds 3,000 decompressed bytes",
        ),
    ],
    ids=["not-a-zip", "doctype", "relationship-escapes-package", "decompression-limit"],
)
def test_unsafe_or_invalid_package_is_a_parse_error(
    package: io.BytesIO, limits: PackageLimits | None, message: str
) -> None:
    with pytest.raises(ParseError, match=message):
        DocxParser(limits).parse(package)
