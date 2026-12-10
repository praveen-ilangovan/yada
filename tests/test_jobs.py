"""The job queue and the worker: order, outcomes, interruption and the single-worker lock."""

import threading
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError

from yada.exceptions import YadaException
from yada.ids import YadaId
from yada.jobs.queue import JobQueue, JobRequest
from yada.jobs.worker import INTERRUPTED, STOPPED, Worker, WorkerAlreadyRunningError, worker_lock
from yada.models import Collection, CollectionDocument, Job, JobStatus


@pytest.fixture
def queue(engine: Engine) -> JobQueue:
    return JobQueue(engine)


def request(resource_id: str = "r1", operation: str = "op") -> JobRequest:
    return JobRequest(operation, "thing", resource_id)


def test_jobs_are_claimed_oldest_first_and_one_at_a_time(queue: JobQueue) -> None:
    first, second = queue.submit(request("a")), queue.submit(request("b"))

    claimed = queue.claim_next()
    assert claimed is not None and claimed.id == first.id and claimed.status is JobStatus.RUNNING
    assert claimed.started_at is not None
    again = queue.claim_next()
    assert again is not None and again.id == second.id
    assert queue.claim_next() is None


def test_outcomes_are_recorded(queue: JobQueue) -> None:
    good, bad = queue.submit(request("a")), queue.submit(request("b"))
    queue.claim_next(), queue.claim_next()

    queue.succeed(good.id)
    queue.fail(bad.id, "it broke")

    assert queue.get(good.id).status is JobStatus.SUCCEEDED and queue.get(good.id).finished_at is not None
    assert (queue.get(bad.id).status, queue.get(bad.id).error) == (JobStatus.FAILED, "it broke")


def test_a_job_is_submitted_with_its_rows_or_not_at_all(queue: JobQueue, engine: Engine) -> None:
    orphan = CollectionDocument(
        collection_id=YadaId("missing"), document_id=YadaId("missing")
    )  # violates its foreign keys

    with pytest.raises(IntegrityError):
        queue.submit(request("x"), with_rows=[orphan])

    assert queue.claim_next() is None
    queue.submit(request("y"), with_rows=[Collection(name="c")])
    assert queue.latest("thing", ["y"])["y"].status is JobStatus.QUEUED


def test_the_latest_job_of_each_resource_is_found(queue: JobQueue) -> None:
    queue.submit(request("a"))
    later = queue.submit(request("a"))
    other = queue.submit(request("b"))

    latest = queue.latest("thing", ["a", "b", "c"])

    assert {key: job.id for key, job in latest.items()} == {"a": later.id, "b": other.id}


def test_queued_jobs_are_cancelled_and_finished_ones_forgotten_but_a_running_one_stays(queue: JobQueue) -> None:
    running = queue.submit(request("a"))
    queue.claim_next()
    queue.submit(request("a"))

    assert queue.cancel_queued("thing", "a") == 1
    queue.forget("thing", "a")
    assert queue.latest("thing", ["a"])["a"].id == running.id
    queue.succeed(running.id)
    queue.forget("thing", "a")
    assert queue.latest("thing", ["a"]) == {}


def worker(
    queue: JobQueue, tmp_path: Path, execute: list[Job] | None = None, error: BaseException | None = None
) -> Worker:
    ran = execute if execute is not None else []

    def run(job: Job) -> None:
        ran.append(job)
        if error is not None:
            raise error

    return Worker(queue, run, tmp_path / "worker.lock", poll_interval=0.01)


def test_the_worker_runs_a_job_and_records_success(queue: JobQueue, tmp_path: Path) -> None:
    job = queue.submit(request())
    ran: list[Job] = []

    assert worker(queue, tmp_path, ran).run_next() is True

    assert [j.id for j in ran] == [job.id] and ran[0].status is JobStatus.RUNNING
    assert queue.get(job.id).status is JobStatus.SUCCEEDED
    assert worker(queue, tmp_path).run_next() is False


def test_a_failing_job_records_the_error_and_the_worker_carries_on(queue: JobQueue, tmp_path: Path) -> None:
    expected, unexpected = queue.submit(request("a")), queue.submit(request("b"))

    worker(queue, tmp_path, error=YadaException("not parsed")).run_next()
    worker(queue, tmp_path, error=RuntimeError("boom")).run_next()

    assert queue.get(expected.id).error == "not parsed"
    assert queue.get(unexpected.id).error == "internal error: RuntimeError: boom"


def test_a_stopped_worker_records_its_job_as_failed(queue: JobQueue, tmp_path: Path) -> None:
    job = queue.submit(request())

    with pytest.raises(KeyboardInterrupt):
        worker(queue, tmp_path, error=KeyboardInterrupt()).run_next()

    assert (queue.get(job.id).status, queue.get(job.id).error) == (JobStatus.FAILED, STOPPED)


def test_a_starting_worker_fails_the_jobs_left_running_and_then_runs_the_queue(queue: JobQueue, tmp_path: Path) -> None:
    interrupted = queue.submit(request("a"))
    queue.claim_next()  # a worker that was killed while running it
    waiting = queue.submit(request("b"))
    stop = threading.Event()
    ran: list[Job] = []

    def run(job: Job) -> None:
        ran.append(job)
        stop.set()

    Worker(queue, run, tmp_path / "worker.lock", poll_interval=0.01).run(stop)

    assert (queue.get(interrupted.id).status, queue.get(interrupted.id).error) == (JobStatus.FAILED, INTERRUPTED)
    assert [job.id for job in ran] == [waiting.id] and queue.get(waiting.id).status is JobStatus.SUCCEEDED


def test_only_one_worker_holds_the_lock(tmp_path: Path) -> None:
    lock = tmp_path / "data" / "worker.lock"
    with worker_lock(lock), pytest.raises(WorkerAlreadyRunningError), worker_lock(lock):
        pass
    with worker_lock(lock):  # released when the holder ends
        pass
