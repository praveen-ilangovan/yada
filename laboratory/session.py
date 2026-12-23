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

**Persistent Python (Experiment 015), optional.** ``Session(kernel=True)`` (image 003 or later) starts one Python
kernel per session (``/opt/laboratory/kernel.py``), held through a long-lived ``docker exec -i``.
- **The channel:** one JSON object per line over the kernel's stdin and stdout.
- **Executions:** ``session.execute_python(code, on_llm_query, timeout)`` runs ``code`` in the kernel's one
  namespace. Each ``llm_query`` the code makes is answered by ``on_llm_query``; the container never reaches a model or
  a network itself.
- **Time limits:** an execution past ``timeout`` is interrupted (SIGINT). If it does not stop within
  ``INTERRUPT_GRACE_SECONDS``, or if the kernel ends, the kernel is restarted with an empty namespace, and the result
  says so.
- **The cleanup** after every command and execution kills every process except process 1 and the kernel. So
  processes a command or the kernel's code started still never outlive their call.

**Skills (Experiment 015), optional.** ``Session(skills=[...])`` mounts each named directory of ``laboratory/skills/``
read-only at ``/skills/<name>``. Names are checked as collection names are.

The Docker CLI is called directly; there are no new dependencies.
"""

from __future__ import annotations

import contextlib
import json
import queue
import re
import subprocess
import threading
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import IO, Any

IMAGE = "yada-laboratory:001"
LABEL = "org.yada.laboratory.session"
STARTUP_SECONDS = 30.0
COLLECTIONS = Path(__file__).resolve().parent / "collections"
SKILLS = Path(__file__).resolve().parent / "skills"
SKILLS_MOUNT = "/skills"
KERNEL = "/opt/laboratory/kernel.py"
KERNEL_STARTUP_SECONDS = 30.0
INTERRUPT_GRACE_SECONDS = 15.0  # after SIGINT, an execution that has not stopped gets its kernel restarted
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


def _cleanup(kernel: int | None) -> str:
    """The cleanup command: every process but process 1, the caller and, when there is one, the kernel."""
    if kernel is None:
        return CLEANUP
    return (
        'for d in /proc/[0-9]*; do p="${d#/proc/}"; '
        f'case "$p" in 1|"$$"|{kernel}) ;; *) kill -KILL "$p" 2>/dev/null ;; esac; done; true'
    )


NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")  # one path component: no separators, never "." or ".."


class SessionError(RuntimeError):
    """A session's container could not be started or removed."""


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=False)


def collection_path(name: str, collections: Path = COLLECTIONS, kind: str = "collection") -> Path:
    """The directory of collection ``name``: a real directory directly inside ``collections``, never a symlink.
    (Skills are checked the same way, with ``kind="skill"``.)"""
    if not NAME.fullmatch(name):
        raise SessionError(
            f"invalid {kind} name {name!r}: one name, of letters, digits, '.', '_' and '-', starting with a letter"
            " or digit"
        )
    try:
        root = collections.resolve(strict=True)
    except OSError as error:
        raise SessionError(f"the {kind}s directory {collections} does not exist") from error
    path = root / name
    if path.is_symlink():
        raise SessionError(f"{kind} {name!r} is a symbolic link; {kind}s must be real directories")
    if not path.is_dir():
        raise SessionError(f"no {kind} {name!r} in {root}")
    if path.resolve().parent != root or "," in str(path):  # defensive; a comma would break the --mount option
        raise SessionError(f"{kind} {name!r} cannot be mounted from {path}")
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


@dataclass(frozen=True)
class PythonExecution:
    """One execution in the session's Python kernel. Output is kept up to ``OUTPUT_BYTES`` per stream."""

    status: str
    """``ok``, ``error`` (an exception was raised), ``interrupted`` (stopped at the time limit; the namespace was
    kept) or ``restarted`` (the kernel was restarted; the namespace is empty)."""
    stdout: str
    stderr: str
    seconds: float
    stdout_bytes: int
    stderr_bytes: int
    note: str | None = None
    """Why the kernel was restarted, when it was."""
    llm_queries: int = 0
    """How many ``llm_query`` calls the execution made."""


LlmQueryHandler = Callable[[str, float], dict[str, Any]]
"""Answers one ``llm_query``: given the prompt and the seconds left in the execution, returns the reply frame,
``{"type": "llm_reply", "text": ...}`` or ``{"type": "llm_error", "kind": ..., "message": ...}``."""


