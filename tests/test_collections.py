"""Collections: many-to-many membership of available documents, and what changing it never touches."""

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import Engine, text
from sqlmodel import Session

from yada.embeddings import EmbeddingModel
from yada.ids import CollectionId, DocumentId
from yada.models import SourceType
from yada.pagination import PageRequest
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.collection_repository import (
    CollectionNotFoundError,
    CollectionRepository,
    MissingReferenceError,
)
from yada.repositories.document_repository import DocumentNotFoundError, DocumentRepository
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.repositories.session_repository import SessionRepository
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
    assert [(s.collection.name, s.document_count) for s in summaries] == [
        ("All docs", 0),
        ("Research", 1),
        ("Legal", 2),
    ]


def test_only_ingested_parsed_and_embedded_documents_can_join_and_every_problem_is_reported(library: Library) -> None:
    available, stored, parsed = library.available(), library.stored(), library.parsed()

    with pytest.raises(DocumentsNotAvailableError) as raised:
        library.collections.create("Research", [available, DocumentId("missing"), stored, parsed])

    assert raised.value.problems == {
        DocumentId("missing"): "no such document",
        stored: "not ready: its ingestion has not finished, or it failed and can be retried",
        parsed: f"not embedded: run `yada embed {parsed}`",
    }
    assert [s.collection.name for s in library.collections.list_collections()] == ["All docs"]  # nothing was created


def test_a_collection_needs_a_name_but_may_be_empty(library: Library) -> None:
    with pytest.raises(InvalidCollectionError):
        library.collections.create("  ", [library.available()])

    empty = library.collections.create("Research", [])

    assert library.collections.documents(empty.id) == []


def test_adding_documents_reports_those_already_in_and_adds_nothing_when_one_is_unavailable(library: Library) -> None:
    first, second, parsed = library.available(), library.available(), library.parsed()
    collection = library.collections.create("Research", [first])

    with pytest.raises(DocumentsNotAvailableError):
        library.collections.add_documents(collection.id, [second, parsed])
    assert [d.id for d in library.collections.documents(collection.id)] == [first]

    assert library.collections.add_documents(collection.id, [first, second]) == [second]
    assert [d.id for d in library.collections.documents(collection.id)] == [first, second]


def test_removing_documents_keeps_them_and_may_empty_a_collection(library: Library, engine: Engine) -> None:
    first, second, outsider = library.available(), library.available(), library.available()
    collection = library.collections.create("Research", [first, second])

    with pytest.raises(DocumentNotInCollectionError, match=outsider):
        library.collections.remove_documents(collection.id, [first, outsider])
    library.collections.remove_documents(collection.id, [first])
    assert [d.id for d in library.collections.documents(collection.id)] == [second]
    library.collections.remove_documents(collection.id, [second])

    assert library.collections.documents(collection.id) == []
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


# --- rename, pages, and safety between checking and writing (ADR 0009) ---------------------------------------------


def set_times(engine: Engine, table: str, column: str, when: str) -> None:
    with engine.begin() as connection:
        connection.execute(text(f"UPDATE {table} SET {column} = :when"), {"when": when})


def test_renaming_keeps_the_collection_its_documents_and_sessions(library: Library, engine: Engine) -> None:
    document = library.available()
    collection = library.collections.create("Research", [document])
    session = SessionRepository(engine).create(collection.id, datetime.now(UTC))

    renamed = library.collections.rename(collection.id, "  Papers  ")

    assert (renamed.id, renamed.name) == (collection.id, "Papers")
    assert [d.id for d in library.collections.documents(collection.id)] == [document]
    assert SessionRepository(engine).get(session.id).collection_id == collection.id
    with pytest.raises(InvalidCollectionError):
        library.collections.rename(collection.id, "   ")
    with pytest.raises(CollectionNotFoundError):
        library.collections.rename(CollectionId("missing"), "Papers")
    assert library.collections.get(collection.id).name == "Papers"


def test_a_page_of_collections_is_the_default_first_then_newest_first_with_counts_and_ties_by_id(
    library: Library, engine: Engine
) -> None:
    default = library.collections.list_collections()[0].collection
    empty = library.collections.create("Empty", [])
    full = library.collections.create("Full", [library.available(), library.available()])
    newest = library.collections.create("Newest", [library.available()])

    page = library.collections.page_collections(PageRequest(0, 3))
    assert ([s.collection.id for s in page.items], [s.document_count for s in page.items]) == (
        [default.id, newest.id, full.id],
        [0, 1, 2],
    )
    assert (page.total, library.collections.page_collections(PageRequest(3, 2)).items[0].document_count) == (4, 0)
    # The CLI's list keeps its order: the default, then oldest first.
    names = [s.collection.name for s in library.collections.list_collections()]
    assert names == ["All docs", "Empty", "Full", "Newest"]

    set_times(engine, "collections", "created_at", "2026-12-01 12:00:00.000000")
    ids = [s.collection.id for s in library.collections.page_collections(PageRequest()).items]
    assert ids == [default.id, *sorted([empty.id, full.id, newest.id], reverse=True)]


