"""record ingestion provenance: a document keeps its stored original's SHA-256 and size (``sha256``, ``byte_size``),
computed while it is stored, and what produced its blocks (``parse_provenance``: YADA, Python, the parser's rules
version and libraries, the PDF layout model), recorded when it is parsed (ADR 0016).

The columns are added empty, and this migration reads no documents. Existing documents keep ``NULL``. Their SHA-256
and size can be filled from the stored originals with the backfill deferred to T6.6. Their parse provenance is unknown
for good: past parses cannot be reconstructed.

Revision ID: d5a9e2c7f4b1
Revises: b3f8d1e6a2c9
Create Date: 2026-12-05 16:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d5a9e2c7f4b1"
down_revision: str | Sequence[str] | None = "b3f8d1e6a2c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.add_column(sa.Column("sha256", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("byte_size", sa.BigInteger(), nullable=True))
        batch_op.add_column(sa.Column("parse_provenance", sa.JSON(none_as_null=True), nullable=True))
        batch_op.create_check_constraint("byte_size_not_negative", "byte_size IS NULL OR byte_size >= 0")


def downgrade() -> None:
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.drop_constraint("byte_size_not_negative", type_="check")
        batch_op.drop_column("parse_provenance")
        batch_op.drop_column("byte_size")
        batch_op.drop_column("sha256")