class _Kernel:
    """The session's Python kernel process and its channel."""

    def __init__(self, container: str) -> None:
        self.process = subprocess.Popen(
            ["docker", "exec", "--interactive", "--workdir", WORKSPACE, container, "python3", "-u", KERNEL],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.frames: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self.stderr: list[bytes] = []
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._read_stderr, daemon=True).start()
        try:
            ready = self.frames.get(timeout=KERNEL_STARTUP_SECONDS)
        except queue.Empty:
            ready = None
        if ready is None or ready.get("type") != "ready":
            self.stop()
            raise SessionError(f"the Python kernel did not start: {b''.join(self.stderr).decode(errors='replace')}")
        self.pid = int(ready["pid"])

    def _read(self) -> None:
        assert self.process.stdout is not None
        for line in self.process.stdout:
            try:
                self.frames.put(json.loads(line))
            except ValueError:
                continue  # not a frame; the protocol's own descriptors carry frames only
        self.frames.put(None)  # the kernel has ended

    def _read_stderr(self) -> None:
        assert self.process.stderr is not None
        for line in self.process.stderr:
            if sum(map(len, self.stderr)) < OUTPUT_BYTES:
                self.stderr.append(line)

    def send(self, frame: dict[str, Any]) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write((json.dumps(frame) + "\n").encode())
        self.process.stdin.flush()

    def stop(self) -> None:
        if self.process.stdin:
            with contextlib.suppress(OSError):
                self.process.stdin.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()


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

    def __init__(
        self,
        image: str = IMAGE,
        collection: str | None = None,
        collections: Path = COLLECTIONS,
        kernel: bool = False,
        skills: Sequence[str] = (),
        skills_root: Path = SKILLS,
    ) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.kernel = kernel  # start a persistent Python kernel (image 003 or later)
        self.skills = list(skills)  # mounted read-only at /skills/<name>
        self.skills_root = skills_root
        self._kernel: _Kernel | None = None
        self.kernel_restarts = 0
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
        for name in self.skills:
            source = collection_path(name, self.skills_root, kind="skill")
            mount += ["--mount", f"type=bind,source={source},target={SKILLS_MOUNT}/{name},readonly"]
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
                    if self.kernel:
                        self._kernel = _Kernel(self.container)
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
            _docker("exec", self.container, "bash", "-c", self._cleanup_command())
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

    def _cleanup_command(self) -> str:
        return _cleanup(self._kernel.pid if self._kernel is not None else None)

    def execute_python(
        self, code: str, on_llm_query: LlmQueryHandler, timeout: float, limit: int = OUTPUT_BYTES
    ) -> PythonExecution:
        """Run ``code`` in the session's Python kernel, answering its ``llm_query`` calls with ``on_llm_query``.
        ``limit`` is how much of each output stream is kept (Experiment 016's RLM loop keeps more than the default)."""
        with self._executing:
            if self.container is None:
                raise SessionError(f"session {self.id} is not open")
            if self._kernel is None:
                raise SessionError(f"session {self.id} has no Python kernel")
            started = time.monotonic()
            deadline = started + timeout
            queries = 0
            kernel = self._kernel
            kernel.send({"type": "execute", "code": code, "limit": limit})
            interrupted_at: float | None = None
            result: dict[str, Any] | None = None
            note: str | None = None
            while result is None:
                wait = (
                    deadline if interrupted_at is None else interrupted_at + INTERRUPT_GRACE_SECONDS
                ) - time.monotonic()
                try:
                    frame = kernel.frames.get(timeout=max(wait, 0.0))
                except queue.Empty:
                    if interrupted_at is None:
                        interrupted_at = time.monotonic()
                        _docker(
                            "exec", self.container, "bash", "-c", f"kill -INT {kernel.pid}"
                        )  # kill is a bash builtin here
                        continue
                    note = (f"the execution did not stop within {INTERRUPT_GRACE_SECONDS:.0f} seconds of being "
                            "interrupted")  # fmt: skip
                    break
                if frame is None:
                    note = "the Python process ended (for example, it ran out of memory or exited)"
                    break
                if frame.get("type") == "llm_query":
                    queries += 1
                    kernel.send(on_llm_query(str(frame.get("prompt", "")), max(deadline - time.monotonic(), 0.0)))
                elif frame.get("type") == "result":
                    result = frame
            seconds = time.monotonic() - started
            if result is None:
                self._restart_kernel()
                execution = PythonExecution("restarted", "", "", seconds, 0, 0, note, queries)
            else:
                status = str(result["status"])
                if status == "interrupted" and interrupted_at is None:
                    status = "error"  # a KeyboardInterrupt the code raised itself, not the time limit
                execution = PythonExecution(
                    status, str(result["stdout"]), str(result["stderr"]), seconds,
                    int(result["stdout_bytes"]), int(result["stderr_bytes"]), None, queries,
                )  # fmt: skip
            _docker("exec", self.container, "bash", "-c", self._cleanup_command())
            return execution

    def _restart_kernel(self) -> None:
        assert self.container is not None
        if self._kernel is not None:
            _docker("exec", self.container, "bash", "-c", f"kill -KILL {self._kernel.pid} 2>/dev/null; true")
            self._kernel.stop()
        self.kernel_restarts += 1
        self._kernel = _Kernel(self.container)

    def close(self) -> None:
        """Stop and remove the session's container. Closing a closed session does nothing."""
        if self._process is None:
            return
        self._abandon()
        if self._mine():
            raise SessionError(f"session {self.id}: its container was not removed")

    def _abandon(self) -> None:
        """Remove this session's container, if any, and end the Docker CLI process holding it."""
        if self._kernel is not None:
            self._kernel.stop()
            self._kernel = None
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
