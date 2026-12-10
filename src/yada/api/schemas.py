"""The API's request and response bodies. The web app's types are generated from them (``@yada/core``)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from yada.api.pagination import Paginated
from yada.models import BlockType, FileType
from yada.processing_status import ProcessingStatus
from yada.progress import Stage


class Progress(BaseModel):
    """The latest progress of a running ingestion: its current stage, and how far it is when that is counted."""

    stage: Stage
    done: int
    total: int | None
    finished: bool


class Processing(BaseModel):
    status: ProcessingStatus
    progress: Progress | None = None
    """Only while ``running``, once the first stage has started."""
    error: str | None = None
    """Only when ``failed``."""


class DocumentOut(BaseModel):
    id: str
    name: str
    """The file's name."""
    file_type: FileType
    created_at: datetime
    processing: Processing


class ErrorOut(BaseModel):
    detail: str


class DocumentPage(Paginated[DocumentOut]):
    """A page of documents, newest first."""


class BlockLocationOut(BaseModel):
    """Where one block is in its document's source, as stored when it was parsed, for a viewer to show it as evidence.
    ``lines``: for a Markdown document, the first and last of the source lines that show the block (1-based, inclusive;
    a section's heading alone). ``paragraphs``: for a DOCX, the first and last raw paragraphs of its main part that
    show it (a section's heading paragraph alone), as the marked copy numbers them (``GET …/file?view=marked``);
    ``null`` for furniture (footnotes, endnotes, headers, footers), which is not marked. ``regions``: for a PDF, where
    the block is on its pages, as ``[page, x0, y0, x1, y1]`` each (ADR 0014: points in the page's unrotated space, from
    the top left of its CropBox; pages from 0); ``null`` for a block stored before regions were. ``null`` where they do
    not apply."""

    block_id: str
    type: BlockType
    lines: list[int] | None
    paragraphs: list[int] | None
    regions: list[list[float]] | None


class BlockLocationsOut(BaseModel):
    """The locations of the blocks asked for that are the document's (in the order asked), and those that are not
    (``missing``: unknown, another document's, or gone since it was processed again)."""

    blocks: list[BlockLocationOut]
    missing: list[str]


class CollectionOut(BaseModel):
    """A collection: a named set of documents, the scope of an investigation. Names need not be unique."""

    id: str
    name: str
    created_at: datetime
    document_count: int
    is_default: bool
    """Whether this is the library's default collection: every document joins it when it first becomes ready; it can
    be renamed and emptied, not deleted."""


class CollectionPage(Paginated[CollectionOut]):
    """A page of collections, the default collection first, then newest first."""


class CollectionCreate(BaseModel):
    """A new collection: its name, and optionally its first documents (each must be ready)."""

    name: str
    document_ids: list[str] = []


class CollectionRename(BaseModel):
    """A collection's new name."""

    name: str


class DocumentIds(BaseModel):
    """Documents to add to a collection (each must be ready); those already in it are left as they are."""

    document_ids: list[str]


class AddedDocuments(BaseModel):
    """The documents that were added: those given that were not in the collection already."""

    added: list[str]


ActionType = Literal[
    "search_passages",
    "search_section_titles",
    "list_documents",
    "look_up_document",
    "list_sections",
    "look_through",
    "navigate",
    "read_section",
    "read_document",
    "read_page",
    "create_note",
    "update_note",
    "delete_note",
    "review_notes",
    "check_coverage",
    "review_analysis",
]


class PhaseOut(BaseModel):
    """What a running investigation is doing now, as its run recorded it, and since when: ``model`` (waiting for the
    analysing model's response), ``curating`` (the context curator at work) or ``tool`` (a tool call: its ``action``
    from the activity's vocabulary, ``null`` for one this version does not describe, and a search's ``query`` or a
    read's ``page``). Never inferred: no phase is given when none is recorded."""

    kind: Literal["model", "curating", "tool"]
    since: datetime
    action: ActionType | None
    query: str | None
    page: int | None


