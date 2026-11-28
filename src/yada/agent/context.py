"""The working context: what the model is sent for one call, built from the log and fitted to a budget.

The context is derived, never stored: it is rebuilt from the session's memory (earlier questions and
answers) and the current turn's events each time, so the log stays complete and compaction never
changes it. In order of priority:

1. the system message (``prompt``: the instructions, the collection's documents with their keys), and the summary
   of earlier turns (all of them, within a size limit), a system message of its own;
2. the current turn: its question, the model's messages, the tools' results (refused submissions
   included) and what the harness told the model (``Finalising``; ``Corrected`` and ``FinalRequested`` in older logs);
3. earlier turns' questions and answers, most recent first.

A status (the turn's retrieval coverage) may end the context: a message of its own (``Role.STATE``), after all
the others, which are never changed for it. It is derived for each call, never recorded in the log's messages,
so earlier calls' statuses are never repeated; it is never compacted.

Every tool result is shown as its view (``results.view``): its key ``R#`` and as much of it as it was shown when
recorded; a part read with ``read_result`` is rebuilt from the result it reads. Compaction happens only when the
context, as estimated and calibrated by what the provider reported, does not fit the budget, and stops as soon as it
does: first the results of earlier tool rounds are replaced, oldest first, by stubs (``results.stub``: the key and a
short description); at most ``max_stubs`` stubs are kept, the earliest steps whose results are all stubs being left
out entirely beyond them; a note ending the context (with its investigation state) says that what was left out is
kept and how to find and read it (``investigation_history``, ``read_result``); then earlier turns are left out,
oldest first. The results the model is about
to respond to are never compacted. Only the last of the model's messages keeps its reasoning (as
gpt-oss needs while calling tools); a response cut off at the output limit is left out. If even that
does not fit, ``ContextFullError``.

Sizes are estimated (``approximate_tokens``, one per four characters), times a calibration factor the
caller derives from the tokens the provider reported for an earlier context.

When the turn was curated (``curation``; the harness's ``Curated`` event), the curated history, as presented, takes the
place of the turn's messages it covers (all before the last model message, ``latest_round_start``): one message after
the question, never compacted; the messages after it are shown, and compacted if need be, as above.
"""

import json
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace

from yada.agent import results
from yada.agent.events import (
    Corrected,
    Finalising,
    FinalRequested,
    ModelResponded,
    ToolFinished,
    TurnEvent,
)
from yada.exceptions import YadaException
from yada.llm import Message, Role, StopReason, ToolSpec
from yada.units import approximate_tokens

MESSAGE_OVERHEAD = 4
"""Tokens a message costs besides its text (role, separators), as estimated."""


class ContextFullError(YadaException):
    """What the model must see does not fit its context, even compacted."""


@dataclass(frozen=True, slots=True)
class PriorTurn:
    """An earlier turn of the session, as the model sees it: its question and its answer."""

    question: str
    answer: str


@dataclass(frozen=True, slots=True)
class Context:
    messages: tuple[Message, ...]
    tokens: int
    """The estimated size (calibrated) of the messages and tool specs."""
    elided: int
    """How many tool results were replaced by stubs (or left out with their steps)."""
    left_out: int
    """How many earlier turns were left out."""
    steps_left_out: int = 0
    """How many of the turn's earliest steps (a model message and its results) were left out entirely."""


@dataclass(frozen=True, slots=True)
class CuratedView:
    """The turn's first ``covers`` messages, shown as ``text`` (the curated history as presented)."""

    covers: int
    text: str


MAX_STUBS = 10
"""The most stubs a context keeps by default: beyond them, the earliest steps whose results are all stubs are left out
entirely (the log keeps them; the investigation state says how to find them)."""


