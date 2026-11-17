"""DOCX block extraction and package safety, on small synthetic packages."""

import io
import zipfile
from typing import Any

import pytest

from yada.parsers import ParsedBlock, ParseError
from yada.providers.parsers.docx import DocxParser
from yada.providers.parsers.docx.package import PackageLimits

NAMESPACES = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
    'xmlns:v="urn:schemas-microsoft-com:vml"'
)
RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
STYLES = f"""<w:styles {NAMESPACES}>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading3"><w:pPr><w:outlineLvl w:val="2"/></w:pPr></w:style>
  <w:style w:type="paragraph" w:styleId="Chapter"><w:basedOn w:val="Heading1"/></w:style>
  <w:style w:type="paragraph" w:styleId="TOCHeading">
    <w:basedOn w:val="Heading1"/><w:pPr><w:outlineLvl w:val="9"/></w:pPr>
  </w:style>
</w:styles>"""


def p(text: str = "", style: str | None = None, extra: str = "") -> str:
    properties = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    run = f"<w:r><w:t>{text}</w:t></w:r>" if text else ""
    return f"<w:p>{properties}{run}{extra}</w:p>"


def graphic(uri: str, content: str = "") -> str:
    return (
        f'<w:r><w:drawing><a:graphic><a:graphicData uri="{uri}">{content}</a:graphicData></a:graphic></w:drawing></w:r>'
    )


LIST_ITEM = '<w:p><w:pPr><w:numPr><w:numId w:val="3"/></w:numPr></w:pPr><w:r><w:t>item</w:t></w:r></w:p>'
BODY = "".join(
    [
        p("Report"),  # 0: body before any heading
        p("Intro", "Heading1"),  # 1: section, level 0
        p("Some text."),  # 2
        LIST_ITEM,  # 3 \ one body block
        LIST_ITEM,  # 4 /
        p(),  # 5: empty, skipped
        p("Detail", "Heading3"),  # 6: section, level 2, nested directly under Intro
        p(extra=graphic("http://schemas.openxmlformats.org/drawingml/2006/picture", "<pic:pic/>")),  # 7: image
        p(extra=graphic("http://schemas.openxmlformats.org/drawingml/2006/chart")),  # 8: chart
        f"<w:tbl><w:tr><w:tc>{p('In table', 'Heading1')}</w:tc><w:tc>{p('cell')}</w:tc></w:tr></w:tbl>",  # 9-10
        p("Chapter two", "Chapter"),  # 11: section through basedOn Heading1
        "<w:p><w:del><w:r><w:delText>gone</w:delText></w:r></w:del></w:p>",  # 12: deleted text only, skipped
        p("Contents", "TOCHeading"),  # 13: outline level 9 stops inheritance: body
        '<w:sdt><w:sdtPr><w:docPartObj><w:docPartGallery w:val="Table of Contents"/></w:docPartObj></w:sdtPr>'
        f"<w:sdtContent>{p('Intro 1')}{p('Detail 2')}</w:sdtContent></w:sdt>",  # 14-15: one contents block
        '<w:p><w:r><mc:AlternateContent><mc:Choice Requires="x"><w:t>new</w:t></mc:Choice>'
        "<mc:Fallback><w:pict><v:shape><v:imagedata/></v:shape></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>",  # 16: fallback picture, choice text ignored: image
        "<w:p><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath></w:p>",  # 17: equation: body
    ]
)
FOOTNOTES = (
    f'<w:footnotes {NAMESPACES}><w:footnote w:type="separator" w:id="-1">{p()}</w:footnote>'
    f'<w:footnote w:type="continuationSeparator" w:id="0">{p()}</w:footnote>'
    f'<w:footnote w:id="1">{p("A note.")}</w:footnote></w:footnotes>'
)
HEADER = f"<w:hdr {NAMESPACES}>{p('Running head')}</w:hdr>"


def docx(body: str = BODY, *, document: str | None = None, root_target: str = "word/document.xml") -> io.BytesIO:
    files = {
        "[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{RELS}/officeDocument" Target="{root_target}"/></Relationships>',
        "word/_rels/document.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{RELS}/styles" Target="styles.xml"/>'
        f'<Relationship Id="rId2" Type="{RELS}/footnotes" Target="footnotes.xml"/>'
        f'<Relationship Id="rId3" Type="{RELS}/header" Target="header1.xml"/></Relationships>',
        "word/document.xml": document or f"<w:document {NAMESPACES}><w:body>{body}</w:body></w:document>",
        "word/styles.xml": STYLES,
        "word/footnotes.xml": FOOTNOTES,
        "word/header1.xml": HEADER,
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
        for name, content in files.items():
            package.writestr(name, content)
    buffer.seek(0)
    return buffer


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
