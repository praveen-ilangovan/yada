"""index documents by creation time: lists of documents are newest first (created_at, then id, descending), and
read backwards this index gives that order, so a page is read without sorting the table (ADR 0008).

Revision ID: f2bfe63b00c2
Revises: 39bfde891cfc
Create Date: 2026-12-01 21:36:02.857982
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f2bfe63b00c2"
down_revision: str | Sequence[str] | None = "39bfde891cfc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.create_index("ix_documents_created_at_id", ["created_at", "id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.drop_index("ix_documents_created_at_id")