class InvestigationOut(BaseModel):
    """A session's latest question or resume. ``status`` is whether that work ran (``queued``, ``running``,
    ``succeeded``, ``failed``, or ``cancelled``: stopped before it started), never how its turn ended: a turn that
    paused at a limit, or was stopped, was investigated, its status ``succeeded`` (the turn's ``state`` and ``outcome``
    say it paused). ``started``: its turn is in the conversation. ``unstarted_question``: a question asked whose turn
    has not begun: queued, or ended (``error``, or cancelled) before it began, then resuming the session asks it again.
    ``stop_requested_at``: when someone asked it to stop; while it is still ``running``, it is stopping. ``id`` is its
    job's: two reads with the same ``id`` are of the same question or resume (order them by ``status``), and of two
    ``id``s, the one ``submitted_at`` later is the more recent."""

    id: str
    operation: Literal["ask", "resume"]
    status: Literal["queued", "running", "succeeded", "failed", "cancelled"]
    turn: int
    question: str | None
    started: bool
    unstarted_question: str | None
    error: str | None
    submitted_at: datetime
    started_at: datetime | None
    """When its job began running: this run's start (a resume's own); ``null`` while queued or if it never ran."""
    phase: PhaseOut | None
    """While it runs, what it is doing now; ``null`` between phases, when not recorded, and once it no longer runs."""
    finished_at: datetime | None
    stop_requested_at: datetime | None
    investigator: str | None = None
    """The investigator its request named (a question's selection, or a resume's substitution); ``null``: none."""
    curator: str | None = None
    """The curator its request named; ``null``: none."""


class SessionOut(BaseModel):
    """A session: the investigation of one collection (fixed), a conversation of questions. Its title is ``Session N``
    until renamed (titles need not be unique); sessions are listed by when they were last active: created, or a
    question or a resume of it accepted. ``investigation``: its latest question or resume (none before the first)."""

    id: str
    title: str
    collection_id: str
    collection_name: str
    created_at: datetime
    last_active_at: datetime
    investigation: InvestigationOut | None


class SessionPage(Paginated[SessionOut]):
    """A page of sessions, most recently active first."""


class SessionCreate(BaseModel):
    """A new session: the collection it investigates (one with documents), fixed for good."""

    collection_id: str


class QuestionIn(BaseModel):
    """A question for the session's next turn (not blank once trimmed), with the models to investigate it with: the
    ``investigator`` and ``curator`` model profiles."""

    question: str
    investigator: str
    curator: str


class ResumeIn(BaseModel):
    """What to resume with, instead of what the turn last ran with: an investigator, a curator, or both (model profile
    names). A turn recorded before runs were, or a question asked without a selection, has none to keep: it needs
    both."""

    investigator: str | None = None
    curator: str | None = None


class AvailabilityOut(BaseModel):
    """Whether a model can be used, as far as a lightweight check tells (an Ollama server listing it; a hosted model's
    API key configured), and if not, why. It informs a choice; it never prevents an attempt."""

    model: str
    available: bool
    reason: str | None


class ModelOut(BaseModel):
    """A model profile as a person chooses it: ``id`` is what a selection names."""

    id: str
    display_name: str
    provider: str
    """The integration protocol: ``ollama``, ``openai_compatible`` or ``openai_responses``; not who provides it."""
    provider_name: str | None
    """Who provides the model, as its profile names it (purely presentation); ``null``: not configured."""
    investigator: AvailabilityOut
    curator: AvailabilityOut | None
    """As the curator, for a profile that can curate; ``null``: it cannot."""


class ModelPreferencesOut(BaseModel):
    """The investigator and the curator selected: those last chosen, or the first of each list (``null``: none)."""

    investigator: str | None
    curator: str | None


class ModelPreferencesIn(BaseModel):
    """The investigator, the curator or both just chosen, to remember."""

    investigator: str | None = None
    curator: str | None = None


class SessionRename(BaseModel):
    """A session's new title: 3 to 100 characters once trimmed. A title given here is never replaced
    automatically."""

    title: str


class SectionRefOut(BaseModel):
    """A section on a path: its block, and its stored heading (``null`` when it is not known)."""

    block_id: str
    heading: str | None


