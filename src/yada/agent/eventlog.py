"""The session's events, for the investigator and the curator: ``list_events``, ``read_event`` and ``search_events``.

The session's event log is the record of everything its turns did. Each event has a key ``E#``: its position in the
log (``E1`` the session's first event). The log is append-only, so a key never changes; it is derived, not stored.
The curator's own records (``Curated``, ``CurationFailed``) are not events of these tools: a curation never sees an
earlier curation's output (ADR 0002). Their keys stay unused.

Every event can be read in two forms (``mode``):

- ``text`` (the default): its readable content. A tool result is its result, exactly as recorded, its call named
  apart (``LogEvent.title``); a model response its reasoning, message and tool calls; a turn's start its question; a
  turn's end its answer, findings and problems; what the harness told the model its text. A ``read_event`` call's
  own result is which event and characters it read, not repeated.
- ``source``: its stored form (``events.to_json``, as JSON), whole: nothing filtered, so access to the stored events
  is lossless.

``list_events`` lists events in order with a preview, ``search_events`` finds those whose text contains every word of
a query, both a part at a time (``limit`` per ``part``) and optionally kept to one turn. ``read_event`` reads one
event from a character ``offset``, ``chars`` at most. The tools change nothing. The harness runs them for the
investigator: a read is recorded as which event, form and characters it showed (``events.EventRead``), never as a
copy, and is rebuilt from the event itself (``part``). The curator runs them through ``EventLog.run``.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from yada.agent.events import (
    CallBudgeted,
    Corrected,
    Curated,
    CurationFailed,
    EventRead,
    Finalising,
    FinalRequested,
    ModelFailed,
    ModelResponded,
    Retrying,
    ToolFinished,
    ToolStarted,
    TurnEvent,
    TurnFinished,
    TurnPaused,
    TurnStarted,
    to_json,
)
from yada.llm import ToolCall, ToolSpec

LIST_EVENTS = "list_events"
READ_EVENT = "read_event"
SEARCH_EVENTS = "search_events"
EVENT_TOOLS = (LIST_EVENTS, READ_EVENT, SEARCH_EVENTS)
KINDS = (
    "turn_started",
    "model_responded",
    "call_budgeted",
    "tool_started",
    "tool_finished",
    "final_requested",
    "corrected",
    "finalising",
    "retrying",
    "model_failed",
    "turn_paused",
    "turn_finished",
)
"""The kinds of events the tools show (every kind but the curator's records), in a turn's usual order."""
MODES = ("text", "source")


def unknown_tool(name: str, tools: Sequence[str]) -> str:
    """The error for a call of a tool not offered, the investigator's or the curator's: the name, and every tool
    offered."""
    return f"error: there is no tool {name!r}; the tools are: {', '.join(tools)}"


class EventToolError(ValueError):
    """A mistake in a call of an event tool that the model can correct."""


@dataclass(frozen=True, slots=True)
class EventLimits:
    events_listed: int = 20
    """How many events one part of ``list_events`` holds when the model does not say."""
    events_listed_max: int = 100
    events_found: int = 20
    """How many events one part of ``search_events`` holds when the model does not say."""
    events_found_max: int = 100
    read_chars: int = 6000
    """How many characters one part of ``read_event`` holds when the model does not say."""
    read_chars_max: int = 24_000
    preview_chars: int = 120
    """How much of an event's text a listing or search shows."""


class LogEvent:
    """One event of the session's log: its key, turn and kind, its readable text (and, for a tool result, its call),
    and its stored form."""

    def __init__(self, number: int, turn: int, event: TurnEvent, calls: Mapping[str, ToolCall]) -> None:
        self.number = number
        self.turn = turn
        self.event = event
        self.kind: str = to_json(event)["type"]
        self.title, self.text = _readable(event, calls)

    @property
    def key(self) -> str:
        return f"E{self.number}"

    @cached_property
    def source(self) -> str:
        """The event's stored form, whole (``from_json`` reads it back exactly)."""
        return json.dumps(to_json(self.event), ensure_ascii=False)

    def content(self, mode: str) -> str:
        return self.source if mode == "source" else self.text

    @property
    def summary(self) -> str:
        """What a listing previews: the call, for a tool result, then the text."""
        return f"{self.title} → {self.text}" if self.title else self.text


def event_log(turns: Sequence[Sequence[TurnEvent]], limits: EventLimits | None = None) -> "EventLog":
    """The event tools over the session's events (its turns' events, in order), the curator's own records left out
    but their keys known, so that reading one says what it is."""
    numbered = [event for events in turns for event in events]
    curations = frozenset(f"E{n}" for n, e in enumerate(numbered, start=1) if isinstance(e, Curated | CurationFailed))
    return EventLog(log_events(turns), limits or EventLimits(), curations)


def log_events(turns: Sequence[Sequence[TurnEvent]]) -> list[LogEvent]:
    """The session's events (its turns' events, in order), numbered by their place in the log, the curator's own
    records left out."""
    found: list[LogEvent] = []
    calls: dict[str, ToolCall] = {}
    number = 0
    for turn, events in enumerate(turns, start=1):
        for event in events:
            number += 1
            if isinstance(event, ModelResponded):
                calls.update((c.id, c) for c in event.message.tool_calls)
            elif isinstance(event, ToolStarted):
                calls[event.call.id] = event.call
            if isinstance(event, Curated | CurationFailed):
                continue
            found.append(LogEvent(number, turn, event, calls))
    return found


def specs(limits: EventLimits) -> list[ToolSpec]:
    turn = {"type": "integer", "minimum": 1, "description": "Optional: only this turn's events (1 first)."}
    part = {"type": "integer", "minimum": 1, "description": "Which part of the list (1 first)."}
    line = "each event with its key [E#], turn, kind, size in characters and {what} (for a tool result, its call first)"
    return [
        ToolSpec(
            LIST_EVENTS,
            "Lists the session's events in order, a part at a time: questions, model responses, tool calls and "
            "results, what the harness said, answers.\n\n"
            "Use it: to see what was done, in one turn or the whole session, and find events to read, including tool "
            "results no longer in the conversation.\n\n"
            f"Returns: how many events there are in all, how many this part returns and their positions, the part, "
            f"and whether more follow; then {line.format(what='the beginning of its text')}.",
            {
                "type": "object",
                "properties": {
                    "turn": turn,
                    "kinds": {
                        "type": "array",
                        "items": {"type": "string", "enum": list(KINDS)},
                        "description": "Optional: only events of these kinds (turn_started, turn_finished and "
                        "turn_paused give each turn's question and outcome).",
                    },
                    "limit": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": limits.events_listed_max,
                        "description": f"Events per part ({limits.events_listed} if not given).",
                    },
                    "part": part,
                },
            },
        ),
        ToolSpec(
            READ_EVENT,
            "Reads one event in full, from a character offset, a part at a time.\n\n"
            "Use it: to see an event whole, such as a tool result shown in part or no longer in the conversation, or "
            "a turn's answer.\n\n"
            "Returns: the event's key, turn and kind (for a tool result, its call), the characters this part holds "
            "of how many, and whether more follow; then its content.",
            {
                "type": "object",
                "properties": {
                    "event": {"type": "string", "description": "The event (E#)."},
                    "offset": {
                        "type": "integer",
                        "minimum": 0,
                        "description": "The first character to read (0 if not given).",
                    },
                    "chars": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": limits.read_chars_max,
                        "description": f"How many characters this part may hold ({limits.read_chars} if not given).",
                    },
                    "mode": {
                        "type": "string",
                        "enum": list(MODES),
                        "description": "Its readable content (text, if not given), or its stored form, whole "
                        "(source, JSON).",
                    },
                },
                "required": ["event"],
            },
        ),
        ToolSpec(
            SEARCH_EVENTS,
            "Searches the session's events for the words given: those whose text contains every word (case "
            "ignored), in order, a part at a time.\n\n"
            "Use it: to find where something was looked up, found or said.\n\n"
            f"Returns: the query, how many events match in all, how many this part returns and their positions, the "
            f"part, and whether more follow; then {line.format(what='its text around the first word')}.",
            {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Words that must all appear in an event's text."},
                    "turn": turn,
                    "limit": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": limits.events_found_max,
                        "description": f"Events per part ({limits.events_found} if not given).",
                    },
                    "part": part,
                },
                "required": ["query"],
            },
        ),
    ]


