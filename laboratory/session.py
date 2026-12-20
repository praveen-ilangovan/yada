"""A research session and its container.

- Experiment 001: the lifecycle.
- Experiment 002: a collection's documents.
- Experiment 003: Bash commands.
- Experiment 004: the safeguards needed before a model controls execution.

One session has one container. The container is created eagerly when the session starts, stays running while the
session is open, and is stopped and removed when the session closes::

    with Session() as session:
        ...  # session.container is the running container's ID

**The container:**
- runs as the image's non-root user;
- has no network (``--network none``);
- has no capabilities (``--cap-drop ALL``) and no privilege escalation (``no-new-privileges``);
- has no host mounts;
- is never pulled (``--pull never``) and runs natively on arm64;
- has a read-only root filesystem. The writable areas are ``/workspace`` (the working area) and ``/tmp``, both
  ``tmpfs``, size-limited, ``nosuid`` and ``nodev``, and discarded with the container;
- is limited to 1 GB of memory (no swap), one CPU and 128 processes.

**A collection's documents.** A session may name a collection. That is a real directory directly inside the
collections directory (``laboratory/collections/`` by default), not a symbolic link. It is mounted read-only at
``/documents``, and nothing else from the host is mounted. A name is a single path component, so selection cannot
leave the collections directory.

**Commands.** ``session.execute(command)`` runs ``command`` with a new ``bash -c`` in the session's container:
- as the container's user, in ``/workspace``, with no stdin;
- under coreutils ``timeout`` inside the container. On expiry, the command's process group gets ``SIGTERM``, then
  ``SIGKILL`` two seconds later;
- one command at a time per session.

The result carries stdout and stderr (each kept up to ``OUTPUT_BYTES``, with its full size counted), the exit code
and the duration. After every command, every process in the container except process 1 is killed, so nothing a
command started outlives it, detached or not.

**Tied to the harness process.** Process 1 is a Bash loop that reads the stdin the harness holds open, and reaps
orphaned processes. If the harness dies without closing the session, even through ``SIGKILL``, the stdin reaches end
of file, the loop ends, and ``--rm`` removes the container.

The Docker CLI is called directly; there are no new dependencies.
"""

from __future__ import annotations

import re
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import IO

IMAGE = "yada-laboratory:001"
LABEL = "org.yada.laboratory.session"
STARTUP_SECONDS = 30.0
COLLECTIONS = Path(__file__).resolve().parent / "collections"
DOCUMENTS = "/documents"
TIMEOUT_SECONDS = 30.0
KILL_AFTER_SECONDS = 2.0  # after SIGTERM, a command that has not stopped gets SIGKILL
TIMED_OUT = (124, 137)  # coreutils timeout's statuses: stopped by SIGTERM, or by SIGKILL
WORKSPACE = "/workspace"
OUTPUT_BYTES = 16_384  # of each stream, kept per command; the rest is counted and discarded
LIMITS = [
    "--read-only",
    "--tmpfs", f"{WORKSPACE}:rw,nosuid,nodev,size=256m,uid=10001,gid=10001,mode=0700",
    "--tmpfs", "/tmp:rw,nosuid,nodev,size=64m",
    "--memory", "1g", "--memory-swap", "1g", "--cpus", "1", "--pids-limit", "128",
]  # fmt: skip
KEEPALIVE = "while read -r _; do :; done"  # process 1: ends at the end of stdin, and reaps orphans meanwhile
CLEANUP = "kill -KILL -1 2>/dev/null; true"  # every process but process 1 and the caller
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")  # one path component: no separators, never "." or ".."


class SessionError(RuntimeError):
    """A session's container could not be started or removed."""


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=False)


def collection_path(name: str, collections: Path = COLLECTIONS) -> Path:
    """The directory of collection ``name``: a real directory directly inside ``collections``, never a symlink."""
    if not NAME.fullmatch(name):
        raise SessionError(
            f"invalid collection name {name!r}: one name, of letters, digits, '.', '_' and '-', starting with a letter"
            " or digit"
        )
    try:
        root = collections.resolve(strict=True)
    except OSError as error:
        raise SessionError(f"the collections directory {collections} does not exist") from error
    path = root / name
    if path.is_symlink():
        raise SessionError(f"collection {name!r} is a symbolic link; collections must be real directories")
    if not path.is_dir():
        raise SessionError(f"no collection {name!r} in {root}")
    if path.resolve().parent != root or "," in str(path):  # defensive; a comma would break the --mount option
        raise SessionError(f"collection {name!r} cannot be mounted from {path}")
    return path


