"""Stored embeddings: 32-bit vectors, specs stored once, all-or-nothing saves and integrity on reading."""

import math
import struct
from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy import Engine, text
from sqlmodel import Session

from yada.embeddings import DocumentEmbeddings, EmbeddingModel, EmbeddingSpec, UnitEmbedding
from yada.ids import DocumentId, derived_id, new_id
from yada.models import Document, FileType, SourceType
from yada.repositories.document_repository import DocumentRepository
from yada.repositories.embedding_repository import (
    EmbeddingRepository,
    EmbeddingsAlreadyStoredError,
    EmbeddingsNotFoundError,
    StoredEmbeddingsError,
)

MODEL = EmbeddingModel("ollama", "qwen3-embedding:0.6b", "f2d9809d46a6" + "0" * 52, 3, 2048, {"format": "gguf"})
SPEC = EmbeddingSpec(MODEL, "", "0.1", 512, "approximate_tokens")


@pytest.fixture
def repository(engine: Engine) -> EmbeddingRepository:
    return EmbeddingRepository(engine)


def document(engine: Engine, tmp_path: Path) -> DocumentId:
    record = Document(
        storage_id=new_id(), source_type=SourceType.FILE, location=str(tmp_path / "a.md"), file_type=FileType.MD
    )
    return DocumentRepository(engine).create(record).id


def embeddings(document_id: DocumentId, *vectors: tuple[float, ...], spec: EmbeddingSpec = SPEC) -> DocumentEmbeddings:
    units = tuple(UnitEmbedding(derived_id(document_id, str(n)), n, vector) for n, vector in enumerate(vectors))
    return DocumentEmbeddings(document_id, spec, units)


def test_vectors_are_stored_and_read_back_as_32_bit_floats(
    repository: EmbeddingRepository, engine: Engine, tmp_path: Path
) -> None:
    document_id = document(engine, tmp_path)
    repository.save(embeddings(document_id, (0.5, -0.25, 1.0), (0.1, 0.2, 0.3)))

    stored = repository.get(document_id, SPEC.id)

    assert stored.spec == SPEC and stored.spec.id == SPEC.id
    assert [(unit.unit_id, unit.position) for unit in stored.units] == [
        (derived_id(document_id, "0"), 0),
        (derived_id(document_id, "1"), 1),
    ]
    assert stored.units[0].vector == (0.5, -0.25, 1.0)  # exact in 32 bits
    assert stored.units[1].vector == struct.unpack("<3f", struct.pack("<3f", 0.1, 0.2, 0.3))  # rounded to 32 bits
    assert stored.units[1].vector != (0.1, 0.2, 0.3)


def test_a_spec_is_stored_once_for_every_document_embedded_under_it(
    repository: EmbeddingRepository, engine: Engine, tmp_path: Path
) -> None:
    first, second = document(engine, tmp_path), document(engine, tmp_path)

    repository.save(embeddings(first, (1.0, 0.0, 0.0)))
    repository.save(embeddings(second, (0.0, 1.0, 0.0)))

    with Session(engine) as session:
        assert session.exec(text("SELECT count(*) FROM embedding_specs")).one()[0] == 1  # type: ignore[call-overload]
    assert repository.specs_for_document(first) == repository.specs_for_document(second) == [SPEC]


def test_a_documents_embeddings_under_a_spec_are_never_replaced(
    repository: EmbeddingRepository, engine: Engine, tmp_path: Path
) -> None:
    document_id = document(engine, tmp_path)
    repository.save(embeddings(document_id, (1.0, 0.0, 0.0)))

    with pytest.raises(EmbeddingsAlreadyStoredError):
        repository.save(embeddings(document_id, (0.0, 0.0, 1.0)))
    assert repository.get(document_id, SPEC.id).units[0].vector == (1.0, 0.0, 0.0)


@pytest.mark.parametrize(
    ("vector", "message"),
    [((1.0, 2.0), "2 dimensions, not the spec's 3"), ((1.0, 2.0, 1e39), "32-bit"), ((1.0, math.nan, 0.0), "finite")],
    ids=["length", "overflow", "nan"],
)
def test_a_vector_that_cannot_be_stored_stores_nothing(
    repository: EmbeddingRepository, engine: Engine, tmp_path: Path, vector: tuple[float, ...], message: str
) -> None:
    document_id = document(engine, tmp_path)

    with pytest.raises(ValueError, match=message):
        repository.save(embeddings(document_id, (1.0, 0.0, 0.0), vector))
    assert not repository.exists(document_id, SPEC.id)
    assert repository.specs_for_document(document_id) == []


def test_missing_embeddings_are_reported(repository: EmbeddingRepository, engine: Engine, tmp_path: Path) -> None:
    document_id = document(engine, tmp_path)
    repository.save(embeddings(document_id, (1.0, 0.0, 0.0)))
    other = replace(SPEC, unit_token_budget=256)

    assert not repository.exists(document_id, other.id)
    with pytest.raises(EmbeddingsNotFoundError):
        repository.get(document_id, other.id)


def test_stored_embeddings_that_no_longer_match_their_spec_are_refused(
    repository: EmbeddingRepository, engine: Engine, tmp_path: Path
) -> None:
    document_id = document(engine, tmp_path)
    repository.save(embeddings(document_id, (1.0, 0.0, 0.0)))

    with Session(engine) as session, session.begin():
        session.exec(text("UPDATE unit_embeddings SET vector = :v"), params={"v": b"\0" * 8})  # type: ignore[call-overload]
    with pytest.raises(StoredEmbeddingsError, match="8 bytes, not 3 32-bit floats"):
        repository.get(document_id, SPEC.id)

    with Session(engine) as session, session.begin():
        session.exec(text("UPDATE embedding_specs SET spec = :s"), params={"s": '{"unit_rules": "x"}'})  # type: ignore[call-overload]
    with pytest.raises(StoredEmbeddingsError, match="unreadable"):
        repository.get(document_id, SPEC.id)


def test_a_documents_vectors_go_with_it(repository: EmbeddingRepository, engine: Engine, tmp_path: Path) -> None:
    document_id = document(engine, tmp_path)
    repository.save(embeddings(document_id, (1.0, 0.0, 0.0)))

    with Session(engine) as session, session.begin():
        session.exec(text("DELETE FROM documents WHERE id = :id"), params={"id": document_id})  # type: ignore[call-overload]

    assert not repository.exists(document_id, SPEC.id)
