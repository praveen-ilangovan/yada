"""Database access: the engine for the configured database.

Models are SQLModel classes; their tables are created and changed only by Alembic
migrations (``src/yada/migrations``), never by ``SQLModel.metadata.create_all``.
"""

from pathlib import Path
from typing import Any

from sqlalchemy import Engine, event
from sqlalchemy.engine import make_url
from sqlmodel import create_engine

from yada.settings import Settings


def create_db_engine(settings: Settings) -> Engine:
    """An engine for ``settings.database_url``, creating the database's directory if needed.

    SQLite enforces foreign keys only when asked, so every connection turns them on.
    """
    database = make_url(settings.database_url).database
    if database:  # validated by Settings: an absolute file path
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(settings.database_url)
    event.listen(engine, "connect", _enable_foreign_keys)
    return engine


def _enable_foreign_keys(dbapi_connection: Any, _record: Any) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()
