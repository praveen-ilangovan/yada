"""DocumentRepository against a migrated database."""

from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError

from yada.ids import YadaId, new_id
from yada.models import Document, FileType, SourceType
from yada.repositories.document_repository import DocumentNotFoundError, DocumentRepository


def new_document(**values: Any) -> Document:
    fields: dict[str, Any] = {
        "storage_id": new_id(),
        "source_type": SourceType.FILE,
        "location": "/papers/acl.pdf",
        "file_type": FileType.PDF,
        **values,
    }
    return Document(**fields)


def test_created_document_can_be_retrieved(engine: Engine) -> None:
    created = DocumentRepository(engine).create(new_document())

    retrieved = DocumentRepository(engine).get(created.id)  # a separate repository: really saved

    assert retrieved.model_dump() == created.model_dump()


def test_failed_create_saves_nothing(engine: Engine) -> None:
    repository = DocumentRepository(engine)
    original = repository.create(new_document(location="/papers/original.pdf"))

    with pytest.raises(IntegrityError):
        repository.create(new_document(id=original.id, location="/papers/duplicate.pdf"))

    assert repository.get(original.id).location == "/papers/original.pdf"


def test_unknown_document_is_not_found(engine: Engine) -> None:
    with pytest.raises(DocumentNotFoundError, match="nonexistent"):
        DocumentRepository(engine).get(YadaId("nonexistent"))
