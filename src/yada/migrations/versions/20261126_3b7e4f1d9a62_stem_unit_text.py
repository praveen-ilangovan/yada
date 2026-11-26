"""stem unit text: a second FTS5 index of the stored units' stemmed terms, and term lists for fuzzy matching

Revision ID: 3b7e4f1d9a62
Revises: 8f3d2a6c1b90
Create Date: 2026-11-26 15:00:00.000000

Adds ``units_fts_stem`` (each unit's Porter-stemmed terms), the ``fts5vocab`` tables listing both indexes' terms
(``units_fts_vocab``, ``units_fts_stem_vocab``), and has the delete trigger drop a document's rows from both indexes.
Then rebuilds both indexes from the stored units. SQLite only, like the index it extends.
"""

from collections.abc import Sequence

from alembic import op

from yada.providers.search.fts5 import rebuild

revision: str = "3b7e4f1d9a62"
down_revision: str | Sequence[str] | None = "8f3d2a6c1b90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name != "sqlite":
        return
    op.execute(
        "CREATE VIRTUAL TABLE units_fts_stem USING fts5("
        "unit_id UNINDEXED, document_id UNINDEXED, text, tokenize = 'unicode61 remove_diacritics 2')"
    )
    op.execute("CREATE VIRTUAL TABLE units_fts_vocab USING fts5vocab('units_fts', 'row')")
    op.execute("CREATE VIRTUAL TABLE units_fts_stem_vocab USING fts5vocab('units_fts_stem', 'row')")
    op.execute("DROP TRIGGER units_fts_delete")
    op.execute(
        "CREATE TRIGGER units_fts_delete AFTER DELETE ON unit_configs BEGIN "
        "DELETE FROM units_fts WHERE document_id = old.document_id; "
        "DELETE FROM units_fts_stem WHERE document_id = old.document_id; END"
    )
    rebuild(connection)


def downgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        return
    op.execute("DROP TRIGGER units_fts_delete")
    op.execute(
        "CREATE TRIGGER units_fts_delete AFTER DELETE ON unit_configs BEGIN "
        "DELETE FROM units_fts WHERE document_id = old.document_id; END"
    )
    op.execute("DROP TABLE units_fts_stem_vocab")
    op.execute("DROP TABLE units_fts_vocab")
    op.execute("DROP TABLE units_fts_stem")
