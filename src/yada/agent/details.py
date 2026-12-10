"""One turn's analysis in detail, derived from the session's event log and the evidence it names (nothing stored).

It holds what the log substantiates, and nothing it does not (ADR 0013, "Analysis details"). Each part says what it
measures; none of it measures how good the answer is.

- **timing**: when the turn's first and last events were recorded, and the time between them (``elapsed``):
  wall-clock time, including any time the turn waited between runs. A resumed run records nothing when it begins, and
  an interrupted one nothing when it stops, so working time is not derived;
- **pauses**: each time a run of the turn paused, and why. An interruption that was resumed since is not recorded:
  only a turn interrupted now says so (its state);
- **models**: each model that served the turn, by identity and role, as recorded: ``analysing`` (its responses, by
  protocol, name and revision) and ``curating`` (the context curator, by name, and by protocol once curation events
  record it; its curations), with the tokens its provider reported. How a model is shown (its profile's display name
  and provider name) is attributed only from the snapshot of the run that recorded it, never from configuration now
  or from its name; the turn's sum keeps it only where every run that used the model agrees. A response that could
  not be used records neither its model nor its tokens: it is counted apart (``unusable_responses``);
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
- **sources**: the conversation's, each with whether any of the content it cites was presented during the turn (an
  answer can cite a passage presented in an earlier turn). Their text is not read: a source names where its content
  is (document, pages, section, blocks), for a viewer to show.

Content that cannot be read now (its document deleted, or its stored source missing) is marked so where it is used
(a source unavailable, a document unmeasured, a name or heading unknown); the rest of the details are kept.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any, Protocol

from yada.agent.conversation import (
    PAUSED,
    Activity,
    Source,
    conversation_turn,
    document_identity,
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
from yada.agent.refs import Ref, References
from yada.agent.toolbox import Described, ToolError
from yada.content import ContentUnavailableError
from yada.ids import BlockId, DocumentId
from yada.investigation import Extent, InvestigationMemory, MemoryEntry, Shown
from yada.llm import NO_USAGE, Usage
from yada.services.coverage_service import Coverage, Tally
from yada.services.navigation_service import section_title
from yada.storage import StorageError

ANALYSING = "analysing"
CURATING = "curating"


class Evidence(Protocol):
    """The content a session's log names, read as it is stored now."""

    def describe(self, ref: Ref) -> Described:
        """What ``ref`` names. Raises ``ToolError`` if it is no longer stored."""
        ...

    def presented(self, document_id: DocumentId, shown: Mapping[BlockId, Extent]) -> Coverage:
        """How much of document ``document_id`` the blocks ``shown`` cover. Raises ``ToolError`` when the document is
        no longer stored, or the blocks are not its blocks now (it was processed again)."""
        ...


@dataclass(frozen=True, slots=True)
class ModelUse:
    """One model that served the turn, in one role: ``analysing`` (``count``: the responses it gave) or ``curating``
    (``count``: the curations it made, each of which may take several model calls, not counted). ``provider`` and
    ``revision`` are as its events recorded them (``None`` for a curator's before curation events recorded them).
    ``display_name`` and ``provider_name``: how its run's snapshot shows it (``None`` when no recorded run
    substantiates it)."""

    role: str
    provider: str | None
    name: str
    revision: str | None
    count: int
    usage: Usage
    """The tokens its provider reported, summed over the calls that reported them (``None`` when none did)."""
    display_name: str | None = None
    provider_name: str | None = None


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
    tool: str | None = None
    """For a ``tool`` step whose text names the tool (one this version does not know): its name."""
    started_at: datetime | None = None
    """For a tool call: when the event that began it was recorded (``at`` is when it finished)."""
    revision: str | None = None
    """For a ``model`` step: the new model's revision; ``previous_model`` and ``previous_revision``, the one before."""
    previous_model: str | None = None
    previous_revision: str | None = None
    outcome: Outcome | None = None
    """For a ``paused`` step: why it paused, as recorded."""
    told: Activity | None = None
    """For a step the conversation tells: its curated facts (action, input, targets, outcome)."""


