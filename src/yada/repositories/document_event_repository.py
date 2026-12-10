"""Database operations for documents' event logs (``document_events``), as ``SessionRepository`` keeps sessions'."""

from collections.abc import Sequence

from sqlalchemy import Engine, func
from sqlmodel import Session, col, select

from yada.ids import DocumentId
from yada.ingestion_events import IngestionEvent, from_json, to_json
from yada.models import DocumentEvent


class DocumentEventRepository:
    """Appends to documents' event logs and reads them; never changes or removes an event (deleting a document
    removes its log)."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def append(self, document_id: DocumentId, event: IngestionEvent) -> int:
        """Append ``event`` to document ``document_id``'s log, durably, and return its position."""
        payload = to_json(event)
        with self._session() as session, session.begin():
            last = session.exec(
                select(func.max(DocumentEvent.position)).where(DocumentEvent.document_id == document_id)
            ).one()
            position = 0 if last is None else last + 1
            session.add(
                DocumentEvent(document_id=document_id, position=position, kind=payload["type"], payload=payload)
            )
        return position

    def events(self, document_id: DocumentId) -> list[IngestionEvent]:
        """Document ``document_id``'s events, in order."""
        with self._session() as session:
            rows = session.exec(
                select(DocumentEvent)
                .where(DocumentEvent.document_id == document_id)
                .order_by(col(DocumentEvent.position))
            ).all()
        return [from_json(row.payload) for row in rows]

    def last(self, document_ids: Sequence[DocumentId]) -> dict[DocumentId, IngestionEvent]:
        """The latest event of each of ``document_ids`` (those with none are left out)."""
        if not document_ids:
            return {}
        latest = (
            select(DocumentEvent.document_id, func.max(DocumentEvent.position).label("position"))
            .where(col(DocumentEvent.document_id).in_(document_ids))
            .group_by(col(DocumentEvent.document_id))
            .subquery()
        )
        query = select(DocumentEvent).join(
            latest,
            (col(DocumentEvent.document_id) == latest.c.document_id)
            & (col(DocumentEvent.position) == latest.c.position),
        )
        with self._session() as session:
            return {DocumentId(row.document_id): from_json(row.payload) for row in session.exec(query).all()}

    def _session(self) -> Session:
        return Session(self._engine, expire_on_commit=False)
