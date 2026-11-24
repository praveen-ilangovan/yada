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

    id: YadaId = Field(default_factory=new_id, primary_key=True, sa_type=String(21))
    """The document's ID."""

    storage_id: YadaId = Field(sa_type=String(21))
    """Storage ID of the document's stored source; an identity independent of ``id``."""

    source_type: SourceType = Field(sa_type=_choice(SourceType, "source_type"))

    location: str = Field(sa_type=Text)
    """Where the document came from, as the user gave it; for ``file``, the original file path."""

    file_type: FileType = Field(sa_type=_choice(FileType, "file_type"))

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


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

    Units are derived, not stored: a unit is identified by its ID (``EmbeddingUnit.id``) and
    its position among its document's units. The database guarantees that the spec and the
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
    __table_args__ = (CheckConstraint("length(trim(name)) > 0", name="name_not_blank"),)

    id: YadaId = Field(default_factory=new_id, primary_key=True, sa_type=String(21))

    name: str = Field(sa_type=Text)
    """A label for people; not unique (collections are identified by ID, like documents)."""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class CollectionDocument(SQLModel, table=True):
    """A document's membership of a collection. A document may be in any number of collections.

    The database guarantees that both exist; deleting either removes the membership, never the other.
    """

    __tablename__ = "collection_documents"

    collection_id: CollectionId = Field(
        primary_key=True, sa_type=String(21), foreign_key="collections.id", ondelete="CASCADE"
    )

    document_id: DocumentId = Field(
        primary_key=True, sa_type=String(21), foreign_key="documents.id", ondelete="CASCADE", index=True
    )

    added_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)


class AgentSession(SQLModel, table=True):
    """An investigation of one collection: a conversation of turns, each a question the agent answers.

    Everything the session did is in its events (``SessionEvent``); this row holds only what the session
    is about (its collection, fixed) and who may write to it now. The lease is the session's lock: a
    process works on a session only while it holds an unexpired lease, renewed with every event it
    records. A collection cannot be deleted while it has sessions.
    """

    __tablename__ = "sessions"

    id: SessionId = Field(default_factory=new_id, primary_key=True, sa_type=String(21))

    collection_id: CollectionId = Field(
        sa_type=String(21), foreign_key="collections.id", ondelete="RESTRICT", index=True
    )

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=UTCDateTime)

    lease_owner: str | None = Field(default=None, sa_type=String(21))
    """Who holds the session's lease (a random token per run), if anyone."""

    lease_expires_at: datetime | None = Field(default=None, sa_type=UTCDateTime)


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
