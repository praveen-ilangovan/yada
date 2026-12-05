"""record session runs: each run of a session's turn (its start, or a resume) records the investigator and curator
configuration it was built with, in a table of its own (``session_runs``), apart from the event log (product decision
of 2026-12-05). The table is created empty: earlier runs were not recorded.

Revision ID: e2c7a9f4b6d1
Revises: d5a9e2c7f4b1
Create Date: 2026-12-05 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e2c7a9f4b6d1"
down_revision: str | Sequence[str] | None = "d5a9e2c7f4b1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "session_runs",
        sa.Column("session_id", sa.String(length=21), nullable=False),
        sa.Column("turn", sa.Integer(), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("first_event", sa.Integer(), nullable=False),
        sa.Column("investigator", sa.JSON(), nullable=False),
        sa.Column("curator", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"], ["sessions.id"], name=op.f("fk_session_runs_session_id_sessions"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("session_id", "turn", "attempt", name=op.f("pk_session_runs")),
    )


def downgrade() -> None:
    op.drop_table("session_runs")