@dataclass(frozen=True, slots=True)
class SectionPresented:
    """A top-level section of a document presented during the turn: its heading (``None`` when it is not known)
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
    file_type: str | None = None
    """Its recorded type, while it is stored."""


@dataclass(frozen=True, slots=True)
class SourceDetail:
    source: Source
    presented_in_turn: bool | None
    """Whether any of its blocks was presented during this turn (if not, in an earlier one); ``None`` when the source
    is no longer stored."""


@dataclass(frozen=True, slots=True)
class RecordedRun:
    """One run (execution attempt) of the turn as ``session_runs`` recorded it: where in the session's log it began and
    the configuration snapshots it was built with (``yada.run_configuration``)."""

    attempt: int
    started_at: datetime
    first_event: int
    investigator: Mapping[str, Any]
    curator: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class ConfiguredModel:
    """A model a run was configured with, as its snapshot records it: ``profile``, the profile it was selected by
    (``None`` for a curator the settings configured); ``display_name``, how it is shown."""

    profile: str | None
    display_name: str
    provider: str | None
    """The integration protocol, as the snapshot records it (``None`` for a curator snapshot recorded before it did)."""
    name: str
    revision: str | None
    context_window: int | None
    max_output_tokens: int | None
    provider_name: str | None = None
    """Who provides it, as its profile named it when the run began; ``None``: not configured, or not recorded."""


@dataclass(frozen=True, slots=True)
class RunDetail:
    """One run of the turn: what it was configured with, and what took part in it.

    ``attempt``, ``started_at``, ``investigator`` and ``curator`` are ``None`` for the turn's runs from before
    configurations were recorded (a legacy turn's, or the earlier runs of a turn resumed since), told as one, never
    inferred. ``events``: how many events the run recorded (an attempt that failed before recording any has none).
    ``models``: the models that served it, from its events. ``curations`` and ``curation_failures``: how often its
    configured curator curated, or failed to; neither means curation was not needed."""

    attempt: int | None
    started_at: datetime | None
    investigator: ConfiguredModel | None
    curator: ConfiguredModel | None
    events: int
    models: tuple[ModelUse, ...]
    curations: int
    curation_failures: int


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
    runs: tuple[RunDetail, ...] = ()
    """The turn's runs, in order: each one's configuration, and the models that took part (``models`` sums them)."""


def details(
    turns: Sequence[Turn],
    index: int,
    times: Sequence[datetime],
    refs: References,
    memory: InvestigationMemory,
    evidence: Evidence,
    runs: Sequence[RecordedRun] = (),
) -> TurnDetails:
    """Turn ``turns[index]`` in detail. ``turns`` are the session's, in order; ``times``, when each of that turn's
    events was recorded; ``refs``, the session's keys; ``memory``, a new investigation memory, into which the turns up
    to this one are replayed; ``runs``, the turn's recorded runs (none for a legacy turn)."""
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
        _summed(found := _runs(turn.events, first, runs)),
        sum(isinstance(event, ModelFailed) for event in turn.events),
        sum(isinstance(event, ToolFinished) for event in turn.events),
        sum(isinstance(event, ToolFinished) and event.failed for event in turn.events),
        _steps(turn.events, first, times, read.activity),
        tuple(_presented(document_id, blocks, evidence) for document_id, blocks in shown.items()),
        tuple(_source(source, shown) for source in read.sources),
        read.validation,
        read.warnings,
        found,
    )


def _runs(events: Sequence[TurnEvent], first: int, recorded: Sequence[RecordedRun]) -> tuple[RunDetail, ...]:
    """The turn's runs, each with the events it recorded: a recorded run's from where it began (its ``first_event``)
    to where the next began, or to the turn's end. Several attempts may begin at the same place (an attempt that
    recorded nothing): each keeps its own entry, the earlier ones with no events. Events before the first recorded
    run (all of a legacy turn's) are one entry, its configuration unrecorded."""
    end = first + len(events)
    ordered = sorted(recorded, key=lambda run: run.attempt)
    starts = [min(max(run.first_event, first), end) for run in ordered]
    found: list[RunDetail] = []
    if not ordered or starts[0] > first:
        found.append(_run(None, events[: (starts[0] if ordered else end) - first]))
    for i, run in enumerate(ordered):
        stop = starts[i + 1] if i + 1 < len(ordered) else end
        found.append(_run(run, events[starts[i] - first : stop - first]))
    return tuple(found)


def _run(run: RecordedRun | None, events: Sequence[TurnEvent]) -> RunDetail:
    investigator = configured_investigator(run.investigator) if run else None
    curator = configured_curator(run.curator) if run else None
    return RunDetail(
        run.attempt if run else None,
        run.started_at if run else None,
        investigator,
        curator,
        len(events),
        tuple(_attributed(use, investigator, curator) for use in _models(events)),
        sum(isinstance(event, Curated) for event in events),
        sum(isinstance(event, CurationFailed) for event in events),
    )


def _attributed(use: ModelUse, investigator: ConfiguredModel | None, curator: ConfiguredModel | None) -> ModelUse:
    """``use``, shown as the run's snapshot shows the model it was configured with in that role, when the model the
    events recorded is that model (the same name, and the same protocol where both are recorded)."""
    configured = investigator if use.role == ANALYSING else curator
    if configured is None or configured.name != use.name:
        return use
    if use.provider is not None and configured.provider is not None and use.provider != configured.provider:
        return use
    return replace(use, display_name=configured.display_name, provider_name=configured.provider_name)


