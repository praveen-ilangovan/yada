"""Experiment 001: the session's container lifecycle, against the real Docker daemon.

    uv run pytest laboratory/tests

Skipped when Docker is unavailable. The image is built once per run (cached by Docker after the first build).

What is ours to test: the image holds the runtimes and utilities; a session creates exactly one container, with the
isolation we ask for; sessions are independent; closing removes only the session's own container; startup failures,
interruptions and a killed harness leave nothing behind; containers, volumes and images that are not ours are
untouched.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from laboratory.session import IMAGE, LABEL, Session, SessionError

ROOT = Path(__file__).resolve().parents[2]
BASE = "python:3.12-slim-bookworm"


def docker(*args: str, check: bool = True) -> str:
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=check).stdout.strip()


def available() -> bool:
    try:
        return subprocess.run(["docker", "info"], capture_output=True, check=False, timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


pytestmark = pytest.mark.skipif(not available(), reason="Docker is not available")


def containers() -> set[str]:
    """Every container on the host, running or not."""
    return set(docker("ps", "--all", "--quiet", "--no-trunc").split())


def labelled(session_id: str) -> list[str]:
    return docker("ps", "--all", "--quiet", "--no-trunc", "--filter", f"label={LABEL}={session_id}").split()


def inspect(container: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(docker("inspect", container))[0]
    return found


def run_in(container: str, script: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", "exec", container, "bash", "-c", script], capture_output=True, text=True)


def gone(container: str, seconds: float = 15) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if container not in containers():
            return True
        time.sleep(0.2)
    return False


@pytest.fixture(scope="module", autouse=True)
def image() -> None:
    """Build the image (the first validation)."""
    subprocess.run(
        ["docker", "build", "--platform", "linux/arm64", "-t", IMAGE, str(ROOT / "laboratory" / "image")],
        check=True,
        capture_output=True,
    )


@pytest.fixture
def unrelated() -> Iterator[str]:
    """A container that is not the laboratory's, running throughout the test."""
    container = docker("run", "--detach", "--network", "none", "--label", "purpose=unrelated", BASE, "sleep", "600")
    yield container
    docker("rm", "--force", container, check=False)


def test_the_image_is_native_arm64_and_runs_as_a_non_root_user() -> None:
    found = json.loads(docker("image", "inspect", IMAGE))[0]

    assert found["Architecture"] == "arm64"
    assert found["Config"]["User"] == "lab"


def test_the_required_runtimes_and_utilities_are_available() -> None:
    with Session() as session:
        assert session.container is not None
        result = run_in(
            session.container,
            "set -e; bash --version | head -1; python --version; ls --version | head -1; find --version | head -1;"
            " file --version | head -1; id -u; id -un; file /bin/ls",
        )

    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0].startswith("GNU bash, version 5.")
    assert lines[1].startswith("Python 3.12.")
    assert lines[2].startswith("ls (GNU coreutils)")
    assert lines[3].startswith("find (GNU findutils)")
    assert lines[4].startswith("file-")
    assert lines[5:7] == ["10001", "lab"]
    assert "ELF 64-bit" in lines[7] and "ARM aarch64" in lines[7]


def test_starting_a_session_creates_exactly_one_running_container() -> None:
    before = containers()

    with Session() as session:
        created = containers() - before
        assert created == {session.container}
        assert labelled(session.id) == [session.container]
        assert inspect(str(session.container))["State"]["Running"] is True

    assert containers() == before


def test_the_container_has_no_network_privileges_or_host_mounts() -> None:
    with Session() as session:
        assert session.container is not None
        found = inspect(session.container)
        # The VM's kernel gives every namespace its fallback tunnel devices (tunl0, gre0, ...), all down; only the
        # interfaces that are up, and the routes, matter.
        interfaces = run_in(
            session.container,
            "for i in /sys/class/net/*/flags; do (( $(cat $i) & 1 )) && basename $(dirname $i); done; true",
        )
        routes = run_in(session.container, "tail -n +2 /proc/net/route")
        connect = run_in(
            session.container,
            "python -c \"import socket; socket.create_connection(('1.1.1.1', 53), timeout=3)\"",
        )
        escalate = run_in(session.container, "grep -E '^(CapEff|NoNewPrivs)' /proc/self/status")

    host = found["HostConfig"]
    assert host["NetworkMode"] == "none"
    assert host["Privileged"] is False
    assert host["CapDrop"] == ["ALL"]
    assert host["SecurityOpt"] == ["no-new-privileges"]
    assert found["Mounts"] == [] and not host["Binds"]
    assert found["Config"]["User"] == "lab"
    assert interfaces.stdout.split() == ["lo"]
    assert routes.stdout.strip() == ""
    assert connect.returncode != 0 and "Network is unreachable" in connect.stderr
    assert escalate.stdout.split() == ["CapEff:", "0000000000000000", "NoNewPrivs:", "1"]


