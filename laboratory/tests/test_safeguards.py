"""Experiment 004's safeguards, needed before a model controls execution. Run against the real Docker daemon.

    uv run pytest laboratory/tests

What is ours to test:
- **Resource limits:** memory, processes and CPU are bounded, and the session survives reaching them.
- **Filesystem:** the root filesystem is read-only. ``/workspace`` and ``/tmp`` are writable, size-limited, empty at
  start and private to the session.
- **Output:** each stream is kept up to ``OUTPUT_BYTES``, with its full size counted.
- **Cleanup:** nothing a command started survives it (timed out, ``setsid``, ``nohup``), process 1 stays, and no
  zombies remain.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from laboratory.session import OUTPUT_BYTES, Session
from laboratory.tests.test_session import docker, image, inspect, run_in

__all__ = ["image"]

# Every process in the container other than the one listing them: pid, state, command.
PROCESSES = r"""for d in /proc/[0-9]*; do p=${d#/proc/}; [ "$p" = "$$" ] && continue
  read -r _ _ state _ < "$d/stat" 2>/dev/null || continue
  echo "$p $state $(tr '\0' ' ' < "$d/cmdline")"; done"""


@pytest.fixture
def session() -> Iterator[Session]:
    with Session(collection="alpha") as opened:
        yield opened


def others(session: Session) -> list[str]:
    """The processes other than process 1 and the listing's own (its Bash and its ``tr``), seen from outside."""
    listed = run_in(str(session.container), PROCESSES).stdout.splitlines()
    return [line for line in listed if not line.startswith("1 ") and " tr " not in f" {line.split(' ', 2)[2]}"]


def test_the_limits_are_set_on_the_container(session: Session) -> None:
    host = inspect(str(session.container))["HostConfig"]

    assert (host["Memory"], host["MemorySwap"], host["NanoCpus"], host["PidsLimit"]) == (2**30, 2**30, 10**9, 128)
    assert host["ReadonlyRootfs"] is True
    assert set(host["Tmpfs"]) == {"/workspace", "/tmp"}


def test_exceeding_memory_kills_the_command_and_the_session_survives(session: Session) -> None:
    result = session.execute("python -c \"b = bytearray(1536 * 1024 * 1024); print('allocated')\"")

    assert result.exit_code == 137 and "allocated" not in result.stdout  # killed by the kernel's OOM killer
    assert session.execute("echo alive").stdout == "alive\n"


def test_too_many_processes_fail_and_the_session_survives(session: Session) -> None:
    result = session.execute("for i in $(seq 300); do sleep 20 & done; wait", timeout=10)

    assert "Resource temporarily unavailable" in result.stderr
    assert others(session) == []  # the ones that did start are cleaned up
    assert session.execute("echo alive").stdout == "alive\n"


def test_the_root_filesystem_is_read_only_and_the_working_areas_are_writable(session: Session) -> None:
    for path in ("/etc/x", "/home/lab/x", "/usr/local/x", "/x"):
        result = session.execute(f"echo x > {path}")
        assert result.exit_code == 1 and "Read-only file system" in result.stderr, path

    written = session.execute("pwd; echo kept > note.txt && cat /workspace/note.txt; echo t > /tmp/t && cat /tmp/t")
    assert written.stdout == "/workspace\nkept\nt\n"
    assert session.execute("cat /workspace/note.txt").stdout == "kept\n"  # kept between commands


def test_the_working_area_is_empty_at_start_private_to_its_session_and_size_limited(session: Session) -> None:
    with Session() as other:
        assert other.execute("ls -A /workspace /tmp").stdout.split() == ["/tmp:", "/workspace:"]
        session.execute("echo mine > /workspace/mine")
        assert other.execute("test -e /workspace/mine").exit_code == 1

    full = session.execute("head -c 300M /dev/zero > /workspace/big")
    assert full.exit_code == 1 and "No space left on device" in full.stderr
    flags = session.execute("grep ' /workspace ' /proc/mounts").stdout
    assert "nosuid" in flags and "nodev" in flags and "size=262144k" in flags


def test_output_is_kept_up_to_the_bound_and_its_full_size_counted(session: Session) -> None:
    large = session.execute("head -c 1000000 /dev/zero | tr '\\0' a; head -c 50000 /dev/zero | tr '\\0' e >&2")
    small = session.execute("echo small")

    assert len(large.stdout) == OUTPUT_BYTES and large.stdout_bytes == 1_000_000
    assert len(large.stderr) == OUTPUT_BYTES and large.stderr_bytes == 50_000
    assert (small.stdout, small.stdout_bytes) == ("small\n", 6)


def test_endless_output_is_bounded_and_stopped_by_the_timeout(session: Session) -> None:
    result = session.execute("yes", timeout=2)

    assert result.timed_out
    assert len(result.stdout) == OUTPUT_BYTES and result.stdout_bytes > OUTPUT_BYTES


@pytest.mark.parametrize(
    "command",
    [
        "setsid sleep 41 > /dev/null 2>&1 &",  # its own session and process group
        "nohup sleep 42 > /dev/null 2>&1 &",  # detached in the background
        "(sleep 43 &) ; echo started",  # orphaned to process 1
        "setsid sleep 44 & sleep 30",  # escapes the timeout's process group
    ],
)
def test_nothing_a_command_started_outlives_it(session: Session, command: str) -> None:
    result = session.execute(command, timeout=2)

    assert others(session) == []  # no survivors and no zombies
    assert session.execute("echo alive").stdout == "alive\n"
    assert result.seconds < 6


def test_process_one_and_the_writable_areas_survive_the_cleanup(session: Session) -> None:
    session.execute("echo kept > /workspace/kept; sleep 60 &")

    assert session.execute("cat /workspace/kept").stdout == "kept\n"
    assert session.execute("tr '\\0' ' ' < /proc/1/cmdline").stdout.startswith("bash -c while read")


def test_the_process_listing_does_see_a_survivor(session: Session) -> None:
    """A positive control for ``others``: a process started outside ``execute`` (so not cleaned up) is listed."""
    docker("exec", "--detach", str(session.container), "sleep", "77")

    assert [line.split(" ", 2)[2] for line in others(session)] == ["sleep 77 "]
