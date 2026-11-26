"""Collections: many-to-many membership of available documents, and what changing it never touches."""

from collections.abc import Sequence
from pathlib import Path

import pytest
from sqlalchemy import Engine, text
from sqlmodel import Session

from yada.embeddings import EmbeddingModel
from yada.ids import CollectionId, DocumentId
from yada.models import SourceType
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.collection_repository import CollectionNotFoundError, CollectionRepository
from yada.repositories.document_repository import DocumentNotFoundError, DocumentRepository
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.repositories.unit_repository import UnitRepository
from yada.services.collection_service import (
    CollectionService,
    DocumentNotInCollectionError,
    DocumentsNotAvailableError,
    InvalidCollectionError,
)
from yada.services.document_service import DocumentService
from yada.services.embedding_service import EmbeddingService
from yada.services.unit_service import UnitService


class FakeEmbedder:
    def model(self) -> EmbeddingModel:
        return EmbeddingModel("fake", "fake-embedder", "0" * 64, 2, 2048)

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        return [(1.0, 0.0) for _ in texts]


class Library:
    """Documents at each stage of ingestion, and the services that see them."""

    def __init__(self, engine: Engine, tmp_path: Path) -> None:
        self.tmp_path = tmp_path
        self.documents = DocumentService(
            DocumentRepository(engine), BlockRepository(engine), LocalDocumentStorage(tmp_path / "docs")
        )
        self.units = UnitService(self.documents, UnitRepository(engine))
        self.embeddings = EmbeddingService(self.units, FakeEmbedder(), EmbeddingRepository(engine))
        self.collections = CollectionService(
            CollectionRepository(engine),
            DocumentRepository(engine),
            BlockRepository(engine),
            EmbeddingRepository(engine),
        )
        self.count = 0

    def stored(self) -> DocumentId:
        self.count += 1
        source = self.tmp_path / f"doc{self.count}.md"
        source.write_text(f"# Document {self.count}\n\nText.\n")
        return self.documents.ingest(str(source), SourceType.FILE)

    def parsed(self) -> DocumentId:
        document_id = self.stored()
        self.documents.parse(document_id)
        return document_id

    def available(self) -> DocumentId:
        document_id = self.parsed()
        self.units.generate(document_id)
        self.embeddings.embed_document(document_id)
        return document_id


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def test_a_collection_holds_its_documents_in_the_order_given(library: Library) -> None:
    first, second = library.available(), library.available()

    collection = library.collections.create("  Research  ", [second, first, second])

    assert collection.name == "Research"
    assert library.collections.get(collection.id) == collection
    assert [document.id for document in library.collections.documents(collection.id)] == [second, first]


def test_a_document_may_be_in_many_collections(library: Library) -> None:
    shared, other = library.available(), library.available()

    research = library.collections.create("Research", [shared])
    legal = library.collections.create("Legal", [shared, other])

    assert [c.id for c in library.collections.collections_of(shared)] == [research.id, legal.id]
    assert [c.id for c in library.collections.collections_of(other)] == [legal.id]
    summaries = library.collections.list_collections()
    assert [(s.collection.name, s.document_count) for s in summaries] == [("Research", 1), ("Legal", 2)]


def test_only_ingested_parsed_and_embedded_documents_can_join_and_every_problem_is_reported(library: Library) -> None:
    available, stored, parsed = library.available(), library.stored(), library.parsed()

    with pytest.raises(DocumentsNotAvailableError) as raised:
        library.collections.create("Research", [available, DocumentId("missing"), stored, parsed])

    assert raised.value.problems == {
        DocumentId("missing"): "no such document",
        stored: "not parsed (its ingestion failed): ingest the file again",
        parsed: f"not embedded: run `yada embed {parsed}`",
    }
    assert library.collections.list_collections() == []  # nothing was created


@pytest.mark.parametrize(("name", "documents"), [("  ", 1), ("Research", 0)], ids=["blank-name", "no-documents"])
def test_a_collection_needs_a_name_and_documents(library: Library, name: str, documents: int) -> None:
    with pytest.raises(InvalidCollectionError):
        library.collections.create(name, [library.available() for _ in range(documents)])


def test_adding_documents_reports_those_already_in_and_adds_nothing_when_one_is_unavailable(library: Library) -> None:
    first, second, parsed = library.available(), library.available(), library.parsed()
    collection = library.collections.create("Research", [first])

    with pytest.raises(DocumentsNotAvailableError):
        library.collections.add_documents(collection.id, [second, parsed])
    assert [d.id for d in library.collections.documents(collection.id)] == [first]

    assert library.collections.add_documents(collection.id, [first, second]) == [second]
    assert [d.id for d in library.collections.documents(collection.id)] == [first, second]


def test_removing_documents_keeps_them_and_never_empties_a_collection(library: Library, engine: Engine) -> None:
    first, second, outsider = library.available(), library.available(), library.available()
    collection = library.collections.create("Research", [first, second])

    with pytest.raises(DocumentNotInCollectionError, match=outsider):
        library.collections.remove_documents(collection.id, [first, outsider])
    with pytest.raises(InvalidCollectionError, match="empty"):
        library.collections.remove_documents(collection.id, [first, second])
    library.collections.remove_documents(collection.id, [first])

    assert [d.id for d in library.collections.documents(collection.id)] == [second]
    assert DocumentRepository(engine).get(first) and EmbeddingRepository(engine).exists_for_document(first)


def test_deleting_a_collection_keeps_its_documents_and_their_embeddings(library: Library, engine: Engine) -> None:
    document_id = library.available()
    collection = library.collections.create("Research", [document_id])

    library.collections.delete(collection.id)

    with pytest.raises(CollectionNotFoundError):
        library.collections.get(collection.id)
    assert library.collections.collections_of(document_id) == []
    assert EmbeddingRepository(engine).exists_for_document(document_id)
    with pytest.raises(CollectionNotFoundError):
        library.collections.delete(collection.id)


def test_unknown_collections_and_documents_are_reported(library: Library) -> None:
    document_id = library.available()

    with pytest.raises(CollectionNotFoundError):
        library.collections.add_documents(CollectionId("missing"), [document_id])
    with pytest.raises(CollectionNotFoundError):
        library.collections.documents(CollectionId("missing"))
    with pytest.raises(DocumentNotFoundError):
        library.collections.collections_of(DocumentId("missing"))


def test_a_deleted_document_leaves_its_collections(library: Library, engine: Engine) -> None:
    kept, deleted = library.available(), library.available()
    collection = library.collections.create("Research", [kept, deleted])

    with Session(engine) as session, session.begin():
        session.exec(text("DELETE FROM documents WHERE id = :id"), params={"id": deleted})  # type: ignore[call-overload]

    assert [d.id for d in library.collections.documents(collection.id)] == [kept]


def test_the_database_refuses_a_blank_name_and_unknown_members(engine: Engine, library: Library) -> None:
    document_id = library.available()
    collection = library.collections.create("Research", [document_id])

    for statement, params in (
        ("UPDATE collections SET name = '  ' WHERE id = :id", {"id": collection.id}),
        ("INSERT INTO collection_documents VALUES (:id, 'missing', CURRENT_TIMESTAMP)", {"id": collection.id}),
    ):
        with pytest.raises(Exception, match="constraint"), Session(engine) as session, session.begin():
            session.exec(text(statement), params=params)  # type: ignore[call-overload]
