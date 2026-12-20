"""The minimal agent loop of Experiment 004: a model answers a question with one tool, ``bash``.

The model is any of YADA's model clients (``yada.llm``: Ollama, OpenAI-compatible, OpenAI Responses); nothing else of
YADA is used. Each question gets a fresh conversation:

1. the instructions and the question go to the model, with the ``bash`` tool;
2. each tool call runs through ``Session.execute``, and its result goes back;
3. the model's first reply without tool calls is its answer.

There is no persistence, curation, retrieval or other tool. Every step is recorded: the model's text, its tool
calls, each command's result, tokens and time.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from laboratory.session import DOCUMENTS, OUTPUT_BYTES, TIMEOUT_SECONDS, WORKSPACE, Execution, Session
from yada.llm import NO_USAGE, Llm, LlmError, Message, StopReason, ToolCall, ToolSpec, Usage

MAX_STEPS = 20  # model responses per question

INSTRUCTIONS = f"""You are investigating a collection of documents. The documents are in {DOCUMENTS}, read-only, \
inside a Linux container with no network access.

You can run Bash commands in the container with the bash tool. Use it to examine the documents. Base your answer only \
on what you observe, and do not guess.

When you have the answer, reply to the user without calling a tool."""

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


def _run_call(session: Session, call: ToolCall) -> Command:
    command = call.arguments.get("command")
    if call.name != BASH.name:
        return Command(call.id, call.arguments, f"error: there is no tool {call.name!r}; the only tool is bash")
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


def investigate(llm: Llm, session: Session, question: str, max_steps: int = MAX_STEPS) -> Run:
    """Let the model answer ``question`` using ``bash`` in ``session``'s container."""
    run = Run(question)
    started = time.monotonic()
    messages = [Message.system(INSTRUCTIONS), Message.user(question)]
    try:
        for number in range(1, max_steps + 1):
            asked = time.monotonic()
            response = llm.chat(messages, tools=[BASH])
            message = response.message
            step = Step(
                number, response.stop.value, message.content, message.reasoning, response.usage,
                time.monotonic() - asked,
            )  # fmt: skip
            run.steps.append(step)
            run.usage += response.usage
            run.model = {"provider": response.model.provider, "name": response.model.name,
                         "revision": response.model.revision, "properties": response.model.properties}  # fmt: skip
            messages.append(message)
            if not message.tool_calls:
                run.outcome = "cut short" if response.stop is StopReason.LENGTH else "answered"
                run.answer = message.content
                break
            for call in message.tool_calls:
                command = _run_call(session, call)
                step.commands.append(command)
                messages.append(Message.tool_result(call, command.result))
    except LlmError as error:
        run.outcome = f"error: {error}"
    run.seconds = time.monotonic() - started
    return run
