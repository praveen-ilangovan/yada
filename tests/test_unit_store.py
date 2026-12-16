"""Stored units (FEUs): generated once when a document is ingested, stored with their config, read back exactly; used
by embedding and retrieval without building them again; and the migration that moved their config out of
embedding specs."""

import json
import os
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from test_retrieval import BERT, PRIVACY, Setup

from yada.ids import BlockId, DocumentId, UnitId, derived_id
from yada.models import SourceType
from yada.repositories import unit_repository
from yada.repositories.unit_repository import UnitRepository, UnitsAlreadyStoredError, UnitsNotFoundError
from yada.services.embedding_service import EmbeddingsMismatchError
from yada.settings import PROJECT_ROOT
from yada.units import DocumentUnits, EmbeddingUnit, SourceSpan, UnitConfig, UnitKind


@pytest.fixture
def setup(engine: Engine, tmp_path: Path) -> Setup:
    return Setup(engine, tmp_path)


def parsed(setup: Setup, name: str, text: str) -> DocumentId:
    source = setup.tmp_path / name
    source.write_text(text)
    document_id = setup.documents.ingest(str(source), SourceType.FILE)
    setup.documents.parse(document_id)
    return document_id


def test_generated_units_are_stored_with_their_config_and_read_back_exactly(setup: Setup) -> None:
    document_id = parsed(setup, "bert.md", BERT)

    stored = setup.units.generate(document_id)
    read = setup.units.get(document_id)

    built = setup.units.build(document_id)
    assert [replace(u, id=UnitId("")) for u in stored.units] == [replace(u, id=UnitId("")) for u in built]  # the rules
    assert read == stored and read.config == UnitConfig("0.2", 512, "approximate_tokens", "markdown-source")
    assert [u.position for u in read.units] == list(range(len(read.units)))
    assert setup.units.get_many([read.units[1].id, UnitId("nowhere")]) == {read.units[1].id: read.units[1]}


def test_a_unit_with_pages_and_sections_reads_back_equal(engine: Engine, setup: Setup) -> None:
    document_id = parsed(setup, "bert.md", BERT)
    block = next(setup.documents.walk(document_id))
    spans = (SourceSpan(block.id, 0, 4, (2, 3)), SourceSpan(BlockId("b2"), 0, 9, ()))
    unit = EmbeddingUnit(derived_id("u"), document_id, 0, "BERT\n\nsome text", spans, (block.id,), UnitKind.SPLIT, 5)
    repository = UnitRepository(engine)

    repository.save(DocumentUnits(document_id, UnitConfig(token_budget=64), (unit,)))

    assert repository.get(document_id).units == (unit,)
    assert repository.get(document_id).config.token_budget == 64


def test_units_are_generated_once_and_a_refused_check_stores_nothing(setup: Setup) -> None:
    document_id = parsed(setup, "bert.md", BERT)

    def refuse(units: object) -> None:
        raise EmbeddingsMismatchError("not these")

    with pytest.raises(EmbeddingsMismatchError):
        setup.units.generate(document_id, check=refuse)
    assert not setup.units.exists(document_id)
    setup.units.generate(document_id)
    with pytest.raises(UnitsAlreadyStoredError):
        setup.units.generate(document_id)


def test_a_document_without_stored_units_cannot_be_embedded(setup: Setup) -> None:
    document_id = parsed(setup, "bert.md", BERT)

    with pytest.raises(UnitsNotFoundError, match=f"yada units {document_id}"):
        setup.embedding.embed_document(document_id)


def test_many_units_are_looked_up_in_batches(setup: Setup, monkeypatch: pytest.MonkeyPatch) -> None:
    document_id = parsed(setup, "bert.md", BERT)
    units = setup.units.generate(document_id).units
    monkeypatch.setattr(unit_repository, "LOOKUP_BATCH", 1)

    assert set(setup.units.get_many([u.id for u in units])) == {u.id for u in units}


def test_embedding_and_retrieval_use_the_stored_units_without_the_documents_sources(setup: Setup) -> None:
    bert, privacy = setup.document("bert.md", BERT), setup.document("privacy.md", PRIVACY)
    collection = setup.collections.create("Research", [bert, privacy])
    before = setup.retrieval.search(collection.id, "privacy", limit=10)
    results_section = next(u for u in setup.units.get(bert).units if "Good results" in u.text).section_ids[-1]

    shutil.rmtree(setup.tmp_path / "docs")  # the stored sources are gone: nothing can be built from them
    after = setup.retrieval.search(collection.id, "privacy", limit=10)
    scoped = setup.retrieval.search(collection.id, "bert", 10, [bert], results_section)

    assert [(r.unit, r.score) for r in after.results] == [(r.unit, r.score) for r in before.results]
    assert scoped.results and all(results_section in r.unit.section_ids for r in scoped.results)


def test_checking_units_against_stored_vectors(setup: Setup) -> None:
    document_id = setup.document("bert.md", BERT)
    units = setup.units.get(document_id).units

    setup.embedding.check_units(document_id, units)  # the same: fine
    with pytest.raises(EmbeddingsMismatchError, match="first at position 0"):
        setup.embedding.check_units(document_id, tuple(reversed(units)))
    with pytest.raises(EmbeddingsMismatchError, match="2 stored vs 1 given"):
        setup.embedding.check_units(document_id, units[:1] if len(units) > 1 else ())


# --- the migration -------------------------------------------------------------------------------------------


def test_the_migration_moves_unit_settings_out_of_embedding_specs_keeping_the_vectors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    url = f"sqlite:///{tmp_path / 'old.db'}"
    monkeypatch.setenv("YADA_DATABASE_URL", url)
    config = Config(PROJECT_ROOT / "alembic.ini")
    command.upgrade(config, "fbf5f1278bea")  # before units were stored
    old = {
        "model": {
            "provider": "ollama",
            "name": "m",
            "revision": "r",
            "dimensions": 2,
            "max_input_tokens": 9,
            "properties": {},
        },
        "document_instruction": "",
        "unit_rules": "0.1",
        "unit_token_budget": 512,
        "unit_token_counter": "approximate_tokens",
    }
    old_id = derived_id(json.dumps(old, sort_keys=True))
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO documents (id, storage_id, source_type, location, file_type, created_at) "
                "VALUES ('doc', 's', 'file', 'x.md', 'md', '2026-11-25 00:00:00')"
            )
        )
        connection.execute(
            text("INSERT INTO embedding_specs VALUES (:id, :spec, '2026-11-25 00:00:00')"),
            {"id": old_id, "spec": json.dumps(old)},
        )
        connection.execute(
            text("INSERT INTO unit_embeddings VALUES (:s, 'u1', 'doc', 0, x'00', '2026-11-25 00:00:00')"), {"s": old_id}
        )

    command.upgrade(config, "head")

    new = {k: v for k, v in old.items() if not k.startswith("unit_")}
    new_id = derived_id(json.dumps(new, sort_keys=True))
    with engine.connect() as connection:
        specs = connection.execute(text("SELECT id, spec FROM embedding_specs")).fetchall()
        vectors = connection.execute(text("SELECT spec_id, unit_id FROM unit_embeddings")).fetchall()
    assert [(s[0], json.loads(s[1])) for s in specs] == [(new_id, new)]
    assert [tuple(v) for v in vectors] == [(new_id, "u1")]  # the vectors kept, under the new ID

    command.downgrade(config, "fbf5f1278bea")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT id FROM embedding_specs")).scalar_one() == old_id  # as it was
        assert connection.execute(text("SELECT spec_id FROM unit_embeddings")).scalar_one() == old_id
    engine.dispose()