class EventLog:
    """The event tools over the session's events."""

    def __init__(
        self, events: Sequence[LogEvent], limits: EventLimits = EventLimits(), curations: frozenset[str] = frozenset()
    ) -> None:
        self.events = list(events)
        self.limits = limits
        self.curations = curations
        """The keys of the curator's records, which are not events of the tools."""
        self.by_key = {e.key: e for e in self.events}
        self.turns = max((e.turn for e in self.events), default=0)

    def run(self, name: str, arguments: Mapping[str, Any]) -> str:
        """The result of event tool ``name``, or ``error: …`` for a mistake (``read_event`` reads within ``chars``)."""
        try:
            if name == LIST_EVENTS:
                return self.list(arguments)
            if name == SEARCH_EVENTS:
                return self.search(arguments)
            if name == READ_EVENT:
                return self.part(self.read(arguments))
        except EventToolError as error:
            return f"error: {error}"
        return unknown_tool(name, EVENT_TOOLS)

    def list(self, arguments: Mapping[str, Any]) -> str:
        _known(LIST_EVENTS, arguments, ("turn", "kinds", "limit", "part"))
        turn = self._turn(arguments)
        kinds = _kinds(arguments)
        limit = _limit(arguments, self.limits.events_listed, self.limits.events_listed_max)
        part = _integer(arguments, "part", 1, 1)
        found = [e for e in self.events if (turn is None or e.turn == turn) and (kinds is None or e.kind in kinds)]
        title = LIST_EVENTS + (f" turn {turn}" if turn is not None else "")
        return self._listing(title, found, limit, part, lambda e: _clip(_flat(e.summary), self.limits.preview_chars))

    def search(self, arguments: Mapping[str, Any]) -> str:
        _known(SEARCH_EVENTS, arguments, ("query", "turn", "limit", "part"))
        query = arguments.get("query")
        if not isinstance(query, str) or not query.split():
            raise EventToolError("'query' must be a non-empty string")
        words = query.lower().split()
        turn = self._turn(arguments)
        limit = _limit(arguments, self.limits.events_found, self.limits.events_found_max)
        part = _integer(arguments, "part", 1, 1)
        found = [
            e
            for e in self.events
            if (turn is None or e.turn == turn) and all(w in f"{e.title}\n{e.text}".lower() for w in words)
        ]
        title = f'{SEARCH_EVENTS} "{" ".join(query.split())}"' + (f" in turn {turn}" if turn is not None else "")
        return self._listing(title, found, limit, part, lambda e: self._snippet(e, words[0]))

    def read(self, arguments: Mapping[str, Any], room: int | None = None) -> EventRead:
        """What ``read_event`` shows for ``arguments``: which event, form and characters, at most ``chars`` (and
        ``room``, when the context gives it less). Raises ``EventToolError``."""
        _known(READ_EVENT, arguments, ("event", "offset", "chars", "mode"))
        wanted = arguments.get("event")
        given = wanted.strip().strip("[]").upper() if isinstance(wanted, str) else ""
        if not given.startswith("E") or not given[1:].isdigit():
            raise EventToolError("'event' must be an event key (E#)")
        event = self.by_key.get(given)
        if event is None:
            if given in self.curations:
                raise EventToolError(f"{given} is not an event of the log (a curation record)")
            raise EventToolError(f"there is no event {given}")
        mode = arguments.get("mode") or "text"
        if mode not in MODES:
            raise EventToolError(f"'mode' must be one of {', '.join(MODES)}")
        content = event.content(mode)
        offset = _integer(arguments, "offset", 0, 0)
        if offset > len(content) or (offset and offset == len(content)):
            raise EventToolError(f"'offset' {offset} is past {given}'s {len(content)} characters")
        chars = _limit(arguments, self.limits.read_chars, self.limits.read_chars_max, "chars")
        if room is not None:
            chars = max(1, min(chars, room))
        return EventRead(given, offset, min(len(content), offset + chars), mode)

    def part(self, read: EventRead) -> str:
        """The part ``read`` of its event as it is shown: what the event is, the characters, the content, and the
        call reading on when more follow."""
        return part(self.by_key[read.event], read)

    def _turn(self, arguments: Mapping[str, Any]) -> int | None:
        if arguments.get("turn") is None:
            return None
        turn = _integer(arguments, "turn", 1, 1)
        if turn > self.turns:
            raise EventToolError(f"there is no turn {turn}: the turns are 1 to {self.turns}")
        return turn

    def _listing(self, title: str, found: Sequence[LogEvent], limit: int, part: int, shown: Any) -> str:
        offset = (part - 1) * limit
        listed = found[offset : offset + limit]
        span = f" ({offset + 1}-{offset + len(listed)})" if listed else ""
        more = offset + len(listed) < len(found)
        lines = [
            f"{title}: {len(found)} event(s) in all; part {part}: {len(listed)} returned{span}; "
            f"{'more follow' if more else 'no more'}"
        ]
        lines += [f"[{e.key}] turn {e.turn} · {e.kind} · {len(e.text)} chars: {shown(e)}" for e in listed]
        if more:
            tool = title.split()[0]
            lines.append(f"(more: {tool} with the same arguments and part {part + 1})")
        return "\n".join(lines)

    def _snippet(self, event: LogEvent, word: str) -> str:
        text = _flat(f"{event.title} → {event.text}" if event.title else event.text)
        at = text.lower().find(word)
        start = max(0, at - self.limits.preview_chars // 3)
        snippet = text[start : start + self.limits.preview_chars]
        return ("…" if start else "") + snippet + ("…" if start + self.limits.preview_chars < len(text) else "")


def part(event: LogEvent, read: EventRead) -> str:
    """The part ``read`` of ``event`` as it is shown."""
    content = event.content(read.mode)
    call = f" · {event.title}" if event.title else ""
    source = ", original source" if read.mode == "source" else ""
    more = read.end < len(content)
    header = (
        f"{READ_EVENT} [{event.key}] turn {event.turn} · {event.kind}{call}{source}, characters {read.start}-"
        f"{read.end} of {len(content)}; {'more follow' if more else 'no more'}"
    )
    lines = [header, content[read.start : read.end]]
    if more:
        lines.append(f"(more: {READ_EVENT} with the same arguments and offset {read.end})")
    return "\n".join(lines)


def _readable(event: TurnEvent, calls: Mapping[str, ToolCall]) -> tuple[str, str]:
    """An event's title (a tool result's call) and readable text."""
    match event:
        case TurnStarted(question=question):
            return "", question
        case ModelResponded(message=message):
            lines = [f"Reasoning: {message.reasoning}"] if message.reasoning else []
            lines += [message.content] if message.content else []
            lines += [f"→ {_call(call)}" for call in message.tool_calls]
            return "", "\n".join(lines)
        case CallBudgeted(step, prompt_tokens, output_tokens):
            return "", f"model call {step}: {prompt_tokens} prompt tokens, {output_tokens} output tokens"
        case ToolStarted(call=call):
            return "", _call(call)
        case ToolFinished(call_id=call_id, content=content, failed=failed, read=read):
            called = calls.get(call_id)
            title = (_call(called) if called is not None else "a tool call") + (" (failed)" if failed else "")
            if read is not None:
                return title, f"(characters {read.start}-{read.end} of [{read.event}], not repeated)"
            return title, content
        case FinalRequested(instruction=text) | Finalising(instruction=text) | Retrying(instruction=text):
            return "", text
        case Corrected(message=text):
            return "", text
        case ModelFailed(error=error):
            return "", f"the model call failed: {error}"
        case TurnPaused(outcome=outcome):
            return "", f"paused: {outcome.value.replace('_', ' ')}"
        case TurnFinished(outcome=outcome, answer=answer, findings=findings, problems=problems):
            lines = [f"Answer ({outcome.value.replace('_', ' ')}): {answer}"]
            lines += [f"- {f.text}" + (f" [{', '.join(f.citations)}]" if f.citations else "") for f in findings]
            if problems:
                lines.append("Citation problems: " + "; ".join(problems))
            return "", "\n".join(lines)
    return "", ""  # pragma: no cover (every kind is matched; the curator's records are not events)


def _call(call: ToolCall) -> str:
    return f"{call.name} {json.dumps(call.arguments, ensure_ascii=False)}"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _clip(text: str, size: int) -> str:
    return text if len(text) <= size else text[: size - 1] + "…"


def _known(tool: str, arguments: Mapping[str, Any], names: Sequence[str]) -> None:
    unknown = [name for name in arguments if name not in names]
    if unknown:
        listed = ", ".join(repr(n) for n in unknown)
        raise EventToolError(f"{tool} has no argument {listed} (it was not run); its arguments are: {', '.join(names)}")


def _kinds(arguments: Mapping[str, Any]) -> frozenset[str] | None:
    value = arguments.get("kinds")
    if value is None:
        return None
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not value or any(k not in KINDS for k in value):
        raise EventToolError(f"'kinds' must be some of {', '.join(KINDS)}")
    return frozenset(value)


def _integer(arguments: Mapping[str, Any], name: str, default: int, low: int) -> int:
    value = arguments.get(name)
    if value is None:
        return default
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int) or value < low:
        raise EventToolError(f"{name!r} must be a whole number from {low}")
    return value


def _limit(arguments: Mapping[str, Any], default: int, maximum: int, name: str = "limit") -> int:
    """``name``, ``default`` if not given; above ``maximum`` is taken as the maximum, not refused."""
    return min(_integer(arguments, name, default, 1), maximum)
