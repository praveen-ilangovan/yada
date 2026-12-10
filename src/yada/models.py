"""YADA's database tables, as SQLModel classes.

Tables are created and changed only by Alembic migrations. Choice columns are
stored as text with a CHECK constraint, not as database-native enum types, so
adding a choice is a simple migration on SQLite and PostgreSQL alike.
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Enum,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlmodel import Field, SQLModel

from yada.database import NAMING_CONVENTION, UTCDateTime
from yada.ids import BlockId, CollectionId, DocumentId, SessionId, SpecId, UnitId, YadaId, new_id

SQLModel.metadata.naming_convention = NAMING_CONVENTION


class SourceType(StrEnum):
    """Where a document came from."""

    FILE = "file"


class FileType(StrEnum):
    """The document formats YADA accepts."""

    PDF = "pdf"
    DOCX = "docx"
    MD = "md"


def _choice(enum: type[StrEnum], name: str) -> Enum:
    """A text column limited to ``enum``'s values (stored by value, e.g. ``"pdf"``)."""
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=16,
        values_callable=lambda members: [member.value for member in members],
    )


class Document(SQLModel, table=True):
    """A document added to YADA."""

    __tablename__ = "documents"
    # Lists of documents are newest first (created_at, then id, both descending): read backwards, this index gives
    # that order, so a page is read without sorting the table.
    __table_args__ = (
        Index("ix_documents_created_at_id", "created_at", "id"),
        CheckConstraint("page_count IS NULL OR page_count >= 0", name="page_count_not_negative"),
        CheckConstraint("byte_size IS NULL OR byte_size >= 0", name="byte_size_not_negative"),
    )

    id: YadaId = Field(default_factory=new_id, primary_key=True, sa_type=String(21))
    """The document's ID."""

    storage_id: YadaId = Field(sa_type=String(21))
    """Storage ID of the document's stored source; an identity independent of ``id``."""

    source_type: SourceType = Field(sa_type=_choice(SourceType, "source_type"))

    location: str = Field(sa_type=Text)
    """Where the document came from, as the user gave it; for ``file``, the original file path (for a file uploaded
    through the API, its file name: a browser gives no path)."""

    file_type: FileType = Field(sa_type=_choice(FileType, "file_type"))

    sha256: str | None = Field(default=None, sa_type=String(64))
    """The SHA-256 of the stored original (hex), computed while it was stored (ADR 0016): YADA's record of what it
    holds, not used to find duplicates (ADR 0006). ``None`` for a document stored before it was recorded."""

    byte_size: int | None = Field(default=None, sa_type=BigInteger)
    """How many bytes the stored original has, counted while it was stored (ADR 0016). ``None`` for a document stored
    before it was recorded."""

    page_count: int | None = Field(default=None)
    """How many pages the source has, as its parser counted them when it was parsed (ADR 0014): every page, blank
    ones included. ``None`` for a format without intrinsic pages (Markdown, DOCX), and for a document not parsed yet
    (or parsed before page counts were stored, until filled)."""

    parse_provenance: dict[str, Any] | None = Field(default=None, sa_type=JSON(none_as_null=True))
    """What produced the document's blocks and locations, recorded when it was parsed (ADR 0016): the YADA and Python
    versions, and the parser's own (``ParsedDocument.provenance``: its rules version, the libraries that read the
    source, the PDF layout model). It describes the current parse, replaced when the document is parsed again.
    ``None`` for a document not parsed yet, or parsed before provenance was recorded (unknown for good)."""

    source_metadata: dict[str, Any] | None = Field(default=None, sa_type=JSON(none_as_null=True))
    """The document's own metadata, as its source has it (ADR 0015): PDF document information, DOCX document
    properties, Markdown front matter, kept best-effort (``document_metadata.retained``). Never YADA's own properties
    of the document, which are its other fields. ``{}`` when it was parsed and none was found or could be kept; ``None``
    for a document not parsed yet (or parsed before metadata was stored)."""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)

    default_admitted_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    """When the document was added to the default collection on first becoming ready (its ingestion succeeding for the
    first time). Set once and never cleared: a document taken out of the default collection afterwards is not added
    back by a later ingestion, a retry or a restart. ``None`` until it first becomes ready."""


