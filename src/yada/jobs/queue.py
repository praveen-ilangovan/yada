"""The job queue: jobs in YADA's database (the ``jobs`` table), submitted, claimed and finished.

A job is ``queued`` when submitted, ``running`` once the worker claims it, then ``succeeded`` or ``failed``; or
``cancelled``, stopped on request before it was claimed (it never runs). Only one worker runs (``yada.jobs.worker``),
so claiming needs no lease: a job left ``running`` when the worker starts was interrupted, and is failed
(``fail_interrupted``). A failed job is never retried automatically; retrying submits a new job. A running job asked to
stop (``stop_requested_at``) stops where its operation can (``stop_requested``).
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Engine, and_, delete, update
from sqlmodel import Session, SQLModel, col, select

from yada.exceptions import YadaException
from yada.models import Job, JobStatus


class JobNotFoundError(YadaException):
    """No job has the given ID."""


@dataclass(frozen=True, slots=True)
class JobRequest:
    """What a job is to do: an operation on a resource, with any input the resource does not already give."""

    operation: str
    resource_type: str
    resource_id: str
    input: dict[str, Any] = field(default_factory=dict)


ACTIVE = (JobStatus.QUEUED, JobStatus.RUNNING)


def _now() -> datetime:
    return datetime.now(UTC)


def new_job(request: JobRequest) -> Job:
    """The queued job for ``request``, not saved: ``JobQueue.submit`` saves one, or a caller adds it to its own
    transaction (e.g. one that decides whether to submit it)."""
    return Job(
        operation=request.operation,
        resource_type=request.resource_type,
        resource_id=request.resource_id,
        input=request.input,
    )


NO_PHASE: dict[str, Any] = {"phase": None, "phase_started_at": None, "phase_detail": None}
"""A job's phase cleared: in the same update that takes it out of ``running``."""


class JobQueue:
    """Submits, claims and finishes jobs. Each operation is one transaction; returned jobs are detached."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def submit(self, request: JobRequest, with_rows: Sequence[SQLModel] = ()) -> Job:
        """Queue a job for ``request``, saving ``with_rows`` in the same transaction (e.g. the record the job acts
        on, so the record never exists without its job, nor the job without its record)."""
        job = new_job(request)
        with self._session() as session, session.begin():
            session.add_all(with_rows)
            session.flush()  # the rows first: the job may name one of them
            session.add(job)
        return job

    def claim_next(self) -> Job | None:
        """Mark the oldest queued job running and return it, or ``None`` if none is queued. Claimed only if still queued
        when marked (it may have been cancelled since it was found): then the next is tried."""
        while True:
            with self._session() as session, session.begin():
                job = session.exec(
                    select(Job)
                    .where(Job.status == JobStatus.QUEUED)
                    .order_by(col(Job.created_at), col(Job.id))
                    .limit(1)
                ).first()
                if job is None:
                    return None
                started = _now()
                claimed = session.connection().execute(
                    update(Job)
                    .where(and_(col(Job.id) == job.id, col(Job.status) == JobStatus.QUEUED))
                    .values(status=JobStatus.RUNNING, started_at=started)
                )
            if claimed.rowcount:
                job.status, job.started_at = JobStatus.RUNNING, started
                return job

    def stop_requested(self, job_id: str) -> bool:
        """Whether job ``job_id`` has been asked to stop."""
        with self._session() as session:
            requested = session.exec(select(Job.stop_requested_at).where(col(Job.id) == job_id)).first()
        return requested is not None

    def succeed(self, job_id: str) -> None:
        """Record that running job ``job_id`` succeeded."""
        self._finish(job_id, JobStatus.SUCCEEDED, None)

    def fail(self, job_id: str, error: str) -> None:
        """Record that running job ``job_id`` failed, and why."""
        self._finish(job_id, JobStatus.FAILED, error)

    def fail_interrupted(self, error: str) -> list[Job]:
        """Fail every job left running, with ``error``, and return them. Only for a worker starting: no other
        worker can be running one."""
        with self._session() as session, session.begin():
            jobs = list(session.exec(select(Job).where(Job.status == JobStatus.RUNNING)).all())
            for job in jobs:
                job.status, job.error, job.finished_at = JobStatus.FAILED, error, _now()
                job.phase, job.phase_started_at, job.phase_detail = None, None, None
        return jobs

    def get(self, job_id: str) -> Job:
        """The job with ``job_id``. Raises ``JobNotFoundError``."""
        with self._session() as session:
            job = session.get(Job, job_id)
        if job is None:
            raise JobNotFoundError(f"no job has ID {job_id!r}")
        return job

    def latest(self, resource_type: str, resource_ids: Sequence[str]) -> dict[str, Job]:
        """The most recently submitted job of each of ``resource_ids`` (those with none are left out)."""
        if not resource_ids:
            return {}
        with self._session() as session:
            jobs = session.exec(
                select(Job)
                .where(Job.resource_type == resource_type, col(Job.resource_id).in_(resource_ids))
                .order_by(col(Job.created_at), col(Job.id))
            ).all()
        return {job.resource_id: job for job in jobs}  # later jobs replace earlier ones

    def cancel_queued(self, resource_type: str, resource_id: str) -> int:
        """Remove the resource's queued jobs (not a running one), and return how many there were."""
        statement = delete(Job).where(
            and_(
                col(Job.resource_type) == resource_type,
                col(Job.resource_id) == resource_id,
                col(Job.status) == JobStatus.QUEUED,
            )
        )
        with self._session() as session, session.begin():
            return session.connection().execute(statement).rowcount

    def forget(self, resource_type: str, resource_id: str) -> None:
        """Remove the resource's finished jobs (for a resource that no longer exists)."""
        statement = delete(Job).where(
            and_(
                col(Job.resource_type) == resource_type,
                col(Job.resource_id) == resource_id,
                col(Job.status).in_([JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED]),
            )
        )
        with self._session() as session, session.begin():
            session.connection().execute(statement)

    def _finish(self, job_id: str, status: JobStatus, error: str | None) -> None:
        statement = (
            update(Job)
            .where(and_(col(Job.id) == job_id, col(Job.status) == JobStatus.RUNNING))
            .values(status=status, error=error, finished_at=_now(), **NO_PHASE)
        )
        with self._session() as session, session.begin():
            if not session.connection().execute(statement).rowcount:
                raise JobNotFoundError(f"no running job has ID {job_id!r}")

    def _session(self) -> Session:
        return Session(self._engine, expire_on_commit=False)
