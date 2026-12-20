"""Experiment 003: Bash commands in the session's container, against the real Docker daemon.

    uv run pytest laboratory/tests

We stand in for the agent and supply the commands ourselves. What is ours to test:
- a command runs with a new Bash in the session's own container, against its collection;
- stdout, stderr, exit code and duration come back;
- pipes, redirects and chaining work as Bash gives them;
- failures are reported as results;
- a timed-out command is stopped inside the container, its pipelines and background children included, and the
  session stays usable.

Commands only read the repository's collections.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from laboratory.session import COLLECTIONS, KILL_AFTER_SECONDS, Session, SessionError
from laboratory.tests.test_session import docker, image

__all__ = ["image"]

ALPHA = COLLECTIONS / "alpha"

# The processes in the container whose arguments are exactly `sleep <seconds>`, for each marker given.
LEFTOVERS = r"""python - "$@" <<'EOF'
import os, sys
for pid in filter(str.isdigit, os.listdir("/proc")):
    try:
        argv = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")[:-1]
    except OSError:
        continue
    if argv[:1] == [b"sleep"] and argv[1:2] and argv[1].decode() in sys.argv[1:]:
        print(pid, *[a.decode() for a in argv])
EOF"""


@pytest.fixture(scope="module")
def alpha() -> Iterator[Session]:
    with Session(collection="alpha") as session:
        yield session


def host_files(root: os.PathLike[str]) -> list[str]:
    return sorted(
        "/documents/" + os.path.relpath(os.path.join(here, name), root)
        for here, _, files in os.walk(root)
        for name in files
    )


def test_lists_the_files_of_the_mounted_collection(alpha: Session) -> None:
    result = alpha.execute("ls /documents")

    assert (result.exit_code, result.stderr, result.timed_out) == (0, "", False)
    assert result.stdout.split() == sorted(p.name for p in ALPHA.iterdir())
    assert 0 < result.seconds < 5


def test_discovers_nested_files(alpha: Session) -> None:
    result = alpha.execute("find /documents -type f | sort")

    assert result.exit_code == 0
    assert result.stdout.splitlines() == host_files(ALPHA)


def test_reads_file_contents_exactly(alpha: Session) -> None:
    result = alpha.execute("cat /documents/reports/2024/summary.txt")

    assert result.stdout == (ALPHA / "reports" / "2024" / "summary.txt").read_text()


def test_inspects_file_sizes_and_types(alpha: Session) -> None:
    sizes = alpha.execute("find /documents -type f -printf '%s %p\\n' | sort -k2")
    types = alpha.execute("file --brief --mime-type /documents/README.txt /documents/payments.csv /documents/reports")

    assert sizes.stdout.splitlines() == [
        f"{os.path.getsize(ALPHA / path.removeprefix('/documents/'))} {path}" for path in host_files(ALPHA)
    ]
    assert types.stdout.split() == ["text/plain", "text/csv", "inode/directory"]


def test_executes_python(alpha: Session) -> None:
    script = (
        "python -c \"import csv, sys; rows = list(csv.DictReader(open('/documents/payments.csv')));"
        " print(len(rows), sum(float(r['amount']) for r in rows), sys.version.split()[0])\""
    )

    result = alpha.execute(script)

    count, total, version = result.stdout.split()
    assert (count, total) == ("2", "219.5")
    assert version.startswith("3.12.")


def test_pipes_redirects_and_chaining_behave_as_in_bash(alpha: Session) -> None:
    piped = alpha.execute("tail -n +2 /documents/payments.csv | cut -d, -f3 | awk '{s += $1} END {print s}'")
    streams = alpha.execute("echo to-stdout; echo to-stderr >&2")
    merged = alpha.execute("ls /documents/missing 2>&1")
    redirected = alpha.execute("grep -c , /documents/payments.csv > /tmp/count && cat /tmp/count")
    chained = alpha.execute("false || echo recovered; true && echo continued; false; echo status $?")

    assert piped.stdout == "219.5\n"
    assert (streams.stdout, streams.stderr) == ("to-stdout\n", "to-stderr\n")
    assert "No such file or directory" in merged.stdout and merged.stderr == "" and merged.exit_code == 2
    assert redirected.stdout == "3\n"
    assert chained.stdout == "recovered\ncontinued\nstatus 1\n"


@pytest.mark.parametrize(
    ("command", "exit_code", "stderr"),
    [
        ("false", 1, ""),
        ("exit 7", 7, ""),
        ("cat /documents/absent.txt", 1, "No such file or directory"),
        ("no-such-command", 127, "command not found"),
        ("if then fi", 2, "syntax error"),
        ("echo partial; exit 3", 3, ""),
    ],
)
def test_unsuccessful_commands_return_their_status_and_stderr(
    alpha: Session, command: str, exit_code: int, stderr: str
) -> None:
    result = alpha.execute(command)

    assert result.exit_code == exit_code and not result.timed_out
    assert stderr in result.stderr
    if command.startswith("echo partial"):
        assert result.stdout == "partial\n"


@pytest.mark.parametrize(
    ("command", "marker", "exit_code", "at_least"),
    [
        ("echo before; sleep 31.5", "31.5", 124, 1.0),
        ("sleep 32.5 | cat", "32.5", 124, 1.0),
        ("sleep 33.5 & wait", "33.5", 124, 1.0),
        ("trap '' TERM; sleep 34.5", "34.5", 137, 1.0 + KILL_AFTER_SECONDS),  # ignores SIGTERM: needs SIGKILL
    ],
)
def test_a_timed_out_command_is_stopped_inside_the_container(
    alpha: Session, command: str, marker: str, exit_code: int, at_least: float
) -> None:
    result = alpha.execute(command, timeout=1.0)

    assert result.timed_out and result.exit_code == exit_code
    assert at_least <= result.seconds < at_least + 3
    if command.startswith("echo before"):
        assert result.stdout == "before\n"  # output before the timeout is kept
    assert alpha.execute(f"{LEFTOVERS.replace('$@', marker)}").stdout == ""  # nothing left running
    assert alpha.execute("echo still usable").stdout == "still usable\n"


def test_a_command_exiting_124_on_its_own_is_not_a_timeout(alpha: Session) -> None:
    result = alpha.execute("exit 124", timeout=5)

    assert result.exit_code == 124 and not result.timed_out


def test_commands_run_in_their_own_session_container() -> None:
    with Session(collection="alpha") as first, Session(collection="beta") as second:
        a, b = str(first.container), str(second.container)
        assert first.execute("hostname").stdout.strip() == a[:12]
        assert second.execute("hostname").stdout.strip() == b[:12]
        assert first.execute("ls /documents").stdout.split() == sorted(p.name for p in ALPHA.iterdir())
        beta = sorted(p.name for p in (COLLECTIONS / "beta").iterdir())
        assert second.execute("ls /documents").stdout.split() == beta
        assert first.execute("echo only-here > /tmp/marker").exit_code == 0
        assert second.execute("test -e /tmp/marker").exit_code == 1
        assert first.execute("cat /tmp/marker").stdout == "only-here\n"
        assert docker("exec", a, "cat", "/tmp/marker") == "only-here"  # Docker's view of the same container


def test_each_command_gets_a_new_bash_as_the_container_user_without_stdin(alpha: Session) -> None:
    first, second = alpha.execute("echo $$"), alpha.execute("echo $$")
    alpha.execute("export SETTING=1; cd /documents")

    assert first.stdout != second.stdout
    assert alpha.execute("echo ${SETTING:-unset} $PWD").stdout == "unset /workspace\n"  # Experiment 004's start
    assert alpha.execute("id -un").stdout == "lab\n"
    assert alpha.execute("cat").stdout == ""  # no stdin: returns at once rather than waiting


def test_output_that_is_not_utf8_is_replaced_not_lost(alpha: Session) -> None:
    result = alpha.execute("printf 'a\\377b'")

    assert result.stdout == "a�b"


def test_executing_without_an_open_container_fails_clearly() -> None:
    session = Session()
    with pytest.raises(SessionError, match="not open"):
        session.execute("true")

    session.start()
    docker("rm", "--force", str(session.container))
    with pytest.raises(SessionError, match="not running"):
        session.execute("true")
    session.close()

    with pytest.raises(SessionError, match="not open"):
        session.execute("true")
