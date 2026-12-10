"""A session's conversation as a person reads it, derived from its event log (the record; nothing here is stored).

Each turn: its question; its state and how it ended (answered, paused and why, or interrupted); its answer with the
citations it resolved, each described from the content it names (its document, blocks or FEU, pages and section), and
how its citations validate; and its activity: what the investigation did, in words, from the events that recorded it.

What the investigation did is told, not shown: a search's query and the names of the documents and sections it looked
at, never its reasoning, the model's responses, a tool's raw arguments or its results. Each step is told twice: in
words (``text``), and as curated facts kept structured for those who show them (ADR 0013, amended 2026-12-10): its
action, from a fixed vocabulary; its input (a search's query, a page); the documents and sections it acted on, by
identity, with their names and paths as stored now; and what the log recorded of its outcome (that it failed, the
content it newly presented). A tool this version does not describe has no action: its words are all there is.

While a turn runs, it is followed by its updates (``updates``): each thing it did, in the same words, and its question
and end, each at the position of the event that recorded it, so a reader that asks from a position gets each once.

A citation whose content is no longer stored (its document was deleted) is kept, marked unavailable, with what its key
recorded (its kind and ID); one whose document only left the collection still resolves. A log this version cannot read
(recorded by an earlier one) is refused as a whole: it is kept as it is, never reinterpreted.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

from yada.agent.eventlog import EVENT_TOOLS
from yada.agent.events import (
    Curated,
    ModelFailed,
    Outcome,
    Retrying,
    ToolFinished,
    ToolStarted,
    TurnEvent,
    TurnFinished,
    TurnPaused,
    TurnStarted,
)
from yada.agent.final import Validation
from yada.agent.harness import answer_citations
from yada.agent.history import Turn, TurnState
from yada.agent.refs import Entity, Ref, References, RefKind
from yada.agent.toolbox import (
    COVERAGE,
    CREATE_NOTE,
    DELETE_NOTE,
    DOCUMENT_INFO,
    LIST_BLOCKS,
    LIST_DOCUMENTS,
    LIST_FEUS,
    LIST_NOTES,
    LIST_SECTIONS,
    NAVIGATE,
    READ,
    READ_DOCUMENT,
    READ_NOTE,
    READ_PAGE,
    SEARCH,
    SEARCH_NOTES,
    SEARCH_SECTIONS,
    UPDATE_NOTE,
    Described,
    PathSection,
    ToolError,
)
from yada.ids import BlockId, DocumentId, UnitId
from yada.investigation import Extent, Shown
from yada.llm import ToolCall

Describe = Callable[[Ref], Described]
"""What a key names, described from the content it names; raises ``ToolError`` when it is no longer stored."""

PAUSED: Mapping[Outcome, str] = {
    Outcome.STEP_LIMIT: "It reached the most steps an analysis may take.",
    Outcome.CONTEXT_LIMIT: "What it must consider no longer fits the model's context.",
    Outcome.TRUNCATED: "A response reached the most the model may write at once.",
    Outcome.MODEL_FAILED: "The model's responses could not be used, also when it was asked once more.",
    Outcome.UNSUBMITTED: "The model did not submit its answer.",
    Outcome.STOPPED: "It was stopped on request.",
}
"""Why a turn paused, for each outcome that pauses one."""

INTERRUPTED = "It stopped before it finished (the process running it ended, or an error stopped it)."


ACTIONS: Mapping[str, str] = {
    SEARCH: "search_passages",
    SEARCH_SECTIONS: "search_section_titles",
    LIST_DOCUMENTS: "list_documents",
    DOCUMENT_INFO: "look_up_document",
    LIST_SECTIONS: "list_sections",
    LIST_FEUS: "look_through",
    LIST_BLOCKS: "look_through",
    NAVIGATE: "navigate",
    READ: "read_section",
    READ_DOCUMENT: "read_document",
    READ_PAGE: "read_page",
    CREATE_NOTE: "create_note",
    UPDATE_NOTE: "update_note",
    DELETE_NOTE: "delete_note",
    LIST_NOTES: "review_notes",
    SEARCH_NOTES: "review_notes",
    READ_NOTE: "review_notes",
    COVERAGE: "check_coverage",
    **{name: "review_analysis" for name in EVENT_TOOLS},
}
"""What each tool this version describes did, as an action of the activity's vocabulary (several tools may do one)."""

TARGETS = ("scope", "document", "section", "start")
"""The arguments that name what a tool acted on, by key."""

QUERIES = (SEARCH, SEARCH_SECTIONS)
"""The tools whose query is an input worth telling (a search of the collection's content)."""


