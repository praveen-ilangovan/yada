"""The API's request and response bodies. The web app's types are generated from them (``@yada/core``)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from yada.api.pagination import Paginated
from yada.models import FileType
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


class CollectionOut(BaseModel):
    """A collection: a named set of documents, the scope of an investigation. Names need not be unique."""

    id: str
    name: str
    created_at: datetime
    document_count: int


class CollectionPage(Paginated[CollectionOut]):
    """A page of collections, newest first."""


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
    finished_at: datetime | None
    stop_requested_at: datetime | None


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
    """A question for the session's next turn: not blank once trimmed."""

    question: str


class SessionRename(BaseModel):
    """A session's new title: 3 to 100 characters once trimmed. A title given here is never replaced
    automatically."""

    title: str


class ActivityOut(BaseModel):
    """One thing an investigation did, in words (never its reasoning, the model's responses, or a tool's raw
    arguments or results). ``position`` is the event in the session's log that completed it."""

    position: int
    kind: Literal["tool", "condensed", "retried"]
    text: str
    failed: bool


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


class ConversationOut(BaseModel):
    """A session as a person reads it: the session, and its turns in order, derived from its log. ``cursor``: how many
    events of the log they were derived from; follow the session from it (``/progress``)."""

    session: SessionOut
    turns: list[TurnOut]
    cursor: int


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
