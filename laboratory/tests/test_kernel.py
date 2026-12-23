"""Experiment 015's persistent Python kernel, in real sessions (image 003), with a scripted ``llm_query`` handler.

    uv run pytest laboratory/tests/test_kernel.py

Skipped when Docker is unavailable. Image 003 is built once per run (cached by Docker after the first build).

What is ours to test:
- one namespace persists across executions: variables, functions, imports and open objects;
- the last expression is printed;
- prints and subprocess output are captured without disturbing the channel;
- an exception is reported, and the namespace keeps what ran before it;
- output is cut at the bound, and its full size reported;
- the time limit interrupts and keeps the namespace;
- an execution that ignores the interrupt, and a kernel that ends, are restarted with an empty namespace, and say so;
- the cleanup kills processes started by code or by bash, but not the kernel;
- ``llm_query`` reaches the handler, returns its text, raises the right exception for each error kind, and is
  counted;
- the kernel has no network;
- skills are mounted read-only;
- a session without a kernel refuses python executions.
"""

from __future__ import annotations

import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from laboratory.session import OUTPUT_BYTES, Session, SessionError
from laboratory.tests.test_session import ROOT, available

IMAGE_003 = "yada-laboratory:003"

pytestmark = pytest.mark.skipif(not available(), reason="Docker is not available")


@pytest.fixture(scope="module", autouse=True)
def image() -> None:
    subprocess.run(
        ["docker", "build", "--platform", "linux/arm64", "-t", IMAGE_003, str(ROOT / "laboratory" / "image-003")],
        check=True,
        capture_output=True,
    )


class Handler:
    """Answers llm_query calls from a script, and keeps the prompts."""

    def __init__(self, *frames: dict[str, Any]) -> None:
        self.frames = list(frames)
        self.prompts: list[str] = []
        self.remaining: list[float] = []

    def __call__(self, prompt: str, remaining: float) -> dict[str, Any]:
        self.prompts.append(prompt)
        self.remaining.append(remaining)
        return self.frames.pop(0) if self.frames else {"type": "llm_reply", "text": f"reply to {prompt}"}


@pytest.fixture
def session() -> Iterator[Session]:
    with Session(image=IMAGE_003, kernel=True) as opened:
        yield opened


def run(session: Session, code: str, timeout: float = 20, handler: Handler | None = None) -> Any:
    return session.execute_python(code, handler or Handler(), timeout)


def processes(session: Session) -> list[str]:
    """Each process as name:state (R running, S sleeping, Z ended but not yet reaped, ...)."""
    script = "for d in /proc/[0-9]*; do echo \"$(cat $d/comm):$(awk '/^State/{print $2}' $d/status)\"; done"
    return session.execute(script).stdout.split()


def test_one_namespace_persists_across_executions(session: Session) -> None:
    first = run(session, "import math\nx = 41\ndef inc(n):\n    return n + 1\nhandle = open('/etc/hostname')")
    second = run(session, "inc(x), round(math.pi, 2), handle.closed")

    assert (first.status, first.stdout) == ("ok", "")
    assert (second.status, second.stdout) == ("ok", "(42, 3.14, False)\n")


def test_prints_and_subprocess_output_are_captured(session: Session) -> None:
    result = run(
        session, "import os, sys\nprint('a')\nos.system('echo from-a-subprocess')\nprint('e', file=sys.stderr)"
    )

    assert result.stdout == "a\nfrom-a-subprocess\n"
    assert result.stderr == "e\n"
    assert run(session, "'the channel still works'").stdout == "'the channel still works'\n"


def test_an_exception_is_reported_and_earlier_statements_stay(session: Session) -> None:
    result = run(session, "kept = 1\n1 / 0\nnever = 2")

    assert result.status == "error"
    assert "ZeroDivisionError" in result.stderr and 'File "<python-1>", line 2' in result.stderr
    assert "kernel.py" not in result.stderr
    assert run(session, "kept, 'never' in dir()").stdout == "(1, False)\n"


def test_output_is_cut_at_the_bound(session: Session) -> None:
    result = run(session, "print('x' * 100_000)")

    assert len(result.stdout) == OUTPUT_BYTES and result.stdout_bytes == 100_001


