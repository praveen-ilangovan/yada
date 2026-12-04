"""store section headings: a section block keeps its heading text (``heading``), established when its document is
parsed (ADR 0014); only sections may have one.

The column is added empty: existing documents' headings are filled from their sources by a one-off script, not by
this migration (which reads no documents).

Revision ID: e8a3c5f1b7d2
Revises: c4e1a7b9d2f6
Create Date: 2026-12-04 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e8a3c5f1b7d2"
down_revision: str | Sequence[str] | None = "c4e1a7b9d2f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("blocks", schema=None) as batch_op:
        batch_op.add_column(sa.Column("heading", sa.Text(), nullable=True))
        batch_op.create_check_constraint("heading_only_on_sections", "heading IS NULL OR type = 'section'")


def downgrade() -> None:
    with op.batch_alter_table("blocks", schema=None) as batch_op:
        batch_op.drop_constraint("heading_only_on_sections", type_="check")
        batch_op.drop_column("heading")