def test_concurrent_sessions_have_independent_containers() -> None:
    sessions = [Session() for _ in range(3)]
    threads = [threading.Thread(target=s.start) for s in sessions]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    try:
        ids = [s.container for s in sessions]
        assert None not in ids and len(set(ids)) == 3
        first, second, third = (str(i) for i in ids)
        # /workspace, the writable area since Experiment 004 (the home directory is now read-only)
        assert run_in(first, "echo mine > /workspace/note").returncode == 0
        assert run_in(second, "test -e /workspace/note").returncode == 1  # nothing shared

        sessions[0].close()

        assert first not in containers()
        assert inspect(second)["State"]["Running"] and inspect(third)["State"]["Running"]
    finally:
        for s in sessions:
            s.close()
    assert not (set(ids) & containers())


def test_closing_a_session_removes_only_its_own_container(unrelated: str) -> None:
    volumes, images = docker("volume", "ls", "--quiet"), docker("images", "--quiet", "--no-trunc")
    with Session() as other:
        mine = Session()
        mine.start()
        container = mine.container

        mine.close()
        mine.close()  # closing again does nothing

        assert container not in containers()
        assert inspect(unrelated)["State"]["Running"] is True
        assert inspect(str(other.container))["State"]["Running"] is True
    assert unrelated in containers()
    assert docker("volume", "ls", "--quiet") == volumes
    assert docker("images", "--quiet", "--no-trunc") == images


def test_a_container_removed_from_outside_still_closes_cleanly(unrelated: str) -> None:
    session = Session()
    session.start()
    docker("rm", "--force", str(session.container))

    session.close()

    assert labelled(session.id) == []
    assert unrelated in containers()


def test_a_missing_image_fails_startup_without_pulling_or_leaving_a_container() -> None:
    before = containers()
    session = Session(image="yada-laboratory:does-not-exist")

    with pytest.raises(SessionError, match="did not start"):
        session.start()

    assert labelled(session.id) == []
    assert containers() == before
    assert session.container is None
    session.close()  # nothing to close


def test_an_unreachable_docker_daemon_fails_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOCKER_HOST", "unix:///nonexistent/docker.sock")

    with pytest.raises(SessionError):
        Session().start()


def test_an_interruption_during_startup_leaves_no_container(monkeypatch: pytest.MonkeyPatch) -> None:
    session = Session()
    real = session._mine
    existed: list[str] = []

    def interrupted(*filters: str) -> list[str]:
        if "status=running" in filters and not existed:
            deadline = time.monotonic() + 15
            while not existed and time.monotonic() < deadline:  # the container exists before the interruption
                existed.extend(labelled(session.id))
                time.sleep(0.1)
            raise KeyboardInterrupt
        return real(*filters)

    monkeypatch.setattr(session, "_mine", interrupted)

    with pytest.raises(KeyboardInterrupt):
        session.start()

    assert existed
    assert labelled(session.id) == []
    assert not (set(existed) & containers())


def test_an_interruption_inside_a_session_removes_its_container() -> None:
    session = Session()

    with pytest.raises(KeyboardInterrupt), session:
        container = session.container
        raise KeyboardInterrupt

    assert container not in containers()


HARNESS = (
    "import sys, time\n"
    "from laboratory.session import Session\n"
    "session = Session(); session.start()\n"
    "print(session.container, flush=True)\n"
    "time.sleep(600)\n"
)


@pytest.mark.parametrize("sent", [signal.SIGKILL, signal.SIGTERM, signal.SIGINT])
def test_a_harness_that_dies_without_closing_leaves_no_container(sent: signal.Signals, unrelated: str) -> None:
    harness = subprocess.Popen(
        [sys.executable, "-c", HARNESS],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        env={**os.environ},
    )
    assert harness.stdout is not None
    container = harness.stdout.readline().strip()
    assert container in containers()

    harness.send_signal(sent)
    harness.wait(timeout=15)

    assert gone(container)
    assert unrelated in containers()
