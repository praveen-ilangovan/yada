"""Tool results: every one kept whole and keyed, shown within the room its call was given, and read again on request.

- **Kept whole.** A tool result is recorded in full in the session's event log (``ToolFinished.content``), however
  much of it the model was shown; nothing in it is ever discarded.
- **Keyed.** Every result of a session has a key, ``R1``, ``R2``..., in the order results were recorded across the
  session's turns. The log is append-only, so a key never changes; it is derived, not stored. Reading a result again
  (``read_result``) makes no new result and takes no key.
- **Shown within a share of the context.** The harness gives each call of a round of tool calls an equal share of
  the room the next model call has for results (in tokens). A result larger than its share is shown in part: its
  start (cut at a line end where one falls in the second half) and where it continues. How much was shown is
  recorded with the result (``ToolFinished.shown``), so the context is rebuilt with exactly the same view.
- **Read on.** ``read_result``, which the harness runs itself, shows a part of any result of the session within its
  own share, without calling the result's tool again: with ``next``, the part after the last one the model was shown
  (by the result's own view or an earlier ``read_result``); without, the result from its beginning, which continuing
  then follows on from. The harness keeps the positions: they are derived from the log (``positions``), so they
  survive resumes. Only which result and which characters are recorded (``ResultRead``); the part is rebuilt from
  the result itself. Each part read is shown on its own, never merged with others.
- **Left out.** A result compacted out of the context (``context``) is replaced by a stub: its key and a short
  description (``stub``).

The notebook is separate: it holds what the model chooses to write, never raw results.
"""

import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from yada.agent.events import ModelResponded, ResultRead, ToolFinished, ToolStarted, TurnEvent
from yada.llm import ToolCall, ToolSpec

READ_RESULT = "read_result"
CHARS_PER_TOKEN = 4
"""As ``approximate_tokens`` estimates: a share in tokens is this many characters (before calibration)."""
CALL_CHARS = 200
"""The most of a call's arguments a ``read_result`` header repeats."""
DESCRIPTION_CHARS = 160
"""The most of a result's first line its stub keeps."""


class ResultError(ValueError):
    """A mistake in a ``read_result`` call the model can correct."""


@dataclass(frozen=True, slots=True)
class StoredResult:
    """A recorded tool result, with its number in the session and the call it answers (``None`` if not recorded)."""

    number: int
    call: ToolCall | None
    finished: ToolFinished

    @property
    def key(self) -> str:
        return key(self.number)


def key(number: int) -> str:
    return f"R{number}"


def numbered(events: Sequence[TurnEvent]) -> list[tuple[ToolFinished, ToolCall | None]]:
    """The results ``events`` record that have keys, in order, each with its call: every one but ``read_result``'s."""
    calls: dict[str, ToolCall] = {}
    kept: list[tuple[ToolFinished, ToolCall | None]] = []
    for event in events:
        if isinstance(event, ModelResponded):
            calls.update((c.id, c) for c in event.message.tool_calls)
        elif isinstance(event, ToolStarted):
            calls[event.call.id] = event.call
        elif isinstance(event, ToolFinished):
            call = calls.get(event.call_id)
            if event.read is None and (call is None or call.name != READ_RESULT):
                kept.append((event, call))
    return kept


def count(events: Sequence[TurnEvent]) -> int:
    """How many keyed results ``events`` record."""
    return len(numbered(events))


def stored(turns: Sequence[Sequence[TurnEvent]]) -> dict[str, StoredResult]:
    """The session's keyed results, by key, from its turns' events in order (numbered from 1)."""
    results: dict[str, StoredResult] = {}
    for events in turns:
        for finished, call in numbered(events):
            result = StoredResult(len(results) + 1, call, finished)
            results[result.key] = result
    return results


