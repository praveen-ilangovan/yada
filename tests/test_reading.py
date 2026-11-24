"""Bounded, resumable reads: whatever the limits, the pages of a read put together are exactly the
content of the block or section read, in reading order, with nothing repeated or skipped."""

import base64
import json
from pathlib import Path

import pytest
from docx_samples import docx
from sqlalchemy import Engine

from yada.ids import BlockId, DocumentId
from yada.models import Block, BlockType, SourceType
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.services.document_service import DocumentService
from yada.services.navigation_service import NavigationService, OutlineSection
from yada.services.reading_service import (
    ContentPage,
    InvalidCursorError,
    InvalidReadError,
    ReadingService,
    ReadLimits,
)

GUIDE = (
    "# Guide\n\nIntro paragraph.\n\n## Install\n\nRun the installer.\n\n### Linux\n\nUse the package.\n\n"
    "### Mac\n\nUse the bundle, which is the longest paragraph of the whole guide by some way.\n\n"
    "## Use\n\nOpen it.\n\n# Appendix\n\nNotes.\n"
)


class Library:
    def __init__(self, engine: Engine, tmp_path: Path) -> None:
        storage = LocalDocumentStorage(tmp_path / "docs")
        self.tmp_path = tmp_path
        self.documents = DocumentService(DocumentRepository(engine), BlockRepository(engine), storage)
        self.navigation = NavigationService(self.documents, BlockRepository(engine))
        self.reading = ReadingService(self.documents, self.navigation, ReadLimits(size=1000, blocks=50))

    def add(self, name: str, data: bytes) -> DocumentId:
        source = self.tmp_path / name
        source.write_bytes(data)
        document_id = self.documents.ingest(str(source), SourceType.FILE)
        self.documents.parse(document_id)
        return document_id

    def section(self, document_id: DocumentId, heading: str) -> Block:
        return next(s.block for s in _flat(self.navigation.outline(document_id)) if s.heading == heading)


def _flat(sections: tuple[OutlineSection, ...]) -> list[OutlineSection]:
    return [item for s in sections for item in [s, *_flat(s.subsections)]]


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def read_all(reading: ReadingService, block_id: BlockId, size: int, blocks: int) -> list[ContentPage]:
    pages = [reading.read(block_id, size, blocks)]
    while (cursor := pages[-1].cursor) is not None:
        pages.append(reading.resume(cursor))  # the limits of later pages default to the service's
        assert len(pages) < 1000
    return pages


def reassemble(pages: list[ContentPage]) -> list[tuple[BlockId, str | bytes | None]]:
    """Each block once, in order, with its content put back together from its parts."""
    whole: list[tuple[BlockId, str | bytes | None]] = []
    for item in (item for page in pages for item in page.contents):
        if whole and whole[-1][0] == item.block.id and item.offset:
            previous = whole[-1][1]
            assert previous is not None and type(previous) is type(item.data)  # text or binary, as stored
            assert len(previous) == item.offset  # nothing skipped or repeated
            whole[-1] = (item.block.id, previous + item.data)  # type: ignore[operator]
        else:
            assert item.offset == 0
            whole.append((item.block.id, item.data))
    return whole


@pytest.mark.parametrize("name", ["guide.md", "report.docx"])
@pytest.mark.parametrize(("size", "blocks"), [(1, 50), (7, 2), (40, 1), (100, 3), (100_000, 1000)])
def test_the_pages_of_a_document_section_read_are_its_whole_content_in_order(
    library: Library, name: str, size: int, blocks: int
) -> None:
    document_id = library.add(name, GUIDE.encode() if name.endswith(".md") else docx().getvalue())
    section = library.navigation.top_level(document_id)[0 if name.endswith(".md") else 1]
    expected = list(library.documents.walk_subtree(section.id))
    contents = library.documents.get_contents(expected)

    pages = [library.reading.read(section.id, size, blocks)]
    while (cursor := pages[-1].cursor) is not None:
        pages.append(library.reading.resume(cursor, size, blocks))

    assert section.type is BlockType.SECTION
    assert reassemble(pages) == [(b.id, c.data) for b, c in zip(expected, contents, strict=True)]
    for page in pages:
        assert page.size == sum(len(i.data or "") for i in page.contents) <= size
        assert 1 <= len(page.contents) <= blocks
        assert page.root == section
    assert [p.done for p in pages] == [False] * (len(pages) - 1) + [True]


