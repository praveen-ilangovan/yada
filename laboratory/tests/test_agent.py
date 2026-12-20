"""Experiment 004's agent loop, with a scripted model in place of a real one and a real session.

    uv run pytest laboratory/tests

What is ours to test:
- tool calls run as commands in the session, and their results go back to the model;
- the first reply without tool calls is the answer;
- bad calls are reported to the model, not raised;
- the step limit, an output-cut reply and a model error end the run with that outcome;
- tokens are summed and each step is recorded.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import Any

import pytest

from laboratory.agent import BASH, INSTRUCTIONS, investigate, tool_result
from laboratory.session import OUTPUT_BYTES, Execution, Session
from laboratory.tests.test_session import image
from yada.llm import ChatResponse, LlmError, LlmModel, Message, Role, StopReason, ToolCall, ToolSpec, Usage

__all__ = ["image"]

MODEL = LlmModel("scripted", "scripted-model", "r1", 8192, frozenset({"tools"}))


class Scripted:
    """Answers with the next of its scripted responses, and keeps every conversation it was given."""

    def __init__(self, *responses: Message | tuple[Message, StopReason] | LlmError) -> None:
        self.responses = list(responses)
        self.seen: list[list[Message]] = []
        self.tools: list[Sequence[ToolSpec]] = []

    def model(self) -> LlmModel:
        return MODEL

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        self.seen.append(list(messages))
        self.tools.append(tools)
        response = self.responses.pop(0)
        if isinstance(response, LlmError):
            raise response
        if isinstance(response, tuple):
            return ChatResponse(*response, Usage(100, 10, 50), MODEL)
        stop = StopReason.TOOL_CALLS if response.tool_calls else StopReason.END
        return ChatResponse(response, stop, Usage(100, 10, 50), MODEL)


def calls(*commands: str | dict[str, Any], name: str = "bash") -> Message:
    return Message(
        Role.ASSISTANT,
        tool_calls=tuple(
            ToolCall(f"c{i}", name, c if isinstance(c, dict) else {"command": c}) for i, c in enumerate(commands)
        ),
    )


def says(text: str) -> Message:
    return Message(Role.ASSISTANT, text)


@pytest.fixture
def session() -> Iterator[Session]:
    with Session(collection="alpha") as opened:
        yield opened


def test_commands_run_in_the_session_and_their_results_reach_the_model(session: Session) -> None:
    llm = Scripted(calls("ls /documents"), calls("wc -l < /documents/payments.csv", "false"), says("Three files."))

    run = investigate(llm, session, "What files are available to you?")

    assert (run.outcome, run.answer) == ("answered", "Three files.")
    assert [len(s.commands) for s in run.steps] == [1, 2, 0]
    first = llm.seen[1][-1]
    assert first.role is Role.TOOL and first.tool_call_id == "c0"
    assert first.content == "exit_code: 0\nstdout:\nREADME.txt\npayments.csv\nreports\n\nstderr: (empty)"
    assert [m.content for m in llm.seen[2][-2:]] == [
        "exit_code: 0\nstdout:\n3\n\nstderr: (empty)",
        "exit_code: 1\nstdout: (empty)\nstderr: (empty)",
    ]
    assert run.steps[1].commands[1].exit_code == 1
    assert llm.seen[0][0].content == INSTRUCTIONS and llm.seen[0][1].content == "What files are available to you?"
    assert all(list(tools) == [BASH] for tools in llm.tools)
    assert run.usage == Usage(300, 30, 150)
    assert run.model["name"] == "scripted-model"


def test_bad_calls_are_reported_to_the_model(session: Session) -> None:
    llm = Scripted(calls({"cmd": "ls"}, {"command": " "}), calls("ls", name="python"), says("Done."))

    run = investigate(llm, session, "q")

    assert [c.result for c in run.steps[0].commands] == ["error: bash needs a 'command': the Bash command to run"] * 2
    assert run.steps[1].commands[0].result == "error: there is no tool 'python'; the only tool is bash"
    assert run.steps[1].commands[0].exit_code is None
    assert run.outcome == "answered"


def test_the_step_limit_ends_the_run_without_an_answer(session: Session) -> None:
    llm = Scripted(*[calls("true")] * 3)

    run = investigate(llm, session, "q", max_steps=3)

    assert (run.outcome, run.answer, len(run.steps)) == ("step limit", None, 3)


def test_a_reply_cut_short_by_the_output_limit_is_recorded_as_such(session: Session) -> None:
    llm = Scripted((says("The largest file is"), StopReason.LENGTH))

    run = investigate(llm, session, "q")

    assert (run.outcome, run.answer, run.steps[0].stop) == ("cut short", "The largest file is", "length")


def test_a_model_error_ends_the_run_with_the_error(session: Session) -> None:
    llm = Scripted(calls("true"), LlmError("the provider is unavailable"))

    run = investigate(llm, session, "q")

    assert run.outcome == "error: the provider is unavailable"
    assert len(run.steps) == 1 and run.seconds > 0


def test_the_result_shows_cut_output_and_timeouts() -> None:
    cut = Execution("a" * OUTPUT_BYTES, "", 124, 30.1, True, 99_999, 0)

    shown = tool_result(cut)

    assert shown.startswith("exit_code: 124\ntimed out: the command was stopped after 30 seconds\n")
    assert f"stdout (cut: first {OUTPUT_BYTES} of 99999 bytes):\n" in shown
    assert shown.endswith("stderr: (empty)")
