"""Navigation: finding blocks, moving through the tree in reading order, pages, the outline, and units.

The DOCX sample holds every kind of block (sections, body, a list, an image, a chart, a table, a table
of contents, furniture), so the same moves are checked whatever the blocks hold.
"""

from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import Any, BinaryIO, ClassVar

import pytest
from docx_samples import docx
from sqlalchemy import Engine, text

from yada.content import Content
from yada.ids import BlockId, DocumentId
from yada.models import Block, BlockType, SourceType
from yada.parsers import ParsedBlock, ParsedDocument
from yada.progress import Progress, no_progress
from yada.projection import PageRange
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.repositories.document_repository import DocumentNotFoundError, DocumentRepository
from yada.repositories.unit_repository import UnitRepository
from yada.services.document_service import DocumentService
from yada.services.navigation_service import NavigationService, OutlineSection, PagesNotAvailableError
from yada.services.unit_service import UnitService

GUIDE = (
    "# Guide\n\nIntro.\n\n### Deep\n\nSkipped a level.\n\n## Setup\n\n- one\n- two\n\n#\n\nUnder an empty heading.\n"
)


class Headings:
    """Stands in for a format's content reader and projector: every section's heading reads ``Heading``."""

    def read(self, stream: BinaryIO, blocks: Sequence[Block]) -> Iterator[Content]:
        return iter([Content(block.id, "text/plain", "Heading") for block in blocks])

    def project(self, block: Block, content: Content) -> str:
        return str(content.data)

    def pages(self, block: Block, content: Content) -> tuple[PageRange, ...]:
        return ()


class Library:
    def __init__(self, engine: Engine, tmp_path: Path) -> None:
        self.tmp_path = tmp_path
        self.engine = engine
        self.documents = self.document_service()
        self.navigation = NavigationService(self.documents, BlockRepository(engine))

    def document_service(self, parser: Any = None) -> DocumentService:
        storage = LocalDocumentStorage(self.tmp_path / "docs")
        repositories = (DocumentRepository(self.engine), BlockRepository(self.engine), storage)
        if parser is None:
            return DocumentService(*repositories)
        # A fake parser's locations are not in a real source: its sections' headings are read by stand-ins.
        return DocumentService(*repositories, lambda _: parser, lambda _: Headings(), lambda _: Headings())

    def add(self, name: str, data: bytes, parser: Any = None) -> DocumentId:
        source = self.tmp_path / name
        source.write_bytes(data)
        documents = self.document_service(parser)
        document_id = documents.ingest(str(source), SourceType.FILE)
        documents.parse(document_id)
        return document_id


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def types(blocks: list[Any]) -> list[BlockType]:
    return [block.type for block in blocks]


@pytest.mark.parametrize("name", ["guide.md", "report.docx"])
def test_next_and_previous_follow_reading_order_exactly(library: Library, name: str) -> None:
    data = GUIDE.encode() if name.endswith(".md") else docx().getvalue()
    document_id = library.add(name, data)
    walked = list(library.documents.walk(document_id))
    navigation = library.navigation

    def follow(step: Callable[[BlockId], Block | None], start: Block) -> list[Block]:
        visited: list[Block] = [start]
        while (following := step(visited[-1].id)) is not None:
            visited.append(following)
        return visited

    forwards = follow(navigation.next, walked[0])
    backwards = follow(navigation.previous, walked[-1])

    assert [b.id for b in forwards] == [b.id for b in walked]
    assert [b.id for b in backwards] == [b.id for b in reversed(walked)]


def test_parents_children_siblings_and_ancestors_work_for_every_kind_of_block(library: Library) -> None:
    document_id = library.add("report.docx", docx().getvalue())
    navigation = library.navigation
    report, intro, chapter, *furniture = navigation.top_level(document_id)
    detail = navigation.children(intro.id)[-1]
    image, chart, table = navigation.children(detail.id)

    assert (report.type, intro.type, chapter.type) == (BlockType.BODY, BlockType.SECTION, BlockType.SECTION)
    assert types(furniture) == [BlockType.FURNITURE] * len(furniture)
    assert types(navigation.children(intro.id)) == [BlockType.BODY, BlockType.BODY, BlockType.SECTION]
    assert (image.type, chart.type, table.type) == (BlockType.IMAGE, BlockType.CHART, BlockType.TABLE)
    assert navigation.parent(table.id) == detail and navigation.parent(intro.id) is None
    assert navigation.ancestors(table.id) == [intro, detail]
    assert navigation.next_sibling(image.id) == chart and navigation.previous_sibling(chart.id) == image
    assert navigation.previous_sibling(image.id) is None and navigation.next_sibling(table.id) is None
    assert navigation.next(table.id) == chapter  # past the end of its section, into the next one
    assert navigation.children(table.id) == []
    assert table.source_location == {"part": "word/document.xml", "start_paragraph": 9, "end_paragraph": 10}


