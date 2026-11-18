"""DocumentService ingestion and parsing, with real local storage and a migrated database."""

import io
import os
from collections import defaultdict
from pathlib import Path
from typing import Any, BinaryIO, ClassVar

import pytest
from docx_samples import docx
from sqlalchemy import Engine, text
from sqlmodel import Session, select

from yada.content import Content, ContentUnavailableError
from yada.ids import BlockId, DocumentId
from yada.models import Block, BlockType, FileType, SourceType
from yada.parsers import ParsedBlock, ParsedDocument, retrievable_block_types
from yada.providers.parsers.docx import DocxParser
from yada.providers.parsers.markdown import MarkdownParser
from yada.providers.parsers.markdown.content import MarkdownContentReader
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.repositories.document_repository import DocumentNotFoundError, DocumentRepository
from yada.services.document_service import (
    DocumentAlreadyParsedError,
    DocumentService,
    InvalidSourceError,
    UnsupportedFileTypeError,
)


@pytest.fixture
def storage(tmp_path: Path) -> LocalDocumentStorage:
    return LocalDocumentStorage(tmp_path / "documents")


@pytest.fixture
def repository(engine: Engine) -> DocumentRepository:
    return DocumentRepository(engine)


@pytest.fixture
def service(repository: DocumentRepository, engine: Engine, storage: LocalDocumentStorage) -> DocumentService:
    return DocumentService(repository, BlockRepository(engine), storage)


def test_ingesting_a_file_stores_it_and_records_the_document(
    service: DocumentService, repository: DocumentRepository, storage: LocalDocumentStorage, tmp_path: Path
) -> None:
    source = tmp_path / "My Papers" / "Report.PDF"
    source.parent.mkdir()
    source.write_bytes(b"%PDF-1.7 " + os.urandom(1000))

    document_id = service.ingest(str(source), SourceType.FILE)

    document = repository.get(document_id)
    assert document.storage_id != document.id
    assert document.source_type is SourceType.FILE
    assert document.location == str(source)
    assert document.file_type is FileType.PDF  # from the extension, ignoring case
    with storage.get(document.storage_id) as stored:
        assert stored.read() == source.read_bytes()


@pytest.mark.parametrize(
    ("name", "error"),
    [("missing.pdf", InvalidSourceError), ("folder.pdf", InvalidSourceError), ("notes.txt", UnsupportedFileTypeError)],
    ids=["missing", "directory", "unsupported-type"],
)
def test_rejected_source_leaves_nothing_behind(
    service: DocumentService,
    storage: LocalDocumentStorage,
    engine: Engine,
    tmp_path: Path,
    name: str,
    error: type[Exception],
) -> None:
    (tmp_path / "folder.pdf").mkdir()
    (tmp_path / "notes.txt").write_text("plain text")

    with pytest.raises(error):
        service.ingest(str(tmp_path / name), SourceType.FILE)

    assert not storage.root.exists()  # nothing stored
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM documents")).scalar() == 0  # nothing recorded


NOTES = b"""---
title: Notes
---
Intro.

# Setup

- install
- configure

## Details

| key | value |
|-----|-------|
| a   | 1     |

# Usage

```python
run()
```

See the note[^1].

[^1]: A footnote.
"""


def parsed_tree(blocks: list[ParsedBlock]) -> list[tuple[Any, ...]]:
    return [(block.type, block.source_location, parsed_tree(block.children)) for block in blocks]


def stored_tree(engine: Engine, document_id: DocumentId) -> list[tuple[Any, ...]]:
    """The document's stored blocks as a tree, checking that sibling positions are 0, 1, 2, ..."""
    with Session(engine) as session:
        rows = session.exec(select(Block).where(Block.document_id == document_id)).all()
    children: dict[BlockId | None, list[Block]] = defaultdict(list)
    for row in rows:
        children[row.parent_id].append(row)

    def build(parent_id: BlockId | None) -> list[tuple[Any, ...]]:
        siblings = sorted(children[parent_id], key=lambda row: row.position)
        assert [row.position for row in siblings] == list(range(len(siblings)))
        return [(row.type, row.source_location, build(row.id)) for row in siblings]

    return build(None)


def ingest_markdown(service: DocumentService, tmp_path: Path, content: bytes) -> DocumentId:
    source = tmp_path / "notes.md"
    source.write_bytes(content)
    return service.ingest(str(source), SourceType.FILE)


