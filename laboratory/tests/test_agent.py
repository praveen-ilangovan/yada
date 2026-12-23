"""Experiment 004's agent loop, with a scripted model in place of a real one and a real session.

    uv run pytest laboratory/tests

What is ours to test:
- tool calls run as commands in the session, and their results go back to the model;
- the first reply without tool calls is the answer;
- bad calls are reported to the model, not raised;
- the step limit, an output-cut reply and a model error end the run with that outcome;
- tokens are summed and each step is recorded;
- planning (Experiment 007): asked after the question with no tool, kept in the conversation, recorded apart from
  the investigation's steps, and followed by the unchanged loop; without the prompts, no planning at all;
- familiarisation (Experiment 008): with bash, limited, every call run, then planning; a structured plan is asked for
  with the schema and checked for structure only; a tool call or invalid plan is a planning failure, recorded in full,
  with no investigation; every response's tool calls are recorded;
- familiarisation without planning (Experiment 009): familiarisation, then the transition prompt and the loop;
- system instructions (Experiment 011): given instructions replace the default system message; by default unchanged;
- budget disclosure (Experiment 014): the budget is stated in the system instructions and counted down after each
  response's tool results; without disclosure, nothing about it is sent.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import Any

import pytest

from laboratory.agent import (
    BASH,
    INSTRUCTIONS,
    PLAN_SCHEMA,
    PlanningFailure,
    budget_instruction,
    budget_status,
    investigate,
    plan_steps,
    tool_result,
)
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
        self.schemas: list[Mapping[str, Any] | None] = []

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
        self.schemas.append(response_schema)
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


def test_without_planning_prompts_the_conversation_is_unchanged(session: Session) -> None:
    llm = Scripted(says("Done."))

    run = investigate(llm, session, "q")

    assert [(m.role, m.content) for m in llm.seen[0]] == [(Role.SYSTEM, INSTRUCTIONS), (Role.USER, "q")]
    assert list(llm.tools[0]) == [BASH]
    assert run.plan is None


def test_planning_comes_first_without_tools_and_stays_in_the_conversation(session: Session) -> None:
    llm = Scripted(says("First I would list the files."), calls("ls /documents"), says("Three files."))

    run = investigate(llm, session, "q", max_steps=2, plan_prompt="How?", proceed_prompt="Go.")

    assert [(m.role, m.content) for m in llm.seen[0]] == [
        (Role.SYSTEM, INSTRUCTIONS), (Role.USER, "q"), (Role.USER, "How?"),
    ]  # fmt: skip
    assert list(llm.tools[0]) == []
    assert [(m.role, m.content) for m in llm.seen[1][3:]] == [
        (Role.ASSISTANT, "First I would list the files."), (Role.USER, "Go."),
    ]  # fmt: skip
    assert all(list(tools) == [BASH] for tools in llm.tools[1:])
    assert run.plan is not None and (run.plan.number, run.plan.text) == (0, "First I would list the files.")
    assert run.plan.usage == Usage(100, 10, 50)
    assert (run.outcome, run.answer, len(run.steps)) == ("answered", "Three files.", 2)  # the full step limit
    assert run.usage == Usage(200, 20, 100)


def test_planning_needs_both_prompts(session: Session) -> None:
    with pytest.raises(ValueError):
        investigate(Scripted(), session, "q", plan_prompt="How?")


def test_a_model_error_while_planning_ends_the_run(session: Session) -> None:
    llm = Scripted(LlmError("the provider is unavailable"))

    run = investigate(llm, session, "q", plan_prompt="How?", proceed_prompt="Go.")

    assert run.outcome == "error while planning: the provider is unavailable"
    assert (run.plan, run.steps) == (None, [])


PLAN = '{"steps": ["List the files.", "Read each file."]}'
STAGES: dict[str, Any] = {
    "familiarise_prompt": "Look.",
    "plan_prompt": "Plan.",
    "proceed_prompt": "Go.",
    "plan_schema": PLAN_SCHEMA,
}


def test_familiarisation_then_a_structured_plan_then_the_full_investigation(session: Session) -> None:
    llm = Scripted(calls("ls /documents"), says("Seen."), says(PLAN), calls("true"), says("Done."))

    run = investigate(llm, session, "q", max_steps=2, **STAGES)

    roles = [(m.role, m.content) for m in llm.seen[0]]
    assert roles == [(Role.SYSTEM, INSTRUCTIONS), (Role.USER, "q"), (Role.USER, "Look.")]
    assert [list(t) for t in llm.tools] == [[BASH], [BASH], [], [BASH], [BASH]]
    assert llm.schemas == [None, None, PLAN_SCHEMA, None, None]
    assert [(m.role, m.content) for m in llm.seen[2][-2:]] == [(Role.ASSISTANT, "Seen."), (Role.USER, "Plan.")]
    assert [(m.role, m.content) for m in llm.seen[3][-2:]] == [(Role.ASSISTANT, PLAN), (Role.USER, "Go.")]
    assert run.familiarisation_ended == "replied" and len(run.familiarisation) == 2
    assert run.familiarisation[0].commands[0].result.startswith("exit_code: 0\nstdout:\nREADME.txt")
    assert run.familiarisation[0].tool_calls == [
        {"id": "c0", "name": "bash", "arguments": {"command": "ls /documents"}}
    ]
    assert run.plan_steps == ["List the files.", "Read each file."]
    assert (run.outcome, run.answer, len(run.steps)) == ("answered", "Done.", 2)  # the full investigation budget


def test_familiarisation_stops_at_its_limit_after_running_the_last_calls(session: Session) -> None:
    llm = Scripted(calls("true"), calls("false"), says(PLAN), says("Done."))

    run = investigate(llm, session, "q", familiarise_steps=2, **STAGES)

    assert run.familiarisation_ended == "limit" and len(run.familiarisation) == 2
    assert run.familiarisation[1].commands[0].exit_code == 1
    assert llm.seen[2][-2].role is Role.TOOL  # the last call's result precedes the planning prompt
    assert run.outcome == "answered"


@pytest.mark.parametrize(
    "reply",
    [calls("ls"), says("Here is my plan: list the files."), says('{"steps": []}'), says('{"steps": ["ok", " "]}')],
)
def test_a_tool_call_or_invalid_plan_is_a_planning_failure_recorded_in_full(session: Session, reply: Message) -> None:
    llm = Scripted(says("Seen."), reply)

    run = investigate(llm, session, "q", **STAGES)

    assert run.outcome.startswith("planning failure: ")
    assert run.plan is not None and (run.plan.text, run.plan.tool_calls) == (
        reply.content, [{"id": c.id, "name": c.name, "arguments": c.arguments} for c in reply.tool_calls],
    )  # fmt: skip
    assert run.steps == [] and run.plan_steps is None and len(llm.seen) == 2  # no retry, no investigation


def test_planning_without_familiarisation_asks_for_the_structured_plan_first(session: Session) -> None:
    llm = Scripted(says(PLAN), says("Done."))

    run = investigate(llm, session, "q", plan_prompt="Plan.", proceed_prompt="Go.", plan_schema=PLAN_SCHEMA)

    assert [(m.role, m.content) for m in llm.seen[0]][1:] == [(Role.USER, "q"), (Role.USER, "Plan.")]
    assert (llm.schemas[0], list(llm.tools[0])) == (PLAN_SCHEMA, [])
    assert run.familiarisation == [] and run.plan_steps == ["List the files.", "Read each file."]


def test_prompts_must_combine_into_a_lifecycle(session: Session) -> None:
    for prompts in (
        {"plan_prompt": "Plan."},
        {"familiarise_prompt": "Look."},
        {"proceed_prompt": "Go."},
        {"plan_schema": PLAN_SCHEMA, "familiarise_prompt": "Look.", "proceed_prompt": "Go."},
    ):
        with pytest.raises(ValueError):
            investigate(Scripted(), session, "q", **prompts)


def test_familiarisation_without_planning_goes_straight_to_the_investigation(session: Session) -> None:
    llm = Scripted(calls("ls /documents"), says("Seen."), calls("true"), says("Done."))

    run = investigate(llm, session, "q", max_steps=2, familiarise_prompt="Look.", proceed_prompt="Go.")

    assert [list(t) for t in llm.tools] == [[BASH]] * 4
    assert llm.schemas == [None] * 4
    assert [(m.role, m.content) for m in llm.seen[2][-2:]] == [(Role.ASSISTANT, "Seen."), (Role.USER, "Go.")]
    assert run.familiarisation_ended == "replied" and len(run.familiarisation) == 2
    assert run.plan is None and run.plan_steps is None
    assert (run.outcome, run.answer, len(run.steps)) == ("answered", "Done.", 2)  # the full investigation budget


def test_plan_steps_checks_structure_only() -> None:
    assert plan_steps('{"steps": ["anything at all"]}') == ["anything at all"]
    for bad in ("not json", "[]", '{"plan": ["a"]}', '{"steps": "a"}', '{"steps": [1]}'):
        with pytest.raises(PlanningFailure):
            plan_steps(bad)


def test_given_instructions_replace_the_system_message(session: Session) -> None:
    default, custom = Scripted(says("Done.")), Scripted(says("Done."))

    investigate(default, session, "q")
    investigate(custom, session, "q", instructions=INSTRUCTIONS + "\n\nEnvironment: facts.")

    assert default.seen[0][0].content == INSTRUCTIONS
    assert custom.seen[0][0].content == INSTRUCTIONS + "\n\nEnvironment: facts."
    assert custom.seen[0][1].content == "q"


def test_a_disclosed_budget_is_stated_and_counted_down(session: Session) -> None:
    llm = Scripted(calls("true"), calls("true", "true"), calls("true"))

    run = investigate(llm, session, "q", max_steps=3, disclose_budget=True)

    assert run.outcome == "step limit"
    assert llm.seen[0][0].content == INSTRUCTIONS + "\n\n" + budget_instruction(3)
    assert "at most 3 responses" in llm.seen[0][0].content
    assert llm.seen[1][-1] == Message.state(budget_status(1, 3))
    assert llm.seen[1][-1].content == "Response budget: 1 of 3 responses used; 2 remaining."
    assert [m.role for m in llm.seen[2][-3:]] == [Role.TOOL, Role.TOOL, Role.STATE]  # after all of a response's results
    assert llm.seen[2][-1].content.endswith("2 of 3 responses used; 1 remaining.")
    assert sum(m.role is Role.STATE for m in llm.seen[2]) == 2


def test_without_disclosure_nothing_about_the_budget_is_sent(session: Session) -> None:
    llm = Scripted(calls("true"), says("Done."))

    investigate(llm, session, "q", max_steps=3)

    assert llm.seen[0][0].content == INSTRUCTIONS
    assert all(m.role is not Role.STATE for seen in llm.seen for m in seen)
