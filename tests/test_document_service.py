"""DocumentService ingestion, with real local storage and a migrated database."""

import os
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from yada.models import FileType, SourceType
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.document_repository import DocumentRepository
from yada.services.document_service import DocumentService, InvalidSourceError, UnsupportedFileTypeError


@pytest.fixture
def storage(tmp_path: Path) -> LocalDocumentStorage:
    return LocalDocumentStorage(tmp_path / "documents")


@pytest.fixture
def repository(engine: Engine) -> DocumentRepository:
    return DocumentRepository(engine)


@pytest.fixture
def service(repository: DocumentRepository, storage: LocalDocumentStorage) -> DocumentService:
    return DocumentService(repository, storage)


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


def test_parse_reads_the_stored_copy(service: DocumentService, tmp_path: Path) -> None:
    source = tmp_path / "notes.md"
    source.write_text("---\ntitle: Stored\n---\n# Notes\n", encoding="utf-8")
    document_id = service.ingest(str(source), SourceType.FILE)
    source.write_text("---\ntitle: Edited later\n---\n", encoding="utf-8")

    parsed = service.parse(document_id)

    assert parsed.metadata == {"title": "Stored"}
    assert [node.type for node in parsed.tree.children] == ["heading"]
