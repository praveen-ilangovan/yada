"""DOCX content: section headings' and body blocks' text, read with the parser's interpretation."""

from typing import Any

import pytest
from docx_samples import docx, p

from yada.content import Content, ContentUnavailableError
from yada.ids import DocumentId
from yada.models import Block, BlockType
from yada.providers.parsers.docx.content import DocxContentReader

PART = "word/document.xml"
NO_BREAK_HYPHEN, SOFT_HYPHEN, ALPHA = chr(0x2011), chr(0x00AD), chr(0x03B1)
RUNS = (
    "<w:p><w:r><w:t xml:space='preserve'>Run </w:t></w:r>"
    "<w:hyperlink><w:r><w:t>link</w:t></w:r></w:hyperlink>"
    "<w:r><w:fldChar w:fldCharType='begin'/></w:r><w:r><w:instrText> PAGE </w:instrText></w:r>"
    "<w:r><w:fldChar w:fldCharType='separate'/></w:r><w:r><w:t>7</w:t></w:r><w:r><w:fldChar w:fldCharType='end'/></w:r>"
    "<w:r><w:tab/><w:t>a</w:t><w:br/><w:t>b</w:t><w:br w:type='page'/><w:t>c</w:t><w:cr/><w:t>d</w:t>"
    "<w:noBreakHyphen/><w:softHyphen/>"
    "<w:sym w:font='Symbol' w:char='03B1'/><w:sym w:font='Wingdings' w:char='F0FC'/></w:r>"
    "<w:r><w:rPr><w:vanish/></w:rPr><w:t>hidden</w:t></w:r></w:p>"
)
BODY = "".join(
    [
        RUNS,  # 0
        "<w:p><m:oMath><m:r><m:t>x=1</m:t></m:r></m:oMath></w:p>",  # 1: an equation
        # 2, with a text box: 3 (mc:Choice) is skipped, 4 (mc:Fallback) belongs to 2.
        "<w:p><w:del w:id='1'><w:r><w:delText>old</w:delText></w:r></w:del>"
        "<w:moveFrom w:id='3'><w:r><w:t>moved away</w:t></w:r></w:moveFrom>"
        "<w:ins w:id='2'><w:r><w:t>new</w:t></w:r></w:ins><w:r><mc:AlternateContent>"
        "<mc:Choice Requires='wps'><w:txbxContent>" + p("choice") + "</w:txbxContent></mc:Choice>"
        "<mc:Fallback><w:pict><w:txbxContent>" + p("boxed") + "</w:txbxContent></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r><w:r><w:t xml:space='preserve'> text</w:t></w:r></w:p>",
        p("one"),  # 5 \
        p(),  # 6  | a list: one body block
        p("two"),  # 7 /
        p(style="Heading1"),  # 8: a heading with no text
        p("Title", "Heading1"),  # 9
    ]
)


def block(block_type: BlockType, **location: Any) -> Block:
    return Block(document_id=DocumentId("d"), type=block_type, position=0, source_location={"part": PART, **location})


def body(start: int, end: int) -> Block:
    return block(BlockType.BODY, start_paragraph=start, end_paragraph=end)


def section(heading: int) -> Block:
    return block(BlockType.SECTION, start_paragraph=heading, end_paragraph=heading, heading_paragraph=heading)


def test_text_follows_the_parsers_interpretation() -> None:
    blocks = [body(0, 0), body(1, 1), body(2, 4), body(5, 7), section(8), section(9)]

    contents = list(DocxContentReader().read(docx(BODY), blocks))

    assert contents == [Content(b.id, "text/plain", text) for b, text in zip(blocks, [
        # field results, not instructions; tab, line breaks (not page breaks), hyphens; a symbol but
        # not a private-use glyph; hidden text, as the parser counts it
        "Run link7\ta\nbc\nd" + NO_BREAK_HYPHEN + SOFT_HYPHEN + ALPHA + "hidden",
        "x=1",  # an equation's text
        "new text\nboxed",  # tracked changes accepted; the text box after its anchor's text, Fallback not Choice
        "one\ntwo",  # each paragraph a line, empty ones left out, no list numbers
        "",  # a heading with no text
        "Title",
    ], strict=True)]  # fmt: skip


@pytest.mark.parametrize(
    ("located", "message"),
    [
        (section(3), "not a top-level paragraph"),  # in a skipped mc:Choice
        (section(4), "not a top-level paragraph"),  # in a text box
        (section(42), "not a top-level paragraph"),  # beyond the document
        (block(BlockType.BODY, start_paragraph=2), "not a paragraph range"),
        (block(BlockType.BODY, start_paragraph=0, end_paragraph=0, part="word/footnotes.xml"), "is not in"),
    ],
    ids=["skipped", "text-box", "beyond", "no-end", "other-part"],
)
def test_a_location_that_does_not_fit_the_document_is_reported(located: Block, message: str) -> None:
    with pytest.raises(ContentUnavailableError, match=message):
        DocxContentReader().read(docx(BODY), [located])
