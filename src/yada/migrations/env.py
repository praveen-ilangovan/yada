"""Alembic environment: migrates the database named by YADA's settings.

On SQLite, the migrations run in one transaction, with foreign keys not enforced (batch mode rebuilds a table to change
it, and dropping the old table would otherwise cascade to the rows that refer to it); they are checked once the
migrations have run, and any violation fails the migration and rolls all of it back. Enforcement is turned on again
whether the migrations succeed or fail. Nothing of this applies to other databases.
"""

from logging.config import fileConfig
from typing import Any, Literal

from alembic import context
from alembic.autogenerate.api import AutogenContext
from sqlalchemy import Connection
from sqlmodel import SQLModel

from yada import models  # noqa: F401  (registers the tables in SQLModel.metadata)
from yada.database import UTCDateTime, create_db_engine, include_object
from yada.settings import Settings

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = SQLModel.metadata


def render_item(type_: str, obj: Any, autogen_context: AutogenContext) -> str | Literal[False]:
    """Render YADA's own column types as plain SQLAlchemy types, so migrations never import YADA code."""
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    return False


def run_migrations_offline() -> None:
    """Emit SQL to stdout instead of applying it."""
    context.configure(
        url=Settings().database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_db_engine(Settings())
    sqlite = engine.dialect.name == "sqlite"
    try:
        with engine.connect() as connection:
            if sqlite:
                # Batch mode rebuilds a table (copy, drop, rename) to change it, as SQLite's ALTER TABLE cannot. With
                # foreign keys enforced, dropping the old table would cascade to the rows that refer to it (a session's
                # events). So they are not enforced while migrating, and are checked once the migrations are done:
                # any violation fails the migration, and rolls it back. Other databases alter tables in place:
                # nothing changes for them.
                _enforce_foreign_keys(connection, False)
            try:
                # Batch mode lets SQLite, which has limited ALTER TABLE, apply column and constraint changes.
                context.configure(
                    connection=connection,
                    target_metadata=target_metadata,
                    render_as_batch=True,
                    render_item=render_item,
                    include_object=include_object,
                    # SQLite: one transaction for every migration, as for other databases (``None``: the dialect's own).
                    transactional_ddl=True if sqlite else None,
                )
                with context.begin_transaction():
                    if sqlite:  # Python's sqlite3 begins one only before writing rows: begin it before any DDL
                        connection.exec_driver_sql("BEGIN")
                    context.run_migrations()
                    if sqlite:
                        violations = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                        if violations:
                            raise ForeignKeyViolationError(
                                f"the migrated database breaks its foreign keys: {violations[:10]}"
                            )
            finally:
                if sqlite:  # whether the migrations succeeded or failed
                    _enforce_foreign_keys(connection, True)
    finally:
        engine.dispose()


class ForeignKeyViolationError(Exception):
    """After migrating, rows refer to rows that do not exist (SQLite's ``PRAGMA foreign_key_check``)."""


def _enforce_foreign_keys(connection: Connection, enforced: bool) -> None:
    """Turn SQLite's foreign key enforcement on or off for ``connection``. SQLite takes this only outside a
    transaction, so any open one is ended first (rolled back: it holds nothing yet, or a migration that failed)."""
    if connection.in_transaction():
        connection.rollback()
    connection.exec_driver_sql(f"PRAGMA foreign_keys = {'ON' if enforced else 'OFF'}")
    connection.commit()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
