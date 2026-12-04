"""store document page counts: a document keeps how many pages its source has (``page_count``), as its parser
counted them (ADR 0014); ``NULL`` for a format without pages.

The column is added empty: existing documents' page counts are filled from their sources by a one-off script, not by
this migration (which reads no documents).

Revision ID: a6d2f9c4e1b8
Revises: e8a3c5f1b7d2
Create Date: 2026-12-04 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a6d2f9c4e1b8"
down_revision: str | Sequence[str] | None = "e8a3c5f1b7d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.add_column(sa.Column("page_count", sa.Integer(), nullable=True))
        batch_op.create_check_constraint("page_count_not_negative", "page_count IS NULL OR page_count >= 0")


def downgrade() -> None:
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.drop_constraint("page_count_not_negative", type_="check")
        batch_op.drop_column("page_count")