class ActionTargetOut(BaseModel):
    """What a step acted on, named by its argument ``role``: the ``key`` the model gave (``null`` when it gave none
    that is text) and, when that is a key of the session (``resolved``), the entity it names (``kind``, ``entity``,
    ``id``), from the log. While that is stored (``available``), also its document (identity, name, recorded type),
    pages (from 1) and section path, as stored now; once deleted (``available`` false), only what the key recorded.
    Unresolved or unavailable is said so, never worded as a name."""

    role: Literal["scope", "document", "section", "start"]
    key: str | None
    resolved: bool
    kind: Literal["document", "section", "passage"] | None
    entity: Literal["document", "block", "unit"] | None
    id: str | None
    available: bool | None
    document_id: str | None
    document_name: str | None
    document_file_type: FileType | None
    section_path: "list[SectionRefOut] | None"
    pages: list[int]


class NewlyPresentedOut(BaseModel):
    """Content of one document a step presented to the model more fully than before in the session or turn, as the log
    recorded it, in blocks: in full, and in part. Content presented before is not recorded again."""

    document_id: str
    blocks_in_full: int
    blocks_in_part: int


class StructuredActivityOut(BaseModel):
    """A tool call's curated facts (ADR 0013, amended): its ``action``, from a fixed vocabulary; the tool's name as
    recorded; its input (a search's ``query``, a read's ``page``, as given); what it acted on (``targets``); and what
    the log recorded of its outcome (``newly_presented``: ``null`` when nothing was recorded, which is not to say
    nothing was returned). Never the model's reasoning, other raw arguments, or a tool's results."""

    action: ActionType
    tool: str
    query: str | None
    page: int | None
    targets: list[ActionTargetOut]
    newly_presented: list[NewlyPresentedOut] | None


class ActivityOut(BaseModel):
    """One thing an investigation did, in words (never its reasoning, the model's responses, or a tool's raw
    arguments or results). ``position`` is the event in the session's log that completed it. ``structured``: its
    curated facts, for a tool call this version describes; ``null`` otherwise (``text`` is then all there is)."""

    position: int
    kind: Literal["tool", "condensed", "retried"]
    text: str
    failed: bool
    structured: StructuredActivityOut | None


class SourceOut(BaseModel):
    """A citation the answer resolved: its key (``S#``), the evidence (a block's or an FEU's ID: ``entity`` and
    ``id``), and where it is. ``available`` is false when the evidence is no longer stored (its document was deleted):
    then only ``key``, ``entity`` and ``id`` are known. ``pages`` are numbered from 1, where the format has pages."""

    key: str
    entity: Literal["block", "unit"]
    id: str
    available: bool
    document_id: str | None
    document_name: str | None
    block_ids: list[str]
    unit_id: str | None
    pages: list[int]
    section: str | None
    """Its section path's headings joined by " > " (kept for earlier clients; ``section_path`` is the same,
    structured)."""
    document_file_type: FileType | None
    """Its document's recorded type, while it is stored."""
    section_path: list[SectionRefOut] | None
    """Its sections, outermost first; ``[]`` before any heading; ``null`` when unavailable."""


class TurnOut(BaseModel):
    """One question and what came of it. ``state``: ``finished`` (answered), ``paused`` (``outcome`` says why; it can
    be resumed) or ``interrupted`` (it stopped otherwise; it can be resumed). ``reason`` says, in words, why it did not
    finish. ``citations`` are as the answer cites them (keys and ranges); ``sources`` are those that resolved."""

    number: int
    question: str
    state: Literal["finished", "paused", "interrupted"]
    outcome: str | None
    reason: str | None
    answer: str | None
    citations: list[str]
    sources: list[SourceOut]
    validation: Literal["valid", "partially_valid", "unverifiable"] | None
    warnings: list[str]
    activity: list[ActivityOut]


class PauseOut(BaseModel):
    """A run of the turn paused: at ``position`` in the session's log, recorded ``at``, and why (``outcome``, and
    ``reason`` in words, as the turn's)."""

    position: int
    at: datetime
    outcome: str
    reason: str


