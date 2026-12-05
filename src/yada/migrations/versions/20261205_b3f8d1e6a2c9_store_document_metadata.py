"""store document metadata: a document keeps its own metadata as its source has it (``source_metadata``: PDF document
information, DOCX document properties, Markdown front matter), best-effort (ADR 0015); ``NULL`` until it is parsed.

The column is added empty: existing documents keep ``NULL`` (not recorded, unlike ``{}``, parsed with none) until they
are filled from their sources, which is left to the backfill deferred with T6.6, not done by this migration (which
reads no documents).

Revision ID: b3f8d1e6a2c9
Revises: a6d2f9c4e1b8
Create Date: 2026-12-05 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b3f8d1e6a2c9"
down_revision: str | Sequence[str] | None = "a6d2f9c4e1b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.add_column(sa.Column("source_metadata", sa.JSON(none_as_null=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.drop_column("source_metadata")
