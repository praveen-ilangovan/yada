"""DocumentRepository against a migrated database."""

import pytest
from sqlalchemy import Engine
from sqlmodel import Session

from yada.ids import YadaId, new_id
from yada.models import Document, FileType, SourceType
from yada.repositories.document_repository import DocumentNotFoundError, DocumentRepository


def new_document() -> Document:
    return Document(
        storage_id=new_id(), source_type=SourceType.FILE, location="/papers/acl.pdf", file_type=FileType.PDF
    )


def test_created_document_can_be_retrieved(engine: Engine) -> None:
    document = new_document()
    with Session(engine) as session, session.begin():
        created = DocumentRepository(session).create(document)
        expected = created.model_dump()

    with Session(engine) as session:
        assert DocumentRepository(session).get(expected["id"]).model_dump() == expected


def test_create_leaves_the_transaction_to_the_caller(engine: Engine) -> None:
    with Session(engine) as session:
        document_id = DocumentRepository(session).create(new_document()).id
        session.rollback()

    with Session(engine) as session, pytest.raises(DocumentNotFoundError):
        DocumentRepository(session).get(document_id)


def test_unknown_document_is_not_found(engine: Engine) -> None:
    with Session(engine) as session, pytest.raises(DocumentNotFoundError, match="nonexistent"):
        DocumentRepository(session).get(YadaId("nonexistent"))
