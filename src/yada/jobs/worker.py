"""The worker: one process that runs queued jobs one at a time (``yada worker``).

It takes an exclusive OS file lock first, so a second worker refuses to start; the operating system releases the
lock when the process ends, however it ends. Holding the lock, it fails the jobs a previous worker left running
(they were interrupted), then repeatedly claims the oldest queued job, marks it running, hands it to ``execute``
and records whether it succeeded or failed. It waits ``poll_interval`` between looks at an empty queue. Stopped
(Ctrl-C or SIGTERM) while running a job, it records the job as failed before it exits.

The worker knows no domain: ``execute`` (``yada.executor``) resolves the job and calls the service.
"""

import fcntl
import logging
import os
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from yada.exceptions import YadaException
from yada.jobs.queue import JobQueue
from yada.models import Job

logger = logging.getLogger(__name__)

INTERRUPTED = "interrupted: the worker stopped while this job was running"
STOPPED = "interrupted: the worker was stopped while this job was running"


class WorkerAlreadyRunningError(YadaException):
    """Another worker holds the lock."""


@contextmanager
def worker_lock(path: Path) -> Iterator[None]:
    """Hold the exclusive worker lock at ``path`` (created if needed) for the block. Raises
    ``WorkerAlreadyRunningError`` at once if another process holds it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise WorkerAlreadyRunningError(f"another worker is running (it holds {str(path)!r})") from None
        yield
    finally:
        os.close(descriptor)  # releases the lock


class Worker:
    """Runs ``queue``'s jobs with ``execute``, one at a time."""

    def __init__(
        self,
        queue: JobQueue,
        execute: Callable[[Job], None],
        lock_path: Path,
        poll_interval: float = 1.0,
    ) -> None:
        self._queue = queue
        self._execute = execute
        self._lock_path = lock_path
        self._poll_interval = poll_interval

    def run(self, stop: threading.Event | None = None) -> None:
        """Run jobs until ``stop`` is set (forever if ``None``) or the process is interrupted.
        Raises ``WorkerAlreadyRunningError``."""
        stop = stop or threading.Event()
        with worker_lock(self._lock_path):
            for job in self._queue.fail_interrupted(INTERRUPTED):
                logger.warning("job %s (%s %s %s) was interrupted: failed", job.id, *_describe(job))
            logger.info("worker ready")
            while not stop.is_set():
                if not self.run_next():
                    stop.wait(self._poll_interval)

    def run_next(self) -> bool:
        """Claim and run the oldest queued job; ``False`` if none is queued. Requires the lock."""
        job = self._queue.claim_next()
        if job is None:
            return False
        logger.info("job %s: %s %s %s started", job.id, *_describe(job))
        try:
            self._execute(job)
        except YadaException as error:
            self._queue.fail(job.id, str(error))
            logger.warning("job %s failed: %s", job.id, error)
        except Exception as error:
            self._queue.fail(job.id, f"internal error: {type(error).__name__}: {error}")
            logger.exception("job %s failed with an unexpected error", job.id)
        except BaseException:  # Ctrl-C or SIGTERM: record it, then stop
            self._queue.fail(job.id, STOPPED)
            logger.warning("job %s: stopped", job.id)
            raise
        else:
            self._queue.succeed(job.id)
            logger.info("job %s succeeded", job.id)
        return True


def _describe(job: Job) -> tuple[str, str, str]:
    return job.operation, job.resource_type, job.resource_id
