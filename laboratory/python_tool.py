"""The ``python`` tool (Experiment 015): the investigator's access to the session's persistent Python kernel.

``PythonTool(session, broker)`` is a ``laboratory.agent.PythonRunner``.
- **Each call:** runs its ``code`` with ``Session.execute_python``, answering the code's ``llm_query`` calls with
  ``broker``.
- **Records:** what happened, as a ``Command`` (status, output, time and the numbers of the ``llm_query`` calls).
- **Limits:** each call has ``execution_timeout`` seconds. When the session's ``session_seconds`` of python execution
  are spent, further calls are refused without running.

The tool's description and results state facts only: what the tool does, what persists, and the limits.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from laboratory.agent import Command
from laboratory.llm_query import QueryBroker
from laboratory.session import OUTPUT_BYTES, PythonExecution, Session
from yada.llm import ToolCall, ToolSpec

EXECUTION_SECONDS = 7200.0  # validated 2026-12-23: one call with a long prompt can take most of an hour
SESSION_SECONDS = 4 * 3600.0


def python_spec(execution_seconds: float = EXECUTION_SECONDS) -> ToolSpec:
    return ToolSpec(
        name="python",
        description=(
            "Run Python code in the session's persistent Python 3.12 process and return its status, stdout and "
            "stderr. All python calls share one namespace for the whole session: variables, functions, imports and "
            "objects persist from one call to the next (bash calls are separate processes; they share only files). "
            "The working directory is /workspace. If the code's last statement is an expression, its value is "
            "printed. In this namespace, llm_query(prompt) sends a prompt to a language model and returns its reply "
            f"as a string. A call is stopped after {execution_seconds:.0f} seconds; the namespace is kept. Output "
            f"beyond {OUTPUT_BYTES} bytes per stream is cut; its full size is reported."
        ),
        parameters={
            "type": "object",
            "properties": {"code": {"type": "string", "description": "The Python code to run."}},
            "required": ["code"],
            "additionalProperties": False,
        },
    )


STATUS = {
    "ok": "ok",
    "error": "error (an exception was raised; the namespace keeps everything that ran before it)",
    "interrupted": "interrupted (stopped at the {limit:.0f}-second limit; the namespace is kept)",
    "restarted": "restarted ({note}; the Python process was restarted and its namespace is now empty)",
}


def python_result(execution: PythonExecution, limit: float) -> str:
    """How a python call's result is shown to the model."""
    lines = [f"status: {STATUS[execution.status].format(limit=limit, note=execution.note)}"]
    for name, text, size in (
        ("stdout", execution.stdout, execution.stdout_bytes),
        ("stderr", execution.stderr, execution.stderr_bytes),
    ):
        cut = f" (cut: first {OUTPUT_BYTES} of {size} bytes)" if size > OUTPUT_BYTES else ""
        lines.append(f"{name}{cut}:\n{text}" if text else f"{name}: (empty)")
    return "\n".join(lines)


@dataclass
class PythonTool:
    """The ``python`` tool over ``session``'s kernel, with ``llm_query`` answered by ``broker``."""

    session: Session
    broker: QueryBroker
    execution_seconds: float = EXECUTION_SECONDS
    session_seconds: float = SESSION_SECONDS
    executions: int = 0
    used_seconds: float = 0.0
    results: list[PythonExecution] = field(default_factory=list)

    @property
    def spec(self) -> ToolSpec:
        return python_spec(self.execution_seconds)

    def run(self, call: ToolCall, response: int) -> Command:
        code = call.arguments.get("code")
        if not isinstance(code, str) or not code.strip():
            return Command(
                call.id, call.arguments, "error: python needs a 'code': the Python code to run", tool="python"
            )
        left = self.session_seconds - self.used_seconds
        if left <= 0:
            message = (f"status: refused (the session's {self.session_seconds:.0f} seconds of python execution are "
                       "used up; the code did not run)")  # fmt: skip
            return Command(call.id, call.arguments, message, tool="python", status="refused")
        self.executions += 1
        self.broker.origin = (response, self.executions)
        before = len(self.broker.records)
        timeout = min(self.execution_seconds, left)
        execution = self.session.execute_python(code, self.broker, timeout)
        self.used_seconds += execution.seconds
        self.results.append(execution)
        queries = [r.number for r in self.broker.records[before:]]
        return Command(
            call.id, call.arguments, python_result(execution, timeout),
            exit_code=0 if execution.status == "ok" else 1, seconds=execution.seconds,
            timed_out=execution.status == "interrupted" or (execution.note or "").startswith("the execution did not"),
            stdout_bytes=execution.stdout_bytes, stderr_bytes=execution.stderr_bytes,
            tool="python", status=execution.status, llm_queries=queries,
        )  # fmt: skip
