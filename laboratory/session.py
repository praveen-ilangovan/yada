"""A research session and its container (Experiment 001: the container lifecycle only).

One session has one container. The container is created eagerly when the session starts, stays running while the
session is open, and is stopped and removed when the session closes::

    with Session() as session:
        ...  # session.container is the running container's ID

**The container:**
- runs as the image's non-root user;
- has no network (``--network none``);
- has no capabilities (``--cap-drop ALL``) and no privilege escalation (``no-new-privileges``);
- has no host mounts;
- is never pulled (``--pull never``) and runs natively on arm64.

**Tied to the harness process.** The container's only process is ``cat``, reading the stdin that the harness holds
open. If the harness dies without closing the session, even through ``SIGKILL``, the stdin reaches end of file, the
container exits, and ``--rm`` removes it.

The Docker CLI is called directly; there are no new dependencies.
"""

from __future__ import annotations

import subprocess
import time
import uuid
from types import TracebackType

IMAGE = "yada-laboratory:001"
LABEL = "org.yada.laboratory.session"
STARTUP_SECONDS = 30.0


class SessionError(RuntimeError):
    """A session's container could not be started or removed."""


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=False)


class Session:
    """One research session and its one container."""

    def __init__(self, image: str = IMAGE) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.image = image
        self.container: str | None = None  # the container's full ID while the session is open
        self._process: subprocess.Popen[bytes] | None = None

    def __enter__(self) -> Session:
        self.start()
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, traceback: TracebackType | None
    ) -> None:
        self.close()

    def _mine(self, *filters: str) -> list[str]:
        """The IDs of this session's containers: by its label, which no other session shares."""
        found = _docker("ps", "--all", "--quiet", "--no-trunc", "--filter", f"label={LABEL}={self.id}", *filters)
        if found.returncode != 0:
            raise SessionError(f"docker ps failed: {found.stderr.strip()}")
        return found.stdout.split()

    def start(self) -> None:
        """Create and start the session's container, and return once it is running."""
        if self._process is not None:
            raise SessionError(f"session {self.id} has already started")
        try:
            self._process = subprocess.Popen(
                [
                    "docker", "run", "--interactive", "--rm", "--pull", "never", "--platform", "linux/arm64",
                    "--name", f"yada-lab-{self.id}", "--label", f"{LABEL}={self.id}",
                    "--network", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                    self.image, "cat",
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )  # fmt: skip
            deadline = time.monotonic() + STARTUP_SECONDS
            while True:
                if self._process.poll() is not None:
                    stderr = self._process.stderr.read().decode().strip() if self._process.stderr else ""
                    raise SessionError(f"session {self.id}: the container did not start: {stderr}")
                running = self._mine("--filter", "status=running")
                if running:
                    self.container = running[0]
                    return
                if time.monotonic() > deadline:
                    raise SessionError(f"session {self.id}: the container was not running after {STARTUP_SECONDS} s")
                time.sleep(0.1)
        except BaseException:  # a failure or an interruption during startup leaves nothing behind
            self._abandon()
            raise

    def close(self) -> None:
        """Stop and remove the session's container. Closing a closed session does nothing."""
        if self._process is None:
            return
        self._abandon()
        if self._mine():
            raise SessionError(f"session {self.id}: its container was not removed")

    def _abandon(self) -> None:
        """Remove this session's container, if any, and end the Docker CLI process holding it."""
        process, self._process, self.container = self._process, None, None
        try:
            for container in self._mine():
                _docker("rm", "--force", container)
        except SessionError:
            pass  # Docker is unreachable; close() reports a container that remains
        finally:
            if process is not None:
                if process.stdin:
                    process.stdin.close()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                if process.stderr:
                    process.stderr.close()
