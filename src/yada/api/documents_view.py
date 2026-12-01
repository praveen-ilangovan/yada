"""Documents as the API shows them: each with its processing status, worked out from its latest ingestion job and
its ingestion state. Shared by every endpoint that returns documents (``/documents``, a collection's documents)."""

from pathlib import PurePath

from yada.api.dependencies import Services
from yada.api.schemas import DocumentOut, Processing, ProcessingStatus, Progress
from yada.executor import DOCUMENT
from yada.ids import DocumentId
from yada.ingestion_events import IngestionFailed, IngestionProgressed
from yada.models import Document, Job, JobStatus
from yada.services.ingestion_service import IngestionState


def document_outs(services: Services, documents: list[Document]) -> list[DocumentOut]:
    """``documents`` with their processing status, in a fixed number of queries whatever their number."""
    ids = [DocumentId(document.id) for document in documents]
    jobs = services.jobs.latest(DOCUMENT, ids)
    states = services.ingestion.states(ids)
    return [document_out(document, jobs.get(document.id), states[DocumentId(document.id)]) for document in documents]


def read_document(services: Services, document_id: DocumentId) -> DocumentOut:
    """Document ``document_id`` with its processing status. Raises ``DocumentNotFoundError``."""
    document = services.documents.get_document(document_id)
    job = services.jobs.latest(DOCUMENT, [document_id]).get(document_id)
    return document_out(document, job, services.ingestion.state(document_id))


def document_out(document: Document, job: Job | None, state: IngestionState | None) -> DocumentOut:
    return DocumentOut(
        id=document.id,
        name=PurePath(document.location).name,
        file_type=document.file_type,
        created_at=document.created_at,
        processing=processing(job, state),
    )


def processing(job: Job | None, state: IngestionState | None) -> Processing:
    """A document's processing status from its latest ingestion job (execution) and its ingestion state (stored
    data and latest event). An active job decides; otherwise the stored data does (``ready``), and anything short
    of ready is ``failed``, with the job's error, or the recorded failure, or (a document whose ingestion never
    ended, e.g. ``yada ingest`` was killed) that it did not finish."""
    last = state.last_event if state is not None else None
    if job is not None and job.status is JobStatus.QUEUED:
        return Processing(status=ProcessingStatus.QUEUED)
    if job is not None and job.status is JobStatus.RUNNING:
        progress = None
        if isinstance(last, IngestionProgressed):
            event = last.progress
            progress = Progress(stage=event.stage, done=event.done, total=event.total, finished=event.finished)
        return Processing(status=ProcessingStatus.RUNNING, progress=progress)
    if state is not None and state.ready:
        return Processing(status=ProcessingStatus.READY)
    if isinstance(last, IngestionFailed):
        error = last.message
    elif job is not None and job.error:
        error = job.error
    else:
        error = "the ingestion did not finish"
    return Processing(status=ProcessingStatus.FAILED, error=error)
