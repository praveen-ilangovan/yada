"""A document's processing status, defined once (ADR 0011): one SQL expression, used wherever a status is shown and,
later, wherever documents are filtered by it, so the rule is never derived twice.

Status is a read model over two things kept apart (ADR 0006): job state, which only describes execution, and the
stored data, which says which steps are complete. So it lives here, not in a service: services and the worker never
read jobs, and only the API reads statuses (``ProcessingStatuses``).

The rule: the document's latest ingestion job decides while it is active (``queued`` or ``running``). Otherwise the
stored data does: ``ready`` when the document has been parsed (it has blocks) and embedded (it has embeddings, under
any spec), ``failed`` when it has not. The latest job is the most recently submitted one, by ``created_at`` and then
``id``, as ``JobQueue.latest`` orders them; no other job is considered, whatever the combination of jobs. The details
shown with a status (a running job's progress, a failure's reason) are not part of the rule.
"""

from collections.abc import Collection, Sequence
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    ColumnElement,
    ColumnExpressionArgument,
    Engine,
    String,
    and_,
    case,
    exists,
    func,
    true,
    type_coerce,
)
from sqlmodel import Session, col, select

from yada.database import read_transaction
from yada.ids import DocumentId
from yada.models import Block, Document, Job, JobStatus, UnitEmbeddingRecord
from yada.names import document_name, matching_page, needle
from yada.pagination import Page, PageRequest
from yada.repositories.document_repository import NEWEST_FIRST

DOCUMENT = "document"
"""The resource type of a document's jobs."""


class ProcessingStatus(StrEnum):
    """Where a document's processing is: ``queued`` and ``running`` while its ingestion job is active, then
    ``ready`` (every step stored) or ``failed`` (it can be retried)."""

    QUEUED = "queued"
    RUNNING = "running"
    READY = "ready"
    FAILED = "failed"


def processing_status(document_id: ColumnExpressionArgument[Any]) -> ColumnElement[str]:
    """The status of the document whose ID is ``document_id`` (a column, e.g. ``Document.id``), as an
    SQL expression giving a ``ProcessingStatus`` value. The latest job is looked up through ``ix_jobs_resource``,
    the data through the indexes that start with ``document_id``."""
    latest_job = (
        select(col(Job.status))
        .where(col(Job.resource_type) == DOCUMENT, col(Job.resource_id) == document_id)
        .order_by(col(Job.created_at).desc(), col(Job.id).desc())
        .limit(1)
        .scalar_subquery()
    )
    parsed = exists().where(col(Block.document_id) == document_id)
    embedded = exists().where(col(UnitEmbeddingRecord.document_id) == document_id)
    stored = case((and_(parsed, embedded), ProcessingStatus.READY.value), else_=ProcessingStatus.FAILED.value)
    # A simple CASE: the latest job is looked up once. Job statuses are compared as the text they are stored as.
    active = case(
        {
            JobStatus.QUEUED.value: ProcessingStatus.QUEUED.value,
            JobStatus.RUNNING.value: ProcessingStatus.RUNNING.value,
        },
        value=latest_job,
        else_=stored,
    )
    return type_coerce(active, String)


class ProcessingStatuses:
    """Reads documents' processing statuses by the rule above, and lists documents by them."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def of(self, document_ids: Sequence[DocumentId]) -> dict[DocumentId, ProcessingStatus]:
        """The status of each of ``document_ids`` that exists (unknown IDs are left out), in one query."""
        if not document_ids:
            return {}
        query = select(Document.id, processing_status(col(Document.id))).where(col(Document.id).in_(document_ids))
        with Session(self._engine) as session:
            rows = session.exec(query).all()
        return {DocumentId(document_id): ProcessingStatus(status) for document_id, status in rows}

    def page(
        self, request: PageRequest, statuses: Collection[ProcessingStatus] = (), name: str | None = None
    ) -> Page[tuple[Document, ProcessingStatus]]:
        """One page of the documents, newest first, each with its status, and how many there are. With
        ``statuses``, only the documents whose status is one of them; with ``name``, only those whose file name
        contains it (``yada.names``); the total counts the documents that match both. Everything is read in one
        read transaction, statuses by the same expression that filters them, so a page never shows a status its
        filter excluded."""
        status = processing_status(col(Document.id))
        by_status = status.in_([s.value for s in statuses]) if statuses else true()
        wanted = needle(name)
        with read_transaction(self._engine) as session:
            if wanted is None:
                count = session.exec(select(func.count()).select_from(Document).where(by_status)).one()
                page = select(Document, status).where(by_status).offset(request.offset).limit(request.limit)
            else:
                candidates = select(Document.id, Document.location).where(by_status).order_by(*NEWEST_FIRST)
                ids, count = matching_page(session, candidates, wanted, request, document_name)
                page = select(Document, status).where(col(Document.id).in_(ids))
            rows = session.exec(page.order_by(*NEWEST_FIRST)).all()
        return Page.of([(document, ProcessingStatus(value)) for document, value in rows], count, request)