def test_a_section_read_includes_nested_subsections_and_stops_at_the_section_end(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    install = library.section(document_id, "Install")

    (page,) = read_all(library.reading, install.id, 1000, 50)

    assert [(i.depth, i.block.type, i.data) for i in page.contents] == [
        (0, BlockType.SECTION, "## Install\n"),
        (1, BlockType.BODY, "Run the installer.\n"),
        (1, BlockType.SECTION, "### Linux\n"),
        (2, BlockType.BODY, "Use the package.\n"),
        (1, BlockType.SECTION, "### Mac\n"),
        (2, BlockType.BODY, "Use the bundle, which is the longest paragraph of the whole guide by some way.\n"),
    ]  # "## Use" is the next section: not read
    assert page.done and page.document.id == document_id


def test_blocks_that_fit_the_limit_are_never_split_and_larger_ones_are_split_across_pages(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    install = library.section(document_id, "Install")

    pages = [library.reading.read(install.id, size=30, blocks=50)]
    while (cursor := pages[-1].cursor) is not None:
        pages.append(library.reading.resume(cursor, size=30))

    parts = [[(i.data, i.offset, i.complete, i.continues) for i in page.contents] for page in pages]
    assert parts == [
        [("## Install\n", 0, True, False), ("Run the installer.\n", 0, True, False)],  # exactly 30
        [("### Linux\n", 0, True, False), ("Use the package.\n", 0, True, False)],  # "### Mac" waits
        [("### Mac\n", 0, True, False), ("Use the bundle, which ", 0, False, True)],  # too long for any page
        [("is the longest paragraph of th", 22, False, True)],
        [("e whole guide by some way.\n", 52, False, False)],
    ]


def test_a_read_resumed_deep_in_a_section_keeps_the_depths_and_provenance(library: Library) -> None:
    document_id = library.add("report.docx", docx().getvalue())
    intro = library.navigation.top_level(document_id)[1]

    pages = read_all(library.reading, intro.id, 100_000, 1)  # one block a page: every page resumes
    items = [item for page in pages for item in page.contents]

    for item in items:
        stored = library.navigation.get_block(item.block.id)
        assert item.block == stored  # type, parent, position, source location and assets as stored
        assert item.depth == len(library.navigation.ancestors(item.block.id))  # the section is top-level
    image, chart, table = (i for i in items if i.block.type in {BlockType.IMAGE, BlockType.CHART, BlockType.TABLE})
    assert (image.depth, chart.depth, table.depth) == (2, 2, 2)
    assert table.media_type is not None and table.complete  # DOCX tables are read as their XML
    assert image.data is None and image.size == 0 and image.complete  # not retrievable yet: keeps its place


def test_a_block_that_is_not_a_section_is_read_alone(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    body = next(b for b in library.documents.walk(document_id) if b.type is BlockType.BODY)

    (page,) = read_all(library.reading, body.id, 1000, 50)

    assert [(i.block, i.data) for i in page.contents] == [(body, "Intro paragraph.\n")]


def test_the_default_limits_apply_unless_a_request_sets_its_own(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    guide = library.navigation.top_level(document_id)[0]
    reading = ReadingService(library.documents, library.navigation, ReadLimits(size=1000, blocks=2))

    assert len(reading.read(guide.id).contents) == 2
    assert len(reading.read(guide.id, blocks=5).contents) == 5
    with pytest.raises(InvalidReadError, match="positive"):
        reading.read(guide.id, size=0)
    with pytest.raises(BlockNotFoundError):
        reading.read(BlockId("missing"))


def cursor_with(cursor: str, **changes: object) -> str:
    raw = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
    return base64.urlsafe_b64encode(json.dumps({**raw, **changes}).encode()).decode()


def test_a_cursor_that_does_not_fit_its_read_is_refused(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    install, use = library.section(document_id, "Install"), library.section(document_id, "Use")
    cursor = library.reading.read(install.id, size=30).cursor
    assert cursor is not None

    for bad, reason in [
        ("not a cursor", "malformed"),
        (cursor_with(cursor, v=99), "malformed"),
        (cursor_with(cursor, b="gone"), "no longer fits"),
        (cursor_with(cursor, b=use.id), "not in the read"),  # outside the section read
        (cursor_with(cursor, o=10_000), "past block"),
    ]:
        with pytest.raises(InvalidCursorError, match=reason):
            library.reading.resume(bad)


def test_after_is_the_block_past_a_section_and_its_subsections(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    navigation = library.navigation

    after_install = navigation.after(library.section(document_id, "Install").id)
    after_guide = navigation.after(library.section(document_id, "Guide").id)

    assert after_install == library.section(document_id, "Use")
    assert after_guide == library.section(document_id, "Appendix")
    assert navigation.after(library.section(document_id, "Appendix").id) is None


def test_contents_are_only_read_for_blocks_of_one_document(library: Library) -> None:
    first = library.add("guide.md", GUIDE.encode())
    second = library.add("other.md", GUIDE.encode())
    blocks = [library.navigation.top_level(first)[0], library.navigation.top_level(second)[0]]

    with pytest.raises(ValueError, match="one document"):
        library.documents.get_contents(blocks)
    assert library.documents.get_contents([]) == []
