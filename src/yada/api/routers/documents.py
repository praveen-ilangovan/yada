"""``/api/v1/documents``: upload, list, read and delete documents, and retry their ingestion."""

from pathlib import PurePath
from typing import Annotated, Any

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status

from yada.api.dependencies import Services, ServicesDep
from yada.api.errors import ConflictError
from yada.api.pagination import PageQuery
from yada.api.schemas import DocumentOut, DocumentPage, ErrorOut, Processing, ProcessingStatus, Progress
from yada.executor import DOCUMENT, ingestion_job
from yada.ids import DocumentId
from yada.ingestion_events import IngestionFailed, IngestionProgressed
from yada.models import Document, Job, JobStatus
from yada.services.ingestion_service import IngestionState

router = APIRouter(prefix="/documents", tags=["documents"])

NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorOut}}
CONFLICT: dict[int | str, dict[str, Any]] = {409: {"model": ErrorOut}}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={415: {"model": ErrorOut}},
    summary="Upload a document and queue its ingestion",
)
def upload_document(services: ServicesDep, file: Annotated[UploadFile, File()]) -> DocumentOut:
    """Store the file, create its document and queue its ingestion (one transaction for the document and the job).
    Every upload is a new document. PDF, DOCX and Markdown (``.md``) are accepted."""
    name = PurePath(file.filename or "").name  # a browser sends the name alone; keep nothing else
    if not name:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "the file has no name")
    document = services.documents.store(file.file, name)
    job = services.jobs.submit(ingestion_job(DocumentId(document.id)), with_rows=[document])
    return _document_out(document, job, None)


@router.get("", summary="A page of the documents, newest first, with their processing status")
def list_documents(services: ServicesDep, page: PageQuery) -> DocumentPage:
    """``total`` counts every document; processing is worked out for the page's documents only, in a fixed number of
    queries."""
    return DocumentPage.of(services.documents.page_documents(page).map(lambda documents: _outs(services, documents)))


@router.get("/{document_id}", responses=NOT_FOUND, summary="A document and its processing status")
def get_document(document_id: str, services: ServicesDep) -> DocumentOut:
    return _read(services, DocumentId(document_id))


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND | CONFLICT,
    summary="Delete a document",
)
def delete_document(document_id: str, services: ServicesDep) -> Response:
    """Delete a document with everything stored of it, and remove it from its collections (which may be left
    empty). A queued ingestion is cancelled; a running one prevents deletion (409)."""
    id_ = DocumentId(document_id)
    services.documents.get_document(id_)
    services.jobs.cancel_queued(DOCUMENT, id_)  # first, so the worker cannot claim it any more
    job = services.jobs.latest(DOCUMENT, [id_]).get(id_)
    if job is not None and job.status is JobStatus.RUNNING:
        raise ConflictError("the document is being ingested: delete it once its ingestion has finished")
    services.documents.delete(id_)
    services.jobs.forget(DOCUMENT, id_)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{document_id}/ingestion",
    status_code=status.HTTP_202_ACCEPTED,
    responses=NOT_FOUND | CONFLICT,
    summary="Retry a failed ingestion",
)
def retry_ingestion(document_id: str, services: ServicesDep) -> DocumentOut:
    """Queue the document's ingestion again; it continues from the steps already stored. Only for a document whose
    processing failed (409 otherwise)."""
    id_ = DocumentId(document_id)
    current = _read(services, id_)
    if current.processing.status is not ProcessingStatus.FAILED:
        raise ConflictError(f"only a failed ingestion can be retried; this document is {current.processing.status}")
    services.jobs.submit(ingestion_job(id_))
    return _read(services, id_)


def _outs(services: Services, documents: list[Document]) -> list[DocumentOut]:
    ids = [DocumentId(document.id) for document in documents]
    jobs = services.jobs.latest(DOCUMENT, ids)
    states = services.ingestion.states(ids)
    return [_document_out(document, jobs.get(document.id), states[DocumentId(document.id)]) for document in documents]


def _read(services: Services, document_id: DocumentId) -> DocumentOut:
    document = services.documents.get_document(document_id)
    job = services.jobs.latest(DOCUMENT, [document_id]).get(document_id)
    return _document_out(document, job, services.ingestion.state(document_id))


def _document_out(document: Document, job: Job | None, state: IngestionState | None) -> DocumentOut:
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
