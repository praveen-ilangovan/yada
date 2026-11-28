"""The investigation log: everything a turn does, recorded as it happens, so it can resume where it stopped.

A turn is a sequence of events. Each is recorded (``TurnLog.append``) before the harness goes on:

- ``TurnStarted``: the question, and the context it is asked in (the collection, as described to the model:
  older logs list its documents, with the keys that listing assigned);
- ``ModelResponded``: the model's message (text, tool calls, reasoning), why it stopped, its usage and
  the exact model; ``ModelFailed``: a model call whose response could not be used (``LlmGenerationError``), asked once
  more;
- ``CallBudgeted``: the budget of the turn's next model call (its prompt budget and output limit), decided once,
  before that call's context is built or a round of results is given room in it, and kept for it across resumes;
- ``ToolStarted``: a tool call, recorded **before** it is executed;
- ``ToolFinished``: its result, recorded as soon as it completes, with the keys and reading cursors it
  added, the changes it made to the investigation memory (notes, content shown) and the units it
  returned for the first time this turn;
- ``Corrected``: what the harness told the model when it replied without calling a tool (it must submit
  its answer with ``submit_answer``, or go on investigating);
- ``Retrying``: a response was cut off at the output limit (it is recorded, its tool calls never run): what the
  harness told the model before asking it once more;
- ``FinalRequested``: recorded only by earlier versions, which asked for the final answer in a separate
  phase without tools; kept so their logs still read back and resume;
- ``Curated``: the curated history that replaces the turn's earlier messages in the model's context from then on
  (``curation``): what it says, the log entries it was drawn from, and what curating it took; ``CurationFailed``: a
  curation that failed, the call compacted instead. The log itself is never changed: curation changes what the model
  sees, not what is kept;
- ``TurnPaused``: a run stopped at a limit (steps, context, output), the turn left to resume;
- ``TurnFinished``: the final answer as validated: its answer, findings and citations, and any problems.

A turn with neither a final ``TurnFinished`` nor a ``TurnPaused`` after its last work was interrupted
(the process stopped, or an error was raised); it resumes the same way.

Replaying a turn's events rebuilds everything: the conversation the model was in, the reference keys
and cursors (``References``), the investigation memory (``InvestigationMemory``), and the model calls
made so far. So a resumed turn reuses every recorded
result and repeats only unfinished work: a tool call started but not finished, or the model call that
was in progress. Events are plain data with a JSON form (``to_json``/``from_json``) for storage.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from yada.agent.refs import Cursor, Entity, Ref, RefChanges, RefKind
from yada.agent.retrieved import Retrieved
from yada.ids import DocumentId, UnitId
from yada.investigation import MemoryEntry, entry_from_json, entry_to_json
from yada.llm import NO_USAGE, LlmModel, Message, Role, StopReason, ToolCall, Usage


class Outcome(StrEnum):
    """How a turn's run ended. ``ANSWERED`` and ``NOT_FOUND`` finish the turn; the others pause it,
    resumable from where it stopped."""

    ANSWERED = "answered"
    NOT_FOUND = "not_found"
    """The model found that the collection does not answer the question."""
    STEP_LIMIT = "step_limit"
    """The run made as many model calls as it may."""
    CONTEXT_LIMIT = "context_limit"
    """What the model must see no longer fits its context, even compacted."""
    TRUNCATED = "truncated"
    """The model's response reached the output limit before it was complete."""
    UNSUBMITTED = "unsubmitted"
    """Asked to submit its answer (finalising), the model did not, as often as it may."""
    MODEL_FAILED = "model_failed"
    """The model's response could not be used (``ModelFailed``), and asking once more did not help."""

    @property
    def finished(self) -> bool:
        return self in (Outcome.ANSWERED, Outcome.NOT_FOUND)


@dataclass(frozen=True, slots=True)
class TurnStarted:
    question: str
    documents: str
    """The collection as described to the model: its name and how many documents it holds (in older logs, its
    documents, each with its key). Named ``documents`` as logs record it."""
    changes: RefChanges


@dataclass(frozen=True, slots=True)
class ModelResponded:
    message: Message
    stop: StopReason
    usage: Usage
    model: LlmModel


@dataclass(frozen=True, slots=True)
class CallBudgeted:
    """The budget of the turn's model call number ``step`` (counted across the turn's runs, from 1)."""

    step: int
    prompt_tokens: int
    output_tokens: int


@dataclass(frozen=True, slots=True)
class EventRead:
    """What a ``read_event`` call showed: characters ``start`` to ``end`` of event ``event`` (its key), in ``mode``
    (``text`` or ``source``). Logs before ``read_event`` recorded ``read_result``'s reads, of a result's text."""

    event: str
    start: int
    end: int
    mode: str = "text"


