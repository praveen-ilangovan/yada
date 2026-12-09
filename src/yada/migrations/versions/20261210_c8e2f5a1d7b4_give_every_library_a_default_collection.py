"""give every library a default collection: ``collections.is_default`` (at most one, by a partial unique index) and
``documents.default_admitted_at`` (when a document was added to it on first becoming ready), then the default
collection itself, "All docs", holding every document that is ready now (each marked as admitted, so one later taken
out of it is never added back). The other collections and their memberships are kept as they are; no collection is
made the default by its name. Collection pages list the default collection first (the new index).

A document is ready when it has been parsed (it has blocks) and embedded (it has embeddings, under any spec): the
rule of ``yada.processing_status`` for the stored data.

Revision ID: c8e2f5a1d7b4
Revises: f6b1d8a3c2e7
Create Date: 2026-12-10 09:00:00.000000
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

from yada.ids import new_id

revision: str = "c8e2f5a1d7b4"
down_revision: str | Sequence[str] | None = "f6b1d8a3c2e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_NAME = "All docs"


def upgrade() -> None:
    with op.batch_alter_table("collections") as batch_op:
        batch_op.add_column(sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.drop_index("ix_collections_created_at_id")
        batch_op.create_index("ix_collections_is_default_created_at_id", ["is_default", "created_at", "id"])
        batch_op.create_index(
            "ux_collections_default",
            ["is_default"],
            unique=True,
            sqlite_where=sa.text("is_default"),
            postgresql_where=sa.text("is_default"),
        )
    with op.batch_alter_table("documents") as batch_op:
        batch_op.add_column(sa.Column("default_admitted_at", sa.DateTime(timezone=True), nullable=True))

    now = datetime.now(UTC)
    collection_id = new_id()
    collections = sa.table(
        "collections",
        sa.column("id", sa.String),
        sa.column("name", sa.Text),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("is_default", sa.Boolean),
    )
    documents = sa.table("documents", sa.column("id", sa.String), sa.column("default_admitted_at", sa.DateTime(True)))
    blocks = sa.table("blocks", sa.column("document_id", sa.String))
    embeddings = sa.table("unit_embeddings", sa.column("document_id", sa.String))
    memberships = sa.table(
        "collection_documents",
        sa.column("collection_id", sa.String),
        sa.column("document_id", sa.String),
        sa.column("added_at", sa.DateTime(timezone=True)),
    )
    ready = sa.and_(
        sa.exists().where(blocks.c.document_id == documents.c.id),
        sa.exists().where(embeddings.c.document_id == documents.c.id),
    )

    op.execute(collections.insert().values(id=collection_id, name=DEFAULT_NAME, created_at=now, is_default=True))
    op.execute(
        memberships.insert().from_select(
            ["collection_id", "document_id", "added_at"],
            sa.select(sa.literal(collection_id), documents.c.id, sa.literal(now, sa.DateTime(timezone=True))).where(
                ready
            ),
        )
    )
    op.execute(documents.update().where(ready).values(default_admitted_at=now))


def downgrade() -> None:
    collections = sa.table("collections", sa.column("id", sa.String), sa.column("is_default", sa.Boolean))
    memberships = sa.table("collection_documents", sa.column("collection_id", sa.String))
    default = sa.select(collections.c.id).where(collections.c.is_default == sa.true())
    # The default collection goes, with its memberships (foreign keys are not enforced while migrating); the others
    # stay.
    op.execute(memberships.delete().where(memberships.c.collection_id.in_(default)))
    op.execute(collections.delete().where(collections.c.is_default == sa.true()))
    with op.batch_alter_table("documents") as batch_op:
        batch_op.drop_column("default_admitted_at")
    with op.batch_alter_table("collections") as batch_op:
        batch_op.drop_index("ux_collections_default")
        batch_op.drop_index("ix_collections_is_default_created_at_id")
        batch_op.create_index("ix_collections_created_at_id", ["created_at", "id"])
        batch_op.drop_column("is_default")
