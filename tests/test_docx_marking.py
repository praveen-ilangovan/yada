"""The marked copy of a DOCX (``docx.marking``): every paragraph of its main part marked with a bookmark named after
its raw index, as the parser counts them, in a copy made on request; and the paragraphs that show each block."""

import io
import re
import zipfile
from pathlib import Path

import pytest
from docx_samples import BODY, NAMESPACES, docx, p

from yada.ids import DocumentId
from yada.models import Block, BlockType
from yada.parsers import ParsedBlock, ParseError
from yada.providers.parsers.docx.marking import MARKER, evidence_paragraphs, marked_copy
from yada.providers.parsers.docx.package import DocxPackage
from yada.providers.parsers.docx.parser import DocxParser
from yada.providers.parsers.docx.reading import P, PartReader
from yada.providers.parsers.docx.styles import W

CORPUS = sorted((Path(__file__).parent.parent / "eval" / "corpus" / "docx" / "files").glob("*.docx"))


def _bookmarks(data: bytes, marker: str) -> tuple[dict[int, int], int, int]:
    """Read back through the parser's reader: each marker bookmark's number, and the paragraph it is in (its raw
    index); the paragraphs the reader opens, and the bookmarks found outside the paragraph they name."""
    found: dict[int, int] = {}
    misplaced = paragraphs = 0
    with DocxPackage(io.BytesIO(data)) as package:
        reader = PartReader(package.iter_xml(package.document_part))
        for event in reader:
            if event.kind == "start" and event.name == P:
                paragraphs += 1
            name = event.attributes.get(f"{W}name", "") if event.kind == "start" else ""
            if event.name == f"{W}bookmarkStart" and name.startswith(marker):
                number = int(name[len(marker) :])
                if reader.paragraph is None or reader.paragraph.index != number or number in found:
                    misplaced += 1
                found[number] = reader.paragraph.index if reader.paragraph else -1
    return found, paragraphs, misplaced


@pytest.mark.parametrize("path", CORPUS, ids=lambda path: path.name)
def test_every_paragraph_of_a_real_document_holds_its_own_bookmark_as_the_parser_numbers_it(path: Path) -> None:
    marked = marked_copy(path.open("rb"))

    found, _, misplaced = _bookmarks(marked.data, marked.marker)
    assert misplaced == 0
    with zipfile.ZipFile(path) as original, zipfile.ZipFile(io.BytesIO(marked.data)) as copy:
        part = DocxPackage(path.open("rb")).document_part
        assert copy.namelist() == original.namelist()
        assert all(copy.read(name) == original.read(name) for name in original.namelist() if name != part)
        empty = len(re.findall(rb"<w:p(?:\s[^>]*)?/>", original.read(part)))
    # Every block's first paragraph can be found, and every paragraph but those written empty is marked.
    blocks = [b for b in _flat(DocxParser().parse(path.open("rb")).blocks) if b.type is not BlockType.FURNITURE]
    starts = {b.source_location.get("heading_paragraph", b.source_location["start_paragraph"]) for b in blocks}
    total = len(re.findall(rb"<w:p[\s>/]", zipfile.ZipFile(path).read(part)))
    marks = re.findall(
        rb'w:name="' + marked.marker.encode() + rb'(\d+)"', zipfile.ZipFile(io.BytesIO(marked.data)).read(part)
    )
    assert starts <= set(
        found
    )  # read as the parser reads (skipped branches' bookmarks unseen), each in its own paragraph
    assert len(marks) == len(set(marks)) == total - empty  # in the part's bytes, one per paragraph not written empty