@dataclass(frozen=True, slots=True)
class ToolStarted:
    call: ToolCall


@dataclass(frozen=True, slots=True)
class ToolFinished:
    call_id: str
    content: str
    """The whole result, however much of it the model was shown (``shown``); empty for a part of an event read with
    ``read_event`` (``read``), which is not repeated."""
    failed: bool
    """Whether it is an error the model was told about (a bad argument, an unknown key...)."""
    changes: RefChanges
    notes: tuple[MemoryEntry, ...] = ()
    """The changes it made to the investigation memory, in order."""
    retrieved: tuple[Retrieved, ...] = ()
    """The units (FEUs) it returned for the first time this turn."""
    shown: int | None = None
    """How much of ``content`` the model was shown: its first ``shown`` characters, then where it continues
    (``results.view``); ``None``: all of it (always, in logs before results were shown in part)."""
    share: int | None = None
    """The tokens of context the call was given for its result (``None`` in logs before shares)."""
    read: EventRead | None = None
    """For ``read_event``: the event, form and characters of it the model was shown."""


@dataclass(frozen=True, slots=True)
class FinalRequested:
    instruction: str
    """What the model was asked, as it was sent."""


@dataclass(frozen=True, slots=True)
class Corrected:
    """What the harness told the model when it replied without a tool (in logs before ``Finalising``)."""

    message: str


@dataclass(frozen=True, slots=True)
class ModelFailed:
    """The model call's response could not be used (``LlmGenerationError``, e.g. a tool call its provider could not
    parse): nothing of it is kept but ``error``. The model is asked once more."""

    error: str


@dataclass(frozen=True, slots=True)
class Retrying:
    """The model's last response was cut off at the output limit: it is recorded but never shown again and its tool
    calls are never run. The model is told ``instruction`` and asked once more."""

    instruction: str


@dataclass(frozen=True, slots=True)
class Finalising:
    """The model replied without a tool call: the turn finalises. The model is told ``instruction`` and offered
    only ``submit_answer`` until it submits (a refused submission returns it to investigating)."""

    instruction: str


@dataclass(frozen=True, slots=True)
class Curated:
    """From now on the turn's first ``covers`` messages (after its question, as the context shows them) are shown as
    ``history``, curated by the context curator (``curation``) from the session's original event log. ``references``
    are the log entries it was drawn from (``E<n>``: the log's ``n``-th event)."""

    covers: int
    history: str
    references: tuple[str, ...]
    budget: int
    """The tokens the curated history could take (the call's room for it, as estimated)."""
    condensed: int
    """How many times the selected entries were condensed to fit (0: they fitted and ``history`` is them, unchanged)."""
    selected_tokens: int
    """The selected entries' estimated size, before any condensation."""
    history_tokens: int
    """``history``'s estimated size."""
    context_tokens: int
    """The context the call needed before curating (estimated, calibrated, nothing compacted)."""
    entries: int
    """How many log entries the curator had access to."""
    unknown: tuple[str, ...]
    """References the curator submitted that are not entries (ignored)."""
    model: str
    selection_steps: int
    select_seconds: float
    condense_seconds: float
    usage: Usage = NO_USAGE
    """The tokens the curator's model calls used, selecting and condensing, as reported."""


@dataclass(frozen=True, slots=True)
class CurationFailed:
    """Curating failed (``reason``) within the execution limits; the call's context was compacted instead."""

    reason: str
    context_tokens: int
    entries: int
    model: str
    selection_steps: int
    select_seconds: float
    condense_seconds: float
    usage: Usage = NO_USAGE
    """The tokens the curator's model calls used before it failed, as reported (unknown when it raised an error)."""


@dataclass(frozen=True, slots=True)
class TurnPaused:
    outcome: Outcome
    """Why: any ``Outcome`` that does not finish the turn."""


@dataclass(frozen=True, slots=True)
class Finding:
    """Something the turn established, as the model stated it, with the passages it says support it (if any)."""

    text: str
    citations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TurnFinished:
    """The turn's final answer, as the model submitted it (``submit_answer``) and it was accepted."""

    outcome: Outcome
    answer: str
    findings: tuple[Finding, ...]
    """What the turn established, each with its evidence: the answer's citations are its findings'."""
    problems: tuple[str, ...] = ()
    """What did not validate (e.g. a key never shown); none when the citations check out."""


TurnEvent = (
    TurnStarted
    | ModelResponded
    | CallBudgeted
    | ToolStarted
    | ToolFinished
    | FinalRequested
    | Corrected
    | Finalising
    | Retrying
    | ModelFailed
    | Curated
    | CurationFailed
    | TurnPaused
    | TurnFinished
)