@dataclass(frozen=True, slots=True)
class Target:
    """What a step acted on, as named by its argument ``role`` (``scope``, ``document``, ``section`` or ``start``): the
    key the model gave (``None`` when it gave none that is text) and, when it is a key of the session (``resolved``),
    the entity it names, by kind and identity, from the log. When that is still stored (``available``), also its
    document's identity, name and recorded type, its pages (from 1) and its section path, as stored now; once deleted,
    only what the key recorded."""

    role: str
    key: str | None
    resolved: bool
    kind: RefKind | None = None
    entity: Entity | None = None
    id: str | None = None
    available: bool | None = None
    document_id: DocumentId | None = None
    document_name: str | None = None
    document_file_type: str | None = None
    section_path: tuple[PathSection, ...] | None = None
    pages: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class NewlyPresented:
    """Content of one document a step presented to the model more fully than before in the session or turn (the log's
    ``Shown`` entries: only blocks whose extent rose), counted in blocks: presented in full, and in part."""

    document_id: DocumentId
    blocks_in_full: int
    blocks_in_part: int


@dataclass(frozen=True, slots=True)
class Activity:
    """One thing the investigation did, in words: ``position`` is the event that completed it (in the session's log);
    a tool call's ``started``, the event that began it."""

    position: int
    kind: str
    """``tool`` (it used a tool), ``condensed`` (its earlier investigation was condensed to fit the model's context) or
    ``retried`` (a response could not be used, and the model was asked once more)."""
    text: str
    failed: bool = False
    """A tool call that failed (it got something wrong, and was told so)."""
    tool: str | None = None
    """The tool's name, when ``text`` names it (a tool this version does not know, told by the name it was recorded
    under); otherwise none: the text tells what the tool did instead."""
    started: int | None = None
    action: str | None = None
    """What it did, from the activity's vocabulary (``ACTIONS``): ``None`` for a tool this version does not describe,
    and for what is not a tool call."""
    recorded_tool: str | None = None
    """The tool's name as recorded, for a tool call."""
    query: str | None = None
    """A search's query, as given."""
    page: int | None = None
    """The page a read asked for, as given (from 1)."""
    targets: tuple[Target, ...] = ()
    newly_presented: tuple[NewlyPresented, ...] | None = None
    """What the log recorded it presented more fully than before; ``None`` when it recorded none (which is not to say
    it returned nothing: content presented before is not recorded again)."""


@dataclass(frozen=True, slots=True)
class Source:
    """A citation the answer resolved: its key, and the content it names. ``available`` is false when that content is no
    longer stored (its document was deleted): then only what the key recorded is known (``entity`` and ``id``)."""

    key: str
    entity: Entity
    id: str
    """The evidence, as YADA identifies it: a block's or an FEU's ID."""
    available: bool
    document_id: DocumentId | None = None
    document_name: str | None = None
    block_ids: tuple[BlockId, ...] = ()
    unit_id: UnitId | None = None
    pages: tuple[int, ...] = ()
    """The source pages, numbered from 1, where the document's format has pages."""
    section: str | None = None
    """Where in the document: its section path (headings, outermost first, joined by ``>``), if it has one. Kept for
    earlier clients; ``section_path`` is the same, structured."""
    document_file_type: str | None = None
    """Its document's recorded type (``pdf``, ``docx``, ``md``), while it is stored."""
    section_path: tuple[PathSection, ...] | None = None
    """Its sections, outermost first, each by block and stored heading (``None`` when not known); ``()`` before any
    heading; ``None`` when unavailable."""


@dataclass(frozen=True, slots=True)
class ConversationTurn:
    number: int
    question: str
    state: TurnState
    outcome: Outcome | None
    """How it ended: ``answered``, why it paused, or ``None`` while interrupted."""
    reason: str | None
    """Why it did not finish, in words: a paused or interrupted turn's."""
    answer: str | None
    citations: tuple[str, ...]
    """What the answer cites, as it cites it (keys and ranges, ``S3-S5``), in order of first citation."""
    sources: tuple[Source, ...]
    validation: Validation | None
    warnings: tuple[str, ...]
    """Why citations did not resolve, as facts."""
    activity: tuple[Activity, ...]


@dataclass(frozen=True, slots=True)
class Update:
    """Something a session's investigation recorded, at ``position`` (its event's, in the session's log), in turn
    ``turn``: ``started`` (its ``question``), ``activity`` (what it did, as in its conversation), ``paused``
    (``outcome`` and ``reason``) or ``finished`` (``outcome``: answered; its answer is the conversation's)."""

    position: int
    turn: int
    kind: str
    question: str | None = None
    activity: Activity | None = None
    outcome: Outcome | None = None
    reason: str | None = None