def test_parse_stores_the_extracted_block_tree(service: DocumentService, engine: Engine, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, NOTES)

    stored = service.parse(document_id)

    expected = parsed_tree(MarkdownParser().parse(io.BytesIO(NOTES)).blocks)
    assert stored_tree(engine, document_id) == expected  # same hierarchy, order, types and source locations
    assert len(stored) == 9
    assert [block.type.value for block in stored if block.parent_id is None] == [
        "body",
        "section",
        "section",
        "furniture",
    ]


def test_parse_stores_docx_blocks(service: DocumentService, engine: Engine, tmp_path: Path) -> None:
    package = docx().getvalue()  # every DOCX block type: sections, list, image, chart, table, contents, furniture
    source = tmp_path / "guide.docx"
    source.write_bytes(package)
    document_id = service.ingest(str(source), SourceType.FILE)

    stored = service.parse(document_id)

    assert stored_tree(engine, document_id) == parsed_tree(DocxParser().parse(io.BytesIO(package)).blocks)
    assert {block.type.value for block in stored} == {
        "section", "body", "image", "chart", "table", "contents", "furniture"
    }  # fmt: skip


def test_parse_uses_the_stored_copy(service: DocumentService, engine: Engine, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, b"# Stored\n\nText.\n")
    (tmp_path / "notes.md").write_bytes(b"Edited later.\n")

    service.parse(document_id)

    assert [(block_type.value, len(children)) for block_type, _, children in stored_tree(engine, document_id)] == [
        ("section", 1)
    ]


def test_document_is_parsed_only_once(service: DocumentService, engine: Engine, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, NOTES)
    service.parse(document_id)

    with pytest.raises(DocumentAlreadyParsedError):
        service.parse(document_id)

    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM blocks")).scalar() == 9


def preorder(blocks: list[ParsedBlock], depth: int = 0) -> list[tuple[Any, ...]]:
    """``(depth, type, source location)`` for every parsed block, each before its children."""
    return [
        row
        for block in blocks
        for row in [(depth, block.type, block.source_location), *preorder(block.children, depth + 1)]
    ]


def test_walk_yields_the_stored_blocks_in_reading_order(service: DocumentService, tmp_path: Path) -> None:
    source = NOTES + b"\n![diagram](diagram.png)\n"  # an image: stored and walked, though not retrievable
    document_id = ingest_markdown(service, tmp_path, source)
    service.parse(document_id)

    walked = list(service.walk(document_id))

    depths: dict[BlockId | None, int] = {None: -1}
    for block in walked:  # every parent is walked before its children
        depths[block.id] = depths[block.parent_id] + 1
    assert [(depths[b.id], b.type, b.source_location) for b in walked] == preorder(
        MarkdownParser().parse(io.BytesIO(source)).blocks
    )  # nested sections included, footnotes last
    # Blocks are stored and walked whether or not their content is retrievable.
    assert BlockType.IMAGE in {b.type for b in walked} - retrievable_block_types(FileType.MD)


def test_walk_and_get_block_report_missing_ids(service: DocumentService, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, b"# Only\n")
    assert list(service.walk(document_id)) == []  # not parsed yet

    (block,) = service.parse(document_id)
    assert service.get_block(block.id) == block
    with pytest.raises(BlockNotFoundError):
        service.get_block(BlockId("missing"))
    with pytest.raises(DocumentNotFoundError):
        service.walk(DocumentId("missing"))  # raised when called, not when first iterated


def test_walk_subtree_yields_a_block_and_its_descendants(service: DocumentService, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, NOTES)
    service.parse(document_id)
    walked = list(service.walk(document_id))
    section = next(b for b in walked if b.type is BlockType.SECTION)
    later = walked.index(next(b for b in walked[walked.index(section) + 1 :] if b.parent_id == section.parent_id))

    assert list(service.walk_subtree(section.id)) == walked[walked.index(section) : later]  # nested sections too
    assert list(service.walk_subtree(walked[-1].id)) == [walked[-1]]  # a leaf: just itself
    with pytest.raises(BlockNotFoundError):
        service.walk_subtree(BlockId("missing"))


class CountingStorage(LocalDocumentStorage):
    """Local storage that counts how often stored sources are read."""

    reads = 0

    def get(self, storage_id: str) -> BinaryIO:
        self.reads += 1
        return super().get(storage_id)


GUIDE_CRLF = (
    b"# Guide\r\n\r\nIntro\r\nover two lines.\r\n\r\n## Setup\r\n\r\n- one\r\n- two\r\n\r\n"
    b"![diagram](diagram.png)\r\n\r\n| a |\r\n|---|\r\n| 1 |\r\n\r\n# Usage\r\n\r\n```sh\r\nrun\r\n```"
)  # no final line ending


