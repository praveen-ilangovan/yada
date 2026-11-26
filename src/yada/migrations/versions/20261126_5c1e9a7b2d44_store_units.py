"""store units: documents' FEUs and their generation config, apart from embedding specs

Revision ID: 5c1e9a7b2d44
Revises: fbf5f1278bea
Create Date: 2026-11-26 09:00:00.000000

Creates ``unit_configs`` (one per document) and ``units`` (each FEU's text, metadata and spans). How units are
generated is no longer part of an embedding spec: each stored spec loses its ``unit_rules``, ``unit_token_budget``
and ``unit_token_counter``, and so gets a new ID (the digest of what remains), which its vectors are moved to.
Units of documents already ingested are not created here (that needs the documents' sources): ``yada units --all``
generates them, checking them against the vectors.
"""

import json
from collections.abc import Callable, Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

from yada.ids import derived_id

revision: str = "5c1e9a7b2d44"
down_revision: str | Sequence[str] | None = "fbf5f1278bea"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UNIT_FIELDS = ("unit_rules", "unit_token_budget", "unit_token_counter")
DEFAULT_UNIT_CONFIG = {"rules": "0.1", "token_budget": 512, "token_counter": "approximate_tokens"}


def upgrade() -> None:
    op.create_table(
        "unit_configs",
        sa.Column("document_id", sa.String(length=21), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"], ["documents.id"], name=op.f("fk_unit_configs_document_id_documents"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("document_id", name=op.f("pk_unit_configs")),
    )
    op.create_table(
        "units",
        sa.Column("id", sa.String(length=21), nullable=False),
        sa.Column("document_id", sa.String(length=21), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("tokens", sa.Integer(), nullable=False),
        sa.Column("section_ids", sa.JSON(), nullable=False),
        sa.Column("spans", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("position >= 0", name=op.f("ck_units_position_not_negative")),
        sa.ForeignKeyConstraint(
            ["document_id"], ["documents.id"], name=op.f("fk_units_document_id_documents"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_units")),
        sa.UniqueConstraint("document_id", "position", name=op.f("uq_units_document_id_position")),
    )
    _rewrite_specs(lambda spec, _documents: {k: v for k, v in spec.items() if k not in UNIT_FIELDS})


def downgrade() -> None:
    connection = op.get_bind()
    configs = {
        document_id: _json(config)
        for document_id, config in connection.execute(sa.text("SELECT document_id, config FROM unit_configs"))
    }

    def with_units(spec: dict[str, Any], document_ids: list[str]) -> dict[str, Any]:
        config = next((configs[d] for d in document_ids if d in configs), DEFAULT_UNIT_CONFIG)
        return {
            **spec,
            "unit_rules": config["rules"],
            "unit_token_budget": config["token_budget"],
            "unit_token_counter": config["token_counter"],
        }

    _rewrite_specs(with_units)
    op.drop_table("units")
    op.drop_table("unit_configs")


def _rewrite_specs(change: Callable[[dict[str, Any], list[str]], dict[str, Any]]) -> None:
    """Give every stored spec its changed form (``change(spec, the documents with vectors under it)``) and the ID
    that form digests to, moving its vectors to it."""
    connection = op.get_bind()
    specs = connection.execute(sa.text("SELECT id, spec, created_at FROM embedding_specs")).fetchall()
    moves: dict[str, str] = {}
    for old_id, raw, created_at in specs:
        spec = _json(raw)
        documents = [
            d
            for (d,) in connection.execute(
                sa.text("SELECT DISTINCT document_id FROM unit_embeddings WHERE spec_id = :s"), {"s": old_id}
            )
        ]
        changed = change(spec, documents)
        new_id = derived_id(json.dumps(changed, sort_keys=True))
        if new_id == old_id:
            continue
        if new_id in moves.values() or new_id in {s[0] for s in specs}:
            raise RuntimeError(
                f"embedding specs {old_id!r} and another become the same spec {new_id!r}: keep only one of them "
                "(delete the other's embeddings) and migrate again"
            )
        connection.execute(
            sa.text("INSERT INTO embedding_specs (id, spec, created_at) VALUES (:id, :spec, :created_at)"),
            {"id": new_id, "spec": json.dumps(changed), "created_at": created_at},
        )
        connection.execute(
            sa.text("UPDATE unit_embeddings SET spec_id = :new WHERE spec_id = :old"), {"new": new_id, "old": old_id}
        )
        connection.execute(sa.text("DELETE FROM embedding_specs WHERE id = :old"), {"old": old_id})
        moves[old_id] = new_id


def _json(value: Any) -> dict[str, Any]:
    return json.loads(value) if isinstance(value, str) else dict(value)
