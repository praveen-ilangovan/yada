"""Database models against the migrated schema."""

import os
import re
from collections.abc import Iterator
from datetime import UTC
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel

from yada.database import create_db_engine
from yada.ids import new_id
from yada.models import Document, FileType, SourceType
from yada.settings import PROJECT_ROOT, Settings


@pytest.fixture
def engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    """An engine for a fresh database migrated to the latest revision."""
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    url = f"sqlite:///{tmp_path / 'yada.db'}"
    monkeypatch.setenv("YADA_DATABASE_URL", url)
    command.upgrade(Config(PROJECT_ROOT / "alembic.ini"), "head")
    engine = create_db_engine(Settings(_env_file=None, database_url=url))
    yield engine
    engine.dispose()


def test_migrations_match_the_models(engine: Engine) -> None:
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), SQLModel.metadata) == []


def test_document_round_trips(engine: Engine) -> None:
    storage_id = new_id()
    document = Document(
        storage_id=storage_id,
        source_type=SourceType.FILE,
        location="/home/ana/My Papers/acl.pdf",
        file_type=FileType.PDF,
    )
    with Session(engine) as session:
        session.add(document)
        session.commit()
        session.refresh(document)
        expected = document.model_dump()

    with Session(engine) as session:
        stored = session.get_one(Document, expected["id"])

    assert re.fullmatch(r"[0-9a-z]{21}", stored.id)
    assert stored.storage_id == storage_id != stored.id  # independent identities
    assert stored.model_dump() == expected
    assert stored.file_type is FileType.PDF
    assert stored.created_at.tzinfo is UTC


@pytest.mark.parametrize("column", ["file_type", "source_type"])
def test_database_rejects_unknown_choices(engine: Engine, column: str) -> None:
    values = {"id": "x", "storage_id": "y", "source_type": "file", "location": "/x", "file_type": "pdf", column: "txt"}
    with engine.begin() as connection, pytest.raises(IntegrityError, match=f"ck_documents_{column}"):
        connection.execute(
            text(
                "INSERT INTO documents (id, storage_id, source_type, location, file_type, created_at) "
                "VALUES (:id, :storage_id, :source_type, :location, :file_type, CURRENT_TIMESTAMP)"
            ),
            values,
        )