class TurnLog(Protocol):
    """Where a turn's events are kept. ``append`` returns once the event is durable."""

    def events(self) -> Sequence[TurnEvent]: ...

    def append(self, event: TurnEvent) -> None: ...


class MemoryTurnLog:
    """A ``TurnLog`` in memory (for tests, and runs that need not survive the process)."""

    def __init__(self, events: Sequence[TurnEvent] = ()) -> None:
        self._events = list(events)

    def events(self) -> Sequence[TurnEvent]:
        return tuple(self._events)

    def append(self, event: TurnEvent) -> None:
        self._events.append(event)


# --- JSON ---------------------------------------------------------------------------------


def to_json(event: TurnEvent) -> dict[str, Any]:
    """``event`` as JSON-ready data (``from_json`` reads it back)."""
    match event:
        case TurnStarted(question, documents, changes):
            return {"type": "turn_started", "question": question, "documents": documents, "changes": _changes(changes)}
        case ModelResponded(message, stop, usage, model):
            return {
                "type": "model_responded",
                "message": _message(message),
                "stop": stop.value,
                "usage": _usage(usage),
                "model": {
                    "provider": model.provider,
                    "name": model.name,
                    "revision": model.revision,
                    "context_tokens": model.context_tokens,
                    "capabilities": sorted(model.capabilities),
                    "properties": model.properties,
                    "max_output_tokens": model.max_output_tokens,
                },
            }
        case CallBudgeted(step, prompt_tokens, output_tokens):
            return {
                "type": "call_budgeted",
                "step": step,
                "prompt_tokens": prompt_tokens,
                "output_tokens": output_tokens,
            }
        case ToolStarted(call):
            return {"type": "tool_started", "call": _call(call)}
        case ToolFinished(call_id, content, failed, changes, notes, retrieved, shown, share, read):
            return {
                "type": "tool_finished",
                "call_id": call_id,
                "content": content,
                "failed": failed,
                "changes": _changes(changes),
                "notes": [entry_to_json(entry) for entry in notes],
                "retrieved": [{"document_id": r.document_id, "unit_ids": list(r.unit_ids)} for r in retrieved],
                "shown": shown,
                "share": share,
                "read": {"event": read.event, "start": read.start, "end": read.end, "mode": read.mode}
                if read is not None
                else None,
            }
        case FinalRequested(instruction):
            return {"type": "final_requested", "instruction": instruction}
        case Corrected(message):
            return {"type": "corrected", "message": message}
        case Finalising(instruction):
            return {"type": "finalising", "instruction": instruction}
        case Retrying(instruction):
            return {"type": "retrying", "instruction": instruction}
        case ModelFailed(error):
            return {"type": "model_failed", "error": error}
        case Curated():
            return {
                "type": "curated",
                "covers": event.covers,
                "history": event.history,
                "references": list(event.references),
                "budget": event.budget,
                "condensed": event.condensed,
                "selected_tokens": event.selected_tokens,
                "history_tokens": event.history_tokens,
                "context_tokens": event.context_tokens,
                "entries": event.entries,
                "unknown": list(event.unknown),
                "model": event.model,
                "selection_steps": event.selection_steps,
                "select_seconds": event.select_seconds,
                "condense_seconds": event.condense_seconds,
                "usage": _usage(event.usage),
            }
        case CurationFailed():
            return {
                "type": "curation_failed",
                "reason": event.reason,
                "context_tokens": event.context_tokens,
                "entries": event.entries,
                "model": event.model,
                "selection_steps": event.selection_steps,
                "select_seconds": event.select_seconds,
                "condense_seconds": event.condense_seconds,
                "usage": _usage(event.usage),
            }
        case TurnPaused(outcome):
            return {"type": "turn_paused", "outcome": outcome.value}
        case TurnFinished(outcome, answer, findings, problems):
            return {
                "type": "turn_finished",
                "outcome": outcome.value,
                "answer": answer,
                "findings": [{"text": f.text, "citations": list(f.citations)} for f in findings],
                "problems": list(problems),
            }


