"""Experiment 015's ``llm_query`` broker and ``python`` tool, with a fake model server and a fake kernel.

What is ours to test:
- the broker sends one user message, with no system prompt, ``truncate: false`` and the session's window and output
  limit;
- it returns the reply's content, and records the reasoning, the tokens and the call's origin;
- a refusal for length, a timeout, an unreachable model and an error each become the right error frame;
- the call budget is enforced without contacting the model;
- the time left in the execution bounds each call;
- the ``python`` tool runs code through the session with the broker, formats the result factually, and records the
  status and the ``llm_query`` calls;
- it refuses once the session's execution time is spent, and rejects a call with no code;
- the agent offers ``python`` only when given, and dispatches its calls.
"""

from __future__ import annotations

import urllib.error
from typing import Any

from laboratory.agent import BASH, _run_call
from laboratory.llm_query import Broker
from laboratory.python_tool import PythonTool, python_result
from laboratory.session import PythonExecution
from yada.llm import ToolCall

REFUSAL = {"error": '{"error":{"type":"exceed_context_size_error","n_prompt_tokens":300000,"n_ctx":262144}}'}


class Server:
    def __init__(self, *replies: tuple[int, dict[str, Any]] | BaseException) -> None:
        self.replies = list(replies)
        self.bodies: list[dict[str, Any]] = []
        self.timeouts: list[float] = []

    def __call__(self, url: str, body: dict[str, Any], timeout: float) -> tuple[int, dict[str, Any]]:
        self.bodies.append(body)
        self.timeouts.append(timeout)
        reply = self.replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply


def broker(*replies: tuple[int, dict[str, Any]] | BaseException, **kwargs: Any) -> tuple[Broker, Server]:
    server = Server(*replies)
    return Broker("qwen3.8:27b", 262_144, 16_384, post=server, **kwargs), server


OK = (
    200,
    {"message": {"content": "an answer", "thinking": "some reasoning"}, "prompt_eval_count": 12, "eval_count": 5},
)


def test_a_call_is_one_user_message_with_no_truncation() -> None:
    answer, server = broker(OK)
    answer.origin = (7, 3)

    frame = answer("the prompt", 900)

    assert frame == {"type": "llm_reply", "text": "an answer"}
    body = server.bodies[0]
    assert body["messages"] == [{"role": "user", "content": "the prompt"}]
    assert body["truncate"] is False and body["stream"] is False and "tools" not in body
    assert body["options"] == {"num_ctx": 262_144, "num_predict": 16_384}
    assert server.timeouts == [900.0]
    call = answer.records[0]
    assert (call.number, call.response, call.execution, call.outcome) == (1, 7, 3, "ok")
    assert (call.reasoning, call.input_tokens, call.output_tokens, call.prompt_chars) == ("some reasoning", 12, 5, 10)
    assert "prompt" not in call.as_record(prompt=False)


def test_errors_become_error_frames() -> None:
    answer, _ = broker((400, REFUSAL), TimeoutError(), urllib.error.URLError("refused"), (500, {"error": "boom"}))

    frames = [answer(p, 900) for p in "abcd"]

    assert [f["kind"] for f in frames] == ["context_exceeded", "timeout", "model_error", "model_error"]
    assert "300000 tokens" in frames[0]["message"] and answer.records[0].full_prompt_tokens == 300_000


def test_the_call_budget_is_enforced_without_contacting_the_model() -> None:
    answer, server = broker(OK, OK, max_calls=2)

    frames = [answer(p, 900) for p in "abc"]

    assert [f["type"] for f in frames] == ["llm_reply", "llm_reply", "llm_error"]
    assert frames[2]["kind"] == "budget_exhausted" and len(server.bodies) == 2


def test_the_time_left_bounds_each_call() -> None:
    answer, server = broker(OK)

    answer("a", 42.0)
    frame = answer("b", 0.0)

    assert server.timeouts == [42.0]
    assert frame["kind"] == "timeout" and len(server.bodies) == 1


class FakeSession:
    def __init__(self, *executions: PythonExecution, queries: int = 0) -> None:
        self.executions = list(executions)
        self.queries = queries
        self.timeouts: list[float] = []

    def execute_python(self, code: str, on_llm_query: Any, timeout: float) -> PythonExecution:
        self.timeouts.append(timeout)
        for _ in range(self.queries):
            on_llm_query("q", timeout)
        return self.executions.pop(0)


def test_the_python_tool_runs_code_and_records_its_queries() -> None:
    answer, _ = broker(OK, OK)
    session = FakeSession(PythonExecution("ok", "out\n", "", 1.5, 4, 0, None, 2), queries=2)
    tool = PythonTool(session, answer)  # type: ignore[arg-type]

    command = tool.run(ToolCall("c1", "python", {"code": "x = 1"}), response=4)

    assert command.result == "status: ok\nstdout:\nout\n\nstderr: (empty)"
    assert (command.tool, command.status, command.exit_code, command.llm_queries) == ("python", "ok", 0, [1, 2])
    assert [r.response for r in answer.records] == [4, 4] and session.timeouts == [7200.0]


def test_python_results_state_what_happened() -> None:
    interrupted = PythonExecution("interrupted", "", "KeyboardInterrupt\n", 1800, 0, 18, None)
    restarted = PythonExecution("restarted", "", "", 3, 0, 0, "the Python process ended (for example, it exited)")

    assert python_result(interrupted, 1800).startswith("status: interrupted (stopped at the 1800-second limit;")
    assert "the Python process ended" in python_result(restarted, 1800)
    assert "namespace is now empty" in python_result(restarted, 1800)


def test_the_python_tool_refuses_when_time_is_spent_or_code_is_missing() -> None:
    answer, _ = broker()
    tool = PythonTool(FakeSession(), answer, used_seconds=4 * 3600)  # type: ignore[arg-type]

    assert tool.run(ToolCall("c1", "python", {"code": "1"}), 1).status == "refused"
    assert "needs a 'code'" in tool.run(ToolCall("c2", "python", {}), 1).result


def test_the_agent_dispatches_python_calls_only_when_offered() -> None:
    answer, _ = broker()
    tool = PythonTool(FakeSession(PythonExecution("ok", "", "", 0.1, 0, 0)), answer)  # type: ignore[arg-type]
    call = ToolCall("c1", "python", {"code": "1"})

    assert _run_call(None, call).result.endswith("the only tool is bash")  # type: ignore[arg-type]
    assert _run_call(None, call, tool, 1).status == "ok"  # type: ignore[arg-type]
    other = _run_call(None, ToolCall("c2", "web", {}), tool, 1)  # type: ignore[arg-type]
    assert other.result.endswith("the tools are bash and python")
    assert BASH.name == "bash" and tool.spec.name == "python" and "llm_query(prompt)" in tool.spec.description
