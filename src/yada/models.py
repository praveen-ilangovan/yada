"""YADA's database tables, as SQLModel classes.

Tables are created and changed only by Alembic migrations. Choice columns are
stored as text with a CHECK constraint, not as database-native enum types, so
adding a choice is a simple migration on SQLite and PostgreSQL alike.
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Enum, ForeignKeyConstraint, Index, String, Text, UniqueConstraint, text
from sqlmodel import Field, SQLModel

from yada.database import NAMING_CONVENTION, UTCDateTime
from yada.ids import BlockId, DocumentId, YadaId, new_id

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
