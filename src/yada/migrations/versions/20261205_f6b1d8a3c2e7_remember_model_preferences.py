"""remember model preferences: the investigator and the curator a person last chose (``model_preferences``, one row),
by model profile name (product decision of 2026-12-05). Created empty: the first of each list is selected until a
person chooses.

Revision ID: f6b1d8a3c2e7
Revises: e2c7a9f4b6d1
Create Date: 2026-12-05 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f6b1d8a3c2e7"
down_revision: str | Sequence[str] | None = "e2c7a9f4b6d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "model_preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("investigator", sa.Text(), nullable=True),
        sa.Column("curator", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_preferences")),
    )


def downgrade() -> None:
    op.drop_table("model_preferences")