def test_a_page_of_a_collections_documents_is_the_most_recently_added_first(library: Library, engine: Engine) -> None:
    first, second, third = library.available(), library.available(), library.available()
    collection = library.collections.create("Research", [first])
    library.collections.add_documents(collection.id, [second])
    library.collections.add_documents(collection.id, [third])

    page = library.collections.page_documents(collection.id, PageRequest(0, 2))

    assert ([d.id for d in page.items], page.total) == ([third, second], 3)
    assert [d.id for d in library.collections.documents(collection.id)] == [first, second, third]  # CLI: as added
    set_times(engine, "collection_documents", "added_at", "2026-12-01 12:00:00.000000")
    tied = [d.id for d in library.collections.page_documents(collection.id, PageRequest()).items]
    assert tied == sorted([first, second, third], reverse=True)
    with pytest.raises(CollectionNotFoundError):
        library.collections.page_documents(CollectionId("missing"), PageRequest())


def test_a_document_deleted_after_the_check_is_reported_as_unavailable(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    collection = library.collections.create("Research", [])
    gone = library.available()
    monkeypatch.setattr(library.collections, "_check_available", lambda document_ids: None)  # it passed the check…
    library.documents.delete(gone)  # …and was deleted before the write

    with pytest.raises(DocumentsNotAvailableError) as raised:
        library.collections.add_documents(collection.id, [gone])
    assert raised.value.problems == {gone: "no such document"}
    with pytest.raises(DocumentsNotAvailableError):
        library.collections.create("Other", [gone])
    assert library.collections.documents(collection.id) == []
    assert [s.collection.name for s in library.collections.list_collections()] == [
        "All docs",
        "Research",
    ]  # nothing new


def test_a_collection_deleted_after_the_check_is_reported_as_not_found(library: Library, engine: Engine) -> None:
    document = library.available()
    collection = library.collections.create("Research", [])
    repository = CollectionRepository(engine)
    repository.delete(collection.id)

    with pytest.raises(MissingReferenceError) as raised:
        repository.add_documents(collection.id, [document])

    assert (raised.value.collection_missing, raised.value.missing_documents) == (True, [])


def test_availability_is_checked_in_the_same_number_of_queries_for_any_number_of_documents(
    library: Library, engine: Engine
) -> None:
    from sqlalchemy import event

    few, many = [library.available()], [library.available() for _ in range(4)]
    statements: list[str] = []

    def count(conn: object, cursor: object, statement: str, *args: object) -> None:
        statements.append(statement)

    event.listen(Engine, "before_cursor_execute", count)
    try:
        library.collections.create("Few", few)
        small = len(statements)
        statements.clear()
        library.collections.create("Many", many)
        large = len(statements)
    finally:
        event.remove(Engine, "before_cursor_execute", count)

    assert small == large


# --- the name rule: 3 to 100 characters, counted as Unicode code points, never truncated ---------------------------


@pytest.mark.parametrize(
    ("name", "valid"),
    [
        ("", False),
        ("   ", False),
        ("ab", False),
        ("  ab  ", False),  # surrounding whitespace does not count
        ("abc", True),
        ("x" * 80, True),
        ("x" * 81, True),
        ("x" * 100, True),
        ("x" * 101, False),
        ("日本語", True),  # three code points
        ("👍👍", False),  # two code points (four UTF-16 units: the web app counts code points too)
        ("👍👍👍", True),
        ("ée", True),  # a combining accent is a code point of its own
    ],
    ids=[
        "empty",
        "whitespace",
        "2",
        "2-padded",
        "3",
        "80",
        "81",
        "100",
        "101",
        "cjk-3",
        "emoji-2",
        "emoji-3",
        "accent",
    ],
)
def test_a_collection_name_has_3_to_100_characters(library: Library, name: str, valid: bool) -> None:
    if valid:
        assert library.collections.create(name, []).name == name.strip()  # stored whole, never truncated
    else:
        with pytest.raises(InvalidCollectionError):
            library.collections.create(name, [])


def test_renaming_follows_the_same_name_rule(library: Library) -> None:
    collection = library.collections.create("Research", [])

    for name in ("", "ab", "x" * 101):
        with pytest.raises(InvalidCollectionError):
            library.collections.rename(collection.id, name)

    assert library.collections.rename(collection.id, "x" * 100).name == "x" * 100
    assert library.collections.rename(collection.id, "  Évolution  ").name == "Évolution"


def test_the_name_rule_says_what_is_wrong(library: Library) -> None:
    with pytest.raises(InvalidCollectionError, match="at least 3 characters; 'ab' has 2"):
        library.collections.create("ab", [])
    with pytest.raises(InvalidCollectionError, match="at most 100 characters; it has 101"):
        library.collections.create("x" * 101, [])
