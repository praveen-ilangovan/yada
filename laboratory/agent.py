"""The minimal agent loop of Experiment 004: a model answers a question with one tool, ``bash``.

The model is any of YADA's model clients (``yada.llm``: Ollama, OpenAI-compatible, OpenAI Responses); nothing else of
YADA is used. Each question gets a fresh conversation:

1. the instructions and the question go to the model, with the ``bash`` tool;
2. each tool call runs through ``Session.execute``, and its result goes back;
3. the model's first reply without tool calls is its answer.

**Planning (Experiment 007), optional.** Given ``plan_prompt`` and ``proceed_prompt``, the model is first asked
``plan_prompt`` in the same conversation, after the question and with no tool offered; its reply (the plan) is kept in
the conversation and recorded as ``Run.plan``. Then ``proceed_prompt`` is sent and the loop above runs unchanged, with
its full step limit. Without them, the loop is exactly Experiment 004's.

**Familiarisation and structured planning (Experiment 008), optional.**
- Given ``familiarise_prompt`` (which needs planning), the model is first asked it after the question, with ``bash``
  offered, for up to ``familiarise_steps`` responses. Its tool calls run as in the loop. The stage ends at the first
  reply without tool calls, or at the limit (the last response's calls still run, so every call has its result).
- Given ``plan_schema``, the planning call asks for JSON of that shape (the client's ``response_schema``), and the
  harness checks only its structure: a ``steps`` list with one or more non-empty strings.
- **A planning-stage failure ends the run** (no retry, no investigation): a plan reply with tool calls, or, with
  ``plan_schema``, one that is not a structurally valid plan. The reply is recorded in full, tool calls included.

Every response's tool calls are recorded as returned (``Step.tool_calls``), whether or not they ran.

**System instructions (Experiment 011), optional.** ``instructions`` replaces the system message; by default it is
``INSTRUCTIONS``, unchanged.

**Response budget awareness (Experiment 014), optional.** With ``disclose_budget``, the model is told its budget,
and nothing else changes:
- the system instructions end with ``budget_instruction(max_steps)``;
- after each response's tool results, an investigation-state message (``Message.state``) gives the responses used
  and remaining (``budget_status``).

Without it, the conversation is exactly as before.

**Persistent Python (Experiment 015), optional.** Given ``python`` (a ``PythonRunner``, such as
``laboratory.python_tool.PythonTool``), the model is offered a second tool alongside ``bash``. Its calls run in the
session's persistent Python kernel, where ``llm_query`` is available. Without it, only ``bash`` is offered, exactly as
before.

**Familiarisation without planning (Experiment 009), optional.** Given ``familiarise_prompt`` and ``proceed_prompt``
but no ``plan_prompt``, ``proceed_prompt`` follows familiarisation directly, and the loop runs unchanged.

There is no persistence, curation, retrieval or other tool. Every step is recorded: the model's text, its tool
calls, each command's result, tokens and time.
"""

from __future__ import annotations

import json
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from laboratory.session import DOCUMENTS, OUTPUT_BYTES, TIMEOUT_SECONDS, WORKSPACE, Execution, Session
from yada.llm import NO_USAGE, ChatResponse, Llm, LlmError, Message, StopReason, ToolCall, ToolSpec, Usage

MAX_STEPS = 100
"""Model responses per question: the laboratory's default from Experiment 014 (adopted 2026-12-23). Experiments
004 to 014 ran with 20, which their runners now state explicitly."""

INSTRUCTIONS = f"""You are investigating a collection of documents. The documents are in {DOCUMENTS}, read-only, \
inside a Linux container with no network access.

You can run Bash commands in the container with the bash tool. Use it to examine the documents. Base your answer only \
on what you observe, and do not guess.

When you have the answer, reply to the user without calling a tool."""


def budget_instruction(total: int) -> str:
    """The budget, as stated in the system instructions when it is disclosed."""
    return (
        f"Response budget: you can make at most {total} responses in this session, and the session ends after the "
        "last of them. Every reply you make counts as one response, whether or not it calls a tool."
    )


def budget_status(used: int, total: int) -> str:
    """The budget's state after a response, when it is disclosed."""
    return f"Response budget: {used} of {total} responses used; {total - used} remaining."


BASH = ToolSpec(
    name="bash",
    description=(
        "Run a Bash command in the container and return its exit code, stdout and stderr. Each call starts a new "
        "Bash: the working directory, variables and background processes do not carry over. Commands start in "
        f"{WORKSPACE}, which is writable and keeps its files between calls. The documents are read-only in "
        f"{DOCUMENTS}. A command is stopped after {TIMEOUT_SECONDS:.0f} seconds. Output beyond {OUTPUT_BYTES} bytes "
        "per stream is cut; its full size is reported."
    ),
    parameters={
        "type": "object",
        "properties": {"command": {"type": "string", "description": "The Bash command to run."}},
        "required": ["command"],
        "additionalProperties": False,
    },
)


