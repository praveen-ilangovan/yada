"""Requesting a document's ingestion (``IngestionRequests``, ADR 0011): idempotent by document ID, a clean-slate
restart for a failed document, and never two active jobs. Built from rows directly (``add_document``), so every
status and job history can be made; ingestion itself is exercised through the API (``test_api``)."""

import threading

import pytest
from sqlalchemy import Engine, func
from sqlmodel import Session, col, select
from test_processing_status import F, Q, R, S, add_document

from yada.executor import IngestionRequests
from yada.ids import DocumentId
from yada.ingestion_events import IngestionFailed, IngestionRestarted, IngestionStep
from yada.jobs.queue import ACTIVE
from yada.models import Block, Document, Job, JobStatus, UnitEmbeddingRecord
from yada.processing_status import DOCUMENT, ProcessingStatus, ProcessingStatuses
from yada.repositories.document_event_repository import DocumentEventRepository
from yada.repositories.document_repository import DocumentNotFoundError


def jobs_of(engine: Engine, document_id: DocumentId) -> list[JobStatus]:
    """The document's jobs' statuses, oldest first."""
    with Session(engine) as session:
        query = (
            select(Job.status)
            .where(Job.resource_type == DOCUMENT, Job.resource_id == document_id)
            .order_by(col(Job.created_at), col(Job.id))
        )
        return [JobStatus(status) for status in session.exec(query).all()]


def blocks_of(engine: Engine, document_id: DocumentId) -> int:
    with Session(engine) as session:
        return session.exec(select(func.count()).where(Block.document_id == document_id)).one()


@pytest.mark.parametrize(
    ("jobs", "parsed", "embedded", "status"),
    [
        ((Q,), False, False, ProcessingStatus.QUEUED),
        ((R,), True, False, ProcessingStatus.RUNNING),
        ((S,), True, True, ProcessingStatus.READY),
        ((), True, True, ProcessingStatus.READY),
    ],
)
def test_a_queued_running_or_ready_document_is_left_as_it_is(
    engine: Engine, jobs: tuple[JobStatus, ...], parsed: bool, embedded: bool, status: ProcessingStatus
) -> None:
    document_id = add_document(engine, jobs, parsed=parsed, embedded=embedded)

    assert IngestionRequests(engine).request(document_id) is status

    assert jobs_of(engine, document_id) == list(jobs)
    assert blocks_of(engine, document_id) == int(parsed)
    assert DocumentEventRepository(engine).events(document_id) == []


def test_a_failed_document_is_restarted_from_a_clean_slate_and_keeps_its_history(engine: Engine) -> None:
    document_id = add_document(engine, (F,), parsed=True)  # parsed, not embedded: failed
    events = DocumentEventRepository(engine)
    failure = IngestionFailed(IngestionStep.EMBED, "EmbeddingError", "the model crashed")
    events.append(document_id, failure)

    assert IngestionRequests(engine).request(document_id) is ProcessingStatus.FAILED

    assert ProcessingStatuses(engine).of([document_id]) == {document_id: ProcessingStatus.QUEUED}
    assert jobs_of(engine, document_id) == [F, Q]
    assert blocks_of(engine, document_id) == 0  # what the earlier run stored is cleared
    assert events.events(document_id) == [failure, IngestionRestarted()]  # the history is kept, then marked
    with Session(engine) as session:
        assert session.get(Document, document_id) is not None  # the same document, with the same ID


def test_a_restart_clears_embeddings_stored_without_blocks(engine: Engine) -> None:
    document_id = add_document(engine, (F,), embedded=True)  # an unexpected partial state: failed

    IngestionRequests(engine).request(document_id)

    with Session(engine) as session:
        stored = select(func.count()).where(UnitEmbeddingRecord.document_id == document_id)
        assert session.exec(stored).one() == 0


def test_a_document_with_an_older_active_job_is_never_restarted(engine: Engine) -> None:
    # A history from before this rule: an older job still running, a newer one finished, nothing stored.
    document_id = add_document(engine, (R, F))
    assert ProcessingStatuses(engine).of([document_id]) == {document_id: ProcessingStatus.FAILED}

    assert IngestionRequests(engine).request(document_id) is ProcessingStatus.FAILED

    assert jobs_of(engine, document_id) == [R, F]  # nothing submitted beside the active one


def test_an_unknown_document_is_refused(engine: Engine) -> None:
    with pytest.raises(DocumentNotFoundError):
        IngestionRequests(engine).request(DocumentId("missing"))


def test_simultaneous_requests_restart_a_failed_document_once(engine: Engine) -> None:
    documents = [add_document(engine, (F,), parsed=True) for _ in range(10)]
    requests = IngestionRequests(engine)
    results: dict[DocumentId, list[ProcessingStatus]] = {document_id: [] for document_id in documents}
    errors: list[BaseException] = []
    start = threading.Barrier(4 * len(documents))

    def request(document_id: DocumentId) -> None:
        start.wait()
        try:
            results[document_id].append(requests.request(document_id))
        except BaseException as error:
            errors.append(error)

    threads = [threading.Thread(target=request, args=(d,)) for d in documents for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    for document_id in documents:
        # One request restarted it; the others found it queued (or already running) and did nothing.
        assert sorted(results[document_id]) == sorted([ProcessingStatus.FAILED] + [ProcessingStatus.QUEUED] * 3)
        assert [status for status in jobs_of(engine, document_id) if status in ACTIVE] == [Q]
        assert DocumentEventRepository(engine).events(document_id) == [IngestionRestarted()]