def test_the_time_limit_interrupts_and_keeps_the_namespace(session: Session) -> None:
    run(session, "kept = 'yes'")
    result = run(session, "import time\nwhile True:\n    time.sleep(0.1)", timeout=2)

    assert result.status == "interrupted" and "KeyboardInterrupt" in result.stderr
    assert 2 <= result.seconds < 10
    assert run(session, "kept").stdout == "'yes'\n"


def test_an_execution_that_ignores_the_interrupt_restarts_the_kernel(session: Session) -> None:
    run(session, "lost = 1")
    result = run(session, "import signal, time\nsignal.signal(signal.SIGINT, signal.SIG_IGN)\ntime.sleep(120)", 1)

    assert result.status == "restarted" and "did not stop" in (result.note or "")
    assert session.kernel_restarts == 1
    assert run(session, "'lost' in dir()").stdout == "False\n"


def test_a_kernel_that_ends_is_restarted(session: Session) -> None:
    result = run(session, "import os\nos._exit(3)")

    assert result.status == "restarted" and "ended" in (result.note or "")
    assert run(session, "1 + 1").stdout == "2\n"


def test_the_cleanup_spares_only_the_kernel(session: Session) -> None:
    run(session, "import subprocess\nchild = subprocess.Popen(['sleep', '300'])")
    session.execute("sleep 300 & disown")

    left = processes(session)
    assert any(p.startswith("python3:") for p in left)
    assert all(p == "sleep:Z" for p in left if p.startswith("sleep:"))  # killed; the kernel's child awaits reaping
    assert run(session, "child.poll() is not None").stdout == "True\n"
    assert not [p for p in processes(session) if p.startswith("sleep:")]  # reaped before that execution


def test_llm_query_round_trip_and_errors(session: Session) -> None:
    handler = Handler(
        {"type": "llm_reply", "text": "first"},
        {"type": "llm_error", "kind": "context_exceeded", "message": "too long"},
        {"type": "llm_error", "kind": "timeout", "message": "slow"},
        {"type": "llm_error", "kind": "budget_exhausted", "message": "spent"},
        {"type": "llm_error", "kind": "model_error", "message": "broken"},
    )
    code = """
results = [llm_query('one')]
for error in (LLMContextExceededError, LLMQueryTimeoutError, LLMBudgetExhaustedError, LLMQueryError):
    try:
        llm_query('again')
    except error as caught:
        results.append((type(caught).__name__, str(caught), isinstance(caught, LLMQueryError)))
results
"""
    result = run(session, code, handler=handler)

    assert result.status == "ok" and result.llm_queries == 5
    assert handler.prompts == ["one", "again", "again", "again", "again"]
    assert 0 < handler.remaining[0] <= 20
    assert eval(result.stdout) == [
        "first",
        ("LLMContextExceededError", "too long", True),
        ("LLMQueryTimeoutError", "slow", True),
        ("LLMBudgetExhaustedError", "spent", True),
        ("LLMQueryError", "broken", True),
    ]


def test_llm_query_in_a_loop(session: Session) -> None:
    result = run(session, "{p: llm_query(p) for p in ['a', 'b', 'c']}")

    assert result.llm_queries == 3
    assert eval(result.stdout) == {"a": "reply to a", "b": "reply to b", "c": "reply to c"}


def test_the_kernel_has_no_network(session: Session) -> None:
    code = """
import socket
try:
    socket.create_connection(('1.1.1.1', 53), timeout=3)
    outcome = 'connected'
except OSError as error:
    outcome = type(error).__name__
outcome
"""
    assert run(session, code).stdout != "'connected'\n"


def test_skills_are_mounted_read_only(tmp_path: Path) -> None:
    (tmp_path / "example").mkdir()
    (tmp_path / "example" / "SKILL.md").write_text("# Example\n")
    with Session(image=IMAGE_003, skills=["example"], skills_root=tmp_path) as session:
        assert session.execute("cat /skills/example/SKILL.md").stdout == "# Example\n"
        assert session.execute("touch /skills/example/x").exit_code != 0


def test_a_session_without_a_kernel_refuses_python() -> None:
    with Session(image=IMAGE_003) as session, pytest.raises(SessionError, match="no Python kernel"):
        session.execute_python("1", Handler(), 5)