def tool_result(execution: Execution) -> str:
    """How a command's result is shown to the model."""
    lines = [f"exit_code: {execution.exit_code}"]
    if execution.timed_out:
        lines.append(f"timed out: the command was stopped after {TIMEOUT_SECONDS:.0f} seconds")
    for name, text, size in (
        ("stdout", execution.stdout, execution.stdout_bytes),
        ("stderr", execution.stderr, execution.stderr_bytes),
    ):
        cut = f" (cut: first {OUTPUT_BYTES} of {size} bytes)" if size > OUTPUT_BYTES else ""
        lines.append(f"{name}{cut}:\n{text}" if text else f"{name}: (empty)")
    return "\n".join(lines)


@dataclass
class Command:
    """One tool call and what came of it."""

    call: str  # the call's ID
    arguments: dict[str, Any]
    result: str  # as shown to the model
    exit_code: int | None = None  # None when the call did not run a command
    seconds: float | None = None
    timed_out: bool = False
    stdout_bytes: int = 0
    stderr_bytes: int = 0
    tool: str = "bash"
    status: str | None = None  # a python call's status: ok, error, interrupted, restarted or refused
    llm_queries: list[int] = field(default_factory=list)  # the numbers of the llm_query calls a python call made


class PythonRunner(Protocol):
    """Runs one tool's calls outside ``bash``: the ``python`` tool (Experiment 015), or a host-side tool such as
    ``web_search`` and ``web_read`` (Experiment 017, ``host_tools``)."""

    @property
    def spec(self) -> ToolSpec: ...

    def run(self, call: ToolCall, response: int) -> Command:
        """Run ``call`` (a ``python`` call made in investigator response ``response``) and return its record."""
        ...


@dataclass
class Step:
    """One model response."""

    number: int
    stop: str
    text: str
    reasoning: str | None
    usage: Usage
    model_seconds: float
    commands: list[Command] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)  # as returned by the model, run or not


@dataclass
class Run:
    """One question, answered (or not) by one model."""

    question: str
    outcome: str = "step limit"  # "answered", "step limit", "cut short" (output limit) or "error: ..."
    answer: str | None = None
    steps: list[Step] = field(default_factory=list)
    usage: Usage = NO_USAGE
    seconds: float = 0.0
    model: dict[str, Any] = field(default_factory=dict)
    plan: Step | None = None  # the planning response, when asked for; not counted in steps, usage or seconds
    plan_steps: list[str] | None = None  # the structured plan's steps, when a plan_schema was given and it is valid
    familiarisation: list[Step] = field(default_factory=list)  # not counted in steps, usage or seconds
    familiarisation_ended: str | None = None  # "replied" or "limit"
    familiarisation_seconds: float = 0.0


def _run_call(
    session: Session,
    call: ToolCall,
    python: PythonRunner | None = None,
    response: int = 0,
    host_tools: Sequence[PythonRunner] = (),
) -> Command:
    if python is not None and call.name == python.spec.name:
        return python.run(call, response)
    for tool in host_tools:
        if call.name == tool.spec.name:
            return tool.run(call, response)
    command = call.arguments.get("command")
    if call.name != BASH.name:
        names = [BASH.name] + ([python.spec.name] if python is not None else []) + [t.spec.name for t in host_tools]
        tools = "the only tool is bash" if len(names) == 1 else f"the tools are {', '.join(names[:-1])} and {names[-1]}"
        return Command(call.id, call.arguments, f"error: there is no tool {call.name!r}; {tools}")
    if not isinstance(command, str) or not command.strip():
        return Command(call.id, call.arguments, "error: bash needs a 'command': the Bash command to run")
    execution = session.execute(command)
    return Command(
        call.id,
        call.arguments,
        tool_result(execution),
        execution.exit_code,
        execution.seconds,
        execution.timed_out,
        execution.stdout_bytes,
        execution.stderr_bytes,
    )


PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"steps": {"type": "array", "minItems": 1, "items": {"type": "string", "minLength": 1}}},
    "required": ["steps"],
    "additionalProperties": False,
}
"""A plan: one or more non-empty steps. Their content is the model's; nothing about them is prescribed."""


class PlanningFailure(Exception):
    """The planning stage produced no usable plan; the run ends."""


def _step(number: int, response: ChatResponse, seconds: float) -> Step:
    message = response.message
    calls = [{"id": c.id, "name": c.name, "arguments": c.arguments} for c in message.tool_calls]
    return Step(number, response.stop.value, message.content, message.reasoning, response.usage, seconds, [], calls)


def _act(
    session: Session,
    step: Step,
    calls: Sequence[ToolCall],
    messages: list[Message],
    python: PythonRunner | None = None,
    host_tools: Sequence[PythonRunner] = (),
) -> None:
    for call in calls:
        command = _run_call(session, call, python, step.number, host_tools)
        step.commands.append(command)
        messages.append(Message.tool_result(call, command.result))


def plan_steps(text: str) -> list[str]:
    """The steps of a structured plan, or ``PlanningFailure`` if ``text`` is not one: JSON with a ``steps`` list of one
    or more strings, none blank."""
    try:
        plan = json.loads(text)
    except ValueError as error:
        raise PlanningFailure(f"the plan is not JSON: {error}") from None
    steps = plan.get("steps") if isinstance(plan, dict) else None
    if not isinstance(steps, list) or not steps:
        raise PlanningFailure("the plan has no steps")
    if not all(isinstance(s, str) and s.strip() for s in steps):
        raise PlanningFailure("the plan has a step that is empty or not text")
    return steps


