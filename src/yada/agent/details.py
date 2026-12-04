"""One turn's analysis in detail, derived from the session's event log and the evidence it names (nothing stored).

It holds what the log substantiates, and nothing it does not (ADR 0013, "Analysis details"). Each part says what it
measures; none of it measures how good the answer is.

- **timing**: when the turn's first and last events were recorded, and the time between them (``elapsed``):
  wall-clock time, including any time the turn waited between runs. A resumed run records nothing when it begins, and
  an interrupted one nothing when it stops, so working time is not derived;
- **pauses**: each time a run of the turn paused, and why. An interruption that was resumed since is not recorded:
  only a turn interrupted now says so (its state);
- **models**: each model that served the turn, by identity and role, as recorded: ``analysing`` (its responses, by
  provider, name and revision) and ``curating`` (the context curator, by name; its curations), with the tokens its
  provider reported. A response that could not be used records neither its model nor its tokens: it is counted
  apart (``unusable_responses``);
- **activity**: what the conversation tells, each step with when it was recorded and what can be counted of it (the
  passages a search or listing returned for the first time in the turn; a curation's sizes), and the pauses, the
  curations that failed, and each change of the analysing model;
- **presented**: each document whose content was presented to the model during the turn (all its runs), and how
  much of it, in content blocks (``CoverageService``): presented in full, in part, not presented, and unavailable
  (content YADA cannot retrieve from the format: never presented, and no part of what could be). Blocks are counted,
  not words: a caption weighs as much as a long paragraph. Presented is all that is known: not whether the content
  was read closely, understood or used. Content earlier turns carried into this turn's history whole is not counted
  (what each call's context held is not recorded); content shown again by the event tools, or by a curated history,
  is. A document deleted since, or processed again (its blocks are not those recorded), is listed unmeasured;
- **sources**: the conversation's, each with an excerpt of the text it cites and whether any of that text was
  presented during the turn (an answer can cite a passage presented in an earlier turn). An excerpt is ``None`` when
  the passage has no text, or its content cannot be read now (``content_available``).

Content that cannot be read now (its document deleted, or its stored source missing) is marked so where it is used
(a source unavailable, a document unmeasured, a name or heading unknown); the rest of the details are kept.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from yada.agent.conversation import (
    PAUSED,
    Activity,
    Source,
    conversation_turn,
    document_name,
)
from yada.agent.events import (
    Curated,
    CurationFailed,
    ModelFailed,
    ModelResponded,
    Outcome,
    ToolFinished,
    TurnEvent,
    TurnPaused,
)
from yada.agent.final import Validation
from yada.agent.history import Turn, TurnState, curated_shown, replay_notes
from yada.agent.refs import Entity, Ref, References, RefKind
from yada.agent.toolbox import Described, ToolError
from yada.content import ContentUnavailableError
from yada.ids import BlockId, DocumentId
from yada.investigation import Extent, InvestigationMemory, MemoryEntry, Shown
from yada.llm import NO_USAGE, Usage
from yada.services.coverage_service import Coverage, Tally
from yada.storage import StorageError

ANALYSING = "analysing"
CURATING = "curating"

EXCERPT_CHARS = 300
"""The most characters an excerpt holds, its ellipsis included."""


class Evidence(Protocol):
    """The content a session's log names, read as it is stored now."""

    def describe(self, ref: Ref) -> Described:
        """What ``ref`` names. Raises ``ToolError`` if it is no longer stored."""
        ...

    def text(self, ref: Ref) -> str | None:
        """The whole text of the passage ``ref`` names (an FEU's, or a block's own); ``None`` when it has none (an
        image, say). Raises ``ToolError`` when its content cannot be read (no longer stored, or its source missing)."""
        ...

    def presented(self, document_id: DocumentId, shown: Mapping[BlockId, Extent]) -> Coverage:
        """How much of document ``document_id`` the blocks ``shown`` cover. Raises ``ToolError`` when the document is
        no longer stored, or the blocks are not its blocks now (it was processed again)."""
        ...