class BlockType(StrEnum):
    """What a block is."""

    SECTION = "section"
    BODY = "body"
    TABLE = "table"
    IMAGE = "image"
    CHART = "chart"
    CODE = "code"
    FURNITURE = "furniture"
    """Material around the content rather than part of it: footnotes, headers, footers, page numbers."""
    CONTENTS = "contents"
    """A table of contents: navigation generated from the document's headings."""


_ROOT = text("parent_id IS NULL")


class Block(SQLModel, table=True):
    """A structural unit of a document, in a tree: a block's children are ordered by ``position``.

    The database guarantees that a block belongs to an existing document, that its
    parent (if any) is a block of the same document, and that sibling positions are
    distinct and not negative.
    """

    __tablename__ = "blocks"
    __table_args__ = (
        # Target of the parent reference below, which pairs parent_id with this block's document_id.
        UniqueConstraint("document_id", "id"),
        ForeignKeyConstraint(["document_id", "parent_id"], ["blocks.document_id", "blocks.id"], ondelete="CASCADE"),
        UniqueConstraint("parent_id", "position"),
        # Top-level blocks have no parent, so their positions are unique per document instead.
        Index(
            "uq_blocks_document_id_position_top_level",
            "document_id",
            "position",
            unique=True,
            sqlite_where=_ROOT,
            postgresql_where=_ROOT,
        ),
        CheckConstraint("position >= 0", name="position_not_negative"),
        CheckConstraint("heading IS NULL OR type = 'section'", name="heading_only_on_sections"),
    )

    id: BlockId = Field(default_factory=new_id, primary_key=True, sa_type=String(21))

    document_id: DocumentId = Field(sa_type=String(21), foreign_key="documents.id", ondelete="CASCADE")

    parent_id: BlockId | None = Field(default=None, sa_type=String(21))
    """The containing block, or ``None`` for a top-level block."""

    type: BlockType = Field(sa_type=_choice(BlockType, "type"))

    position: int
    """Zero-based order among the block's siblings."""

    source_location: dict[str, Any] = Field(default_factory=dict, sa_type=JSON)
    """Where the block comes from in the source, in a format-specific shape (e.g. a page and box, or lines)."""

    assets: list[dict[str, Any]] = Field(default_factory=list, sa_type=JSON)
    """References to the block's binary content (e.g. images) kept in document storage, in order.

    Only references: the content itself is never stored in the database.
    """

    heading: str | None = Field(default=None, sa_type=Text)
    """A section's heading text, established when the document is parsed (ADR 0014): projected from the source as an
    FEU's text is (``TextProjector.project``), so ``""`` for a section whose heading is empty. ``None`` when it is not
    known (a section of a document parsed before headings were stored, whose source could not be read since), and for
    every block that is not a section (the database guarantees it). The one block content stored: the rest is read
    from the source when needed.
    """


