"""The executor: resolves a job's contract and calls the service that performs it (ADR 0006).

The only place where jobs meet the domain. The worker hands it each job; the API builds job requests with the
functions here, so the operation and resource names live in one place, and requests a document's ingestion here
(``IngestionRequests``).
"""

from sqlalchemy import Engine, delete, exists, func, literal, update
from sqlmodel import Session, col, select

from yada.exceptions import YadaException
from yada.ids import DocumentId
from yada.ingestion_events import IngestionRestarted, to_json
from yada.jobs.queue import ACTIVE, JobRequest, new_job
from yada.models import Block, Document, DocumentEvent, Job, UnitConfigRecord, UnitEmbeddingRecord, UnitRecord
from yada.processing_status import DOCUMENT, ProcessingStatus, processing_status
from yada.repositories.document_repository import DocumentNotFoundError
from yada.services.ingestion_service import IngestionService, create_ingestion_service
from yada.settings import Settings

INGEST = "ingest"


class UnknownOperationError(YadaException):
    """The job names an operation the executor does not know."""


def ingestion_job(document_id: DocumentId) -> JobRequest:
    """The job that ingests document ``document_id`` (``IngestionService.ingest``)."""
    return JobRequest(INGEST, DOCUMENT, document_id)


class IngestionRequests:
    """Requesting a document's ingestion, by its ID (ADR 0011). Idempotent: a document that is queued, running or
    ready is left as it is; a failed one is restarted from the beginning. A document never has two active ingestion
    jobs."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def request(self, document_id: DocumentId) -> ProcessingStatus:
        """Request document ``document_id``'s ingestion, and return its status before the request: ``failed`` means
        it was restarted (now ``queued``); any other status means nothing was done. Raises
        ``DocumentNotFoundError``.

        A restart, in one transaction: what the earlier runs stored (blocks, units and their config, and embeddings;
        the lexical index follows the units) is deleted, ``IngestionRestarted`` is appended to the document's event
        log (kept whole), and a new ingestion job is queued. The document, its ID, its source file and its
        collection memberships (a failed document has none) are kept.

        The transaction starts by writing the document's row, which locks it (SQLite's single writer; a row lock on
        PostgreSQL): requests for the same document run one after the other, and each decides from what the one
        before it committed. A document with any active job, even one older than its latest (a history from before
        this rule), is never restarted."""
        with Session(self._engine) as session, session.begin():
            locked = session.connection().execute(
                update(Document).where(col(Document.id) == document_id).values(id=Document.id)
            )
            if not locked.rowcount:
                raise DocumentNotFoundError(f"no document has ID {document_id!r}")
            status = ProcessingStatus(session.exec(select(processing_status(literal(document_id)))).one())
            if status is not ProcessingStatus.FAILED or self._active(session, document_id):
                return status
            for table in (UnitEmbeddingRecord, UnitRecord, UnitConfigRecord, Block):
                session.connection().execute(delete(table).where(col(table.document_id) == document_id))
            self._append(session, document_id)
            session.add(new_job(ingestion_job(document_id)))
        return status

    @staticmethod
    def _active(session: Session, document_id: DocumentId) -> bool:
        active = exists().where(
            col(Job.resource_type) == DOCUMENT, col(Job.resource_id) == document_id, col(Job.status).in_(ACTIVE)
        )
        return bool(session.exec(select(active)).one())

    @staticmethod
    def _append(session: Session, document_id: DocumentId) -> None:
        last = session.exec(
            select(func.max(DocumentEvent.position)).where(DocumentEvent.document_id == document_id)
        ).one()
        payload = to_json(IngestionRestarted())
        session.add(
            DocumentEvent(
                document_id=document_id,
                position=0 if last is None else last + 1,
                kind=payload["type"],
                payload=payload,
            )
        )


class Executor:
    """Runs jobs with the services configured in ``settings``, made once, when first needed."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._ingestion: IngestionService | None = None

    def __call__(self, job: Job) -> None:
        if (job.operation, job.resource_type) == (INGEST, DOCUMENT):
            self.ingestion.ingest(DocumentId(job.resource_id))
        else:
            raise UnknownOperationError(f"no operation {job.operation!r} on a {job.resource_type!r}")

    @property
    def ingestion(self) -> IngestionService:
        if self._ingestion is None:
            self._ingestion = create_ingestion_service(self._settings)
        return self._ingestion