def test_blocks_are_found_by_id_in_the_order_asked(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    first, second, *_ = library.documents.walk(document_id)

    assert library.navigation.get_blocks([second.id, first.id]) == [second, first]
    assert library.navigation.get_block(first.id) == first
    with pytest.raises(BlockNotFoundError, match="'nope', 'gone'"):
        library.navigation.get_blocks([first.id, BlockId("nope"), BlockId("gone")])
    with pytest.raises(DocumentNotFoundError):
        library.navigation.top_level(DocumentId("missing"))


def flatten(sections: tuple[OutlineSection, ...], depth: int = 0) -> list[tuple[int, str | None]]:
    return [item for s in sections for item in [(depth, s.heading), *flatten(s.subsections, depth + 1)]]


def test_the_outline_is_the_section_tree_with_its_headings(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())

    outline = library.navigation.outline(document_id)

    assert flatten(outline) == [(0, "Guide"), (1, "Deep"), (1, "Setup"), (0, "")]
    assert outline[0].block.type is BlockType.SECTION
    assert outline[0].subsections[0].block.source_location["start_line"] == 5


def test_a_docx_outline_leaves_out_headings_that_are_not_sections(library: Library) -> None:
    document_id = library.add("report.docx", docx().getvalue())

    assert flatten(library.navigation.outline(document_id)) == [(0, "Intro"), (1, "Detail"), (0, "Chapter two")]


def test_the_outline_is_read_from_the_stored_headings_never_the_source(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    for stored in (library.tmp_path / "docs").rglob("*"):  # the source is gone
        if stored.is_file():
            stored.unlink()
    deep = library.navigation.outline(document_id)[0].subsections[0].block
    with library.engine.begin() as connection:  # a heading not known (parsed before headings were stored)
        connection.execute(text("update blocks set heading = null where id = :id"), {"id": deep.id})

    assert flatten(library.navigation.outline(document_id)) == [(0, "Guide"), (1, None), (1, "Setup"), (0, "")]


class Nested:
    """A parser putting a section inside a block that is not a section (no format does yet)."""

    retrievable: ClassVar[frozenset[BlockType]] = frozenset()

    def parse(self, stream: BinaryIO, progress: Progress = no_progress) -> ParsedDocument:
        def section(*children: ParsedBlock) -> ParsedBlock:
            return ParsedBlock(BlockType.SECTION, {}, list(children))

        quote = ParsedBlock(BlockType.BODY, {}, [section()])
        return ParsedDocument({}, [section(section(), quote, section()), section()])


def test_a_section_inside_another_block_is_placed_under_its_nearest_enclosing_section(library: Library) -> None:
    document_id = library.add("nested.md", b"", parser=Nested())

    outline = library.navigation.outline(document_id)

    assert [(depth, heading) for depth, heading in flatten(outline)] == [
        (0, "Heading"),
        (1, "Heading"),
        (1, "Heading"),  # inside the body block: under the section enclosing it, in reading order
        (1, "Heading"),
        (0, "Heading"),
    ]
    quoted = outline[0].subsections[1].block
    assert library.navigation.get_block(quoted.parent_id).type is BlockType.BODY  # type: ignore[arg-type]


def test_a_documents_blocks_are_counted_by_type(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())

    walked = Counter(block.type for block in library.documents.walk(document_id))
    assert library.navigation.type_counts(document_id) == walked == {BlockType.SECTION: 4, BlockType.BODY: 4}
    with pytest.raises(DocumentNotFoundError):
        library.navigation.type_counts(DocumentId("missing"))


class Paged:
    """A parser giving a fixed tree with page locations, as the PDF parser records them."""

    retrievable: ClassVar[frozenset[BlockType]] = frozenset()

    def parse(self, stream: BinaryIO, progress: Progress = no_progress) -> ParsedDocument:
        def at(first: int, last: int, **extra: Any) -> dict[str, Any]:
            return {"start_page": first, "end_page": last, **extra}

        section = ParsedBlock(
            BlockType.SECTION,
            at(1, 3, fragments=[[1, 0, 0, 9]]),  # its heading is on page 1; its content runs to page 3
            [
                ParsedBlock(BlockType.BODY, at(1, 2)),  # runs over a page break
                ParsedBlock(BlockType.TABLE, at(2, 2)),
                ParsedBlock(BlockType.IMAGE, at(3, 3)),
            ],
        )
        return ParsedDocument({}, [ParsedBlock(BlockType.BODY, at(0, 0)), section], pages=4)


def test_blocks_are_found_by_the_page_their_own_content_is_on(library: Library) -> None:
    document_id = library.add("paper.pdf", b"%PDF", parser=Paged())
    navigation = library.navigation

    assert [types(navigation.blocks_on_page(document_id, page)) for page in range(4)] == [
        [BlockType.BODY],
        [BlockType.SECTION, BlockType.BODY],
        [BlockType.BODY, BlockType.TABLE],  # the section is not on page 2: its heading is on page 1
        [BlockType.IMAGE],
    ]
    with pytest.raises(PagesNotAvailableError, match="pages 0 to 3, not 4"):
        navigation.blocks_on_page(document_id, 4)
    with pytest.raises(PagesNotAvailableError, match="from 0"):
        navigation.blocks_on_page(document_id, -1)


def test_a_document_without_pages_has_no_blocks_by_page(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())

    with pytest.raises(PagesNotAvailableError, match="records no source pages"):
        library.navigation.blocks_on_page(document_id, 0)


def test_a_retrieved_unit_leads_to_its_blocks_and_sections(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    units = UnitService(library.documents, UnitRepository(library.engine)).build(document_id)
    unit = next(u for u in units if u.text.startswith("Setup"))

    location = library.navigation.locate_unit(unit)

    assert location.document.id == document_id
    assert [b.id for b in location.blocks] == list(unit.block_ids)
    assert types(list(location.blocks)) == [BlockType.SECTION, BlockType.BODY]
    assert [b.id for b in location.sections] == list(unit.section_ids)
    assert location.scope is not None and location.scope.id == unit.section_ids[-1]
    assert library.navigation.parent(location.blocks[-1].id) == location.scope  # and on from there


def test_a_unit_whose_blocks_are_gone_cannot_be_located(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    unit = UnitService(library.documents, UnitRepository(library.engine)).build(document_id)[0]
    stale = type(unit)(**{**{f: getattr(unit, f) for f in unit.__slots__}, "section_ids": (BlockId("gone"),)})

    with pytest.raises(BlockNotFoundError, match="gone"):
        library.navigation.locate_unit(stale)
