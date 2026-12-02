"""A document's processing status, the one rule (``yada.processing_status``): the latest job decides while it is
active, otherwise the stored data does. Built from rows directly, so every combination can be made, including job
histories the application does not produce."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine
from sqlmodel import Session

from yada.ids import DocumentId, YadaId, new_id
from yada.models import (
    Block,
    BlockType,
    Document,
    EmbeddingSpecRecord,
    FileType,
    Job,
    JobStatus,
    SourceType,
    UnitEmbeddingRecord,
)
from yada.pagination import PageRequest
from yada.processing_status import DOCUMENT, ProcessingStatus, ProcessingStatuses

Q, R, S, F = JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.SUCCEEDED, JobStatus.FAILED
START = datetime(2026, 12, 1, tzinfo=UTC)


def add_document(
    engine: Engine,
    jobs: Sequence[JobStatus] = (),
    *,
    parsed: bool = False,
    embedded: bool = False,
    location: str = "a.md",
) -> DocumentId:
    """A document with ``jobs`` submitted in that order (one second apart), and blocks and embeddings stored as
    asked."""
    document = Document(storage_id=new_id(), source_type=SourceType.FILE, location=location, file_type=FileType.MD)
    document_id = DocumentId(document.id)
    with Session(engine) as session, session.begin():
        session.add(document)
        session.flush()
        for i, status in enumerate(jobs):
            session.add(job(document_id, status, START + timedelta(seconds=i)))
        if parsed:
            session.add(Block(document_id=document_id, type=BlockType.BODY, position=0))
        if embedded:
            spec = EmbeddingSpecRecord(id=new_id(), spec={})
            session.add(spec)
            session.flush()
            session.add(
                UnitEmbeddingRecord(spec_id=spec.id, unit_id=new_id(), document_id=document_id, position=0, vector=b"")
            )
    return document_id


def job(document_id: str, status: JobStatus, created_at: datetime, id_: str | None = None) -> Job:
    return Job(
        id=YadaId(id_) if id_ else new_id(),
        operation="ingest",
        resource_type=DOCUMENT,
        resource_id=document_id,
        status=status,
        created_at=created_at,
    )


def status_of(engine: Engine, document_id: DocumentId) -> ProcessingStatus:
    return ProcessingStatuses(engine).of([document_id])[document_id]


@pytest.mark.parametrize(
    ("jobs", "parsed", "embedded", "expected"),
    [
        # No job: the data decides (e.g. a document `yada ingest` stored).
        ((), False, False, ProcessingStatus.FAILED),
        ((), True, False, ProcessingStatus.FAILED),
        ((), False, True, ProcessingStatus.FAILED),
        ((), True, True, ProcessingStatus.READY),
        # An active latest job decides, whatever is stored.
        ((Q,), False, False, ProcessingStatus.QUEUED),
        ((R,), True, False, ProcessingStatus.RUNNING),
        ((S, Q), True, True, ProcessingStatus.QUEUED),
        # A finished latest job: the data decides, whatever the job's own outcome.
        ((S,), True, True, ProcessingStatus.READY),
        ((F,), True, True, ProcessingStatus.READY),  # e.g. stopped after its results were stored
        ((S,), True, False, ProcessingStatus.FAILED),
        ((F,), False, False, ProcessingStatus.FAILED),
        ((F, F), True, False, ProcessingStatus.FAILED),
        # Only the latest job counts, even when an older one is still active (two retries at once).
        ((R, Q), True, True, ProcessingStatus.QUEUED),
        ((Q, Q), False, False, ProcessingStatus.QUEUED),
        ((R, F), True, True, ProcessingStatus.READY),
        ((Q, S), False, False, ProcessingStatus.FAILED),
    ],
)
def test_the_latest_job_decides_while_active_and_the_stored_data_otherwise(
    engine: Engine, jobs: tuple[JobStatus, ...], parsed: bool, embedded: bool, expected: ProcessingStatus
) -> None:
    document_id = add_document(engine, jobs, parsed=parsed, embedded=embedded)

    assert status_of(engine, document_id) is expected


def test_jobs_submitted_at_the_same_instant_are_ordered_by_id(engine: Engine) -> None:
    document_id = add_document(engine)
    with Session(engine) as session, session.begin():
        session.add(job(document_id, Q, START, id_="b" * 21))  # the latest: the larger ID
        session.add(job(document_id, F, START, id_="a" * 21))

    assert status_of(engine, document_id) is ProcessingStatus.QUEUED


def test_other_resources_jobs_do_not_count(engine: Engine) -> None:
    document_id = add_document(engine, parsed=True, embedded=True)
    with Session(engine) as session, session.begin():
        other = job(document_id, Q, START + timedelta(hours=1))
        other.resource_type = "collection"
        session.add(other)

    assert status_of(engine, document_id) is ProcessingStatus.READY


def test_statuses_are_read_for_many_documents_at_once_and_unknown_ids_are_left_out(engine: Engine) -> None:
    ready = add_document(engine, (S,), parsed=True, embedded=True)
    running = add_document(engine, (F, R), parsed=True)

    statuses = ProcessingStatuses(engine).of([ready, running, DocumentId("missing")])

    assert statuses == {ready: ProcessingStatus.READY, running: ProcessingStatus.RUNNING}
    assert ProcessingStatuses(engine).of([]) == {}


def test_a_page_lists_every_document_newest_first_with_its_status(engine: Engine) -> None:
    failed = add_document(engine, (F,))
    ready = add_document(engine, (S,), parsed=True, embedded=True)
    queued = add_document(engine, (Q,))

    page = ProcessingStatuses(engine).page(PageRequest())

    assert [(d.id, s) for d, s in page.items] == [
        (queued, ProcessingStatus.QUEUED),
        (ready, ProcessingStatus.READY),
        (failed, ProcessingStatus.FAILED),
    ]
    assert page.total == 3


@pytest.mark.parametrize(
    ("wanted", "expected"),
    [
        ({ProcessingStatus.FAILED}, ["failed b", "failed a"]),
        ({ProcessingStatus.QUEUED, ProcessingStatus.RUNNING}, ["running", "queued"]),
        ({ProcessingStatus.READY}, ["ready"]),
        (set(ProcessingStatus), ["failed b", "running", "ready", "queued", "failed a"]),
    ],
)
def test_a_page_can_be_limited_to_some_statuses_and_counts_only_those(
    engine: Engine, wanted: set[ProcessingStatus], expected: list[str]
) -> None:
    names = {
        add_document(engine, (F,)): "failed a",
        add_document(engine, (Q,)): "queued",
        add_document(engine, (S,), parsed=True, embedded=True): "ready",
        add_document(engine, (F, R), parsed=True): "running",  # an active latest job decides, whatever is stored
        add_document(engine, (S,), parsed=True): "failed b",  # finished, not embedded
    }

    page = ProcessingStatuses(engine).page(PageRequest(), wanted)

    assert [names[DocumentId(d.id)] for d, _ in page.items] == expected  # newest first, as unfiltered
    assert {status for _, status in page.items} <= wanted
    assert page.total == len(expected)


def test_a_filtered_list_is_paged_over_the_matching_documents(engine: Engine) -> None:
    failed = [add_document(engine, (F,)) for _ in range(5)]
    for _ in range(5):
        add_document(engine, (S,), parsed=True, embedded=True)

    statuses = ProcessingStatuses(engine)
    pages = [statuses.page(PageRequest(offset, 2), {ProcessingStatus.FAILED}) for offset in (0, 2, 4)]

    assert [[d.id for d, _ in page.items] for page in pages] == [failed[:-3:-1], failed[2:0:-1], failed[:1]]
    assert {page.total for page in pages} == {5}
    assert statuses.page(PageRequest(), {ProcessingStatus.RUNNING}).items == []


def test_a_page_can_be_searched_by_file_name_together_with_statuses(engine: Engine) -> None:
    ready, failed = (S,), (F,)
    names = {
        add_document(engine, ready, parsed=True, embedded=True, location="/q/Quarterly Report 2025.md"): "2025",
        add_document(engine, failed, location="/reports/notes.md"): "notes",  # a directory does not match
        add_document(engine, failed, location="quarterly-plan.md"): "plan",
        add_document(engine, ready, parsed=True, embedded=True, location="QUARTERLY REPORT 2026.md"): "2026",
    }
    statuses = ProcessingStatuses(engine)

    def search(name: str, *wanted: ProcessingStatus) -> tuple[list[str], int]:
        page = statuses.page(PageRequest(), wanted, name)
        return [names[DocumentId(d.id)] for d, _ in page.items], page.total

    assert search("quarterly") == (["2026", "plan", "2025"], 3)  # newest first, as unfiltered
    assert search("report") == (["2026", "2025"], 2)
    assert search("quarterly", ProcessingStatus.READY) == (["2026", "2025"], 2)
    assert search("quarterly", ProcessingStatus.FAILED) == (["plan"], 1)
    assert search("notes", ProcessingStatus.READY) == ([], 0)
    assert search("  ") == (["2026", "plan", "notes", "2025"], 4)  # blank: no search
    first, second = statuses.page(PageRequest(0, 1), (), "quarterly"), statuses.page(PageRequest(1, 2), (), "quarterly")
    assert [names[DocumentId(d.id)] for d, _ in first.items + second.items] == ["2026", "plan", "2025"]
    assert first.total == second.total == 3
    assert [s for _, s in statuses.page(PageRequest(), (), "plan").items] == [ProcessingStatus.FAILED]