def positions(turns: Sequence[Sequence[TurnEvent]]) -> dict[str, int]:
    """Where each keyed result of the session was last shown up to: the end of its own view (all of it, or as far as
    it was cut), or of the last part ``read_result`` showed of it since. Continuing (``next``) reads on from there."""
    at: dict[str, int] = {}
    number = 0
    for events in turns:
        keyed = {id(finished) for finished, _ in numbered(events)}
        for event in events:
            if not isinstance(event, ToolFinished):
                continue
            if id(event) in keyed:
                number += 1
                at[key(number)] = len(event.content) if event.shown is None else event.shown
            elif event.read is not None:
                at[event.read.result] = event.read.end
    return at


def view(number: int, content: str, shown: int | None) -> str:
    """The result as the model is shown it: its key, then all of it (``shown`` ``None``) or its first ``shown``
    characters and where it continues."""
    label = key(number)
    if shown is None or shown >= len(content):
        return f"[{label}] {content}"
    return f"[{label}] {content[:shown]}{_continues(label, shown, len(content))}"


def fit(number: int, content: str, share: int, calibration: float = 1.0) -> int | None:
    """How much of ``content`` its view shows within ``share`` tokens: ``None``, all of it, or the characters it is
    cut after (none, when the share cannot hold even the key and where it continues)."""
    room = chars_within(share, calibration)
    if len(view(number, content, None)) <= room:
        return None
    label = key(number)
    reserve = len(f"[{label}] ") + len(_continues(label, len(content), len(content)))
    return _cut(content, room - reserve)


def chars_within(share: int, calibration: float = 1.0) -> int:
    """The most characters whose estimate, calibrated, is within ``share`` tokens."""
    return max(0, math.floor(share / calibration)) * CHARS_PER_TOKEN


def stub(number: int, content: str) -> str:
    """What replaces a result's view when it is left out to save context: its key and the start of its first line."""
    first = content.split("\n", 1)[0]
    if len(first) > DESCRIPTION_CHARS:
        first = first[: DESCRIPTION_CHARS - 1] + "…"
    return f"[{key(number)} left out: {first}]"


def read_stub(read: ResultRead) -> str:
    """What replaces a part read with ``read_result`` when it is left out to save context."""
    return f"[read_result of {read.result}, characters {read.start}-{read.end}, left out]"


def left_out(dropped: Sequence[str]) -> str:
    """The note that ends a compacted context (in its investigation state): results left out are kept and can be
    found and read again; ``dropped`` are the keys of the results whose steps were left out entirely."""
    steps = ""
    if dropped:
        span = dropped[0] if len(dropped) == 1 else f"{dropped[0]}-{dropped[-1]}"
        steps = f" The earliest steps of this question are left out of the conversation, with their results ({span})."
    return (
        f"Tool results left out to save context are kept whole.{steps} investigation_history lists every step and "
        f"result of this question; {READ_RESULT} reads any result by its key [R#]."
    )


def spec() -> ToolSpec:
    return ToolSpec(
        READ_RESULT,
        "Read more of a tool result [R#], without calling its tool again. Every tool result starts with its key [R#] "
        "and is kept whole for the session. A result too long for the room it was given is shown only in part, "
        "ending with a note that the rest is unseen: to read the rest, call read_result with the result's key and "
        "next: true, and again while more remains; each call continues where the last part you were shown ended. "
        "Without next, it reads the result from its beginning (and continuing then follows on from there). A result "
        "left out of the conversation to save space is replaced by its key: read it the same way. Only result keys "
        "[R#] can be read here: passages [S#] are read with read_section or read_from.",
        {
            "type": "object",
            "properties": {
                "result": {"type": "string", "description": "A result key (R#)."},
                "next": {
                    "type": "boolean",
                    "description": "Optional: true to continue from where the last part you were shown of it ended; "
                    "left out, it is read from its beginning.",
                },
            },
            "required": ["result"],
        },
    )


