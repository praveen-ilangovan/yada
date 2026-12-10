"""record a running job's current phase: ``jobs.phase`` (``model``, ``curating`` or ``tool``), ``phase_started_at``
and ``phase_detail`` (for a tool: its action from the activity's vocabulary, and a search's query or a read's page;
never its other arguments). Transient execution metadata, apart from a session's event log (which is unchanged):
set by the run that owns the job and the session's lease, cleared when the job leaves ``running``. Nothing is filled
for existing jobs: they show no phase.

Revision ID: a7d3e9c1b5f8
Revises: c8e2f5a1d7b4
Create Date: 2026-12-10 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7d3e9c1b5f8"
down_revision: str | Sequence[str] | None = "c8e2f5a1d7b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.add_column(sa.Column("phase", sa.String(16), nullable=True))
        batch_op.add_column(sa.Column("phase_started_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("phase_detail", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.drop_column("phase_detail")
        batch_op.drop_column("phase_started_at")
        batch_op.drop_column("phase")
