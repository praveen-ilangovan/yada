"""The investigation's history, for the model: ``investigation_history``, a tool the harness runs itself.

The session's event log is the record of everything its turns did. This tool shows it, read-only:

- without a turn: every turn of the session (the current one included), each with its question, how it ended
  (or that it is in progress), how many model and tool calls it made, and its answer and findings;
- with a turn: everything that turn did, in order: each tool call with its result's key ``E#``, its arguments and
  its whole result (refused submissions included; history listings are not repeated, and a ``read_result`` call
  shows only which result and characters it read), what the harness told the model, how many passages (FEUs) its
  searches returned per document, and its answer.

Results left out of the model's context to save space (see ``context``), or shown in part, are all here whole, and
their keys are still valid; ``read_result`` reads one directly.
Long output comes in parts of a size the model may choose. Nothing is changed or assigned.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from yada.agent.events import Corrected, Finalising, FinalRequested, ModelFailed, Retrying, ToolFinished, ToolStarted
from yada.agent.history import Turn, TurnState
from yada.agent.refs import References, RefKind
from yada.agent.results import READ_RESULT
from yada.agent.results import key as result_key
from yada.llm import ToolCall, ToolSpec

HISTORY = "investigation_history"
MIN_CHARS = 1000


@dataclass(frozen=True, slots=True)
class HistoryLimits:
    chars: int = 6000
    """How much one part holds when the model does not say."""
    chars_max: int = 24_000
    """The most the model may ask one part to hold."""


def spec(limits: HistoryLimits) -> ToolSpec:
    return ToolSpec(
        HISTORY,
        "Look back over this session's investigation. Without a turn: every question asked so far (this one "
        "included), how each ended, its answer and findings. With a turn number: everything that turn did, in "
        "order: each tool call with its result's key [E#], its arguments and whole result, and its answer. "
        "Results left out of the conversation to save space are all here; their keys [D#] [H#] [S#] are still "
        "valid. To read one result, use read_result.",
        {
            "type": "object",
            "properties": {
                "turn": {"type": "integer", "minimum": 1, "description": "Optional: a turn number (1 first)."},
                "part": {"type": "integer", "minimum": 1, "description": "Which part of a long result (1 first)."},
                "chars": {
                    "type": "integer",
                    "minimum": MIN_CHARS,
                    "maximum": limits.chars_max,
                    "description": f"Optional: how many characters this part may hold ({MIN_CHARS} to "
                    f"{limits.chars_max}; {limits.chars} if not given).",
                },
            },
        },
    )


class HistoryError(ValueError):
    """A mistake in the call the model can correct."""


def recall(arguments: dict[str, Any], turns: Sequence[Turn], refs: References, limits: HistoryLimits) -> str:
    """The tool's result for ``arguments`` over the session's ``turns`` (the last being the current one). Raises
    ``HistoryError``."""
    unknown = [name for name in arguments if name not in ("turn", "part", "chars")]
    if unknown:
        listed = ", ".join(repr(n) for n in unknown)
        raise HistoryError(f"{HISTORY} has no argument {listed} (it was not run); its arguments are: turn, part, chars")
    part = _integer(arguments, "part", 1, 1, None)
    size = _integer(arguments, "chars", limits.chars, min(MIN_CHARS, limits.chars), limits.chars_max)
    current = turns[-1].number
    if arguments.get("turn") is None:
        header = f"{HISTORY}: {len(turns)} turn(s) in this session (turn {current} is this one)"
        body = "\n\n".join(_summary(turn, turn.number == current) for turn in turns)
        call = f"{HISTORY}"
    else:
        number = _integer(arguments, "turn", current, 1, None)
        turn = next((t for t in turns if t.number == number), None)
        if turn is None:
            raise HistoryError(f"there is no turn {number}: the turns are 1 to {current}")
        header = f'{HISTORY} turn {number}: "{turn.question}" ({_state(turn, number == current)})'
        first = 1 + sum(len(t.events) for t in turns if t.number < number)
        body = _details(turn, refs, number == current, first)
        call = f"{HISTORY} turn {number}"
    parts = _parts(body, size)
    if part > len(parts):
        raise HistoryError(f"there is no part {part}: it has {len(parts)} part(s)")
    hint = f" chars {size}" if size != limits.chars else ""
    more = f"\n(more: {call} part {part + 1}{hint})" if part < len(parts) else ""
    return f"{header}, part {part} of {len(parts)}\n{parts[part - 1]}{more}"


def _state(turn: Turn, current: bool) -> str:
    if current:
        return "this question, in progress"
    if turn.state is TurnState.FINISHED:
        assert turn.outcome is not None
        return turn.outcome.value.replace("_", " ")
    if turn.state is TurnState.PAUSED:
        assert turn.outcome is not None
        return f"paused: {turn.outcome.value.replace('_', ' ')}"
    return "interrupted"


def _summary(turn: Turn, current: bool) -> str:
    lines = [
        f'Turn {turn.number}: "{turn.question}" ({_state(turn, current)}; {turn.model_calls} model call(s), '
        f"{turn.tool_calls} tool call(s))"
    ]
    finished = turn.finished
    if finished is not None:
        lines.append(f"  Answer: {finished.answer}")
        lines += [f"  - {f.text}" + (f" [{', '.join(f.citations)}]" if f.citations else "") for f in finished.findings]
    return "\n".join(lines)


def _details(turn: Turn, refs: References, current: bool, first_event: int = 1) -> str:
    """Everything ``turn`` did; ``first_event`` is the session number (``E#``) of its first event."""
    calls: dict[str, ToolCall] = {}
    lines: list[str] = []
    returned: dict[str, int] = {}
    for number, event in enumerate(turn.events, start=first_event):
        if isinstance(event, ToolStarted):
            calls[event.call.id] = event.call
        elif isinstance(event, ToolFinished):
            call = calls.get(event.call_id)
            name = call.name if call is not None else "tool"
            arguments = json.dumps(call.arguments, ensure_ascii=False) if call is not None else "{}"
            failed = " (failed)" if event.failed else ""
            if event.read is not None or name == READ_RESULT:  # no result of its own, and no key
                read = event.read
                content = (
                    f"(characters {read.start}-{read.end} of [{read.result}], not repeated)" if read else event.content
                )
                lines.append(f"{name} {arguments}{failed}\n{content}")
                continue
            content = "(a history listing, not repeated)" if name == HISTORY else event.content
            lines.append(f"[{result_key(number)}] {name} {arguments}{failed}\n{content}")
            for change in event.retrieved:
                key = refs.key_of(RefKind.DOCUMENT, change.document_id)
                label = f"[{key}]" if key is not None else change.document_id
                returned[label] = returned.get(label, 0) + len(change.unit_ids)
        elif isinstance(event, ModelFailed):
            lines.append(f"(a model call failed and was asked again: {event.error})")
        elif isinstance(event, Corrected | FinalRequested | Finalising | Retrying):
            text = event.message if isinstance(event, Corrected) else event.instruction
            lines.append(f"(the harness told the model: {text})")
    if not lines:
        lines.append("(no tool calls)")
    if returned:
        counts = ", ".join(f"{label} {n}" for label, n in returned.items())
        lines.append(f"Passages (FEUs) returned by searches and listings in this turn: {counts}")
    finished = turn.finished
    if finished is not None:
        answer = [f"Answer ({finished.outcome.value.replace('_', ' ')}): {finished.answer}"]
        answer += [f"- {f.text}" + (f" [{', '.join(f.citations)}]" if f.citations else "") for f in finished.findings]
        if finished.problems:
            answer.append("Citation problems: " + "; ".join(finished.problems))
        lines.append("\n".join(answer))
    elif not current:
        lines.append(f"(no answer: {_state(turn, current)})")
    return "\n\n".join(lines)


def _parts(text: str, size: int) -> list[str]:
    """``text`` cut into parts of at most ``size`` characters, at a line end where one falls in the second half."""
    parts = []
    while len(text) > size:
        cut = text.rfind("\n", size // 2, size)
        cut = cut if cut > 0 else size
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    parts.append(text)
    return parts


def _integer(arguments: dict[str, Any], name: str, default: int, low: int, high: int | None) -> int:
    value = arguments.get(name)
    if value is None:
        return default
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int) or value < low or (high is not None and value > high):
        bounds = f"from {low}" + (f" to {high}" if high is not None else "")
        raise HistoryError(f"{name!r} must be a whole number {bounds}")
    return value
