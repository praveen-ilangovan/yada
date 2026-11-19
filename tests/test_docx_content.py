"""DOCX content: each block's original WordprocessingML, cut from its part unchanged."""

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Iterator
from typing import Any

import pytest
from docx_samples import FOOTNOTES, HEADER, NAMESPACES, docx, p

from yada.content import Content, ContentUnavailableError
from yada.ids import DocumentId
from yada.models import Block, BlockType
from yada.parsers import ParsedBlock
from yada.providers.parsers.docx import DocxParser
from yada.providers.parsers.docx.content import MEDIA_TYPE, DocxContentReader
from yada.providers.parsers.docx.package import DocxPackage, LocatedXml, PackageLimits

PART = "word/document.xml"
DECLARED = dict(re.findall(r'xmlns:(\w+)="([^"]+)"', NAMESPACES))  # on the sample's w:document
PARAGRAPHS = [
    # 0: runs, a hyperlink, a field, breaks, symbols, hidden text: all kept as they are
    "<w:p><w:r><w:t xml:space='preserve'>Run </w:t></w:r><w:hyperlink w:anchor='b'><w:r><w:t>link</w:t></w:r>"
    "</w:hyperlink><w:r><w:fldChar w:fldCharType='begin'/></w:r><w:r><w:instrText> PAGE </w:instrText></w:r>"
    "<w:r><w:tab/><w:br/><w:sym w:font='Wingdings' w:char='F0FC'/></w:r>"
    "<w:r><w:rPr><w:b/><w:vanish/></w:rPr><w:t>hidden</w:t></w:r></w:p>",
    # 1, with a text box: 2 in mc:Choice, 3 in mc:Fallback; tracked changes not applied
    "<w:p><w:del w:id='1'><w:r><w:delText>old</w:delText></w:r></w:del><w:ins w:id='2'><w:r><w:t>new</w:t></w:r>"
    "</w:ins><w:r><mc:AlternateContent><mc:Choice Requires='wps'><w:txbxContent>" + p("choice") + "</w:txbxContent>"
    "</mc:Choice><mc:Fallback><w:pict><w:txbxContent>" + p("boxed") + "</w:txbxContent></w:pict></mc:Fallback>"
    "</mc:AlternateContent></w:r></w:p>",
    p("one"),  # 4 \
    "\n  <w:bookmarkStart w:id='0' w:name='b'/><w:p/>",  # 5 | a list: one body block, with what is between
    p("two"),  # 6 /
    p("Title", "Heading1"),  # 7
    "<w:sdt><w:sdtContent>" + p("in a control") + "</w:sdtContent></w:sdt>",  # 8
    p("after the control"),  # 9
]
BODY = "".join(PARAGRAPHS)


def block(block_type: BlockType, **location: Any) -> Block:
    return Block(document_id=DocumentId("d"), type=block_type, position=0, source_location={"part": PART, **location})


def body(start: int, end: int) -> Block:
    return block(BlockType.BODY, start_paragraph=start, end_paragraph=end)


def section(heading: int) -> Block:
    return block(BlockType.SECTION, start_paragraph=heading, end_paragraph=9, heading_paragraph=heading)


def test_a_block_is_its_elements_exactly_as_stored() -> None:
    blocks = [body(0, 0), body(1, 3), body(4, 6), section(7)]

    contents = list(DocxContentReader().read(docx(BODY), blocks))

    metadata = {"namespaces": DECLARED, "encoding": None}  # declared on w:document; no XML declaration
    assert contents == [
        Content(b.id, MEDIA_TYPE, xml.encode(), metadata)
        for b, xml in zip(blocks, [
            PARAGRAPHS[0],
            PARAGRAPHS[1],  # its text box's paragraphs inside it
            "".join(PARAGRAPHS[2:5]),  # from the first paragraph to the last, with everything between
            PARAGRAPHS[5],  # a section: its heading paragraph only
        ], strict=True)
    ]  # fmt: skip


