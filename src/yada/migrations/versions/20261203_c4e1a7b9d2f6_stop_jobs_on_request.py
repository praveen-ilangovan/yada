"""stop jobs on request: a job records when it was asked to stop (``stop_requested_at``), and one stopped before it
started is ``cancelled`` (kept, never run).

Revision ID: c4e1a7b9d2f6
Revises: 7d41c2a9e5b3
Create Date: 2026-12-03 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4e1a7b9d2f6"
down_revision: str | Sequence[str] | None = "7d41c2a9e5b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BEFORE = ("queued", "running", "succeeded", "failed")
AFTER = (*BEFORE, "cancelled")


def _status(values: tuple[str, ...]) -> sa.Enum:
    return sa.Enum(*values, name="job_status", native_enum=False, create_constraint=True, length=16)


def upgrade() -> None:
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.add_column(sa.Column("stop_requested_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.drop_constraint("job_status", type_="check")
        batch_op.alter_column("status", existing_type=_status(BEFORE), type_=_status(AFTER), existing_nullable=False)


def downgrade() -> None:
    jobs = sa.table("jobs", sa.column("status", sa.String(16)), sa.column("error", sa.Text()))
    op.execute(  # a cancelled job, in the statuses before: one that failed, never having run
        jobs.update().where(jobs.c.status == "cancelled").values(status="failed", error="stopped before it started")
    )
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.drop_constraint("job_status", type_="check")
        batch_op.alter_column("status", existing_type=_status(AFTER), type_=_status(BEFORE), existing_nullable=False)
        batch_op.drop_column("stop_requested_at")
