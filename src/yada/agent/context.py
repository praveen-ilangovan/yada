"""The working context: the complete eligible history, assembled into what the model is sent, and the validation of
any view a reducer makes of it.

The one context workflow (ADR 0004) is the harness's: it decides WHEN the context is reduced; the curator (``curation``)
and the generic compactor (``compaction``) decide HOW. This module holds what the harness does, deterministically, and
no strategy:

- **the history** (``history``): every earlier turn of the session whole, then the current turn's messages, rebuilt
  from the log for every call, so the log stays complete and nothing here changes it. An earlier turn is its question,
  the model's messages with their reasoning and tool calls, the tool results, what the harness told the model, and its
  final answer. Every tool result is shown whole, keyed by its event's reference ``E#`` (``results.view``); a part read
  with ``read_event`` is rebuilt from the event it reads. Eligible is everything the model was shown or said, as it
  was: a response cut off at the output limit is left out (its calls never ran, and the model was told it was
  discarded); a tool call with no recorded result is left out of its message (a provider needs a result for every
  call); the curator's records (``Curated``, ``CurationFailed``) are not history. A curated view, once recorded, is
  shown in place of what it covers (every earlier turn and the current turn's messages it was made of), the messages
  after it as they come, until the context no longer fits again;
- **the context** (``assemble``): the fixed parts (the system message, the tool definitions, the current question
  and the investigation state, a message of its own, ``Role.STATE``, last, derived for each call and never recorded)
  around the history, as is or as a reducer's view of it (``Reduction``); sizes are estimated (``approximate_tokens``,
  one per four characters), times a calibration factor the caller derives from the tokens the provider reported;
- **validation** (``validate``): a view is sent only if it fits the call's budget and is a conversation providers
  accept (every tool call followed by its result, every result answering a call); an invalid view is rejected, never
  repaired.

Reducers receive the history and the tokens the budget leaves for it beyond the fixed parts; the whole history is
theirs to reduce, the latest model message and its results included.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from yada.agent import results
from yada.agent.eventlog import READ_EVENT, LogEvent, part
from yada.agent.events import (
    Corrected,
    Finalising,
    FinalRequested,
    ModelResponded,
    Retrying,
    ToolFinished,
    TurnEvent,
    TurnFinished,
    TurnStarted,
)
from yada.llm import Message, Role, StopReason, ToolSpec
from yada.units import approximate_tokens

MESSAGE_OVERHEAD = 4
"""Tokens a message costs besides its text (role, separators), as estimated."""


@dataclass(frozen=True, slots=True)
class Context:
    messages: tuple[Message, ...]
    tokens: int
    """The estimated size (calibrated) of the messages and tool specs."""
    elided: int = 0
    """How many tool results the view replaced by stubs (or left out with their steps)."""
    left_out: int = 0
    """How many earlier turns the view left out."""
    steps_left_out: int = 0
    """How many of the history's earliest steps (a model message and its results) the view left out entirely."""


@dataclass(frozen=True, slots=True)
class CuratedView:
    """Every earlier turn and the current turn's first ``covers`` messages, shown as ``text`` (the curated history as
    presented)."""

    covers: int
    text: str


@dataclass(frozen=True, slots=True)
class Item:
    """A message of the history, with what a reducer needs to know of it."""

    message: Message
    stub: str | None = None
    """For a tool result: what can replace it when it is left out."""
    round: int = -1
    """For a model message and the results of its calls: the model message's index in the history (its step)."""
    key: str | None = None
    """For a keyed result: its key."""


@dataclass(frozen=True, slots=True)
class History:
    """The complete eligible history, as messages in order: every earlier turn whole, then the current turn's messages
    after its question (or a curated view in place of what it covers)."""

    items: tuple[Item, ...]
    owner: tuple[int, ...]
    """For each item, the turn it belongs to: earlier turns from 0, the current turn ``turns``."""
    first: int
    """Where the current turn's messages begin (the current question comes before them)."""
    turns: int
    """How many earlier turns the history holds."""


@dataclass(frozen=True, slots=True)
class Reduction:
    """A view of a history a reducer made: results ``stubbed``, messages ``dropped``, the oldest ``left_out`` earlier
    turns left out whole, and the ``note`` (if any) ending the investigation state."""

    stubbed: frozenset[int] = frozenset()
    dropped: frozenset[int] = frozenset()
    left_out: int = 0
    note: str = ""


