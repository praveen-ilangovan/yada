"""Text projection: the text FEUs are made of, from each format's retrieved content."""

import re

import pytest
from docx_samples import NAMESPACES, p

from yada.content import Content
from yada.ids import DocumentId
from yada.models import Block, BlockType, FileType
from yada.projection import PageRange, ProjectionNotAvailableError, create_text_projector
from yada.providers.parsers.docx.content import MEDIA_TYPE as DOCX_MEDIA_TYPE
from yada.providers.parsers.markdown.content import MEDIA_TYPE as MARKDOWN_MEDIA_TYPE

DECLARED = dict(re.findall(r'xmlns:(\w+)="([^"]+)"', NAMESPACES))


def block(block_type: BlockType) -> Block:
    return Block(document_id=DocumentId("d"), type=block_type, position=0)


def markdown(block_type: BlockType, source: str) -> str:
    section = block(block_type)
    return create_text_projector(FileType.MD).project(section, Content(section.id, MARKDOWN_MEDIA_TYPE, source))


def docx(block_type: BlockType, xml: str, encoding: str | None = None) -> str:
    target = block(block_type)
    content = Content(
        target.id, DOCX_MEDIA_TYPE, xml.encode(encoding or "utf-8"), {"namespaces": DECLARED, "encoding": encoding}
    )
    return create_text_projector(FileType.DOCX).project(target, content)


@pytest.mark.parametrize(
    ("source", "heading"),
    [
        ("## Install `yada` ##\n", "Install `yada`"),
        ("#   Spaced   out   \n", "Spaced out"),
        ("# C# #\n", "C#"),
        ("Multi-line\nsetext title\n=====\n", "Multi-line setext title"),
        ("Underlined\r\n---\r\n", "Underlined"),
        ("#\n", ""),
    ],
    ids=["atx-closing", "whitespace", "hash-in-text", "setext-multiline", "setext-crlf", "empty"],
)
def test_a_markdown_heading_is_its_text_without_markers_on_one_line(source: str, heading: str) -> None:
    assert markdown(BlockType.SECTION, source) == heading


def test_a_markdown_body_keeps_its_inline_syntax_and_lines() -> None:
    source = "- **Bold** item with [a link](x)\r\n- `code`\r\n"

    assert markdown(BlockType.BODY, source) == "- **Bold** item with [a link](x)\n- `code`"


def test_docx_text_reads_runs_as_the_parser_does_and_leaves_markup_out() -> None:
    xml = (
        "<w:p><w:r><w:t xml:space='preserve'>Run </w:t></w:r><w:hyperlink><w:r><w:t>link</w:t></w:r></w:hyperlink>"
        "<w:r><w:fldChar w:fldCharType='begin'/></w:r><w:r><w:instrText> PAGE </w:instrText></w:r>"
        "<w:r><w:fldChar w:fldCharType='separate'/></w:r><w:r><w:t>7</w:t></w:r>"
        "<w:r><w:fldChar w:fldCharType='end'/></w:r>"
        "<w:r><w:tab/><w:t>tabbed</w:t><w:br/><w:t>broken</w:t><w:noBreakHyphen/><w:softHyphen/><w:t>x</w:t></w:r>"
        "<w:del w:id='1'><w:r><w:delText>old</w:delText></w:r></w:del>"
        "<w:ins w:id='2'><w:r><w:t> new</w:t></w:r></w:ins>"
        "<w:r><mc:AlternateContent><mc:Choice Requires='wps'><w:txbxContent>" + p("choice") + "</w:txbxContent>"
        "</mc:Choice><mc:Fallback><w:pict><w:txbxContent>" + p("boxed") + "</w:txbxContent></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>"
    )

    assert docx(BlockType.BODY, xml) == "Run link7 tabbed\nbroken-x new\nboxed"


def test_docx_body_paragraphs_are_lines_and_empty_ones_are_dropped() -> None:
    xml = p("first  item") + "\n <w:bookmarkStart w:id='0' w:name='b'/>" + p() + p("second item")

    assert docx(BlockType.BODY, xml) == "first item\nsecond item"


def test_a_docx_heading_is_on_one_line() -> None:
    xml = "<w:p><w:r><w:t>Chapter</w:t><w:br/><w:t>One</w:t></w:r></w:p>"

    assert docx(BlockType.SECTION, xml) == "Chapter One"


def test_docx_text_is_decoded_in_the_parts_encoding() -> None:
    assert docx(BlockType.BODY, p("café"), encoding="utf-16") == "café"


def test_unreadable_docx_content_is_reported() -> None:
    with pytest.raises(ProjectionNotAvailableError, match="cannot be read"):
        docx(BlockType.BODY, "<w:p><w:r>")


def test_only_section_and_body_blocks_are_projected() -> None:
    table = block(BlockType.TABLE)

    with pytest.raises(ProjectionNotAvailableError, match="'table' blocks are not projected"):
        create_text_projector(FileType.MD).project(table, Content(table.id, MARKDOWN_MEDIA_TYPE, "| a |"))


def pdf_block(block_type: BlockType, fragments: list[list[int]]) -> Block:
    return Block(document_id=DocumentId("d"), type=block_type, position=0, source_location={"fragments": fragments})


def test_pdf_pages_follow_the_fragments_through_the_stripped_text() -> None:
    target = pdf_block(BlockType.BODY, [[3, 0, 10, 17], [3, 4, 0, 2], [4, 0, 0, 6]])  # 7, 2 and 6 characters
    content = Content(target.id, "text/plain", "  Hello\nab\nWorld ")  # joined with newlines
    projector = create_text_projector(FileType.PDF)

    text = projector.project(target, content)
    ranges = projector.pages(target, content)

    assert text == "Hello\nab\nWorld"
    assert ranges == (PageRange(0, 8, 3), PageRange(9, 14, 4))  # page 3's fragments as one range
    assert [text[r.start : r.end] for r in ranges] == ["Hello\nab", "World"]


def test_pdf_heading_fragments_are_joined_with_spaces() -> None:
    target = pdf_block(BlockType.SECTION, [[0, 1, 0, 3], [1, 0, 0, 5]])
    content = Content(target.id, "text/plain", "1.2 Scope")

    assert create_text_projector(FileType.PDF).pages(target, content) == (PageRange(0, 3, 0), PageRange(4, 9, 1))


def test_pdf_pages_are_refused_when_the_fragments_do_not_match_the_text() -> None:
    target = pdf_block(BlockType.BODY, [[0, 0, 0, 3]])

    with pytest.raises(ProjectionNotAvailableError, match="do not match"):
        create_text_projector(FileType.PDF).pages(target, Content(target.id, "text/plain", "longer text"))


def test_markdown_and_docx_have_no_pages() -> None:
    target = block(BlockType.BODY)

    assert create_text_projector(FileType.MD).pages(target, Content(target.id, MARKDOWN_MEDIA_TYPE, "x")) == ()
    assert (
        create_text_projector(FileType.DOCX).pages(target, Content(target.id, DOCX_MEDIA_TYPE, p("x").encode())) == ()
    )
