"""YADA's database tables, as SQLModel classes.

Tables are created and changed only by Alembic migrations. Choice columns are
stored as text with a CHECK constraint, not as database-native enum types, so
adding a choice is a simple migration on SQLite and PostgreSQL alike.
"""

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Enum, String, Text
from sqlmodel import Field, SQLModel

from yada.database import NAMING_CONVENTION, UTCDateTime
from yada.ids import YadaId, new_id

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