def read(
    arguments: dict[str, Any],
    results: Mapping[str, StoredResult],
    at: Mapping[str, int],
    share: int,
    calibration: float = 1.0,
) -> ResultRead:
    """What ``read_result`` shows for ``arguments``: a part of a stored result that fits ``share`` tokens, from its
    beginning, or (``next``) from where it was last shown up to (``at``, from ``positions``). Raises
    ``ResultError``."""
    unknown = [name for name in arguments if name not in ("result", "next")]
    if unknown:
        listed = ", ".join(repr(n) for n in unknown)
        raise ResultError(f"{READ_RESULT} has no argument {listed} (it was not run); its arguments are: result, next")
    wanted = arguments.get("result")
    if not isinstance(wanted, str) or not re.fullmatch(r"\s*\[?R\d+\]?\s*", wanted):
        given = wanted.strip().strip("[]") if isinstance(wanted, str) else ""
        if re.fullmatch(r"[DHS]\d+", given):
            raise ResultError(
                f"{given} is not a result: {READ_RESULT} reads tool results, whose keys are R# (each result starts "
                f"with its key, e.g. [R1]). To read a passage [S#] or section [H#], use read_section or read_from"
            )
        raise ResultError("'result' must be a result key (R#), as each tool result starts with (e.g. [R1])")
    label = wanted.strip().strip("[]")
    found = results.get(label)
    if found is None:
        held = f"the results are R1 to R{len(results)}" if results else "there are no results yet"
        raise ResultError(f"there is no result {label}: {held}")
    going_on = arguments.get("next", False)
    if isinstance(going_on, str) and going_on.strip().lower() in ("true", "false"):
        going_on = going_on.strip().lower() == "true"
    if not isinstance(going_on, bool):
        raise ResultError("'next' must be true or false")
    content = found.finished.content
    start = at.get(label, len(content)) if going_on else 0
    if going_on and start >= len(content):
        raise ResultError(
            f"[{label}] has nothing more: you have been shown it to its end ({len(content)} characters). "
            f'To read it again from its beginning, call {READ_RESULT} with result "{label}" and no next'
        )
    reserve = len(part(found, ResultRead(label, start, start))) + 2 * len(str(len(content)))
    rest = content[start:]
    room = chars_within(share, calibration) - reserve
    end = len(content) if len(rest) <= room else start + _cut(rest, room)
    return ResultRead(label, start, end)


def part(found: StoredResult, read: ResultRead) -> str:
    """The part ``read`` of the result ``found`` as the model is shown it: what it is, its characters, and where it
    continues (or that it ends)."""
    content = found.finished.content
    header = f"{READ_RESULT} [{read.result}] {_described(found)}: characters {read.start}-{read.end} of {len(content)}"
    more = read.end < len(content)
    footer = _rest(read.result, read.end, len(content)) if more else f"(end of [{read.result}])"
    return f"{header}\n{content[read.start : read.end]}\n{footer}"


def _described(found: StoredResult) -> str:
    if found.call is None:
        return "(its call is not recorded)"
    arguments = json.dumps(found.call.arguments, ensure_ascii=False)
    if len(arguments) > CALL_CHARS:
        arguments = arguments[: CALL_CHARS - 1] + "…"
    return f"({found.call.name} {arguments})"


def _continues(label: str, shown: int, total: int) -> str:
    return "\n" + _rest(label, shown, total)


def _rest(label: str, shown: int, total: int) -> str:
    """The note ending a part of a result that does not reach its end: how much is unseen, and the call reading on."""
    return (
        f"([{label}] continues: {total - shown} of its {total} characters are not shown yet. "
        f'To read on: {READ_RESULT} {{"result": "{label}", "next": true}})'
    )


def _cut(text: str, limit: int) -> int:
    """Where to cut ``text`` to at most ``limit`` characters: at a line end in the second half, if there is one."""
    if limit <= 0:
        return 0
    at = text.rfind("\n", limit // 2, limit)
    return at if at > 0 else limit
