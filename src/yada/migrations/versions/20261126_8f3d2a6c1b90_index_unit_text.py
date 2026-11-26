"""index unit text: an FTS5 index of the stored units' normalised text, for lexical search

Revision ID: 8f3d2a6c1b90
Revises: 5c1e9a7b2d44
Create Date: 2026-11-26 12:00:00.000000

Creates ``units_fts`` (FTS5, ``unicode61`` without diacritics) and the trigger that drops a document's rows when its
units are deleted (``unit_configs``, one per document, goes with them), and indexes the units already stored. SQLite
only: other databases get no lexical index (and no lexical search).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from yada.lexical import normalise

revision: str = "8f3d2a6c1b90"
down_revision: str | Sequence[str] | None = "5c1e9a7b2d44"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name != "sqlite":
        return
    op.execute(
        "CREATE VIRTUAL TABLE units_fts USING fts5("
        "unit_id UNINDEXED, document_id UNINDEXED, text, tokenize = 'unicode61 remove_diacritics 2')"
    )
    op.execute(
        "CREATE TRIGGER units_fts_delete AFTER DELETE ON unit_configs BEGIN "
        "DELETE FROM units_fts WHERE document_id = old.document_id; END"
    )
    rows = connection.execute(sa.text("SELECT id, document_id, text FROM units")).fetchall()
    if rows:
        connection.execute(
            sa.text("INSERT INTO units_fts (unit_id, document_id, text) VALUES (:unit_id, :document_id, :text)"),
            [{"unit_id": u, "document_id": d, "text": normalise(t)} for u, d, t in rows],
        )


def downgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        return
    op.execute("DROP TRIGGER IF EXISTS units_fts_delete")
    op.execute("DROP TABLE IF EXISTS units_fts")