class ModelUseOut(BaseModel):
    """A model that served the turn, in one role: ``analysing`` (``count``: the responses it gave; identified by
    provider, name and revision) or ``curating`` (the context curator, recorded by ``name`` alone; ``count``: the
    curations it made, each of which may take several model calls). Tokens are as its provider reported them, summed
    over the calls that reported them: ``null`` when none did."""

    role: Literal["analysing", "curating"]
    provider: str | None
    """The integration protocol, as its events recorded it (``null`` for a curator's before they did)."""
    name: str
    """The model's identifier, as its provider names it."""
    revision: str | None
    count: int
    input_tokens: int | None
    output_tokens: int | None
    cached_input_tokens: int | None
    display_name: str | None
    """How its profile showed it, from the snapshot of the runs it served (``null`` when none substantiates it, or
    they disagree)."""
    provider_name: str | None
    """Who provides it, as its profile named it, by the same rule."""


class ConfiguredModelOut(BaseModel):
    """A model a run was configured with, as recorded when it began: ``profile``, the profile it was selected by
    (``null`` for a curator the server's settings configured); ``display_name``, how it is shown; ``name``, the model
    as its provider names it; its window and output limit."""

    profile: str | None
    display_name: str
    provider: str | None
    """The integration protocol, as recorded (``null`` for a curator snapshot recorded before it did)."""
    name: str
    revision: str | None
    context_window: int | None
    max_output_tokens: int | None
    provider_name: str | None
    """Who provides it, as its profile named it when the run began; ``null``: not configured, or not recorded."""


class RunOut(BaseModel):
    """One run of the turn (its start, or a resume), as configured and as it went. ``attempt``, ``started_at``,
    ``investigator`` and ``curator`` are ``null`` for the runs from before configurations were recorded (a legacy
    turn's), told as one entry: unrecorded, never inferred. ``events``: the events it recorded (``0`` for an attempt
    that failed before recording any). ``models``: the models that took part, from its events, which may differ from
    those configured (a curator configured but never needed takes no part). ``curations`` and ``curation_failures``:
    how often the curator curated, or failed to; neither means curation was not needed."""

    attempt: int | None
    started_at: datetime | None
    investigator: ConfiguredModelOut | None
    curator: ConfiguredModelOut | None
    events: int
    models: list[ModelUseOut]
    curations: int
    curation_failures: int


class ReturnedOut(BaseModel):
    """The passages (FEUs) a search or listing returned for the first time in the turn, and how many documents they
    are of."""

    passages: int
    documents: int


class CurationOut(BaseModel):
    """A curated history's sizes, as recorded (tokens are estimates): the log entries it was ``drawn_from`` of those
    ``available``, how many times it was ``condensed`` to fit (0: kept as it was), its size, the context the call
    needed before curating, the room it had, and how long curating took."""

    drawn_from: int
    available: int
    condensed: int
    history_tokens: int
    context_tokens: int
    budget_tokens: int
    seconds: float


class StepOut(BaseModel):
    """One step of the turn, at ``position`` in the session's log, recorded ``at``: ``tool``, ``condensed`` and
    ``retried`` as the conversation tells them (``text``), ``condensing_failed`` (the context was shortened instead),
    ``paused`` (``text``: why), or ``model`` (the analysing model changed to ``model``). ``tool`` and ``model`` are
    identifiers that ``text`` contains, given apart so a client can set them as identifiers: ``tool`` only when the text
    names the tool (one this version does not know), ``model`` on a ``model`` step."""

    position: int
    at: datetime
    kind: Literal["tool", "condensed", "retried", "condensing_failed", "paused", "model"]
    text: str
    failed: bool
    returned: ReturnedOut | None
    curation: CurationOut | None
    model: str | None
    tool: str | None
    started_at: datetime | None
    """For a tool call: when the event that began it was recorded (``at``: when it finished)."""
    revision: str | None
    """For a ``model`` step: the new model's revision, as recorded."""
    previous_model: str | None
    """For a ``model`` step: the model before the change (the same as ``model`` when only its revision changed)."""
    previous_revision: str | None
    outcome: str | None
    """For a ``paused`` step: why it paused (the turn's ``outcome`` values), as recorded."""
    structured: StructuredActivityOut | None
    """As the conversation's activity: a tool call's curated facts; ``null`` otherwise."""


class BlocksOut(BaseModel):
    """Content blocks (every block but section headings) by how much of each was presented to the model during the
    turn: in full, in part, not at all; ``unavailable``: content YADA cannot retrieve from the format, never presented
    and no part of what could be. Blocks are counted, not words; presented is not read, understood or used."""

    presented_in_full: int
    presented_in_part: int
    not_presented: int
    unavailable: int