def test_a_fragment_is_well_formed_with_its_namespaces() -> None:
    (content,) = DocxContentReader().read(docx(BODY), [body(4, 6)])
    assert isinstance(content.data, bytes)

    declarations = " ".join(f'xmlns:{prefix}="{uri}"' for prefix, uri in content.metadata["namespaces"].items())
    wrapped = ET.fromstring(f"<fragment {declarations}>".encode() + content.data + b"</fragment>")

    assert [element.tag.rsplit("}", 1)[1] for element in wrapped] == ["p", "bookmarkStart", "p", "p"]


TABLE = (
    "<w:tbl><w:tr><w:tc>" + p("a") + "</w:tc><w:tc><w:tbl><w:tr><w:tc>" + p("nested") + "</w:tc></w:tr></w:tbl>"
    "<w:p/></w:tc></w:tr></w:tbl>"  # paragraphs 0-2
)


NOTE = f'<w:footnote w:id="1">{p("A note.")}</w:footnote>'


def test_tables_notes_and_headers_are_their_elements() -> None:
    assert NOTE in FOOTNOTES
    blocks = [
        Block(document_id=DocumentId("d"), type=parsed.type, position=0, source_location=parsed.source_location)
        for parsed in walk_parsed(DocxParser().parse(docx(TABLE)).blocks)
    ]

    contents = DocxContentReader().read(docx(TABLE), blocks)

    assert [(b.type, c.data) for b, c in zip(blocks, contents, strict=True)] == [
        (BlockType.TABLE, TABLE.encode()),  # nested tables included
        (BlockType.FURNITURE, NOTE.encode()),  # the w:footnote
        (BlockType.FURNITURE, HEADER.encode()),  # the whole w:hdr, its declarations included
    ]


def walk_parsed(blocks: list[ParsedBlock]) -> Iterator[ParsedBlock]:
    for parsed in blocks:
        yield parsed
        yield from walk_parsed(parsed.children)


@pytest.mark.parametrize(
    ("located", "message"),
    [
        (section(2), "not a top-level paragraph"),  # in a skipped mc:Choice
        (section(3), "not a top-level paragraph"),  # in a text box
        (section(42), "not a top-level paragraph"),  # beyond the document
        (body(1, 2), "no top-level paragraph ends with paragraph 2"),  # 2 is inside paragraph 1
        (body(8, 9), "in different elements"),  # from inside a content control to outside it
        (block(BlockType.TABLE, start_paragraph=0, end_paragraph=1), "no top-level table"),
        (block(BlockType.BODY, start_paragraph=2), "not a paragraph range"),
        (block(BlockType.BODY, start_paragraph=0, end_paragraph=0, part="word/footnotes.xml"), "is not in"),
    ],
    ids=["skipped", "text-box", "beyond", "mid-paragraph", "crossing", "no-table", "no-end", "other-part"],
)
def test_a_location_that_does_not_fit_the_document_is_reported(located: Block, message: str) -> None:
    with pytest.raises(ContentUnavailableError, match=message):
        DocxContentReader().read(docx(BODY), [located])


def test_located_events_end_where_their_elements_end() -> None:
    part = "<r><a k='>' j=\"/>\"/><b>x<!-- c --></b><c><!-- c --></c></r>"
    source = part.encode()
    package = io.BytesIO()
    with zipfile.ZipFile(docx()) as original, zipfile.ZipFile(package, "w") as archive:
        for item in original.infolist():
            archive.writestr(item, original.read(item))
        archive.writestr("x.xml", part)
    located = LocatedXml(bytearray())

    with DocxPackage(package, PackageLimits(chunk_bytes=5)) as opened:  # tags split across chunks
        spans = [(e.start, e.end) for e in opened.iter_located_xml("x.xml", located) if e.event.kind == "end"]

    assert [source[start:end].decode() for start, end in spans] == [
        "<a k='>' j=\"/>\"/>",  # empty, with ">" and "/>" in attribute values
        "<b>x<!-- c --></b>",
        "<c><!-- c --></c>",  # nothing reported inside it, but not empty
        part,
    ]
    assert located.source == source