def updates(turns: Sequence[Turn], first: int, refs: References, describe: Describe, since: int) -> list[Update]:
    """The updates of ``turns`` (consecutive turns of a session's log, the first at position ``first``) at positions
    ``since`` and after, in order; their keys resolved with ``refs`` (the session's) and described with ``describe``.
    Earlier events are read only to pair a tool's result with its call."""
    result = []
    position = first
    for turn in turns:
        for offset, event in enumerate(turn.events):
            at = position + offset
            if at < since:
                continue
            if isinstance(event, TurnStarted):
                result.append(Update(at, turn.number, "started", question=event.question))
            elif isinstance(event, TurnPaused):
                result.append(
                    Update(at, turn.number, "paused", outcome=event.outcome, reason=PAUSED.get(event.outcome))
                )
            elif isinstance(event, TurnFinished):
                result.append(Update(at, turn.number, "finished", outcome=Outcome.ANSWERED))
        done = _activity(turn.events, position, refs, describe, since)
        result += [Update(a.position, turn.number, "activity", activity=a) for a in done]
        position += len(turn.events)
    return sorted(result, key=lambda update: update.position)


def conversation(turns: Sequence[Turn], refs: References, describe: Describe) -> list[ConversationTurn]:
    """The conversation of ``turns`` (a session's, read from its log), its keys resolved with ``refs`` (the session's)
    and described with ``describe``."""
    result = []
    position = 0  # turns are recorded one after another: their events are numbered across the session
    for turn in turns:
        result.append(conversation_turn(turn, position, refs, describe))
        position += len(turn.events)
    return result


def conversation_turn(turn: Turn, first: int, refs: References, describe: Describe) -> ConversationTurn:
    """Turn ``turn`` of a session (its first event at position ``first`` of the log) as the conversation reads it."""
    finished = turn.finished
    state, outcome = turn.state, turn.outcome
    reason = PAUSED.get(outcome) if state is TurnState.PAUSED and outcome is not None else None
    if state is TurnState.INTERRUPTED:
        reason = INTERRUPTED
    return ConversationTurn(
        turn.number,
        turn.question,
        state,
        outcome,
        reason,
        *_answer(finished, refs, describe),
        _activity(turn.events, first, refs, describe),
    )


def _answer(
    finished: TurnFinished | None, refs: References, describe: Describe
) -> tuple[str | None, tuple[str, ...], tuple[Source, ...], Validation | None, tuple[str, ...]]:
    if finished is None:
        return None, (), (), None, ()
    checked = answer_citations(finished, refs, describe)
    sources = tuple(_source(ref, describe) for key in checked.sources if (ref := refs.get(key)) is not None)
    return finished.answer, finished.citations, sources, checked.validation, checked.warnings


def _source(ref: Ref, describe: Describe) -> Source:
    try:
        described = describe(ref)
    except ToolError:
        return Source(ref.key, ref.entity, ref.id, available=False)
    name, file_type = document_identity(described.document_id, describe)
    prefix = f"{name} > " if name is not None else ""
    section = described.label[len(prefix) :] if prefix and described.label.startswith(prefix) else None
    return Source(
        ref.key,
        ref.entity,
        ref.id,
        available=True,
        document_id=described.document_id,
        document_name=name,
        block_ids=described.block_ids,
        unit_id=described.unit_id,
        pages=tuple(page + 1 for page in described.pages),
        section=section or None,
        document_file_type=file_type,
        section_path=described.section_path,
    )


def document_identity(document_id: DocumentId, describe: Describe) -> tuple[str | None, str | None]:
    """Document ``document_id``'s name and recorded file type; both ``None`` once it is no longer stored."""
    try:
        described = describe(Ref("", RefKind.DOCUMENT, Entity.DOCUMENT, document_id))
    except ToolError:
        return None, None
    return described.label, described.document_file_type


def _activity(
    events: Sequence[TurnEvent], first: int, refs: References, describe: Describe, since: int = 0
) -> tuple[Activity, ...]:
    """What the turn's investigation did, completed: a tool call once its result is recorded; only what completed at
    position ``since`` or after."""
    started: dict[str, ToolCall] = {}
    began: dict[str, int] = {}
    activity = []
    for offset, event in enumerate(events):
        position = first + offset
        if isinstance(event, ToolStarted):
            started[event.call.id] = event.call
            began[event.call.id] = position
        elif position < since:
            continue
        elif isinstance(event, ToolFinished) and (call := started.get(event.call_id)) is not None:
            text, tool = _told(call, event.failed, refs, describe)
            told = Activity(position, "tool", text, event.failed, tool, began[event.call_id])
            activity.append(_structured(told, call, event, refs, describe))
        elif isinstance(event, Curated):
            activity.append(Activity(position, "condensed", "Condensed its earlier analysis to fit the context."))
        elif isinstance(event, Retrying | ModelFailed):
            activity.append(Activity(position, "retried", "A response could not be used: the model was asked again."))
    return tuple(activity)