class SectionPresentedOut(BaseModel):
    """A top-level section: its heading (``null`` when it cannot be told), its first and last pages (from 1, where
    the format has pages) and its content blocks."""

    heading: str | None
    pages: list[int] | None
    blocks: BlocksOut


class DocumentPresentedOut(BaseModel):
    """A document whose content was presented to the model during the turn, and how much, as stored now: ``blocks``
    is ``null`` (and ``sections`` empty) when it cannot be measured (deleted, or processed again since)."""

    document_id: str
    document_name: str | None
    document_file_type: FileType | None
    """Its recorded type, while it is stored."""
    blocks: BlocksOut | None
    sections: list[SectionPresentedOut]


class SourceDetailOut(SourceOut):
    """A source, as the conversation's, with whether any of it was presented during this turn (``presented_in_turn``:
    else in an earlier turn; ``null`` when the source is no longer stored)."""

    presented_in_turn: bool | None


class TurnDetailsOut(BaseModel):
    """One turn's analysis in detail, derived on request from the session's log and the content it names as stored
    now; nothing of it is stored. It says what is recorded, and what it measures: none of it measures how good the
    answer is.

    ``started_at`` and ``last_activity_at``: when its first and last events were recorded; ``elapsed_seconds``: the
    wall-clock time between them, including any time it waited between runs (working time is not recorded). ``pauses``:
    each time a run paused; an interruption resumed since is not recorded. ``models``: each model that served it;
    ``unusable_responses``: responses that could not be used (their model and tokens are not recorded). ``presented``:
    the documents whose content was presented to the model during the turn (all its runs), in the order first
    presented; content earlier turns carried into its history whole is not counted. ``sources``, ``validation`` and
    ``warnings``: as the conversation's."""

    number: int
    question: str
    state: Literal["finished", "paused", "interrupted"]
    outcome: str | None
    reason: str | None
    started_at: datetime
    last_activity_at: datetime
    elapsed_seconds: float
    pauses: list[PauseOut]
    models: list[ModelUseOut]
    unusable_responses: int
    tool_calls: int
    failed_tool_calls: int
    activity: list[StepOut]
    presented: list[DocumentPresentedOut]
    sources: list[SourceDetailOut]
    validation: Literal["valid", "partially_valid", "unverifiable"] | None
    warnings: list[str]
    runs: list[RunOut]
    """The turn's runs, in order: what each was configured with, and what took part (``models`` sums them)."""


class ConversationOut(BaseModel):
    """A session as a person reads it: the session, and its turns in order, derived from its log. ``cursor``: how many
    events of the log they were derived from; follow the session from it (``/progress``)."""

    session: SessionOut
    turns: list[TurnOut]
    cursor: int
    resume_models: "ResumeModelsOut | None" = None
    """For an unfinished last turn, the models it last ran with, which resuming uses unless a person substitutes
    either; ``null`` when it has none recorded (it ran before configurations were: both must be chosen to resume)."""


class ResumeModelsOut(BaseModel):
    """The investigator and the curator an unfinished turn last ran with, as recorded."""

    investigator: ConfiguredModelOut
    curator: ConfiguredModelOut


class UpdateOut(BaseModel):
    """Something the investigation recorded, at ``position`` in the session's log, in turn ``turn``: ``started`` (its
    ``question``), ``activity`` (what it did, as the conversation tells it), ``paused`` (``outcome`` and ``reason``, as
    the turn's) or ``finished`` (``outcome``: ``answered``; the answer is the conversation's)."""

    position: int
    turn: int
    kind: Literal["started", "activity", "paused", "finished"]
    question: str | None
    activity: ActivityOut | None
    outcome: str | None
    reason: str | None


class ProgressOut(BaseModel):
    """What the session's log recorded from the cursor asked with, each update once, in order; ``cursor``: where to
    ask from next. ``investigation``: the latest question or resume, read before the log, so once it is no longer
    queued or running, ``updates`` hold all it recorded."""

    cursor: int
    investigation: InvestigationOut | None
    updates: list[UpdateOut]