@dataclass(frozen=True)
class Execution:
    """One command's result. Output is decoded as UTF-8, with undecodable bytes replaced."""

    stdout: str
    stderr: str
    exit_code: int
    seconds: float
    timed_out: bool
    stdout_bytes: int
    """The size of the command's whole stdout; more than ``OUTPUT_BYTES`` means ``stdout`` was cut."""
    stderr_bytes: int


def _drain(stream: IO[bytes], limit: int, into: list[tuple[bytes, int]]) -> None:
    """Read ``stream`` to its end, keeping its first ``limit`` bytes and counting all of them."""
    kept, total = bytearray(), 0
    while chunk := stream.read(65_536):
        total += len(chunk)
        if len(kept) < limit:
            kept += chunk[: limit - len(kept)]
    into.append((bytes(kept), total))


class Session:
    """One research session and its one container."""

    def __init__(self, image: str = IMAGE, collection: str | None = None, collections: Path = COLLECTIONS) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.image = image
        self.collection = collection  # mounted read-only at /documents; None mounts nothing
        self.collections = collections
        self.container: str | None = None  # the container's full ID while the session is open
        self._process: subprocess.Popen[bytes] | None = None
        self._executing = threading.Lock()  # one command at a time: the cleanup after each kills everything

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
        mount = []
        if self.collection is not None:  # checked before any container exists
            source = collection_path(self.collection, self.collections)
            mount = ["--mount", f"type=bind,source={source},target={DOCUMENTS},readonly"]
        try:
            self._process = subprocess.Popen(
                [
                    "docker", "run", "--interactive", "--rm", "--pull", "never", "--platform", "linux/arm64",
                    "--name", f"yada-lab-{self.id}", "--label", f"{LABEL}={self.id}",
                    "--network", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                    *LIMITS, *mount, self.image, "bash", "-c", KEEPALIVE,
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

    def execute(self, command: str, timeout: float = TIMEOUT_SECONDS) -> Execution:
        """Run ``command`` with a new ``bash -c`` in the session's container, and return its result."""
        with self._executing:
            if self.container is None:
                raise SessionError(f"session {self.id} is not open")
            started = time.monotonic()
            process = subprocess.Popen(
                ["docker", "exec", "--workdir", WORKSPACE, self.container,
                 "timeout", f"--kill-after={KILL_AFTER_SECONDS}", str(timeout), "bash", "-c", command],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )  # fmt: skip
            out: list[tuple[bytes, int]] = []
            err: list[tuple[bytes, int]] = []
            readers = [
                threading.Thread(target=_drain, args=(process.stdout, OUTPUT_BYTES, out)),
                threading.Thread(target=_drain, args=(process.stderr, OUTPUT_BYTES, err)),
            ]
            for reader in readers:
                reader.start()
            try:
                exit_code = process.wait(timeout=timeout + KILL_AFTER_SECONDS + 10)  # only if Docker stops responding
            except subprocess.TimeoutExpired as error:
                process.kill()
                raise SessionError(f"session {self.id}: docker exec did not return") from error
            finally:
                for reader in readers:
                    reader.join()
            seconds = time.monotonic() - started
            _docker("exec", self.container, "bash", "-c", CLEANUP)
            (stdout, stdout_bytes), (stderr, stderr_bytes) = out[0], err[0]
            if exit_code != 0 and not self._mine("--filter", "status=running"):
                raise SessionError(f"session {self.id}: the container is not running: {stderr.decode().strip()}")
            return Execution(
                stdout=stdout.decode(errors="replace"),
                stderr=stderr.decode(errors="replace"),
                exit_code=exit_code,
                seconds=seconds,
                timed_out=exit_code in TIMED_OUT and seconds >= timeout,
                stdout_bytes=stdout_bytes,
                stderr_bytes=stderr_bytes,
            )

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