def history(
    earlier: Sequence[Sequence[TurnEvent]],
    events: Sequence[TurnEvent],
    stored: Mapping[str, LogEvent] | None = None,
    curated: CuratedView | None = None,
) -> History:
    """The complete eligible history: every ``earlier`` turn whole (each a turn's events, its question first), then the
    current turn's ``events`` after its question; with ``curated``, its view in place of what it covers. Events are
    numbered (``E#``) across the session in order; ``stored`` is the session's events by key (what ``read_event``
    parts are rebuilt from)."""
    stored = stored or {}
    turns: list[list[Item]] = []
    number = 1  # events are numbered across the session
    for turn in earlier:
        if curated is None:  # a curated history covers every earlier turn
            turns.append(_earlier(turn, number, stored))
        number += len(turn)
    current = _curated(_turn(events, number + 1, stored), curated)  # after the current turn's question
    items = _rounds([*(item for turn in turns for item in turn), *current])
    owner = [n for n, turn in enumerate(turns) for _ in turn] + [len(turns)] * len(current)
    return History(tuple(items), tuple(owner), len(items) - len(current), len(turns))


def turn_messages(
    events: Sequence[TurnEvent], first_event: int = 1, stored: Mapping[str, LogEvent] | None = None
) -> int:
    """How many messages the current turn's ``events`` (after its question) make in the history: what a curated view
    made now covers."""
    return len(_turn(events, first_event, stored or {}))


def assemble(
    system: str,
    question: str,
    tools: Sequence[ToolSpec],
    history: History,
    status: str = "",
    calibration: float = 1.0,
    view: Reduction | None = None,
) -> Context:
    """The model's context: the system message, the ``history`` (as the ``view`` a reducer made of it, if any) with the
    current ``question`` before the current turn's messages, then ``status`` (and the view's note) as the
    investigation-state message (``Role.STATE``). Nothing is reduced here; the size is estimated, calibrated."""
    view = view or Reduction()
    messages = [
        replace(it.message, content=it.stub) if i in view.stubbed and it.stub is not None else it.message
        for i, it in enumerate(history.items)
        if i not in view.dropped
    ]
    state = "\n\n".join(part for part in (status, view.note) if part)
    before = sum(1 for i in range(history.first) if i not in view.dropped)  # the earlier turns' messages kept
    context = [Message.system(system), *messages[:before], Message.user(question), *messages[before:]]
    if state:
        context.append(Message.state(state))
    tokens = round((_estimate(context) + _tools_estimate(tools)) * calibration)
    whole = {i for i, n in enumerate(history.owner) if n < view.left_out}  # the earlier turns left out whole
    steps = sum(history.items[i].message.role is Role.ASSISTANT for i in view.dropped - whole)
    return Context(tuple(context), tokens, len(view.stubbed), view.left_out, steps)


def validate(context: Context, budget: int) -> tuple[str, ...]:
    """What makes ``context`` unfit to send, as facts: over ``budget`` tokens, or a conversation the providers refuse
    (a tool call without its result before the next message, a result that answers no call of the model message
    before it). Nothing is repaired."""
    problems: list[str] = []
    if context.tokens > budget:
        problems.append(f"it needs about {context.tokens} tokens of context; {budget} are available")
    pending: set[str] = set()
    for message in context.messages:
        if message.role is Role.TOOL:
            if message.tool_call_id not in pending:
                problems.append(
                    f"a tool result ({message.tool_call_id}) answers no call of the model message before it"
                )
            pending.discard(message.tool_call_id or "")
            continue
        if pending:
            problems.append(f"tool calls without their results: {', '.join(sorted(pending))}")
            pending = set()
        if message.role is Role.ASSISTANT:
            pending = {call.id for call in message.tool_calls}
    if pending:
        problems.append(f"tool calls without their results: {', '.join(sorted(pending))}")
    return tuple(dict.fromkeys(problems))


def estimate(messages: Sequence[Message]) -> int:
    """The estimated size of ``messages`` (uncalibrated): their text, reasoning and tool calls, and each message's
    overhead."""
    return _estimate(messages)


