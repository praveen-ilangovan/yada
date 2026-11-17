"""Database operations for documents."""

from sqlmodel import Session

from yada.exceptions import YadaException
from yada.ids import YadaId
from yada.models import Document


class DocumentNotFoundError(YadaException):
    """No document has the requested ID."""


class DocumentRepository:
    """Reads and writes ``Document`` records within a caller-owned session.

    The repository never commits: the caller decides the transaction, so a service
    can make several changes atomically, e.g. ``with Session(engine) as s, s.begin(): ...``.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, document: Document) -> Document:
        """Add ``document``, sending it to the database now so constraint errors surface here."""
        self._session.add(document)
        self._session.flush()
        return document

    def get(self, document_id: YadaId) -> Document:
        """The document with ``document_id``. Raises ``DocumentNotFoundError`` if there is none."""
        document = self._session.get(Document, document_id)
        if document is None:
            raise DocumentNotFoundError(f"no document has ID {document_id!r}")
        return document