def _structured(
    told: Activity, call: ToolCall, finished: ToolFinished, refs: References, describe: Describe
) -> Activity:
    """``told`` with its curated facts: its action, input and targets from the call as recorded, and what the log
    recorded of its outcome. A tool this version does not describe keeps its words alone."""
    action = ACTIONS.get(call.name)
    if action is None:
        return replace(told, recorded_tool=call.name)
    arguments = call.arguments
    query = arguments.get("query") if call.name in QUERIES else None
    page = arguments.get("page")
    return replace(
        told,
        action=action,
        recorded_tool=call.name,
        query=query.strip() if isinstance(query, str) and query.strip() else None,
        page=page if isinstance(page, int) and not isinstance(page, bool) else None,
        targets=tuple(_target(role, arguments[role], refs, describe) for role in TARGETS if role in arguments),
        newly_presented=_newly_presented(finished),
    )


def _target(role: str, value: object, refs: References, describe: Describe) -> Target:
    """What argument ``role`` named: the entity its key names, described as stored now; never a placeholder."""
    key = value.strip().strip("[]") if isinstance(value, str) else None
    ref = refs.get(key) if key else None
    if ref is None:
        return Target(role, key, False)
    try:
        described = describe(ref)
    except ToolError:
        return Target(role, key, True, ref.kind, ref.entity, ref.id, False)
    return Target(
        role,
        key,
        True,
        ref.kind,
        ref.entity,
        ref.id,
        True,
        described.document_id,
        described.document_name,
        described.document_file_type,
        described.section_path,
        tuple(page + 1 for page in described.pages),
    )


def _newly_presented(finished: ToolFinished) -> tuple[NewlyPresented, ...] | None:
    """The blocks ``finished`` recorded it presented more fully than before (``Shown``), by document, in order."""
    counts: dict[DocumentId, list[int]] = {}
    for entry in finished.notes:
        if isinstance(entry, Shown):
            tally = counts.setdefault(entry.document_id, [0, 0])
            tally[0 if entry.extent is Extent.COMPLETE else 1] += len(entry.block_ids)
    return tuple(NewlyPresented(document, full, part) for document, (full, part) in counts.items()) or None


def _told(call: ToolCall, failed: bool, refs: References, describe: Describe) -> tuple[str, str | None]:
    """A tool call in words: what it did, with its query and the names of what it looked at, nothing else. A tool this
    version does not know is told by the name it was recorded under (one an earlier version had), never by its
    arguments, and that name is returned beside the words; one the model made up (refused: ``failed``) only as a tool
    it does not have."""
    arguments = call.arguments

    def named(argument: str, otherwise: str) -> str:
        """The document or section an argument's key names, by name; ``otherwise`` when it names none."""
        value = arguments.get(argument)
        ref = refs.get(value) if isinstance(value, str) else None
        if ref is None:
            return otherwise
        try:
            return describe(ref).label
        except ToolError:
            return otherwise

    def query() -> str:
        value = arguments.get("query")
        return f"“{value.strip()}”" if isinstance(value, str) and value.strip() else "something"

    def within() -> str:
        scope = named("scope", "")
        return f" in {scope}" if scope else ""

    name = call.name
    if name == SEARCH:
        return f"Searched the collection for {query()}{within()}.", None
    if name == SEARCH_SECTIONS:
        return f"Searched section titles for {query()}{within()}.", None
    if name == LIST_DOCUMENTS:
        return "Listed the collection's documents.", None
    if name == DOCUMENT_INFO:
        return f"Looked up {named('document', 'a document')}.", None
    if name == LIST_SECTIONS:
        return f"Looked at the sections of {named('scope', 'a document')}.", None
    if name in (LIST_FEUS, LIST_BLOCKS):
        return f"Looked through {named('scope', 'a document')}.", None
    if name == NAVIGATE:
        return f"Moved through {named('start', 'a document')}.", None
    if name == READ:
        return f"Read {named('section', 'a section')}.", None
    if name == READ_DOCUMENT:
        return f"Read {named('start', 'a document')}.", None
    if name == READ_PAGE:
        page = arguments.get("page")
        where = named("document", "a document")
        return (f"Read page {page} of {where}." if isinstance(page, int) else f"Read a page of {where}."), None
    if name == CREATE_NOTE:
        return "Made a note.", None
    if name == UPDATE_NOTE:
        return "Updated a note.", None
    if name == DELETE_NOTE:
        return "Deleted a note.", None
    if name in (LIST_NOTES, SEARCH_NOTES, READ_NOTE):
        return "Reviewed its notes.", None
    if name == COVERAGE:
        return "Checked how much it has read.", None
    if name in EVENT_TOOLS:
        return "Looked back at its analysis.", None
    return ("Tried a tool it does not have.", None) if failed else (f"Used {name}.", name)
