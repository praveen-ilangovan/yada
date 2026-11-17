"""Database infrastructure: our engine setup and the Alembic environment."""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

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