def _curated(items: list["Item"], curated: CuratedView | None) -> list["Item"]:
    """The current turn's ``items`` with the first ``curated.covers`` replaced by the curated history (never
    stubbed)."""
    if curated is None:
        return items
    return [Item(Message.user(curated.text)), *items[curated.covers :]]


def _earlier(events: Sequence[TurnEvent], number: int, stored: Mapping[str, LogEvent]) -> list["Item"]:
    """An earlier turn whole, its first event (its question) numbered ``number``: its question, its messages as the
    current turn's are shown, and its final answer when the model did not give it as its last message (a submission,
    in logs of earlier versions)."""
    started = events[0]
    assert isinstance(started, TurnStarted)
    items = [Item(Message.user(started.question)), *_turn(events[1:], number + 1, stored)]
    finished = next((e for e in events if isinstance(e, TurnFinished)), None)
    said = [it.message for it in items if it.message.role is Role.ASSISTANT]
    if finished is not None and not (said and not said[-1].tool_calls and said[-1].content == finished.answer):
        items.append(Item(Message(Role.ASSISTANT, finished.answer)))
    return items


def _rounds(items: Sequence["Item"]) -> list["Item"]:
    """``items`` with their steps numbered across the history: a model message's step is its index, and its results'
    are its."""
    numbered: list[Item] = []
    step = -1
    for index, item in enumerate(items):
        if item.round >= 0 and item.message.role is Role.ASSISTANT:
            step = index
            numbered.append(replace(item, round=index))
        elif item.round >= 0:
            numbered.append(replace(item, round=step))
        else:
            numbered.append(item)
    return numbered


def _turn(events: Sequence[TurnEvent], first_event: int, stored: Mapping[str, LogEvent]) -> list[Item]:
    """A turn after its question, as messages: model messages with their reasoning, tool results as they
    are shown (``results``), and tool calls that were never run (in logs of earlier versions, asked for when no tools
    were offered) left out."""
    answered = {event.call_id for event in events if isinstance(event, ToolFinished)}
    names: dict[str, str] = {}
    items: list[Item] = []
    step = -1
    for number, event in enumerate(events, start=first_event):
        if isinstance(event, ModelResponded) and event.stop is not StopReason.LENGTH:
            message = event.message
            names.update((c.id, c.name) for c in message.tool_calls)
            if any(call.id not in answered for call in message.tool_calls):
                message = replace(message, tool_calls=tuple(c for c in message.tool_calls if c.id in answered))
            step = len(items)
            items.append(Item(message, round=step))
        elif isinstance(event, ToolFinished):
            items.append(_result(event, names.get(event.call_id), number, stored, step))
        elif isinstance(event, FinalRequested | Finalising | Retrying):
            items.append(Item(Message.user(event.instruction)))
        elif isinstance(event, Corrected):
            items.append(Item(Message.user(event.message)))
    return items


def _result(event: ToolFinished, name: str | None, number: int, stored: Mapping[str, LogEvent], step: int) -> Item:
    if event.read is not None:
        found = stored.get(event.read.event)
        text = part(found, event.read) if found else f"{READ_EVENT} [{event.read.event}]"
        return Item(Message(Role.TOOL, text, tool_call_id=event.call_id), results.read_stub(event.read), step)
    if name in (READ_EVENT, "read_result"):  # a read refused (read_result: before read_event): it read nothing
        stub = f"[{name} refused, left out]"
        return Item(Message(Role.TOOL, event.content, tool_call_id=event.call_id), stub, step)
    text = results.view(number, event.content)
    stub = results.stub(number, event.content)
    return Item(Message(Role.TOOL, text, tool_call_id=event.call_id), stub, step, results.key(number))


def _estimate(messages: Sequence[Message]) -> int:
    total = 0
    for message in messages:
        total += MESSAGE_OVERHEAD + approximate_tokens(message.content)
        if message.reasoning:
            total += approximate_tokens(message.reasoning)
        if message.tool_calls:
            calls = [{"name": c.name, "arguments": c.arguments} for c in message.tool_calls]
            total += approximate_tokens(json.dumps(calls))
    return total


def _tools_estimate(tools: Sequence[ToolSpec]) -> int:
    specs = [{"name": t.name, "description": t.description, "parameters": t.parameters} for t in tools]
    return approximate_tokens(json.dumps(specs)) if specs else 0
