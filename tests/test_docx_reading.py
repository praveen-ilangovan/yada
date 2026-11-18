"""The DOCX reading rules that parsing and content retrieval share."""

from docx_samples import docx, p

from yada.providers.parsers.docx.package import DocxPackage
from yada.providers.parsers.docx.reading import P, PartReader
from yada.providers.parsers.docx.styles import W

BODY = "".join(
    [
        p("intro"),  # 0
        # 1, anchoring a text box: the mc:Choice paragraph (2) is skipped but counted; the
        # mc:Fallback text box paragraph (3) belongs to 1.
        "<w:p><w:r><mc:AlternateContent>"
        "<mc:Choice Requires='wps'><w:txbxContent>" + p("choice") + "</w:txbxContent></mc:Choice>"
        "<mc:Fallback><w:pict><w:txbxContent>" + p("boxed") + "</w:txbxContent></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>",
        # 4: tracked changes read as accepted; a deleted paragraph mark removes nothing.
        "<w:p><w:pPr><w:rPr><w:del w:id='1'/></w:rPr></w:pPr>"
        "<w:del w:id='2'><w:r><w:delText>gone</w:delText><w:t>deleted</w:t></w:r></w:del>"
        "<w:moveFrom w:id='3'><w:r><w:t>moved away</w:t></w:r></w:moveFrom>"
        "<w:ins w:id='4'><w:r><w:t>inserted</w:t></w:r></w:ins>"
        "<w:r><w:t>kept</w:t></w:r></w:p>",
        "<w:tbl><w:tr><w:tc>" + p("cell") + "</w:tc></w:tr></w:tbl>",  # 5: in a table, so not top level
    ]
)


def test_paragraphs_are_indexed_and_owned_and_removed_content_is_marked() -> None:
    with DocxPackage(docx(BODY)) as package:
        reader = PartReader(package.iter_xml(package.document_part))
        paragraphs, texts = [], []
        for event in reader:
            if event.kind == "start" and reader.element == P:
                assert reader.paragraph is not None
                paragraphs.append((reader.paragraph.index, reader.paragraph.top_level))
            elif event.kind == "text" and reader.element == f"{W}t":
                owner = reader.owner.index if reader.owner else None
                texts.append((event.text, owner, reader.removed))

    assert paragraphs == [(0, True), (1, True), (3, False), (4, True), (5, False)]  # 2 skipped, still counted
    assert reader.index == 5
    assert texts == [
        ("intro", 0, False),
        ("boxed", 1, False),  # a text box's text belongs to its anchor; "choice" is never read
        ("deleted", 4, True),
        ("moved away", 4, True),
        ("inserted", 4, False),
        ("kept", 4, False),  # not removed by the deleted paragraph mark
        ("cell", None, False),  # no owner: in a table
    ]
