"""Documents as the API shows them: each with its processing status (``yada.processing_status``, the one rule) and
that status's details: a running ingestion's latest progress, a failed one's reason. Shared by every endpoint that
returns documents (``/documents``, a collection's documents)."""

from yada.api.dependencies import Services
from yada.api.schemas import DocumentOut, Processing, Progress
from yada.ids import DocumentId
from yada.ingestion_events import IngestionEvent, IngestionFailed, IngestionProgressed
from yada.models import Document, Job
from yada.names import document_name
from yada.processing_status import DOCUMENT, ProcessingStatus


def document_outs(services: Services, documents: list[Document]) -> list[DocumentOut]:
    """``documents`` with their processing status, in a fixed number of queries whatever their number."""
    statuses = services.statuses.of([DocumentId(document.id) for document in documents])
    return documents_with_status(services, [(document, statuses[DocumentId(document.id)]) for document in documents])


def documents_with_status(services: Services, rows: list[tuple[Document, ProcessingStatus]]) -> list[DocumentOut]:
    """Documents whose status has already been read (e.g. with their page), with that status's details, in a fixed
    number of queries whatever their number."""
    ids = [DocumentId(document.id) for document, _ in rows]
    jobs = services.jobs.latest(DOCUMENT, ids)
    events = services.ingestion.last_events(ids)
    return [
        document_out(document, status, jobs.get(document.id), events.get(DocumentId(document.id)))
        for document, status in rows
    ]


def read_document(services: Services, document_id: DocumentId) -> DocumentOut:
    """Document ``document_id`` with its processing status. Raises ``DocumentNotFoundError``."""
    return document_outs(services, [services.documents.get_document(document_id)])[0]


def document_out(
    document: Document, status: ProcessingStatus, job: Job | None, last_event: IngestionEvent | None
) -> DocumentOut:
    return DocumentOut(
        id=document.id,
        name=document_name(document.location),
        file_type=document.file_type,
        created_at=document.created_at,
        processing=processing(status, job, last_event),
    )


def processing(status: ProcessingStatus, job: Job | None, last_event: IngestionEvent | None) -> Processing:
    """The status with its details, from the document's latest job and the latest event of its log. Only the
    details are worked out here: a running ingestion's progress is its latest progress event; a failure's reason is
    the recorded failure, or else the job's error, or else (a document whose ingestion never ended, e.g. ``yada
    ingest`` was killed) that it did not finish."""
    match status:
        case ProcessingStatus.RUNNING:
            progress = None
            if isinstance(last_event, IngestionProgressed):
                event = last_event.progress
                progress = Progress(stage=event.stage, done=event.done, total=event.total, finished=event.finished)
            return Processing(status=status, progress=progress)
        case ProcessingStatus.FAILED:
            if isinstance(last_event, IngestionFailed):
                error = last_event.message
            elif job is not None and job.error:
                error = job.error
            else:
                error = "the ingestion did not finish"
            return Processing(status=status, error=error)
        case _:
            return Processing(status=status)