def build_context(
    system: str,
    prior: Sequence[PriorTurn],
    question: str,
    events: Sequence[TurnEvent],
    tools: Sequence[ToolSpec],
    budget: int,
    calibration: float = 1.0,
    status: str = "",
    summary: str = "",
    first_result: int = 1,
    stored: Mapping[str, results.StoredResult] | None = None,
    max_stubs: int = MAX_STUBS,
    curated: CuratedView | None = None,
) -> Context:
    """The messages for the model's next call, within ``budget`` tokens: the system message, the ``summary`` of
    earlier turns (if any) as a system message of its own, the earlier turns, the question and this turn's
    messages, then ``status`` (if any) as an investigation-state message (``Role.STATE``), with a note of what was
    left out when anything was. Raises ``ContextFullError``. ``first_result`` is the number of the turn's first
    keyed result in the session; ``stored`` the session's results by key (what ``read_result`` parts are rebuilt
    from); at most ``max_stubs`` stubs are kept; ``curated`` (if any) replaces the messages it covers."""
    items = _curated(_turn(events, first_result, stored or {}), curated)
    protected = _latest_round(items)
    fixed = _fixed(system, summary, question, tools)

    def size(earlier: Sequence[PriorTurn], current: Sequence[Message], state: str) -> int:
        history = [m for t in earlier for m in (Message.user(t.question), Message(Role.ASSISTANT, t.answer))]
        notes = _estimate([Message.state(state)]) if state else 0
        return round((fixed + notes + _estimate(history) + _estimate(current)) * calibration)

    earlier = list(prior)
    stubbed: set[int] = set()
    dropped: set[int] = set()
    for index in (i for i, item in enumerate(items) if item.stub is not None and i not in protected):
        if size(earlier, *_shape(items, stubbed, dropped, status)) <= budget:
            break
        stubbed.add(index)
    dropped = _bound(items, stubbed, max_stubs)
    current, state = _shape(items, stubbed, dropped, status)
    left_out = 0
    while earlier and size(earlier, current, state) > budget:
        earlier.pop(0)
        left_out += 1
    tokens = size(earlier, current, state)
    if tokens > budget:
        raise ContextFullError(f"the investigation needs about {tokens} tokens of context; {budget} are available")
    summarised = [Message.system(summary)] if summary else []
    history = [m for t in earlier for m in (Message.user(t.question), Message(Role.ASSISTANT, t.answer))]
    messages = [Message.system(system), *summarised, *history, Message.user(question), *current]
    if state:
        messages.append(Message.state(state))
    steps = sum(items[i].message.role is Role.ASSISTANT for i in dropped)
    return Context(tuple(messages), tokens, len(stubbed), left_out, steps)


def essential_tokens(
    system: str,
    question: str,
    events: Sequence[TurnEvent],
    tools: Sequence[ToolSpec],
    calibration: float = 1.0,
    status: str = "",
    summary: str = "",
    first_result: int = 1,
    leaving_out: Collection[str] = (),
    stored: Mapping[str, results.StoredResult] | None = None,
    max_stubs: int = MAX_STUBS,
) -> int:
    """The estimated size (calibrated) of the smallest context compaction can make of the turn: the system message,
    summary, question, status and tools, and the turn's messages with every tool result but those of the calls
    ``leaving_out`` (left out) replaced by its stub, at most ``max_stubs`` of them kept, with the note of what was
    left out; earlier turns all left out. The rest of the budget is the room tool results can be given."""
    items = [
        item
        for item in _turn(events, first_result, stored or {})
        if not (item.message.role is Role.TOOL and item.message.tool_call_id in leaving_out)
    ]
    stubbed = {i for i, item in enumerate(items) if item.stub is not None}
    current, state = _shape(items, stubbed, _bound(items, stubbed, max_stubs), status)
    notes = _estimate([Message.state(state)]) if state else 0
    return round((_fixed(system, summary, question, tools) + notes + _estimate(current)) * calibration)


def latest_round_start(
    events: Sequence[TurnEvent], first_result: int = 1, stored: Mapping[str, results.StoredResult] | None = None
) -> int:
    """How many of the turn's messages (after its question, as the context shows them) come before its last model
    message: what a curated history replaces, the last model message and its results always shown as they are."""
    items = _turn(events, first_result, stored or {})
    return max((i for i, it in enumerate(items) if it.message.role is Role.ASSISTANT), default=0)


def _curated(items: list["_Item"], curated: CuratedView | None) -> list["_Item"]:
    """``items`` with the first ``curated.covers`` replaced by the curated history (never stubbed), steps renumbered."""
    if curated is None:
        return items
    shift = curated.covers - 1
    rest = [replace(it, round=it.round - shift if it.round >= 0 else -1) for it in items[curated.covers :]]
    return [_Item(Message.user(curated.text)), *rest]


@dataclass(frozen=True, slots=True)
class _Item:
    """A message of the turn, with what compaction needs to know of it."""

    message: Message
    stub: str | None = None
    """For a tool result: what replaces it when it is left out to save context."""
    round: int = -1
    """For a model message and the results of its calls: the model message's index (the step it is part of)."""
    key: str | None = None
    """For a keyed result: its key."""