class UnitConfigRecord(SQLModel, table=True):
    """The one ``UnitConfig`` a document's FEUs were generated by."""

    __tablename__ = "unit_configs"

    document_id: DocumentId = Field(
        primary_key=True, sa_type=String(21), foreign_key="documents.id", ondelete="CASCADE"
    )

    config: dict[str, Any] = Field(sa_type=JSON)
    """The config, as ``UnitConfig.to_dict`` gives it."""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class UnitRecord(SQLModel, table=True):
    """One FEU of a document, as generated when it was ingested (``units.EmbeddingUnit``): its text, its
    metadata and the source spans it is made of. The database guarantees that its document exists and
    that a document has one unit per position."""

    __tablename__ = "units"
    __table_args__ = (
        UniqueConstraint("document_id", "position"),
        CheckConstraint("position >= 0", name="position_not_negative"),
    )

    id: UnitId = Field(primary_key=True, sa_type=String(21))
    """``EmbeddingUnit.id``: derived from the document and the spans."""

    document_id: DocumentId = Field(sa_type=String(21), foreign_key="documents.id", ondelete="CASCADE")

    position: int
    """0-based, in document order among the document's units."""

    text: str = Field(sa_type=Text)

    kind: str = Field(sa_type=String(16))
    """``UnitKind``: ``block``, ``packed`` or ``split``."""

    tokens: int

    section_ids: list[str] = Field(default_factory=list, sa_type=JSON)
    """The unit's scope and the sections containing it, outermost first."""

    spans: list[list[Any]] = Field(default_factory=list, sa_type=JSON)
    """Each span as ``[block_id, start, end, [page, ...]]``, in order."""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class EmbeddingSpecRecord(SQLModel, table=True):
    """An ``EmbeddingSpec`` that stored vectors were made with, kept once for all its vectors."""

    __tablename__ = "embedding_specs"

    id: SpecId = Field(primary_key=True, sa_type=String(21))
    """The spec's own ID (``EmbeddingSpec.id``), a digest of ``spec``."""

    spec: dict[str, Any] = Field(sa_type=JSON)
    """The whole spec, as ``EmbeddingSpec.to_dict`` gives it."""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class UnitEmbeddingRecord(SQLModel, table=True):
    """The vector of one embedding unit (FEU), made under one spec.

    The unit is one of the document's stored units (``UnitRecord``), identified by its ID and its
    position among its document's units. The database guarantees that the spec and the
    document exist, and that a document has one vector per position under a spec.
    """

    __tablename__ = "unit_embeddings"
    __table_args__ = (
        UniqueConstraint("spec_id", "document_id", "position"),
        Index("ix_unit_embeddings_document_id_spec_id", "document_id", "spec_id"),
        CheckConstraint("position >= 0", name="position_not_negative"),
    )

    spec_id: SpecId = Field(primary_key=True, sa_type=String(21), foreign_key="embedding_specs.id")

    unit_id: UnitId = Field(primary_key=True, sa_type=String(21))

    document_id: DocumentId = Field(sa_type=String(21), foreign_key="documents.id", ondelete="CASCADE")

    position: int
    """The unit's 0-based position among its document's units."""

    vector: bytes = Field(sa_type=LargeBinary)
    """The vector as little-endian 32-bit floats, ``dimensions`` of the spec's model."""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class Collection(SQLModel, table=True):
    """A named set of documents: the scope of retrieval. It refers to its documents, copying nothing of
    theirs, and is not tied to an embedding model."""

    __tablename__ = "collections"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="name_not_blank"),
        # Pages of collections are the default collection first, then newest first (created_at, then id,
        # descending): read backwards, this gives that order.
        Index("ix_collections_is_default_created_at_id", "is_default", "created_at", "id"),
        # At most one default collection; the migration that introduced it creates it, so every library has one.
        Index(
            "ux_collections_default",
            "is_default",
            unique=True,
            sqlite_where=text("is_default"),
            postgresql_where=text("is_default"),
        ),
    )

    id: YadaId = Field(default_factory=new_id, primary_key=True, sa_type=String(21))

    name: str = Field(sa_type=Text)
    """A label for people; not unique (collections are identified by ID, like documents)."""

    is_default: bool = Field(default=False)
    """Whether this is the library's default collection: every document is added to it when it first becomes ready
    (``Document.default_admitted_at``). It can be renamed and its documents removed, but not deleted. Identified by
    this designation, never by its name."""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class CollectionDocument(SQLModel, table=True):
    """A document's membership of a collection. A document may be in any number of collections.

    The database guarantees that both exist; deleting either removes the membership, never the other.
    """

    __tablename__ = "collection_documents"
    # A collection's documents, the most recently added first (added_at, then document_id, descending): read
    # backwards, this gives a page of them without sorting.
    __table_args__ = (
        Index("ix_collection_documents_collection_id_added_at", "collection_id", "added_at", "document_id"),
    )

    collection_id: CollectionId = Field(
        primary_key=True, sa_type=String(21), foreign_key="collections.id", ondelete="CASCADE"
    )

    document_id: DocumentId = Field(
        primary_key=True, sa_type=String(21), foreign_key="documents.id", ondelete="CASCADE", index=True
    )

    added_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class TitleSource(StrEnum):
    """Where a session's title came from: a manual title is never replaced automatically."""

    SEQUENTIAL = "sequential"
    """``Session N``, given at creation from the session's number."""
    GENERATED = "generated"
    """Written from the session's first question (only while the title was still sequential)."""
    MANUAL = "manual"
    """Given by a person: it always wins."""


