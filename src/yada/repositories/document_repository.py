"""Database operations for documents."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import Engine
from sqlmodel import Session, col, select

from yada.exceptions import YadaException
from yada.ids import YadaId
from yada.models import Block, Document


class DocumentNotFoundError(YadaException):
    """No document has the requested ID."""


NEWEST_FIRST = (col(Document.created_at).desc(), col(Document.id).desc())
"""The order of document lists: newest first, and by ID (descending) among documents created at the same instant,
so it is deterministic; ``ix_documents_created_at_id`` serves it."""


class DocumentRepository:
    """Reads and writes ``Document`` records.

    Each operation runs in its own session and transaction: it commits on success
    and rolls back on failure, so callers never handle sessions. Returned documents
    are detached from any session and remain fully readable.
    """

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def create(self, document: Document) -> Document:
        """Save ``document`` and return it. Nothing is saved if this raises."""
        with self._session() as session, session.begin():
            session.add(document)
        return document

    def record_parse(
        self,
        document_id: YadaId,
        page_count: int | None,
        source_metadata: dict[str, Any],
        provenance: dict[str, Any],
        blocks: Sequence[Block],
    ) -> list[Block]:
        """Store what parsing document ``document_id`` found, all together or nothing if this raises: its page count,
        its own metadata (``Document.source_metadata``), what produced it (``Document.parse_provenance``) and its
        ``blocks`` (inserted in the given order, so a parent must come before its children). Raises
        ``DocumentNotFoundError``."""
        with self._session() as session, session.begin():
            document = session.get(Document, document_id)
            if document is None:
                raise DocumentNotFoundError(f"no document has ID {document_id!r}")
            document.page_count = page_count
            document.source_metadata = source_metadata
            document.parse_provenance = provenance
            session.add_all(blocks)
        return list(blocks)

    def get(self, document_id: YadaId) -> Document:
        """The document with ``document_id``. Raises ``DocumentNotFoundError`` if there is none."""
        with self._session() as session:
            document = session.get(Document, document_id)
        if document is None:
            raise DocumentNotFoundError(f"no document has ID {document_id!r}")
        return document

    def list(self) -> list[Document]:
        """Every document, newest first."""
        with self._session() as session:
            return list(session.exec(select(Document).order_by(*NEWEST_FIRST)).all())

    def ids_among(self, document_ids: Sequence[YadaId]) -> set[YadaId]:
        """Which of ``document_ids`` exist, in one query."""
        if not document_ids:
            return set()
        with self._session() as session:
            found: list[str] = list(session.exec(select(Document.id).where(col(Document.id).in_(document_ids))))
        return {YadaId(document_id) for document_id in found}

    def delete(self, document_id: YadaId) -> Document:
        """Delete the document with ``document_id`` (the database removes its blocks, units, embeddings, events and
        collection memberships with it) and return it. Raises ``DocumentNotFoundError``; nothing is deleted then."""
        with self._session() as session, session.begin():
            document = session.get(Document, document_id)
            if document is None:
                raise DocumentNotFoundError(f"no document has ID {document_id!r}")
            session.delete(document)
        return document

    def _session(self) -> Session:
        # Keep attributes loaded after commit, so returned documents work without a session.
        return Session(self._engine, expire_on_commit=False)