@dataclass(frozen=True, slots=True)
class ModelUse:
    """One model that served the turn, in one role: ``analysing`` (``count``: the responses it gave) or ``curating``
    (``count``: the curations it made, each of which may take several model calls, not counted). The curator is
    recorded by name alone (``provider`` and ``revision`` ``None``)."""

    role: str
    provider: str | None
    name: str
    revision: str | None
    count: int
    usage: Usage
    """The tokens its provider reported, summed over the calls that reported them (``None`` when none did)."""


@dataclass(frozen=True, slots=True)
class Pause:
    position: int
    at: datetime
    outcome: Outcome
    reason: str


@dataclass(frozen=True, slots=True)
class Returned:
    """The FEUs a search or listing returned for the first time in the turn, and how many documents they are of."""

    passages: int
    documents: int


@dataclass(frozen=True, slots=True)
class Curation:
    """The sizes of a curated history (estimated tokens, as recorded)."""

    drawn_from: int
    """The log entries it was drawn from."""
    available: int
    """The log entries the curator could draw from."""
    condensed: int
    """How many times the selection was condensed to fit (0: it was kept as it was)."""
    history_tokens: int
    """The curated history's size."""
    context_tokens: int
    """The context the call needed before curating."""
    budget_tokens: int
    """The room the call had for the history."""
    seconds: float
    """How long selecting and condensing took."""


@dataclass(frozen=True, slots=True)
class Step:
    """One step of the turn, at ``position`` in the session's log, recorded ``at``: ``tool``, ``condensed``,
    ``retried`` (as the conversation tells them), ``condensing_failed`` (curating failed: the context was shortened
    instead), ``paused``, or ``model`` (the analysing model changed: ``model`` names the new one)."""

    position: int
    at: datetime
    kind: str
    text: str
    failed: bool = False
    returned: Returned | None = None
    curation: Curation | None = None
    model: str | None = None


@dataclass(frozen=True, slots=True)
class SectionPresented:
    """A top-level section of a document presented during the turn: its heading (``None`` when it cannot be told)
    and pages (the first and last, from 1, where the format has pages), and its content blocks by how much of them
    was presented."""

    heading: str | None
    pages: tuple[int, int] | None
    tally: Tally


@dataclass(frozen=True, slots=True)
class DocumentPresented:
    """A document whose content was presented during the turn: its content blocks by how much of them was presented,
    and its top-level sections'. ``tally`` is ``None`` (and ``sections`` empty) when it cannot be measured now (the
    document was deleted, or processed again since)."""

    document_id: DocumentId
    name: str | None
    tally: Tally | None
    sections: tuple[SectionPresented, ...]


@dataclass(frozen=True, slots=True)
class SourceDetail:
    source: Source
    excerpt: str | None
    """Its text, flattened, cut at a word to ``EXCERPT_CHARS`` at most; ``None`` when it has none or cannot be read."""
    content_available: bool
    """Whether its content can be read now."""
    presented_in_turn: bool | None
    """Whether any of its blocks was presented during this turn (if not, in an earlier one); ``None`` when the source
    is no longer stored."""


@dataclass(frozen=True, slots=True)
class TurnDetails:
    number: int
    question: str
    state: TurnState
    outcome: Outcome | None
    reason: str | None
    started_at: datetime
    last_activity_at: datetime
    elapsed: timedelta
    pauses: tuple[Pause, ...]
    models: tuple[ModelUse, ...]
    unusable_responses: int
    """Model responses that could not be used (their model and tokens are not recorded)."""
    tool_calls: int
    failed_tool_calls: int
    activity: tuple[Step, ...]
    presented: tuple[DocumentPresented, ...]
    sources: tuple[SourceDetail, ...]
    validation: Validation | None
    warnings: tuple[str, ...]