class AgentSession(SQLModel, table=True):
    """An investigation of one collection: a conversation of turns, each a question the agent answers.

    Everything the session did is in its events (``SessionEvent``); this row holds what the session is about (its
    collection, fixed), what it is called (its number, never reused, and its title), when it was last active, and
    who may write to it now. The lease is the session's lock: a process works on a session only while it holds an
    unexpired lease, renewed with every event it records. A collection cannot be deleted while it has sessions.
    """

    __tablename__ = "sessions"
    __table_args__ = (Index("ix_sessions_last_active_at_id", "last_active_at", "id"),)

    id: SessionId = Field(default_factory=new_id, primary_key=True, sa_type=String(21))

    collection_id: CollectionId = Field(
        sa_type=String(21), foreign_key="collections.id", ondelete="RESTRICT", index=True
    )

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)

    number: int = Field(unique=True)
    """The session's place in the order sessions were created (1, 2, …): never reused, even once it is deleted
    (``SessionNumbers``)."""

    title: str = Field(sa_type=Text)
    """What the session is called: ``Session N`` at first (``title_source``)."""

    title_source: TitleSource = Field(default=TitleSource.SEQUENTIAL, sa_type=_choice(TitleSource, "title_source"))

    last_active_at: datetime = Field(sa_type=UTCDateTime)
    """When the session was created, or a question or a resume of it was last accepted: sessions are listed most
    recently active first. Reading or renaming it is not activity."""

    lease_owner: str | None = Field(default=None, sa_type=String(21))
    """Who holds the session's lease (a random token per run), if anyone."""

    lease_expires_at: datetime | None = Field(default=None, sa_type=UTCDateTime)


class SessionNumbers(SQLModel, table=True):
    """The last session number given (one row): the next session is numbered after it, so a number is never given
    twice, even after its session is deleted."""

    __tablename__ = "session_numbers"

    id: int = Field(default=1, primary_key=True)
    last: int = 0


class SessionEvent(SQLModel, table=True):
    """One event of a session's log (``yada.agent.events``), in order: the authoritative record.

    Events are only ever appended. Turns, findings, reference keys and the model's context are all
    derived from them.
    """

    __tablename__ = "session_events"

    session_id: SessionId = Field(primary_key=True, sa_type=String(21), foreign_key="sessions.id", ondelete="CASCADE")

    position: int = Field(primary_key=True)
    """0-based, consecutive within the session."""

    turn: int
    """The 1-based turn the event belongs to."""

    kind: str = Field(sa_type=Text)
    """The event's type (as in its payload), for reading the log by eye."""

    payload: dict[str, Any] = Field(sa_type=JSON)
    """The event as ``yada.agent.events.to_json`` gives it."""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class SessionRun(SQLModel, table=True):
    """One run of a session's turn (an execution attempt: its start, or a resume) and the configuration it was built
    with (``yada.run_configuration``; product decision of 2026-12-05). Kept apart from the event log, which it never
    changes: the log's events, and so the keys (``E#``) and context derived from it, are exactly as without it.

    Written once, as the run begins, and never changed. An attempt that ends before recording any event leaves its row
    too, so several attempts of a turn may begin at the same ``first_event``."""

    __tablename__ = "session_runs"

    session_id: SessionId = Field(primary_key=True, sa_type=String(21), foreign_key="sessions.id", ondelete="CASCADE")

    turn: int = Field(primary_key=True)
    """The 1-based turn the run belongs to."""

    attempt: int = Field(primary_key=True)
    """The run's place among its turn's runs: 1 for its start, then 2, 3, … for each resume."""

    started_at: datetime = Field(sa_type=UTCDateTime)

    first_event: int
    """How many events the session's log held when the run began: the position its first event takes, if it records
    any."""

    investigator: dict[str, Any] = Field(sa_type=JSON)
    """The investigator's configuration snapshot (``run_configuration.investigator_snapshot``)."""

    curator: dict[str, Any] = Field(sa_type=JSON)
    """The curator's configuration snapshot (``run_configuration.curator_snapshot``)."""