def test_get_content_of_a_section_is_its_heading_then_its_descendants_exactly(
    engine: Engine, repository: DocumentRepository, tmp_path: Path
) -> None:
    storage = CountingStorage(tmp_path / "documents")
    service = DocumentService(repository, BlockRepository(engine), storage)
    document_id = ingest_markdown(service, tmp_path, GUIDE_CRLF)
    service.parse(document_id)
    guide, *_, usage, code = list(service.walk(document_id))
    storage.reads = 0

    contents = list(service.get_content(guide.id))

    assert storage.reads == 1  # the source is read once for the whole section
    assert [c.block_id for c in contents] == [b.id for b in service.walk_subtree(guide.id)]  # positions kept
    assert [(c.media_type, c.data) for c in contents] == [
        ("text/markdown", "# Guide\r\n"),  # the heading only: its descendants follow
        ("text/markdown", "Intro\r\nover two lines.\r\n"),
        ("text/markdown", "## Setup\r\n"),
        ("text/markdown", "- one\r\n- two\r\n"),
        (None, None),  # an image is not retrievable, but keeps its place
        ("text/markdown", "| a |\r\n|---|\r\n| 1 |\r\n"),
    ]
    assert list(service.get_content(code.id)) == [Content(code.id, "text/markdown", "```sh\r\nrun\r\n```")]
    assert [c.data for c in service.get_content(usage.id)] == ["# Usage\r\n", "```sh\r\nrun\r\n```"]


def test_get_content_fails_when_called_for_a_missing_block_or_a_location_off_the_source(
    service: DocumentService, tmp_path: Path
) -> None:
    with pytest.raises(BlockNotFoundError):
        service.get_content(BlockId("missing"))  # raised when called, not when first iterated

    beyond = Block(
        document_id=DocumentId("d"), type=BlockType.BODY, position=0, source_location={"start_line": 2, "end_line": 3}
    )
    with pytest.raises(ContentUnavailableError, match="does not fit"):
        MarkdownContentReader().read(io.BytesIO(b"one\ntwo\n"), [beyond])


def test_blocks_of_a_format_without_retrievable_types_yield_empty_content_without_reading(
    engine: Engine, repository: DocumentRepository, tmp_path: Path
) -> None:
    class Parsed:  # stands in for the PDF parser, which needs the layout model
        retrievable: ClassVar[frozenset[BlockType]] = frozenset()

        def parse(self, stream: BinaryIO) -> ParsedDocument:
            heading = {"start_page": 0, "end_page": 0}
            return ParsedDocument({}, [ParsedBlock(BlockType.SECTION, heading, [ParsedBlock(BlockType.BODY, heading)])])

    def no_reader(file_type: FileType) -> Any:
        raise AssertionError("no reader is needed")

    storage = CountingStorage(tmp_path / "documents")
    service = DocumentService(repository, BlockRepository(engine), storage, lambda _: Parsed(), no_reader)
    source = tmp_path / "report.pdf"
    source.write_bytes(b"%PDF-1.7")
    document_id = service.ingest(str(source), SourceType.FILE)
    service.parse(document_id)
    section = next(iter(service.walk(document_id)))
    storage.reads = 0

    contents = list(service.get_content(section.id))  # PDF declares no retrievable types yet

    assert [c.block_id for c in contents] == [b.id for b in service.walk_subtree(section.id)]
    assert {(c.media_type, c.data) for c in contents} == {(None, None)}
    assert storage.reads == 0


def test_get_content_of_a_docx_section_is_its_heading_and_body_text(service: DocumentService, tmp_path: Path) -> None:
    source = tmp_path / "guide.docx"
    source.write_bytes(docx().getvalue())
    document_id = service.ingest(str(source), SourceType.FILE)
    service.parse(document_id)
    intro = next(b for b in service.walk(document_id) if b.type is BlockType.SECTION)

    contents = list(service.get_content(intro.id))

    assert [c.block_id for c in contents] == [b.id for b in service.walk_subtree(intro.id)]
    assert [(c.media_type, c.data) for c in contents] == [
        ("text/plain", "Intro"),
        ("text/plain", "Some text."),
        ("text/plain", "item\nitem"),  # a list: one line per item, without numbers
        ("text/plain", "Detail"),
        (None, None),  # image
        (None, None),  # chart
        (None, None),  # table
    ]