def details(
    turns: Sequence[Turn],
    index: int,
    times: Sequence[datetime],
    refs: References,
    memory: InvestigationMemory,
    evidence: Evidence,
) -> TurnDetails:
    """Turn ``turns[index]`` in detail. ``turns`` are the session's, in order; ``times``, when each of that turn's
    events was recorded; ``refs``, the session's keys; ``memory``, a new investigation memory, into which the turns up
    to this one are replayed."""
    turn = turns[index]
    if len(times) != len(turn.events):
        raise ValueError(f"{len(times)} times for {len(turn.events)} events")
    first = sum(len(earlier.events) for earlier in turns[:index])
    evidence = _Guarded(evidence)
    read = conversation_turn(turn, first, refs, evidence.describe)
    shown = _shown(turns, index, memory)
    return TurnDetails(
        turn.number,
        turn.question,
        read.state,
        read.outcome,
        read.reason,
        times[0],
        times[-1],
        times[-1] - times[0],
        tuple(
            Pause(first + i, times[i], event.outcome, PAUSED.get(event.outcome, event.outcome.value))
            for i, event in enumerate(turn.events)
            if isinstance(event, TurnPaused)
        ),
        _models(turn.events),
        sum(isinstance(event, ModelFailed) for event in turn.events),
        sum(isinstance(event, ToolFinished) for event in turn.events),
        sum(isinstance(event, ToolFinished) and event.failed for event in turn.events),
        _steps(turn.events, first, times, read.activity),
        tuple(_presented(document_id, blocks, evidence) for document_id, blocks in shown.items()),
        tuple(_source(source, refs, evidence, shown) for source in read.sources),
        read.validation,
        read.warnings,
    )


class _Guarded:
    """``evidence``, with content whose stored source cannot be read (``StorageError``, ``ContentUnavailableError``)
    told as unavailable (``ToolError``), as deleted content is: the rest of the details are kept."""

    def __init__(self, evidence: Evidence) -> None:
        self._evidence = evidence

    def describe(self, ref: Ref) -> Described:
        return _guarded(lambda: self._evidence.describe(ref))

    def text(self, ref: Ref) -> str | None:
        return _guarded(lambda: self._evidence.text(ref))

    def presented(self, document_id: DocumentId, shown: Mapping[BlockId, Extent]) -> Coverage:
        return _guarded(lambda: self._evidence.presented(document_id, shown))


def _guarded[T](read: Callable[[], T]) -> T:
    try:
        return read()
    except (StorageError, ContentUnavailableError) as error:
        raise ToolError(f"content cannot be read: {error}") from error


def excerpt(text: str, size: int = EXCERPT_CHARS) -> str | None:
    """``text`` with its spacing flattened, cut at the last word boundary that leaves room for an ellipsis when it is
    longer than ``size`` (mid-word only when no boundary does); ``None`` when it has no text."""
    flat = " ".join(text.split())
    if not flat:
        return None
    if len(flat) <= size:
        return flat
    cut = flat.rfind(" ", 0, size)
    return flat[: cut if cut > 0 else size - 1].rstrip() + "…"


def _shown(
    turns: Sequence[Turn], index: int, memory: InvestigationMemory
) -> dict[DocumentId, Mapping[BlockId, Extent]]:
    """What turn ``turns[index]`` presented of each document, in the order first presented, replayed as its runs
    recorded it (the turns before it replayed first, as a run of it replays them)."""
    replay_notes(turns[:index], memory)
    memory.begin_turn()
    numbered: dict[str, TurnEvent] = {}  # the log's entries by key (``E<n>``), as a curated history names them
    for earlier in turns[:index]:
        for event in earlier.events:
            numbered[f"E{len(numbered) + 1}"] = event
    documents: dict[DocumentId, None] = {}
    for event in turns[index].events:
        numbered[f"E{len(numbered) + 1}"] = event
        entries: Sequence[MemoryEntry] = ()
        if isinstance(event, ToolFinished):
            entries = event.notes
        elif isinstance(event, Curated):
            entries = curated_shown(event, numbered)
        memory.apply(entries)
        documents.update((entry.document_id, None) for entry in entries if isinstance(entry, Shown))
    return {document_id: memory.shown(document_id, turn=True) for document_id in documents}


