"""DocumentService ingestion and parsing, with real local storage and a migrated database."""

import io
import os
from collections import defaultdict
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, text
from sqlmodel import Session, select

from yada.ids import BlockId, DocumentId
from yada.models import Block, FileType, SourceType
from yada.parsers import ParsedBlock
from yada.providers.parsers.docx import DocxParser
from yada.providers.parsers.markdown import MarkdownParser
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.services.document_service import (
    DocumentAlreadyParsedError,
    DocumentService,
    InvalidSourceError,
    UnsupportedFileTypeError,
)
from yada.settings import PROJECT_ROOT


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
    corpus_file = PROJECT_ROOT / "eval/corpus/docx/files/document-001.docx"  # sections, lists, tables, TOC, furniture
    source = tmp_path / "guide.docx"
    source.write_bytes(corpus_file.read_bytes())
    document_id = service.ingest(str(source), SourceType.FILE)

    stored = service.parse(document_id)

    with corpus_file.open("rb") as file:
        expected = parsed_tree(DocxParser().parse(file).blocks)
    assert stored_tree(engine, document_id) == expected
    assert {block.type.value for block in stored} == {"section", "body", "table", "contents", "furniture"}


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
