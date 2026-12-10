"""The migration that gives an existing library its default collection: created by designation, never by name,
holding every document ready then (each marked as admitted), keeping the other collections and their memberships."""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from yada.settings import PROJECT_ROOT

BEFORE = "f6b1d8a3c2e7"
WHEN = "'2026-12-01 10:00:00.000000'"


def test_an_existing_library_gets_a_default_collection_of_its_ready_documents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    url = f"sqlite:///{tmp_path / 'old.db'}"
    monkeypatch.setenv("YADA_DATABASE_URL", url)
    config = Config(PROJECT_ROOT / "alembic.ini")
    command.upgrade(config, BEFORE)
    engine = create_engine(url)
    with engine.begin() as connection:
        for document_id in ("ready", "parsed", "stored"):
            connection.execute(
                text(
                    f"INSERT INTO documents (id, storage_id, source_type, location, file_type, created_at) "
                    f"VALUES ('{document_id}', 's-{document_id}', 'file', '/x/{document_id}.md', 'md', {WHEN})"
                )
            )
        for document_id in ("ready", "parsed"):  # both parsed; only "ready" embedded
            connection.execute(
                text(
                    f"INSERT INTO blocks (id, document_id, type, position, source_location, assets) "
                    f"VALUES ('b-{document_id}', '{document_id}', 'body', 0, '{{}}', '[]')"
                )
            )
        connection.execute(text(f"INSERT INTO embedding_specs VALUES ('spec', '{{}}', {WHEN})"))
        connection.execute(text(f"INSERT INTO unit_embeddings VALUES ('spec', 'u1', 'ready', 0, x'00', {WHEN})"))
        # A collection already named like the default: it stays an ordinary collection, with its members.
        connection.execute(text(f"INSERT INTO collections (id, name, created_at) VALUES ('mine', 'All docs', {WHEN})"))
        connection.execute(text(f"INSERT INTO collection_documents VALUES ('mine', 'parsed', {WHEN})"))

    command.upgrade(config, "head")

    with engine.connect() as connection:
        collections = connection.execute(text("SELECT id, name, is_default FROM collections ORDER BY id")).fetchall()
        defaults = [c for c in collections if c.is_default]
        assert len(defaults) == 1 and defaults[0].id != "mine" and defaults[0].name == "All docs"
        assert ("mine", "All docs", 0) in [tuple(c) for c in collections]  # kept, not made the default
        members = connection.execute(
            text("SELECT collection_id, document_id FROM collection_documents ORDER BY collection_id, document_id")
        ).fetchall()
        assert sorted(tuple(m) for m in members) == sorted([(defaults[0].id, "ready"), ("mine", "parsed")])
        admitted: dict[str, int] = dict(
            connection.execute(text("SELECT id, default_admitted_at IS NOT NULL FROM documents")).fetchall()
        )
        assert admitted == {"ready": 1, "parsed": 0, "stored": 0}  # the others join it once they become ready

    command.downgrade(config, BEFORE)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT id FROM collections")).scalars().all() == ["mine"]
        assert connection.execute(text("SELECT collection_id FROM collection_documents")).scalars().all() == ["mine"]
    engine.dispose()
