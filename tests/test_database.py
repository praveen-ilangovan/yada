"""Database infrastructure: our engine setup and the Alembic environment."""

import os
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, event, inspect, text

from yada import database as database_module
from yada.database import create_db_engine
from yada.settings import PROJECT_ROOT, Settings


def test_engine_creates_the_database_directory_and_enforces_foreign_keys(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path / "new" / "data")

    engine = create_db_engine(settings)
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
    engine.dispose()

    assert (tmp_path / "new" / "data" / "yada.db").is_file()


def test_postgresql_engine_needs_no_local_setup(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path / "data", database_url="postgresql://yada@localhost/yada")

    engine = create_db_engine(settings)  # loads the driver; connects only when used

    assert engine.dialect.name == "postgresql"
    assert not (tmp_path / "data").exists()


def test_alembic_migrates_the_configured_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    database = tmp_path / "configured" / "yada.db"
    monkeypatch.setenv("YADA_DATABASE_URL", f"sqlite:///{database}")  # also overrides any project .env

    command.upgrade(Config(PROJECT_ROOT / "alembic.ini"), "head")

    engine = create_db_engine(Settings(_env_file=None, database_url=f"sqlite:///{database}"))
    assert "alembic_version" in inspect(engine).get_table_names()
    engine.dispose()


# --- migrating SQLite safely ---------------------------------------------------------------


def _migration_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Config]:
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    database = tmp_path / "yada.db"
    monkeypatch.setenv("YADA_DATABASE_URL", f"sqlite:///{database}")
    return database, Config(PROJECT_ROOT / "alembic.ini")