def _summed(runs: Sequence[RunDetail]) -> tuple[ModelUse, ...]:
    """The runs' models, summed by identity (role, protocol, name, revision), in order of first use: each shown as its
    runs show it only where they all agree (a use no run substantiates shows nothing)."""
    summed: dict[tuple[str, str | None, str, str | None], ModelUse] = {}
    for run in runs:
        for use in run.models:
            key = (use.role, use.provider, use.name, use.revision)
            seen = summed.get(key)
            if seen is None:
                summed[key] = use
                continue
            summed[key] = replace(
                seen,
                count=seen.count + use.count,
                usage=seen.usage + use.usage,
                display_name=seen.display_name if seen.display_name == use.display_name else None,
                provider_name=seen.provider_name if seen.provider_name == use.provider_name else None,
            )
    return tuple(summed.values())


def configured_investigator(snapshot: Mapping[str, Any]) -> ConfiguredModel:
    """The investigator a run's snapshot records."""
    configuration = snapshot.get("configuration") or {}
    profile = snapshot.get("profile")
    return ConfiguredModel(
        profile,
        configuration.get("display_name") or profile or str(configuration.get("name", "")),
        configuration.get("provider"),
        str(configuration.get("name", "")),
        configuration.get("revision"),
        configuration.get("context_window"),
        configuration.get("max_output_tokens"),
        configuration.get("provider_name"),
    )


def configured_curator(snapshot: Mapping[str, Any]) -> ConfiguredModel:
    """The curator a run's snapshot records: its protocol and how its profile shows it only as the snapshot recorded
    them (``None`` for a snapshot recorded before it did; never assumed)."""
    configuration = snapshot.get("configuration") or {}
    profile = snapshot.get("profile")
    name = str(configuration.get("name", ""))
    return ConfiguredModel(
        profile,
        snapshot.get("display_name") or profile or name,
        snapshot.get("provider"),
        name,
        None,
        configuration.get("context_window"),
        configuration.get("max_output_tokens"),
        snapshot.get("provider_name"),
    )


class _Guarded:
    """``evidence``, with content whose stored source cannot be read (``StorageError``, ``ContentUnavailableError``)
    told as unavailable (``ToolError``), as deleted content is: the rest of the details are kept."""

    def __init__(self, evidence: Evidence) -> None:
        self._evidence = evidence

    def describe(self, ref: Ref) -> Described:
        return _guarded(lambda: self._evidence.describe(ref))

    def presented(self, document_id: DocumentId, shown: Mapping[BlockId, Extent]) -> Coverage:
        return _guarded(lambda: self._evidence.presented(document_id, shown))


def _guarded[T](read: Callable[[], T]) -> T:
    try:
        return read()
    except (StorageError, ContentUnavailableError) as error:
        raise ToolError(f"content cannot be read: {error}") from error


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
            key = (CURATING, event.provider, event.model, event.revision)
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
        began = activity.started
        steps.append(
            Step(
                activity.position,
                at,
                activity.kind,
                activity.text,
                activity.failed,
                returned,
                curation,
                tool=activity.tool,
                started_at=times[began - first] if began is not None and 0 <= began - first < len(times) else None,
                told=activity,
            )
        )
    model: tuple[str, str, str] | None = None
    for offset, event in enumerate(events):
        position, at = first + offset, times[offset]
        if isinstance(event, ModelResponded):
            now = (event.model.provider, event.model.name, event.model.revision)
            if model is not None and now != model:
                name = event.model.name
                text = f"Continued with another revision of {name}." if name == model[1] else f"Continued with {name}."
                steps.append(
                    Step(
                        position,
                        at,
                        "model",
                        text,
                        model=name,
                        revision=event.model.revision,
                        previous_model=model[1],
                        previous_revision=model[2],
                    )
                )
            model = now
        elif isinstance(event, CurationFailed):
            text = "Its earlier analysis could not be condensed: it was shortened to fit the context instead."
            steps.append(Step(position, at, "condensing_failed", text))
        elif isinstance(event, TurnPaused):
            steps.append(
                Step(position, at, "paused", PAUSED.get(event.outcome, event.outcome.value), outcome=event.outcome)
            )
    return tuple(sorted(steps, key=lambda step: step.position))


def _presented(document_id: DocumentId, shown: Mapping[BlockId, Extent], evidence: Evidence) -> DocumentPresented:
    name, file_type = document_identity(document_id, evidence.describe)
    try:
        coverage = evidence.presented(document_id, shown)
    except ToolError:
        return DocumentPresented(document_id, name, None, (), file_type)
    sections = tuple(
        SectionPresented(
            section_title(section.section),  # the block in hand: its stored heading, never the source (ADR 0014)
            (section.pages[0] + 1, section.pages[1] + 1) if section.pages is not None else None,
            section.tally,
        )
        for section in coverage.sections
    )
    return DocumentPresented(document_id, name, coverage.tally, sections, file_type)


def _source(source: Source, shown: Mapping[DocumentId, Mapping[BlockId, Extent]]) -> SourceDetail:
    if not source.available or source.document_id is None:
        return SourceDetail(source, None)
    return SourceDetail(source, any(block_id in shown.get(source.document_id, {}) for block_id in source.block_ids))