class ModelPreferences(SQLModel, table=True):
    """The investigator and the curator a person last chose (one row; product decision of 2026-12-05), by model
    profile name, kept as soon as they are chosen. Not a default: a selection remembered across conversations and
    restarts."""

    __tablename__ = "model_preferences"

    id: int = Field(default=1, primary_key=True)
    investigator: str | None = Field(default=None, sa_type=Text)
    curator: str | None = Field(default=None, sa_type=Text)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class DocumentEvent(SQLModel, table=True):
    """One event of a document's processing log (``yada.ingestion_events``), in order, as ``SessionEvent`` is for
    sessions. Events are only ever appended. They describe execution (progress and outcomes); the stored blocks,
    units and embeddings stay authoritative for which stages are complete.
    """

    __tablename__ = "document_events"

    document_id: DocumentId = Field(
        primary_key=True, sa_type=String(21), foreign_key="documents.id", ondelete="CASCADE"
    )

    position: int = Field(primary_key=True)
    """0-based, consecutive within the document."""

    kind: str = Field(sa_type=Text)
    """The event's type (as in its payload), for reading the log by eye."""

    payload: dict[str, Any] = Field(sa_type=JSON)
    """The event as ``yada.ingestion_events.to_json`` gives it."""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class JobStatus(StrEnum):
    """Where a background job is in its execution."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    """Stopped on request before it started: it never ran."""


class Job(SQLModel, table=True):
    """A background job (``yada.jobs``): an operation on a resource, and its execution status. Domain-agnostic: the
    resource is named, not referenced (no foreign key), and the operation's progress is the service's own business.
    """

    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_status_created_at", "status", "created_at"),
        Index("ix_jobs_resource", "resource_type", "resource_id"),
    )

    id: YadaId = Field(default_factory=new_id, primary_key=True, sa_type=String(21))

    operation: str = Field(sa_type=String(64))
    """What to do, e.g. ``ingest``; the executor resolves it."""

    resource_type: str = Field(sa_type=String(32))
    """What kind of thing the operation acts on, e.g. ``document``."""

    resource_id: str = Field(sa_type=String(21))

    input: dict[str, Any] = Field(default_factory=dict, sa_type=JSON)
    """Operation-specific input beyond the resource (empty when the resource is all the operation needs)."""

    status: JobStatus = Field(default=JobStatus.QUEUED, sa_type=_choice(JobStatus, "job_status"))

    error: str | None = Field(default=None, sa_type=Text)
    """Why a failed job failed."""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)

    started_at: datetime | None = Field(default=None, sa_type=UTCDateTime)

    finished_at: datetime | None = Field(default=None, sa_type=UTCDateTime)

    stop_requested_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    """When it was asked to stop: a queued job is cancelled then; a running one stops where its operation can."""

    phase: str | None = Field(default=None, sa_type=String(16))
    """While it runs, what it is doing now, as its operation records it (an investigation: ``model``, ``curating``
    or ``tool``); ``None`` between phases, when not recorded, and once it is no longer running (cleared with its
    status)."""

    phase_started_at: datetime | None = Field(default=None, sa_type=UTCDateTime)

    phase_detail: dict[str, Any] | None = Field(default=None, sa_type=JSON)
    """What the phase concerns, curated by its operation (for a tool: its action, and a search's query or a read's
    page), never raw arguments."""