def from_json(data: dict[str, Any]) -> TurnEvent:
    """The event ``to_json`` gave ``data`` for. Raises ``ValueError`` if it is not one."""
    try:
        kind = data["type"]
        if kind == "turn_started":
            return TurnStarted(data["question"], data["documents"], _read_changes(data["changes"]))
        if kind == "model_responded":
            usage, model = data["usage"], data["model"]
            return ModelResponded(
                _read_message(data["message"]),
                StopReason(data["stop"]),
                _read_usage(usage),
                LlmModel(
                    model["provider"],
                    model["name"],
                    model["revision"],
                    model["context_tokens"],
                    frozenset(model["capabilities"]),
                    dict(model["properties"]),
                    model.get("max_output_tokens"),  # absent from logs recorded before it was kept
                ),
            )
        if kind == "tool_started":
            return ToolStarted(_read_call(data["call"]))
        if kind == "tool_finished":
            return ToolFinished(
                data["call_id"],
                data["content"],
                data["failed"],
                _read_changes(data["changes"]),
                tuple(entry_from_json(entry) for entry in data.get("notes", [])),  # absent in logs before notes
                tuple(  # absent in logs before FEUs returned were recorded
                    Retrieved(DocumentId(r["document_id"]), tuple(UnitId(u) for u in r["unit_ids"]))
                    for r in data.get("retrieved", [])
                ),
                data.get("shown"),  # absent in logs before results were shown in part
                data.get("share"),
                _read_event(r) if (r := data.get("read")) is not None else None,
            )
        if kind == "call_budgeted":
            return CallBudgeted(data["step"], data["prompt_tokens"], data["output_tokens"])
        if kind == "final_requested":
            return FinalRequested(data["instruction"])
        if kind == "corrected":
            return Corrected(data["message"])
        if kind == "finalising":
            return Finalising(data["instruction"])
        if kind == "retrying":
            return Retrying(data["instruction"])
        if kind == "model_failed":
            return ModelFailed(data["error"])
        if kind == "curated":
            return Curated(
                data["covers"],
                data["history"],
                tuple(data["references"]),
                data["budget"],
                data["condensed"],
                data["selected_tokens"],
                data["history_tokens"],
                data["context_tokens"],
                data["entries"],
                tuple(data["unknown"]),
                data["model"],
                data["selection_steps"],
                data["select_seconds"],
                data["condense_seconds"],
                _read_usage(data.get("usage")),  # not recorded before 2026-11-28
            )
        if kind == "curation_failed":
            return CurationFailed(
                data["reason"],
                data["context_tokens"],
                data["entries"],
                data["model"],
                data["selection_steps"],
                data["select_seconds"],
                data["condense_seconds"],
                _read_usage(data.get("usage")),  # not recorded before 2026-11-28
            )
        if kind == "turn_paused":
            return TurnPaused(Outcome(data["outcome"]))
        if kind == "turn_finished":
            return TurnFinished(
                Outcome(data["outcome"]),
                data["answer"],
                tuple(Finding(f["text"], tuple(f["citations"])) for f in data["findings"]),
                tuple(data["problems"]),
            )
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"not a turn event: {error!r}") from error
    raise ValueError(f"not a turn event: unknown type {data.get('type')!r}")


def _call(call: ToolCall) -> dict[str, Any]:
    return {"id": call.id, "name": call.name, "arguments": call.arguments}


def _read_call(data: dict[str, Any]) -> ToolCall:
    return ToolCall(data["id"], data["name"], dict(data["arguments"]))


def _message(message: Message) -> dict[str, Any]:
    return {
        "role": message.role.value,
        "content": message.content,
        "tool_calls": [_call(call) for call in message.tool_calls],
        "tool_call_id": message.tool_call_id,
        "reasoning": message.reasoning,
    }


def _read_message(data: dict[str, Any]) -> Message:
    return Message(
        Role(data["role"]),
        data["content"],
        tuple(_read_call(call) for call in data["tool_calls"]),
        data["tool_call_id"],
        data["reasoning"],
    )


def _usage(usage: Usage) -> dict[str, Any]:
    return {"input": usage.input_tokens, "output": usage.output_tokens, "cached": usage.cached_input_tokens}


def _read_usage(data: dict[str, Any] | None) -> Usage:
    return NO_USAGE if data is None else Usage(data["input"], data["output"], data["cached"])


def _changes(changes: RefChanges) -> dict[str, Any]:
    return {
        "refs": [
            {
                "key": ref.key,
                "kind": ref.kind.value,
                "entity": ref.entity.value,
                "id": ref.id,
            }
            for ref in changes.refs
        ],
        "cursors": [{"key": c.key, "page": c.page, "cursor": c.cursor} for c in changes.cursors],
    }


def _read_changes(data: dict[str, Any]) -> RefChanges:
    refs = tuple(Ref(r["key"], RefKind(r["kind"]), Entity(r["entity"]), r["id"]) for r in data["refs"])
    cursors = tuple(Cursor(c["key"], c["page"], c["cursor"]) for c in data["cursors"])
    return RefChanges(refs, cursors)


def _read_event(data: dict[str, Any]) -> EventRead:
    """A recorded read; ``read_result``'s (before ``read_event``) read a result's text, keyed ``result``."""
    event = data["event"] if "event" in data else data["result"]
    return EventRead(event, data["start"], data["end"], data.get("mode", "text"))
