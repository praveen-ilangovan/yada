"""Alembic environment: migrates the database named by YADA's settings."""

from logging.config import fileConfig

from alembic import context
from sqlmodel import SQLModel

from yada.database import create_db_engine
from yada.settings import Settings

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Import model modules here as they are added, so autogenerate sees their tables.
target_metadata = SQLModel.metadata


def run_migrations_offline() -> None:
    """Emit SQL to stdout instead of applying it."""
    context.configure(
        url=Settings().database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_db_engine(Settings())
    with engine.connect() as connection:
        # Batch mode lets SQLite, which has limited ALTER TABLE, apply column and constraint changes.
        context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
