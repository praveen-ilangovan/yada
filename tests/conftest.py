"""Fixtures shared across test modules."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine

from yada.database import create_db_engine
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
