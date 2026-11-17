"""Database access: the engine for the configured database (SQLite by default, or PostgreSQL).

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
    """An engine for ``settings.database_url``. Nothing is connected until the engine is used.

    For SQLite, the database's directory is created if needed, and every connection
    turns on foreign keys, which SQLite otherwise ignores. PostgreSQL needs neither.
    """
    url = make_url(settings.database_url)
    engine = create_engine(url)
    if url.get_backend_name() == "sqlite":
        if url.database:  # validated by Settings: an absolute file path
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _record: Any) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()
