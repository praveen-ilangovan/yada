"""Database access: the engine for the configured database (SQLite by default, or PostgreSQL).

Models are SQLModel classes; their tables are created and changed only by Alembic
migrations (``src/yada/migrations``), never by ``SQLModel.metadata.create_all``.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import DateTime, Engine, TypeDecorator, event
from sqlalchemy.engine import make_url
from sqlmodel import Session, create_engine

from yada.settings import Settings

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}
"""Predictable constraint names, which migrations need to alter constraints (SQLite batch mode in particular)."""


class UTCDateTime(TypeDecorator[datetime]):
    """A timestamp that is always timezone-aware UTC in Python, on SQLite as well as PostgreSQL.

    SQLite has no timezone support and would otherwise return naive datetimes.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("timestamps must be timezone-aware")
        return None if value is None else value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def create_db_engine(settings: Settings) -> Engine:
    """An engine for ``settings.database_url``. Nothing is connected until the engine is used.

    For SQLite, the database's directory is created if needed, and every connection turns on foreign keys, which
    SQLite otherwise ignores, write-ahead logging (WAL), so readers (the API) and the writer (the worker or the CLI)
    do not block each other, and a busy timeout, so a writer waits for another instead of failing at once.
    PostgreSQL needs none of these.
    """
    url = make_url(settings.database_url)
    engine = create_engine(url)
    if url.get_backend_name() == "sqlite":
        if url.database:  # validated by Settings: an absolute file path
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)
        event.listen(engine, "connect", _configure_sqlite)
    return engine


SQLITE_BUSY_TIMEOUT_MS = 30_000
"""How long a SQLite connection waits for another's write to finish before "database is locked"."""


def _configure_sqlite(dbapi_connection: Any, _record: Any) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.execute(f"PRAGMA busy_timeout = {SQLITE_BUSY_TIMEOUT_MS}")
    cursor.execute("PRAGMA journal_mode = WAL")  # stored in the database file; repeating it is harmless
    cursor.close()


@contextmanager
def read_transaction(engine: Engine) -> Iterator[Session]:
    """A session whose reads all see the same state of the database, e.g. a page and its total count; it writes
    nothing.

    Python's SQLite driver starts no transaction for reads, so each SELECT would otherwise see the latest commit: a
    write between two reads would show in one and not the other. Here an explicit BEGIN holds one snapshot until the
    session ends. On another database (PostgreSQL), the transaction is REPEATABLE READ, for the same reason.
    Instances read here remain readable afterwards.
    """
    with engine.connect() as connection:
        if connection.dialect.name == "sqlite":
            connection.exec_driver_sql("BEGIN")
        else:
            connection = connection.execution_options(isolation_level="REPEATABLE READ")
        with Session(bind=connection) as session:
            yield session
        # Leaving the connection rolls the read transaction back; the session is closed without expiring its
        # instances, so they keep their loaded values.


SQL_MANAGED_TABLES = ("units_fts",)
"""Tables the migrations make in SQL and no model describes: the lexical index (FTS5) and its own tables."""


def include_object(item: Any, name: str | None, type_: str, reflected: bool, compare_to: Any) -> bool:
    """Whether Alembic compares ``item`` with the models: not the tables made in SQL alone (``SQL_MANAGED_TABLES``)."""
    return not (type_ == "table" and name is not None and name.startswith(SQL_MANAGED_TABLES))
