"""Bounded, resumable reads: whatever the limits and mode, the pages of a read put together are
exactly the content of the block or section read, in reading order, with nothing repeated or
skipped. Readable text is the projectors' text for sections and body blocks; other blocks and the
source mode are the content as retrieved."""

import base64
import json
from pathlib import Path
from typing import Any

import pytest
from docx_samples import docx
from sqlalchemy import Engine

from yada.content import Content
from yada.ids import BlockId, DocumentId
from yada.models import Block, BlockType, FileType, SourceType
from yada.projection import PROJECTED, PageRange, create_text_projector
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.services.document_service import DocumentService
from yada.services.navigation_service import NavigationService, OutlineSection
from yada.services.reading_service import (
    BlockContent,
    ContentPage,
    InvalidCursorError,
    InvalidReadError,
    ReadingService,
    ReadLimits,
    ReadMode,
)

GUIDE = (
    "# Guide\n\nIntro paragraph.\n\n## Install\n\nRun the installer.\n\n### Linux\n\nUse the package.\n\n"
    "### Mac\n\nUse the bundle, which is the longest paragraph of the whole guide by some way.\n\n"
    "## Use\n\nOpen it.\n\n```sh\nyada read\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n# Appendix\n\nNotes.\n"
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


def read_all(
    reading: ReadingService, block_id: BlockId, size: int, blocks: int, mode: ReadMode = ReadMode.TEXT
) -> list[ContentPage]:
    pages = [reading.read(block_id, size, blocks, mode)]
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


def expected_content(library: Library, root: Block, mode: ReadMode) -> list[tuple[BlockId, str | bytes | None]]:
    """What a read of ``root`` should put together to: its blocks in reading order, each block's
    content as retrieved, or, for readable text, projected for sections and body blocks."""
    blocks = list(library.documents.walk_subtree(root.id))
    file_type = library.documents.get_document(root.document_id).file_type
    projector = create_text_projector(file_type)
    expected: list[tuple[BlockId, str | bytes | None]] = []
    for block, content in zip(blocks, library.documents.get_contents(blocks), strict=True):
        readable = mode is ReadMode.TEXT and block.type in PROJECTED and content.data is not None
        expected.append((block.id, projector.project(block, content) if readable else content.data))
    return expected


@pytest.mark.parametrize("mode", list(ReadMode))
@pytest.mark.parametrize("name", ["guide.md", "report.docx"])
@pytest.mark.parametrize(("size", "blocks"), [(1, 50), (7, 2), (40, 1), (100, 3), (100_000, 1000)])
def test_the_pages_of_a_document_section_read_are_its_whole_content_in_order(
    library: Library, name: str, size: int, blocks: int, mode: ReadMode
) -> None:
    document_id = library.add(name, GUIDE.encode() if name.endswith(".md") else docx().getvalue())
    section = library.navigation.top_level(document_id)[0 if name.endswith(".md") else 1]

    pages = [library.reading.read(section.id, size, blocks, mode)]
    while (cursor := pages[-1].cursor) is not None:
        pages.append(library.reading.resume(cursor, size, blocks))  # in the read's mode

    assert section.type is BlockType.SECTION
    assert reassemble(pages) == expected_content(library, section, mode)
    for page in pages:
        assert page.size == sum(len(i.data or "") for i in page.contents) <= size
        assert 1 <= len(page.contents) <= blocks
        assert page.root == section and page.mode is mode
    assert [p.done for p in pages] == [False] * (len(pages) - 1) + [True]


def test_a_section_read_includes_nested_subsections_and_stops_at_the_section_end(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    install = library.section(document_id, "Install")

    (page,) = read_all(library.reading, install.id, 1000, 50)

    assert [(i.depth, i.block.type, i.data) for i in page.contents] == [
        (0, BlockType.SECTION, "Install"),
        (1, BlockType.BODY, "Run the installer."),
        (1, BlockType.SECTION, "Linux"),
        (2, BlockType.BODY, "Use the package."),
        (1, BlockType.SECTION, "Mac"),
        (2, BlockType.BODY, "Use the bundle, which is the longest paragraph of the whole guide by some way."),
    ]  # "## Use" is the next section: not read
    assert page.done and page.document.id == document_id


def test_readable_text_is_the_default_and_the_source_stays_available(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    use = library.section(document_id, "Use")

    (text,) = read_all(library.reading, use.id, 1000, 50)
    (source,) = read_all(library.reading, use.id, 1000, 50, ReadMode.SOURCE)

    assert [(i.block.type, i.form, i.media_type, i.data) for i in text.contents] == [
        (BlockType.SECTION, ReadMode.TEXT, "text/plain", "Use"),
        (BlockType.BODY, ReadMode.TEXT, "text/plain", "Open it."),
        (BlockType.CODE, ReadMode.SOURCE, "text/markdown", "```sh\nyada read\n```\n"),  # unchanged for now
        (BlockType.TABLE, ReadMode.SOURCE, "text/markdown", "| a | b |\n|---|---|\n| 1 | 2 |\n"),
    ]
    assert [(i.form, i.media_type, i.data) for i in source.contents] == [
        (ReadMode.SOURCE, "text/markdown", "## Use\n"),
        (ReadMode.SOURCE, "text/markdown", "Open it.\n"),
        (ReadMode.SOURCE, "text/markdown", "```sh\nyada read\n```\n"),
        (ReadMode.SOURCE, "text/markdown", "| a | b |\n|---|---|\n| 1 | 2 |\n"),
    ]
    assert [i.block for i in text.contents] == [i.block for i in source.contents]  # the same blocks, as stored
    assert (text.mode, source.mode) == (ReadMode.TEXT, ReadMode.SOURCE)


def test_blocks_that_fit_the_limit_are_never_split_and_larger_ones_are_split_across_pages(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    install = library.section(document_id, "Install")

    pages = [library.reading.read(install.id, size=30, blocks=50, mode=ReadMode.SOURCE)]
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


def test_a_text_read_split_inside_a_block_resumes_in_the_text(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    install = library.section(document_id, "Install")

    pages = [library.reading.read(install.id, size=20)]
    while (cursor := pages[-1].cursor) is not None:
        pages.append(library.reading.resume(cursor, size=20))
    parts = [[(i.data, i.offset) for i in page.contents] for page in pages]

    assert parts == [
        [("Install", 0)],  # with "Run the installer." it would be 25
        [("Run the installer.", 0)],
        [("Linux", 0)],
        [("Use the package.", 0), ("Mac", 0), ("U", 0)],  # too long for any page: it fills this one
        [("se the bundle, which", 1)],  # offsets count the readable text, not the source
        [(" is the longest para", 21)],
        [("graph of the whole g", 41)],
        [("uide by some way.", 61)],
    ]
    assert all(item.form is ReadMode.TEXT for page in pages for item in page.contents)


class PagedProjector:
    """Projects each block's content as it is and says its text spans two pages, as PDF's does."""

    def project(self, block: Block, content: Content) -> str:
        return str(content.data).strip()

    def pages(self, block: Block, content: Content) -> tuple[PageRange, ...]:
        text = self.project(block, content)
        return (PageRange(0, len(text) // 2, 4), PageRange(len(text) // 2, len(text), 5))


def test_readable_text_says_which_pages_its_parts_come_from(library: Library) -> None:
    def projectors(file_type: FileType) -> Any:
        return PagedProjector()

    reading = ReadingService(library.documents, library.navigation, ReadLimits(1000, 50), projectors)
    document_id = library.add("guide.md", GUIDE.encode())
    body = next(b for b in library.documents.walk(document_id) if b.type is BlockType.BODY)

    (item,) = reading.read(body.id).contents

    assert (item.data, item.metadata) == ("Intro paragraph.", {"pages": [(0, 8, 4), (8, 16, 5)]})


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
    assert table.form is ReadMode.SOURCE and table.complete  # DOCX tables are read as their XML, for now
    assert image.data is None and image.size == 0 and image.complete  # not retrievable yet: keeps its place


def test_a_block_that_is_not_a_section_is_read_alone(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    body = next(b for b in library.documents.walk(document_id) if b.type is BlockType.BODY)

    (page,) = read_all(library.reading, body.id, 1000, 50)

    assert [(i.block, i.data) for i in page.contents] == [(body, "Intro paragraph.")]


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
        (cursor_with(cursor, m="html"), "malformed"),  # a mode YADA does not read in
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


def test_a_read_on_continues_past_its_section_to_the_end_of_the_document(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    linux = library.section(document_id, "Linux")

    pages = [library.reading.read_on(linux.id, size=40)]
    while (cursor := pages[-1].cursor) is not None:
        pages.append(library.reading.resume(cursor, size=40))
        assert len(pages) < 50

    items = [item for page in pages for item in page.contents]
    walked = list(library.documents.walk(document_id))
    start = [b.id for b in walked].index(linux.id)
    assert [i.block.id for i in reassemble_on(items)] == [b.id for b in walked[start:]]  # Linux on, every block once
    depths = {i.block.id: i.depth for i in items}
    assert depths[linux.id] == 2 and depths[library.section(document_id, "Appendix").id] == 0  # document depths
    assert all(page.through for page in pages) and pages[-1].done


def test_a_read_on_can_enter_its_first_block_part_way_and_go_on_in_order(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    linux = library.section(document_id, "Linux")
    body = library.navigation.children(linux.id)[0]
    whole = library.reading.read_on(body.id, size=1000)
    text = whole.contents[0].data
    assert isinstance(text, str) and len(text) > 5

    entered = library.reading.read_on(body.id, size=1000, offset=5)

    first = entered.contents[0]
    assert first.block.id == body.id and first.offset == 5 and first.data == text[5:] and not first.complete
    assert [i.block.id for i in entered.contents[1:]] == [i.block.id for i in whole.contents[1:]]  # then on in order
    with pytest.raises(InvalidReadError, match="negative"):
        library.reading.read_on(body.id, offset=-1)
    with pytest.raises(InvalidCursorError, match="past"):
        library.reading.read_on(body.id, offset=len(text) + 1)


def test_texts_are_blocks_own_content_read_once(library: Library) -> None:
    document_id = library.add("guide.md", GUIDE.encode())
    install = library.section(document_id, "Install")
    body = library.navigation.children(install.id)[0]

    assert library.reading.texts([install, body]) == ["Install", "Run the installer."]
    assert library.reading.texts([]) == []


def reassemble_on(items: list[BlockContent]) -> list[BlockContent]:
    """Each block once, in order: the first part of any block split across pages."""
    seen: list[BlockContent] = []
    for item in items:
        if item.offset == 0:
            seen.append(item)
    return seen
