"""index collections and their documents for pages: collections newest first, and a collection's documents the
most recently added first; read backwards, each index gives its order without sorting (ADR 0009).

Revision ID: 92e8b0c7863d
Revises: f2bfe63b00c2
Create Date: 2026-12-01 21:49:36.139686
"""

from collections.abc import Sequence

from alembic import op

revision: str = "92e8b0c7863d"
down_revision: str | Sequence[str] | None = "f2bfe63b00c2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("collection_documents", schema=None) as batch_op:
        batch_op.create_index(
            "ix_collection_documents_collection_id_added_at", ["collection_id", "added_at", "document_id"], unique=False
        )

    with op.batch_alter_table("collections", schema=None) as batch_op:
        batch_op.create_index("ix_collections_created_at_id", ["created_at", "id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("collections", schema=None) as batch_op:
        batch_op.drop_index("ix_collections_created_at_id")

    with op.batch_alter_table("collection_documents", schema=None) as batch_op:
        batch_op.drop_index("ix_collection_documents_collection_id_added_at")