def _familiarise(llm: Llm, session: Session, messages: list[Message], prompt: str, limit: int, run: Run) -> None:
    """Ask ``prompt`` with ``bash`` offered, for up to ``limit`` responses; run every call."""
    started = time.monotonic()
    messages.append(Message.user(prompt))
    run.familiarisation_ended = "limit"
    for number in range(1, limit + 1):
        asked = time.monotonic()
        response = llm.chat(messages, tools=[BASH])
        step = _step(number, response, time.monotonic() - asked)
        run.familiarisation.append(step)
        messages.append(response.message)
        if not response.message.tool_calls:
            run.familiarisation_ended = "replied"
            break
        _act(session, step, response.message.tool_calls, messages)
    run.familiarisation_seconds = time.monotonic() - started


def _plan(
    llm: Llm, messages: list[Message], plan_prompt: str, proceed_prompt: str, schema: Mapping[str, Any] | None, run: Run
) -> None:
    """Ask for the plan with no tool offered; record it; keep it in ``messages`` and add ``proceed_prompt``. Raises
    ``PlanningFailure`` (with the reply recorded) for tool calls or, with ``schema``, a structurally invalid plan."""
    messages.append(Message.user(plan_prompt))
    asked = time.monotonic()
    response = llm.chat(messages, response_schema=schema)
    run.plan = _step(0, response, time.monotonic() - asked)
    if response.message.tool_calls:
        raise PlanningFailure("the plan reply has tool calls")
    if schema is not None:
        run.plan_steps = plan_steps(response.message.content)
    messages.append(response.message)
    messages.append(Message.user(proceed_prompt))


def investigate(
    llm: Llm,
    session: Session,
    question: str,
    max_steps: int = MAX_STEPS,
    plan_prompt: str | None = None,
    proceed_prompt: str | None = None,
    familiarise_prompt: str | None = None,
    familiarise_steps: int = 5,
    plan_schema: Mapping[str, Any] | None = None,
    instructions: str = INSTRUCTIONS,
    disclose_budget: bool = False,
    python: PythonRunner | None = None,
    host_tools: Sequence[PythonRunner] = (),
) -> Run:
    """Let the model answer ``question`` using ``bash`` in ``session``'s container, after planning when the two
    prompts are given. ``Run.steps``, ``usage`` and ``seconds`` cover the investigation; ``Run.plan`` the planning.
    ``host_tools`` (Experiment 017) are offered after ``bash`` and ``python``; the harness runs them, not the
    container."""
    if plan_prompt is not None and proceed_prompt is None:
        raise ValueError("planning needs both plan_prompt and proceed_prompt")
    if familiarise_prompt is not None and proceed_prompt is None:
        raise ValueError("familiarisation needs proceed_prompt")
    if proceed_prompt is not None and plan_prompt is None and familiarise_prompt is None:
        raise ValueError("proceed_prompt follows familiarisation or planning")
    if plan_schema is not None and plan_prompt is None:
        raise ValueError("a plan schema needs planning")
    run = Run(question)
    if disclose_budget:
        instructions = f"{instructions}\n\n{budget_instruction(max_steps)}"
    messages = [Message.system(instructions), Message.user(question)]
    if familiarise_prompt is not None:
        try:
            _familiarise(llm, session, messages, familiarise_prompt, familiarise_steps, run)
        except LlmError as error:
            run.outcome = f"error while familiarising: {error}"
            return run
    if plan_prompt is not None and proceed_prompt is not None:
        try:
            _plan(llm, messages, plan_prompt, proceed_prompt, plan_schema, run)
        except LlmError as error:
            run.outcome = f"error while planning: {error}"
            return run
        except PlanningFailure as failure:
            run.outcome = f"planning failure: {failure}"
            return run
    elif proceed_prompt is not None:  # familiarisation without planning (Experiment 009)
        messages.append(Message.user(proceed_prompt))
    tools = ([BASH] if python is None else [BASH, python.spec]) + [t.spec for t in host_tools]
    started = time.monotonic()
    try:
        for number in range(1, max_steps + 1):
            asked = time.monotonic()
            response = llm.chat(messages, tools=tools)
            message = response.message
            step = _step(number, response, time.monotonic() - asked)
            run.steps.append(step)
            run.usage += response.usage
            run.model = {"provider": response.model.provider, "name": response.model.name,
                         "revision": response.model.revision, "properties": response.model.properties}  # fmt: skip
            messages.append(message)
            if not message.tool_calls:
                run.outcome = "cut short" if response.stop is StopReason.LENGTH else "answered"
                run.answer = message.content
                break
            _act(session, step, message.tool_calls, messages, python, host_tools)
            if disclose_budget and number < max_steps:
                messages.append(Message.state(budget_status(number, max_steps)))
    except LlmError as error:
        run.outcome = f"error: {error}"
    run.seconds = time.monotonic() - started
    return run