def _models(events: Sequence[TurnEvent]) -> tuple[ModelUse, ...]:
    used: dict[tuple[str, str | None, str, str | None], tuple[int, Usage]] = {}
    for event in events:
        key: tuple[str, str | None, str, str | None]
        if isinstance(event, ModelResponded):
            key = (ANALYSING, event.model.provider, event.model.name, event.model.revision)
        elif isinstance(event, Curated | CurationFailed):
            key = (CURATING, None, event.model, None)
        else:
            continue
        count, usage = used.get(key, (0, NO_USAGE))
        used[key] = (count + 1, usage + event.usage)
    return tuple(ModelUse(*key, count, usage) for key, (count, usage) in used.items())


def _steps(
    events: Sequence[TurnEvent], first: int, times: Sequence[datetime], told: Sequence[Activity]
) -> tuple[Step, ...]:
    steps = []
    for activity in told:
        event, at = events[activity.position - first], times[activity.position - first]
        returned = curation = None
        if isinstance(event, ToolFinished) and event.retrieved:
            returned = Returned(
                sum(len(r.unit_ids) for r in event.retrieved), len({r.document_id for r in event.retrieved})
            )
        elif isinstance(event, Curated):
            curation = Curation(
                len(event.references),
                event.entries,
                event.condensed,
                event.history_tokens,
                event.context_tokens,
                event.budget,
                event.select_seconds + event.condense_seconds,
            )
        steps.append(Step(activity.position, at, activity.kind, activity.text, activity.failed, returned, curation))
    model: tuple[str, str, str] | None = None
    for offset, event in enumerate(events):
        position, at = first + offset, times[offset]
        if isinstance(event, ModelResponded):
            now = (event.model.provider, event.model.name, event.model.revision)
            if model is not None and now != model:
                name = event.model.name
                text = f"Continued with another revision of {name}." if name == model[1] else f"Continued with {name}."
                steps.append(Step(position, at, "model", text, model=name))
            model = now
        elif isinstance(event, CurationFailed):
            text = "Its earlier analysis could not be condensed: it was shortened to fit the context instead."
            steps.append(Step(position, at, "condensing_failed", text))
        elif isinstance(event, TurnPaused):
            steps.append(Step(position, at, "paused", PAUSED.get(event.outcome, event.outcome.value)))
    return tuple(sorted(steps, key=lambda step: step.position))


def _presented(document_id: DocumentId, shown: Mapping[BlockId, Extent], evidence: Evidence) -> DocumentPresented:
    name = document_name(document_id, evidence.describe)
    try:
        coverage = evidence.presented(document_id, shown)
    except ToolError:
        return DocumentPresented(document_id, name, None, ())
    sections = tuple(
        SectionPresented(
            _heading(section.section.id, evidence),
            (section.pages[0] + 1, section.pages[1] + 1) if section.pages is not None else None,
            section.tally,
        )
        for section in coverage.sections
    )
    return DocumentPresented(document_id, name, coverage.tally, sections)


def _heading(block_id: BlockId, evidence: Evidence) -> str | None:
    try:
        return evidence.describe(Ref("", RefKind.SECTION, Entity.BLOCK, block_id)).label or None
    except ToolError:
        return None


def _source(
    source: Source, refs: References, evidence: Evidence, shown: Mapping[DocumentId, Mapping[BlockId, Extent]]
) -> SourceDetail:
    ref = refs.get(source.key)
    if not source.available or ref is None:
        return SourceDetail(source, None, False, None)
    presented = source.document_id is not None and any(
        block_id in shown.get(source.document_id, {}) for block_id in source.block_ids
    )
    try:
        text = evidence.text(ref)
    except ToolError:
        return SourceDetail(source, None, False, presented)
    return SourceDetail(source, excerpt(text) if text is not None else None, True, presented)
