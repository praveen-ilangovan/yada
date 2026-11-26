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

When it does not fit the budget, it is compacted deterministically: first the results of earlier tool
rounds are replaced, oldest first, by a one-line stub naming the keys they showed (the model can call
the tool again for them); then earlier turns are left out, oldest first. The results the model is about
to respond to are never compacted. Only the last of the model's messages keeps its reasoning (as
gpt-oss needs while calling tools); a response cut off at the output limit is left out. If even that
does not fit, ``ContextFullError``.

Sizes are estimated (``approximate_tokens``, one per four characters), times a calibration factor the
caller derives from the tokens the provider reported for an earlier context.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace

from yada.agent.events import Corrected, Finalising, FinalRequested, ModelResponded, ToolFinished, TurnEvent
from yada.agent.refs import KEY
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
    """How many tool results were replaced by stubs."""
    left_out: int
    """How many earlier turns were left out."""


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
) -> Context:
    """The messages for the model's next call, within ``budget`` tokens: the system message, the ``summary`` of
    earlier turns (if any) as a system message of its own, the earlier turns, the question and this turn's
    messages, then ``status`` (if any) as an investigation-state message (``Role.STATE``). Raises
    ``ContextFullError``."""
    turn = _turn_messages(events)
    protected = _latest_round(turn)
    summarised = [Message.system(summary)] if summary else []
    fixed = _estimate([Message.system(system), *summarised, Message.user(question)]) + _tools_estimate(tools)
    fixed += _estimate([Message.state(status)]) if status else 0

    def size(earlier: Sequence[PriorTurn], current: Sequence[Message]) -> int:
        history = [m for t in earlier for m in (Message.user(t.question), Message(Role.ASSISTANT, t.answer))]
        return round((fixed + _estimate(history) + _estimate(current)) * calibration)

    current = list(turn)
    earlier = list(prior)
    elided = 0
    candidates = [i for i, m in enumerate(current) if m.role is Role.TOOL and i not in protected]
    for index in candidates:
        if size(earlier, current) <= budget:
            break
        current[index] = replace(current[index], content=_stub(current[index].content))
        elided += 1
    left_out = 0
    while earlier and size(earlier, current) > budget:
        earlier.pop(0)
        left_out += 1
    tokens = size(earlier, current)
    if tokens > budget:
        raise ContextFullError(f"the investigation needs about {tokens} tokens of context; {budget} are available")
    history = [m for t in earlier for m in (Message.user(t.question), Message(Role.ASSISTANT, t.answer))]
    messages = [Message.system(system), *summarised, *history, Message.user(question), *current]
    if status:
        messages.append(Message.state(status))
    return Context(tuple(messages), tokens, elided, left_out)


def _turn_messages(events: Sequence[TurnEvent]) -> list[Message]:
    """The current turn after its question, as messages: only the last model message keeps its reasoning, and
    tool calls that were never run (in logs of earlier versions, asked for when no tools were offered) are left
    out."""
    answered = {event.call_id for event in events if isinstance(event, ToolFinished)}
    messages: list[Message] = []
    for event in events:
        if isinstance(event, ModelResponded) and event.stop is not StopReason.LENGTH:
            message = event.message
            if any(call.id not in answered for call in message.tool_calls):
                message = replace(message, tool_calls=tuple(c for c in message.tool_calls if c.id in answered))
            messages.append(message)
        elif isinstance(event, ToolFinished):
            messages.append(Message(Role.TOOL, event.content, tool_call_id=event.call_id))
        elif isinstance(event, FinalRequested):
            messages.append(Message.user(event.instruction))
        elif isinstance(event, Corrected):
            messages.append(Message.user(event.message))
        elif isinstance(event, Finalising):
            messages.append(Message.user(event.instruction))
    last = max((i for i, m in enumerate(messages) if m.role is Role.ASSISTANT), default=None)
    return [
        replace(m, reasoning=None) if m.role is Role.ASSISTANT and i != last and m.reasoning is not None else m
        for i, m in enumerate(messages)
    ]


def _latest_round(messages: Sequence[Message]) -> set[int]:
    """The indexes of the tool results that answer the last model message: the model responds to them next."""
    last = max((i for i, m in enumerate(messages) if m.role is Role.ASSISTANT), default=-1)
    return {i for i in range(last + 1, len(messages)) if messages[i].role is Role.TOOL}


def _stub(content: str) -> str:
    first = content.split("\n", 1)[0][:200]
    keys = list(dict.fromkeys(KEY.findall(content)))
    shown = f"; keys shown: {', '.join(keys[:40])}{' …' if len(keys) > 40 else ''}" if keys else ""
    return f"[result left out to save context: {first}{shown}. Call the tool again to see it.]"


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