def _turn(events: Sequence[TurnEvent], first_result: int, stored: Mapping[str, results.StoredResult]) -> list[_Item]:
    """The current turn after its question, as messages: tool results as they are shown (``results``), only the last
    model message keeping its reasoning, and tool calls that were never run (in logs of earlier versions, asked for
    when no tools were offered) left out."""
    answered = {event.call_id for event in events if isinstance(event, ToolFinished)}
    names: dict[str, str] = {}
    items: list[_Item] = []
    number = first_result
    step = -1
    for event in events:
        if isinstance(event, ModelResponded) and event.stop is not StopReason.LENGTH:
            message = event.message
            names.update((c.id, c.name) for c in message.tool_calls)
            if any(call.id not in answered for call in message.tool_calls):
                message = replace(message, tool_calls=tuple(c for c in message.tool_calls if c.id in answered))
            step = len(items)
            items.append(_Item(message, round=step))
        elif isinstance(event, ToolFinished):
            items.append(_result(event, names.get(event.call_id), number, stored, step))
            number += items[-1].key is not None
        elif isinstance(event, FinalRequested | Finalising):
            items.append(_Item(Message.user(event.instruction)))
        elif isinstance(event, Corrected):
            items.append(_Item(Message.user(event.message)))
    last = max((i for i, it in enumerate(items) if it.message.role is Role.ASSISTANT), default=None)
    return [
        replace(it, message=replace(it.message, reasoning=None))
        if it.message.role is Role.ASSISTANT and i != last and it.message.reasoning is not None
        else it
        for i, it in enumerate(items)
    ]


def _result(
    event: ToolFinished, name: str | None, number: int, stored: Mapping[str, results.StoredResult], step: int
) -> _Item:
    if event.read is not None:
        found = stored.get(event.read.result)
        text = results.part(found, event.read) if found else f"{results.READ_RESULT} [{event.read.result}]"
        return _Item(Message(Role.TOOL, text, tool_call_id=event.call_id), results.read_stub(event.read), step)
    if name == results.READ_RESULT:  # a read_result call refused: it read nothing
        stub = f"[{results.READ_RESULT} refused, left out]"
        return _Item(Message(Role.TOOL, event.content, tool_call_id=event.call_id), stub, step)
    text = results.view(number, event.content, event.shown)
    stub = results.stub(number, event.content)
    return _Item(Message(Role.TOOL, text, tool_call_id=event.call_id), stub, step, results.key(number))


def _shape(items: Sequence[_Item], stubbed: set[int], dropped: set[int], status: str) -> tuple[list[Message], str]:
    """The turn's messages with ``stubbed`` results as stubs and ``dropped`` messages left out, and the investigation
    state: ``status``, then (when anything was left out) the note of how to find it."""
    messages = [
        replace(it.message, content=it.stub) if i in stubbed and it.stub is not None else it.message
        for i, it in enumerate(items)
        if i not in dropped
    ]
    if not stubbed:
        return messages, status
    note = results.left_out([k for i in sorted(dropped) if (k := items[i].key) is not None])
    return messages, f"{status}\n\n{note}" if status else note


def _bound(items: Sequence[_Item], stubbed: set[int], max_stubs: int) -> set[int]:
    """The messages to leave out so that at most ``max_stubs`` stubs are kept: the earliest steps (a model message and
    its results) whose results are all stubs, oldest first."""
    dropped: set[int] = set()
    steps = sorted({items[i].round for i in stubbed if items[i].round >= 0})
    for step in steps:
        if len(stubbed - dropped) <= max_stubs:
            break
        members = [i for i, it in enumerate(items) if it.round == step and it.message.role is Role.TOOL]
        if not all(i in stubbed for i in members):
            break
        dropped |= {step, *members}
    return dropped


def _fixed(system: str, summary: str, question: str, tools: Sequence[ToolSpec]) -> int:
    summarised = [Message.system(summary)] if summary else []
    return _estimate([Message.system(system), *summarised, Message.user(question)]) + _tools_estimate(tools)


def _latest_round(items: Sequence[_Item]) -> set[int]:
    """The indexes of the tool results that answer the last model message: the model responds to them next."""
    last = max((i for i, it in enumerate(items) if it.message.role is Role.ASSISTANT), default=-1)
    return {i for i in range(last + 1, len(items)) if items[i].message.role is Role.TOOL}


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
