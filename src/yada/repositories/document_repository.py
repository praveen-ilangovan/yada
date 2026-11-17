"""Database operations for documents."""

from sqlalchemy import Engine
from sqlmodel import Session

from yada.exceptions import YadaException
from yada.ids import YadaId
from yada.models import Document


class DocumentNotFoundError(YadaException):
    """No document has the requested ID."""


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

    def get(self, document_id: YadaId) -> Document:
        """The document with ``document_id``. Raises ``DocumentNotFoundError`` if there is none."""
        with self._session() as session:
            document = session.get(Document, document_id)
        if document is None:
            raise DocumentNotFoundError(f"no document has ID {document_id!r}")
        return document

    def _session(self) -> Session:
        # Keep attributes loaded after commit, so returned documents work without a session.
        return Session(self._engine, expire_on_commit=False)