def test_the_bookmark_goes_after_the_paragraphs_properties_and_nothing_else_in_the_part_changes() -> None:
    body = p("Plain") + p("Styled", style="Heading1") + "<w:p/>" + p("After")
    original = docx(body).getvalue()

    marked = marked_copy(io.BytesIO(original))

    part = zipfile.ZipFile(io.BytesIO(marked.data)).read("word/document.xml").decode()
    assert part.count(f'w:name="{MARKER}') == 3  # the empty paragraph (raw index 2) is counted, not marked
    assert f'<w:p><w:bookmarkStart w:id="1" w:name="{MARKER}0"/><w:bookmarkEnd w:id="1"/><w:r>' in part
    assert f'</w:pPr><w:bookmarkStart w:id="2" w:name="{MARKER}1"/>' in part
    assert f'w:name="{MARKER}3"' in part and f'w:name="{MARKER}2"' not in part
    unmarked = re.sub(r"<w:bookmarkStart [^>]*/><w:bookmarkEnd [^>]*/>", "", part)
    assert unmarked == zipfile.ZipFile(io.BytesIO(original)).read("word/document.xml").decode()


def test_its_names_and_ids_never_collide_with_the_documents_own_bookmarks() -> None:
    existing = (
        f'<w:bookmarkStart w:id="907" w:name="{MARKER}0"/><w:bookmarkEnd w:id="907"/>'
        '<w:ins w:id="912" w:author="a"><w:r><w:t>new</w:t></w:r></w:ins>'
    )
    marked = marked_copy(docx(p("One", extra=existing) + p("Two")))

    assert marked.marker == "_yada1_p_"  # a document bookmark's name begins with _yada_p_
    part = zipfile.ZipFile(io.BytesIO(marked.data)).read("word/document.xml").decode()
    ids = [int(i) for i in re.findall(r'w:id="(\d+)"', part)]
    assert len(set(ids)) == len(ids) - 3  # each id twice (start, end), the document's insertion once
    assert min(int(i) for i in re.findall(r'<w:bookmarkStart w:id="(\d+)" w:name="_yada1', part)) == 913
    found, _, misplaced = _bookmarks(marked.data, marked.marker)
    assert (sorted(found), misplaced) == ([0, 1], 0)


@pytest.mark.parametrize(
    ("document", "prefix"),
    [
        (f'<x:document xmlns:x="{W[1:-1]}"><x:body><x:p><x:r><x:t>One</x:t></x:r></x:p></x:body></x:document>', "x:"),
        (f'<document xmlns="{W[1:-1]}"><body><p><r><t>One</t></r></p></body></document>', "yada:"),
    ],
)
def test_it_writes_bookmarks_in_the_parts_own_namespace_prefix(document: str, prefix: str) -> None:
    marked = marked_copy(docx(document=document))

    part = zipfile.ZipFile(io.BytesIO(marked.data)).read("word/document.xml").decode()
    assert f"<{prefix}bookmarkStart" in part
    assert _bookmarks(marked.data, marked.marker)[0] == {0: 0}


def test_a_main_part_not_in_an_ascii_compatible_encoding_cannot_be_marked() -> None:
    document = (
        f'<?xml version="1.0" encoding="UTF-16"?><w:document {NAMESPACES}><w:body>{p("One")}</w:body></w:document>'
    )
    package = docx(document="")
    files = {i.filename: zipfile.ZipFile(package).read(i.filename) for i in zipfile.ZipFile(package).infolist()}
    files["word/document.xml"] = document.encode("utf-16")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as target:
        for name, content in files.items():
            target.writestr(name, content)
    buffer.seek(0)

    with pytest.raises(ParseError, match="ASCII-compatible"):
        marked_copy(buffer)


def test_the_paragraphs_that_show_a_block_are_a_sections_heading_alone_and_none_for_furniture() -> None:
    blocks = _flat(DocxParser().parse(docx(BODY)).blocks)
    shown = {
        b.type: evidence_paragraphs(
            Block(document_id=DocumentId("d"), type=b.type, position=0, source_location=b.source_location)
        )
        for b in blocks
    }
    section = next(b for b in blocks if b.type is BlockType.SECTION)

    heading = section.source_location["heading_paragraph"]
    assert evidence_paragraphs(
        Block(document_id=DocumentId("d"), type=BlockType.SECTION, position=0, source_location=section.source_location)
    ) == (heading, heading)
    assert shown[BlockType.FURNITURE] is None
    assert shown[BlockType.TABLE] is not None


def _flat(blocks: list[ParsedBlock]) -> list[ParsedBlock]:
    return [found for block in blocks for found in (block, *_flat(block.children))]