def _foreign_key_switches(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The foreign key PRAGMAs the migrations' connection is sent, in order (the engine the Alembic environment makes
    is watched)."""
    sent: list[str] = []
    make = database_module.create_db_engine

    def watched(settings: Settings) -> Engine:
        engine = make(settings)

        @event.listens_for(engine, "before_cursor_execute")
        def record(*arguments: Any) -> None:
            statement = arguments[2]
            if "foreign_keys =" in statement:
                sent.append(statement)

        return engine

    monkeypatch.setattr(database_module, "create_db_engine", watched)
    return sent


def test_migrating_sqlite_does_not_cascade_to_rows_and_enforces_foreign_keys_again_afterwards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, config = _migration_database(tmp_path, monkeypatch)
    sent = _foreign_key_switches(monkeypatch)

    command.upgrade(config, "head")

    assert sent == ["PRAGMA foreign_keys = OFF", "PRAGMA foreign_keys = ON"]


def test_a_migration_that_leaves_broken_foreign_keys_fails_and_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, config = _migration_database(tmp_path, monkeypatch)
    command.upgrade(config, "92e8b0c7863d")
    with sqlite3.connect(database) as connection:  # an event of no session (this connection enforces nothing)
        connection.execute(
            "insert into session_events (session_id, position, turn, kind, payload, created_at)"
            " values ('ghost', 0, 1, 'TurnStarted', '{}', '2026-11-24')"
        )
    sent = _foreign_key_switches(monkeypatch)

    with pytest.raises(Exception, match="breaks its foreign keys"):
        command.upgrade(config, "head")

    assert sent == ["PRAGMA foreign_keys = OFF", "PRAGMA foreign_keys = ON"]  # enforced again, though it failed
    with sqlite3.connect(database) as connection:  # all of it rolled back: as it was
        assert connection.execute("select version_num from alembic_version").fetchone() == ("92e8b0c7863d",)
        assert "session_numbers" not in {row[0] for row in connection.execute("select name from sqlite_master")}
        assert connection.execute("select count(*) from session_events").fetchone() == (1,)


def test_storing_headings_keeps_existing_blocks_with_their_headings_unknown_and_reverts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, config = _migration_database(tmp_path, monkeypatch)
    command.upgrade(config, "c4e1a7b9d2f6")
    with sqlite3.connect(database) as connection:
        connection.execute(
            "insert into documents (id, storage_id, source_type, location, file_type, created_at)"
            " values ('d', 's', 'file', '/a.md', 'md', '2026-12-01')"
        )
        connection.execute(
            "insert into blocks (id, document_id, parent_id, type, position, source_location, assets)"
            " values ('h', 'd', null, 'section', 0, '{}', '[]'), ('b', 'd', 'h', 'body', 0, '{}', '[]')"
        )

    command.upgrade(config, "e8a3c5f1b7d2")

    with sqlite3.connect(database) as connection:
        assert connection.execute("select id, heading from blocks order by id").fetchall() == [("b", None), ("h", None)]
        connection.execute("update blocks set heading = 'Introduction' where id = 'h'")
        with pytest.raises(sqlite3.IntegrityError, match="heading_only_on_sections"):
            connection.execute("update blocks set heading = 'Body' where id = 'b'")

    command.downgrade(config, "c4e1a7b9d2f6")

    with sqlite3.connect(database) as connection:
        assert connection.execute("select count(*) from blocks").fetchone() == (2,)
        assert "heading" not in {row[1] for row in connection.execute("pragma table_info(blocks)")}


def test_storing_page_counts_keeps_existing_documents_with_their_count_unknown_and_reverts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, config = _migration_database(tmp_path, monkeypatch)
    command.upgrade(config, "e8a3c5f1b7d2")
    with sqlite3.connect(database) as connection:
        connection.execute(
            "insert into documents (id, storage_id, source_type, location, file_type, created_at)"
            " values ('d', 's', 'file', '/a.pdf', 'pdf', '2026-12-01')"
        )

    command.upgrade(config, "a6d2f9c4e1b8")

    with sqlite3.connect(database) as connection:
        assert connection.execute("select id, page_count from documents").fetchall() == [("d", None)]
        connection.execute("update documents set page_count = 0 where id = 'd'")
        with pytest.raises(sqlite3.IntegrityError, match="page_count_not_negative"):
            connection.execute("update documents set page_count = -1 where id = 'd'")

    command.downgrade(config, "e8a3c5f1b7d2")

    with sqlite3.connect(database) as connection:
        assert connection.execute("select count(*) from documents").fetchone() == (1,)
        assert "page_count" not in {row[1] for row in connection.execute("pragma table_info(documents)")}


def test_storing_document_metadata_keeps_existing_documents_unrecorded_and_reverts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, config = _migration_database(tmp_path, monkeypatch)
    command.upgrade(config, "a6d2f9c4e1b8")
    with sqlite3.connect(database) as connection:
        connection.execute(
            "insert into documents (id, storage_id, source_type, location, file_type, created_at)"
            " values ('d', 's', 'file', '/a.md', 'md', '2026-12-01')"
        )

    command.upgrade(config, "b3f8d1e6a2c9")

    with sqlite3.connect(database) as connection:
        assert connection.execute("select id, source_metadata from documents").fetchall() == [("d", None)]

    command.downgrade(config, "a6d2f9c4e1b8")

    with sqlite3.connect(database) as connection:
        assert connection.execute("select count(*) from documents").fetchone() == (1,)
        assert "source_metadata" not in {row[1] for row in connection.execute("pragma table_info(documents)")}


def test_recording_provenance_keeps_existing_documents_unrecorded_and_reverts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, config = _migration_database(tmp_path, monkeypatch)
    command.upgrade(config, "b3f8d1e6a2c9")
    with sqlite3.connect(database) as connection:
        connection.execute(
            "insert into documents (id, storage_id, source_type, location, file_type, created_at)"
            " values ('d', 's', 'file', '/a.md', 'md', '2026-12-01')"
        )

    command.upgrade(config, "d5a9e2c7f4b1")

    with sqlite3.connect(database) as connection:
        row = connection.execute("select sha256, byte_size, parse_provenance from documents").fetchall()
        assert row == [(None, None, None)]
        with pytest.raises(sqlite3.IntegrityError, match="byte_size_not_negative"):
            connection.execute("update documents set byte_size = -1 where id = 'd'")

    command.downgrade(config, "b3f8d1e6a2c9")

    with sqlite3.connect(database) as connection:
        assert connection.execute("select count(*) from documents").fetchone() == (1,)
        columns = {row[1] for row in connection.execute("pragma table_info(documents)")}
        assert not columns & {"sha256", "byte_size", "parse_provenance"}


def test_recording_session_runs_adds_an_empty_table_and_reverts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, config = _migration_database(tmp_path, monkeypatch)
    command.upgrade(config, "d5a9e2c7f4b1")

    command.upgrade(config, "e2c7a9f4b6d1")

    with sqlite3.connect(database) as connection:
        columns = [row[1] for row in connection.execute("pragma table_info(session_runs)")]
        assert columns == ["session_id", "turn", "attempt", "started_at", "first_event", "investigator", "curator"]
        assert connection.execute("select count(*) from session_runs").fetchone() == (0,)

    command.downgrade(config, "d5a9e2c7f4b1")

    with sqlite3.connect(database) as connection:
        tables = {row[0] for row in connection.execute("select name from sqlite_master where type = 'table'")}
        assert "session_runs" not in tables


def test_remembering_model_preferences_adds_an_empty_table_and_reverts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, config = _migration_database(tmp_path, monkeypatch)
    command.upgrade(config, "e2c7a9f4b6d1")

    command.upgrade(config, "f6b1d8a3c2e7")

    with sqlite3.connect(database) as connection:
        columns = [row[1] for row in connection.execute("pragma table_info(model_preferences)")]
        assert columns == ["id", "investigator", "curator", "updated_at"]
        assert connection.execute("select count(*) from model_preferences").fetchone() == (0,)

    command.downgrade(config, "e2c7a9f4b6d1")

    with sqlite3.connect(database) as connection:
        tables = {row[0] for row in connection.execute("select name from sqlite_master where type = 'table'")}
        assert "model_preferences" not in tables
