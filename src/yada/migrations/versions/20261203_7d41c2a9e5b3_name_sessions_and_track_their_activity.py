"""name sessions and track their activity: every session gets a number (never reused: ``session_numbers`` keeps the
last one given), a title (``Session N`` at first, and where it came from) and the time it was last active, by which
sessions are listed. Existing sessions are numbered in the order they were created, titled ``Session N``, and were last
active at their last event (or their creation, if they have none).

Revision ID: 7d41c2a9e5b3
Revises: 92e8b0c7863d
Create Date: 2026-12-03 09:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7d41c2a9e5b3"
down_revision: str | Sequence[str] | None = "92e8b0c7863d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TITLE_SOURCES = ("sequential", "generated", "manual")

# The tables as this migration sees them, to read and backfill rows (not the application's models, which change).
sessions = sa.table(
    "sessions",
    sa.column("id", sa.String(21)),
    sa.column("created_at", sa.DateTime(timezone=True)),
    sa.column("number", sa.Integer()),
    sa.column("title", sa.Text()),
    sa.column("title_source", sa.String(16)),
    sa.column("last_active_at", sa.DateTime(timezone=True)),
)
session_events = sa.table(
    "session_events", sa.column("session_id", sa.String(21)), sa.column("created_at", sa.DateTime(timezone=True))
)
session_numbers = sa.table("session_numbers", sa.column("id", sa.Integer()), sa.column("last", sa.Integer()))


def upgrade() -> None:
    op.create_table(
        "session_numbers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("last", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_session_numbers")),
    )
    with op.batch_alter_table("sessions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("number", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("title", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("title_source", sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True))

    connection = op.get_bind()
    last_events = dict(
        connection.execute(
            sa.select(session_events.c.session_id, sa.func.max(session_events.c.created_at)).group_by(
                session_events.c.session_id
            )
        ).all()
    )
    existing = connection.execute(
        sa.select(sessions.c.id, sessions.c.created_at).order_by(sessions.c.created_at, sessions.c.id)
    ).all()
    for number, (session_id, created_at) in enumerate(existing, start=1):
        last_event = last_events.get(session_id)
        connection.execute(
            sessions.update()
            .where(sessions.c.id == session_id)
            .values(
                number=number,
                title=f"Session {number}",
                title_source="sequential",
                last_active_at=max(created_at, last_event) if last_event is not None else created_at,
            )
        )
    connection.execute(session_numbers.insert().values(id=1, last=len(existing)))

    with op.batch_alter_table("sessions", schema=None) as batch_op:
        batch_op.alter_column("number", existing_type=sa.Integer(), nullable=False)
        batch_op.alter_column("title", existing_type=sa.Text(), nullable=False)
        batch_op.alter_column(
            "title_source",
            existing_type=sa.String(length=16),
            type_=sa.Enum(*TITLE_SOURCES, name="title_source", native_enum=False, create_constraint=True, length=16),
            nullable=False,
        )
        batch_op.alter_column("last_active_at", existing_type=sa.DateTime(timezone=True), nullable=False)
        batch_op.create_unique_constraint(batch_op.f("uq_sessions_number"), ["number"])
        batch_op.create_index("ix_sessions_last_active_at_id", ["last_active_at", "id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("sessions", schema=None) as batch_op:
        batch_op.drop_index("ix_sessions_last_active_at_id")
        batch_op.drop_constraint(batch_op.f("uq_sessions_number"), type_="unique")
        batch_op.drop_constraint("title_source", type_="check")
        batch_op.drop_column("last_active_at")
        batch_op.drop_column("title_source")
        batch_op.drop_column("title")
        batch_op.drop_column("number")
    op.drop_table("session_numbers")
