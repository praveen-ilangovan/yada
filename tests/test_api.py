"""The HTTP API's documents: upload and queue, processing status, retry and deletion, with the worker's executor
run in the test (no worker process)."""

import io
import json
import zipfile
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from docx_samples import BODY, docx
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, text
from test_agent import FakeToolbox, ScriptedLlm, answers, call, says
from test_pdf_canonical import FixedModel
from test_pdf_regions import heading_and_body_pdf

from yada.agent.events import ToolFinished, ToolStarted, TurnEvent, TurnFinished, TurnStarted
from yada.agent.final import Validation
from yada.agent.harness import Agent, AgentLimits, Observer
from yada.agent.refs import Entity, Ref, RefChanges, RefKind
from yada.api.app import create_app
from yada.database import create_db_engine
from yada.embeddings import EmbeddingError, EmbeddingModel
from yada.executor import Executor
from yada.ids import BlockId, CollectionId, DocumentId, SessionId
from yada.ingestion_events import (
    IngestionFailed,
    IngestionProgressed,
    IngestionRestarted,
    IngestionStarted,
    IngestionStep,
)
from yada.investigation import Extent, Shown
from yada.jobs.queue import JobQueue
from yada.jobs.worker import INTERRUPTED, Worker
from yada.llm import ToolCall
from yada.progress import ProgressEvent, Stage
from yada.providers.parsers.pdf import PdfParser
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.document_event_repository import DocumentEventRepository
from yada.repositories.session_repository import SessionRepository
from yada.run_configuration import ResolvedModels, resolve_resume
from yada.services.collection_service import create_collection_service
from yada.services.ingestion_service import create_ingestion_service
from yada.services.session_service import SessionService
from yada.settings import Settings

MODEL = EmbeddingModel("fake", "fake-embedder", "0" * 64, 4, 2048)
MARKDOWN = b"# Notes\n\nSome text worth embedding.\n"


class FakeEmbedder:
    def __init__(self) -> None:
        self.fail = False

    def model(self) -> EmbeddingModel:
        return MODEL

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        if self.fail:
            raise EmbeddingError("the model crashed")
        return [(float(len(text)), 0.5, -0.25, 1.0) for text in texts]


@pytest.fixture
def embedder(monkeypatch: pytest.MonkeyPatch) -> FakeEmbedder:
    fake = FakeEmbedder()
    monkeypatch.setattr("yada.services.embedding_service.create_embedder", lambda settings: fake)
    return fake


@pytest.fixture
def settings(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, embedder: FakeEmbedder) -> Settings:
    monkeypatch.setenv("YADA_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("YADA_STORAGE_URL", (tmp_path / "documents").as_uri())
    return Settings(_env_file=None)


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


@pytest.fixture
def worker(settings: Settings, tmp_path: Path) -> Worker:
    return Worker(JobQueue(create_db_engine(settings)), Executor(settings), tmp_path / "worker.lock")


def upload(client: TestClient, name: str = "notes.md", content: bytes = MARKDOWN) -> dict[str, Any]:
    response = client.post("/api/v1/documents", files={"file": (name, content)})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def status(client: TestClient, document_id: str) -> dict[str, Any]:
    response = client.get(f"/api/v1/documents/{document_id}")
    assert response.status_code == 200, response.text
    processing: dict[str, Any] = response.json()["processing"]
    return processing


def test_a_documents_own_metadata_is_stored_but_not_part_of_the_documents_api(
    client: TestClient, worker: Worker
) -> None:
    created = upload(client, content=b"---\ntitle: Notes\n---\n# Notes\n\nText.\n")
    assert worker.run_next()

    shown = client.get(f"/api/v1/documents/{created['id']}").json()

    assert shown.keys() == created.keys() == {"id", "name", "file_type", "created_at", "processing"}


def test_an_upload_is_stored_and_queued_and_the_worker_makes_it_ready(client: TestClient, worker: Worker) -> None:
    created = upload(client)

    assert created["name"] == "notes.md" and created["file_type"] == "md"
    assert created["processing"] == {"status": "queued", "progress": None, "error": None}
    assert worker.run_next()
    assert status(client, created["id"]) == {"status": "ready", "progress": None, "error": None}
    assert [document["id"] for document in client.get("/api/v1/documents").json()["items"]] == [created["id"]]


def test_documents_are_listed_newest_first(client: TestClient) -> None:
    first, second = upload(client, "a.md"), upload(client, "b.md")

    listed = client.get("/api/v1/documents").json()["items"]

    assert [document["id"] for document in listed] == [second["id"], first["id"]]
    assert {document["processing"]["status"] for document in listed} == {"queued"}


def test_every_upload_is_a_new_document(client: TestClient) -> None:
    assert upload(client)["id"] != upload(client)["id"]


def test_an_unsupported_file_is_refused_and_nothing_is_stored(client: TestClient, tmp_path: Path) -> None:
    response = client.post("/api/v1/documents", files={"file": ("notes.txt", b"text")})

    assert response.status_code == 415 and ".pdf, .docx, .md" in response.json()["detail"]
    assert client.get("/api/v1/documents").json()["total"] == 0
    assert not any((tmp_path / "documents").glob("*"))


def test_a_failed_ingestion_shows_its_error_and_restarts_from_the_beginning(
    client: TestClient, settings: Settings, worker: Worker, embedder: FakeEmbedder
) -> None:
    document_id = upload(client)["id"]
    embedder.fail = True
    worker.run_next()  # parsed and its units stored (and indexed), then embedding failed

    failed = status(client, document_id)
    assert failed == {"status": "failed", "progress": None, "error": "the model crashed"}
    engine = create_db_engine(settings)
    assert all(stored(engine, document_id).values())

    embedder.fail = False
    retried = client.post(f"/api/v1/documents/{document_id}/ingestion")

    assert retried.status_code == 202 and retried.json()["processing"]["status"] == "queued"
    assert retried.json()["id"] == document_id
    assert stored(engine, document_id) == {"blocks": 0, "units": 0, "unit_configs": 0, "units_fts": 0}
    worker.run_next()
    assert status(client, document_id)["status"] == "ready"
    log = DocumentEventRepository(engine).events(DocumentId(document_id))
    restarted = log.index(IngestionRestarted())
    assert isinstance(log[restarted - 1], IngestionFailed)  # the earlier attempt's history is kept
    assert log[restarted + 1] == IngestionStarted((IngestionStep.PARSE, IngestionStep.UNITS, IngestionStep.EMBED))
    assert client.get(f"/api/v1/documents/{document_id}/file").content == MARKDOWN  # the same source file


def test_a_document_without_text_fails_the_same_way_when_restarted(client: TestClient, worker: Worker) -> None:
    # Its failed run stored its units (none of them) but no blocks; resuming that state refused to store the units
    # again ("units are already stored"). A restart starts from nothing, so it fails for its own reason again.
    document_id = upload(client, "empty.md", b"")["id"]
    worker.run_next()
    first = status(client, document_id)

    assert client.post(f"/api/v1/documents/{document_id}/ingestion").status_code == 202
    worker.run_next()

    assert first["status"] == "failed" and "no text to embed" in first["error"]
    assert status(client, document_id) == first


def test_requesting_ingestion_does_nothing_unless_the_document_failed(
    client: TestClient, settings: Settings, worker: Worker
) -> None:
    document_id = upload(client)["id"]
    queue = JobQueue(create_db_engine(settings))

    queued = client.post(f"/api/v1/documents/{document_id}/ingestion")
    assert queued.status_code == 202 and queued.json()["processing"]["status"] == "queued"
    queue.claim_next()
    running = client.post(f"/api/v1/documents/{document_id}/ingestion")
    assert running.status_code == 202 and running.json()["processing"]["status"] == "running"
    assert queue.claim_next() is None  # no second job was queued
    queue.fail_interrupted(INTERRUPTED)
    client.post(f"/api/v1/documents/{document_id}/ingestion")  # failed: restarted
    worker.run_next()
    ready = client.post(f"/api/v1/documents/{document_id}/ingestion")
    assert ready.status_code == 200 and ready.json()["processing"]["status"] == "ready"
    assert queue.claim_next() is None
    assert client.post("/api/v1/documents/nope/ingestion").status_code == 404


def test_an_earlier_attempts_failure_is_not_shown_for_a_restarted_one(
    client: TestClient, settings: Settings, worker: Worker, embedder: FakeEmbedder
) -> None:
    document_id = upload(client)["id"]
    embedder.fail = True
    worker.run_next()
    client.post(f"/api/v1/documents/{document_id}/ingestion")
    queue = JobQueue(create_db_engine(settings))
    queue.claim_next()

    assert status(client, document_id) == {"status": "running", "progress": None, "error": None}
    queue.fail_interrupted(INTERRUPTED)  # stopped before the new run recorded anything
    assert status(client, document_id) == {"status": "failed", "progress": None, "error": INTERRUPTED}


def stored(engine: Engine, document_id: str) -> dict[str, int]:
    """How many rows of each stored step the document has, and of its lexical index."""
    with engine.connect() as connection:
        return {
            table: connection.execute(
                text(f"SELECT count(*) FROM {table} WHERE document_id = :id"), {"id": document_id}
            ).scalar_one()
            for table in ("blocks", "units", "unit_configs", "units_fts")
        }


def test_a_job_interrupted_by_a_stopped_worker_shows_as_failed(
    client: TestClient, settings: Settings, worker: Worker
) -> None:
    document_id = upload(client)["id"]
    queue = JobQueue(create_db_engine(settings))
    queue.claim_next()  # the worker was killed while running it

    assert status(client, document_id)["status"] == "running"
    queue.fail_interrupted(INTERRUPTED)  # what the next worker does when it starts
    assert status(client, document_id) == {"status": "failed", "progress": None, "error": INTERRUPTED}


def test_a_running_ingestion_shows_its_latest_progress(client: TestClient, settings: Settings) -> None:
    document_id = DocumentId(upload(client)["id"])
    JobQueue(create_db_engine(settings)).claim_next()
    events = DocumentEventRepository(create_db_engine(settings))
    events.append(document_id, IngestionStarted((IngestionStep.PARSE,)))
    assert status(client, document_id) == {"status": "running", "progress": None, "error": None}

    events.append(document_id, IngestionProgressed(ProgressEvent(Stage.ANALYSE_LAYOUT, 3, 12)))

    assert status(client, document_id)["progress"] == {
        "stage": "analyse_layout",
        "done": 3,
        "total": 12,
        "finished": False,
    }


def test_a_document_is_deleted_with_its_stored_file(client: TestClient, worker: Worker, tmp_path: Path) -> None:
    document_id = upload(client)["id"]
    worker.run_next()

    assert client.delete(f"/api/v1/documents/{document_id}").status_code == 204

    assert client.get(f"/api/v1/documents/{document_id}").status_code == 404
    assert not any((tmp_path / "documents").glob("*"))
    assert client.delete(f"/api/v1/documents/{document_id}").status_code == 404


def test_deleting_a_queued_document_cancels_its_ingestion(client: TestClient, worker: Worker) -> None:
    document_id = upload(client)["id"]

    assert client.delete(f"/api/v1/documents/{document_id}").status_code == 204
    assert worker.run_next() is False


def test_a_document_being_ingested_cannot_be_deleted(client: TestClient, settings: Settings) -> None:
    document_id = upload(client)["id"]
    JobQueue(create_db_engine(settings)).claim_next()

    response = client.delete(f"/api/v1/documents/{document_id}")

    assert response.status_code == 409 and "being ingested" in response.json()["detail"]
    assert status(client, document_id)["status"] == "running"


def test_a_document_in_a_collection_is_deleted_and_the_collection_and_its_sessions_stay(
    client: TestClient, worker: Worker, settings: Settings
) -> None:
    document_id = upload(client)["id"]
    worker.run_next()
    collections = create_collection_service(settings)
    collection = collections.create("papers", [DocumentId(document_id)])
    sessions = SessionRepository(create_db_engine(settings))
    session = sessions.create(collection.id, datetime.now(UTC))

    assert client.delete(f"/api/v1/documents/{document_id}").status_code == 204

    assert client.get(f"/api/v1/documents/{document_id}").status_code == 404
    assert collections.documents(collection.id) == []  # the collection stays, empty
    assert sessions.get(session.id).collection_id == collection.id


# --- pagination (ADR 0008) ----------------------------------------------------------------------------------------


def page(client: TestClient, query: str = "") -> dict[str, Any]:
    response = client.get(f"/api/v1/documents{query}")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def names(body: dict[str, Any]) -> list[str]:
    return [document["name"] for document in body["items"]]


def uploads(client: TestClient, count: int) -> list[str]:
    """Upload ``count`` documents, d0.md first: the list shows them newest first (the last uploaded first)."""
    return [upload(client, f"d{index}.md")["name"] for index in range(count)]


def test_the_first_page_by_default_and_an_empty_library(client: TestClient) -> None:
    assert page(client) == {"items": [], "total": 0, "offset": 0, "limit": 50}

    uploads(client, 3)

    assert page(client) | {"items": None} == {"items": None, "total": 3, "offset": 0, "limit": 50}
    assert names(page(client)) == ["d2.md", "d1.md", "d0.md"]


def test_an_explicit_page_and_a_partial_last_page(client: TestClient) -> None:
    uploads(client, 5)  # newest first: d4 d3 d2 d1 d0

    assert names(page(client, "?offset=1&limit=2")) == ["d3.md", "d2.md"]
    last = page(client, "?offset=4&limit=2")
    assert (names(last), last["total"], last["offset"], last["limit"]) == (["d0.md"], 5, 4, 2)


def test_an_offset_at_or_beyond_the_total_gives_no_items_and_the_true_total(client: TestClient) -> None:
    uploads(client, 2)

    assert page(client, "?offset=2") == {"items": [], "total": 2, "offset": 2, "limit": 50}
    assert page(client, "?offset=999&limit=200") == {"items": [], "total": 2, "offset": 999, "limit": 200}


@pytest.mark.parametrize(
    "query",
    ["?limit=0", "?limit=201", "?limit=-1", "?offset=-1", "?limit=ten", "?offset=1.5"],
    ids=["zero-limit", "limit-above-maximum", "negative-limit", "negative-offset", "not-a-number", "not-an-integer"],
)
def test_invalid_page_parameters_are_refused_not_adjusted(client: TestClient, query: str) -> None:
    assert client.get(f"/api/v1/documents{query}").status_code == 422


def test_the_largest_page_is_200(client: TestClient) -> None:
    assert page(client, "?limit=200")["limit"] == 200


def test_documents_created_at_the_same_instant_are_ordered_by_id(client: TestClient, settings: Settings) -> None:
    uploads(client, 4)
    with create_db_engine(settings).begin() as connection:
        connection.execute(text("UPDATE documents SET created_at = '2026-12-01 12:00:00.000000'"))
        ids = sorted(connection.execute(text("SELECT id FROM documents")).scalars(), reverse=True)

    pages = [page(client, f"?offset={offset}&limit=1")["items"][0]["id"] for offset in range(4)]

    assert pages == ids == [document["id"] for document in page(client)["items"]]


def test_each_document_on_a_page_has_its_processing(client: TestClient, worker: Worker) -> None:
    uploads(client, 3)
    worker.run_next()  # d0, the oldest, is ingested; d1 and d2 stay queued

    statuses = {document["name"]: document["processing"]["status"] for document in page(client)["items"]}

    assert statuses == {"d2.md": "queued", "d1.md": "queued", "d0.md": "ready"}
    assert [d["processing"]["status"] for d in page(client, "?offset=2")["items"]] == ["ready"]


def test_the_list_can_be_limited_to_some_statuses(
    client: TestClient, settings: Settings, worker: Worker, embedder: FakeEmbedder
) -> None:
    uploads(client, 4)
    worker.run_next()  # d0 ready
    embedder.fail = True
    worker.run_next()  # d1 failed
    JobQueue(create_db_engine(settings)).claim_next()  # d2 running; d3 stays queued

    def names(query: str) -> tuple[list[str], int]:
        body = page(client, query)
        return [d["name"] for d in body["items"]], body["total"]

    assert names("?status=failed") == (["d1.md"], 1)
    assert names("?status=queued&status=running") == (["d3.md", "d2.md"], 2)  # newest first, as unfiltered
    assert names("?status=ready&status=failed&limit=1&offset=1") == (["d0.md"], 2)
    assert names("") == (["d3.md", "d2.md", "d1.md", "d0.md"], 4)
    statuses = [d["processing"]["status"] for d in page(client, "?status=running&status=failed")["items"]]
    assert statuses == ["running", "failed"]
    assert client.get("/api/v1/documents?status=done").status_code == 422


def test_a_page_costs_the_same_number_of_queries_whatever_its_size(client: TestClient, settings: Settings) -> None:
    from sqlalchemy.engine import Engine

    uploads(client, 6)
    statements: list[str] = []

    def count(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        statements.append(statement)

    event.listen(Engine, "before_cursor_execute", count)
    try:
        page(client, "?limit=2")
        small = len(statements)
        statements.clear()
        page(client, "?limit=6")
        large = len(statements)
    finally:
        event.remove(Engine, "before_cursor_execute", count)

    assert small == large, (small, large)


# --- collections (ADR 0009) ---------------------------------------------------------------------------------------


def ready(client: TestClient, worker: Worker, name: str = "notes.md") -> str:
    """A document uploaded and ingested: ready to join a collection."""
    document_id: str = upload(client, name)["id"]
    assert worker.run_next()
    return document_id


def collection(client: TestClient, name: str = "Research", document_ids: list[str] | None = None) -> dict[str, Any]:
    response = client.post("/api/v1/collections", json={"name": name, "document_ids": document_ids or []})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def test_a_collection_is_created_empty_or_with_ready_documents(client: TestClient, worker: Worker) -> None:
    document_id = ready(client, worker)

    empty = collection(client, "  Empty  ")
    full = collection(client, "Full", [document_id])

    assert (empty["name"], empty["document_count"]) == ("Empty", 0)
    assert full["document_count"] == 1
    assert client.get(f"/api/v1/collections/{full['id']}").json() == full


def test_creating_a_collection_refuses_a_blank_name_and_documents_not_ready(client: TestClient) -> None:
    queued = upload(client)["id"]

    blank = client.post("/api/v1/collections", json={"name": "  "})
    not_ready = client.post("/api/v1/collections", json={"name": "Research", "document_ids": [queued, "missing"]})

    assert blank.status_code == 422 and "needs a name" in blank.json()["detail"]
    assert not_ready.status_code == 409
    assert "2 document(s) cannot be in a collection" in not_ready.json()["detail"]
    assert "missing: no such document" in not_ready.json()["detail"]
    assert client.get("/api/v1/collections").json()["total"] == 1  # the default collection alone


def test_collections_are_paged_the_default_first_then_newest_first(client: TestClient) -> None:
    names = [collection(client, f"col{index}")["name"] for index in range(3)]

    first = client.get("/api/v1/collections?limit=3").json()

    assert ([c["name"] for c in first["items"]], first["total"]) == (["All docs", "col2", "col1"], 4)
    assert [c["is_default"] for c in first["items"]] == [True, False, False]
    assert [c["name"] for c in client.get("/api/v1/collections?offset=3").json()["items"]] == names[:1]
    assert client.get("/api/v1/collections?limit=201").status_code == 422


def test_a_collection_is_renamed_keeping_its_identity(client: TestClient, worker: Worker) -> None:
    created = collection(client, "Research", [ready(client, worker)])

    renamed = client.patch(f"/api/v1/collections/{created['id']}", json={"name": "Papers"})

    assert renamed.status_code == 200 and renamed.json() == created | {"name": "Papers"}
    assert client.patch(f"/api/v1/collections/{created['id']}", json={"name": " "}).status_code == 422
    assert client.patch("/api/v1/collections/missing", json={"name": "Papers"}).status_code == 404


def test_a_collections_documents_are_paged_most_recently_added_first_with_processing(
    client: TestClient, worker: Worker
) -> None:
    first, second = ready(client, worker, "a.md"), ready(client, worker, "b.md")
    created = collection(client, "Research", [first])
    client.post(f"/api/v1/collections/{created['id']}/documents", json={"document_ids": [second]})

    page = client.get(f"/api/v1/collections/{created['id']}/documents?limit=1").json()

    assert ([d["name"] for d in page["items"]], page["total"], page["limit"]) == (["b.md"], 2, 1)
    assert page["items"][0]["processing"] == {"status": "ready", "progress": None, "error": None}
    assert client.get("/api/v1/collections/missing/documents").status_code == 404


def test_documents_are_added_in_a_batch_and_ones_already_in_are_left(client: TestClient, worker: Worker) -> None:
    first, second = ready(client, worker, "a.md"), ready(client, worker, "b.md")
    created = collection(client, "Research", [first])
    path = f"/api/v1/collections/{created['id']}/documents"

    added = client.post(path, json={"document_ids": [first, second]})

    assert added.status_code == 200 and added.json() == {"added": [second]}
    assert client.get(f"/api/v1/collections/{created['id']}").json()["document_count"] == 2
    queued = upload(client)["id"]
    assert client.post(path, json={"document_ids": [queued]}).status_code == 409
    assert client.post("/api/v1/collections/missing/documents", json={"document_ids": [first]}).status_code == 404


def test_a_document_is_removed_from_a_collection_and_kept(client: TestClient, worker: Worker) -> None:
    document_id = ready(client, worker)
    created = collection(client, "Research", [document_id])
    path = f"/api/v1/collections/{created['id']}/documents/{document_id}"

    assert client.delete(path).status_code == 204
    assert client.get(f"/api/v1/collections/{created['id']}").json()["document_count"] == 0
    assert client.get(f"/api/v1/documents/{document_id}").status_code == 200
    assert client.delete(path).status_code == 404  # no longer a member
    assert client.delete(f"/api/v1/collections/missing/documents/{document_id}").status_code == 404


def test_a_collection_is_deleted_unless_sessions_belong_to_it(
    client: TestClient, worker: Worker, settings: Settings
) -> None:
    document_id = ready(client, worker)
    kept, investigated = collection(client, "Kept", [document_id]), collection(client, "Investigated")
    SessionRepository(create_db_engine(settings)).create(CollectionId(investigated["id"]), datetime.now(UTC))

    assert client.delete(f"/api/v1/collections/{kept['id']}").status_code == 204
    refused = client.delete(f"/api/v1/collections/{investigated['id']}")
    assert refused.status_code == 409 and "has agent sessions" in refused.json()["detail"]
    assert client.get(f"/api/v1/documents/{document_id}").status_code == 200
    assert client.delete("/api/v1/collections/missing").status_code == 404


def test_deleting_a_document_takes_it_out_of_its_collections(client: TestClient, worker: Worker) -> None:
    document_id = ready(client, worker)
    created = collection(client, "Research", [document_id])

    client.delete(f"/api/v1/documents/{document_id}")

    assert client.get(f"/api/v1/collections/{created['id']}").json()["document_count"] == 0


def test_pages_of_collections_and_their_documents_cost_a_fixed_number_of_queries(
    client: TestClient, worker: Worker
) -> None:
    from sqlalchemy.engine import Engine

    documents = [ready(client, worker, f"d{index}.md") for index in range(4)]
    created = collection(client, "Research", documents)
    for index in range(3):
        collection(client, f"col{index}", documents[:index])
    statements: list[str] = []

    def count(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        statements.append(statement)

    def queries(path: str) -> int:
        statements.clear()
        assert client.get(path).status_code == 200
        return len(statements)

    event.listen(Engine, "before_cursor_execute", count)
    try:
        assert queries("/api/v1/collections?limit=1") == queries("/api/v1/collections?limit=4")
        documents_path = f"/api/v1/collections/{created['id']}/documents"
        assert queries(f"{documents_path}?limit=1") == queries(f"{documents_path}?limit=4")
    finally:
        event.remove(Engine, "before_cursor_execute", count)


@pytest.mark.parametrize(("name", "status"), [("ab", 422), ("x" * 101, 422), ("abc", 201), ("x" * 100, 201)])
def test_collection_names_are_checked_when_created_and_renamed(client: TestClient, name: str, status: int) -> None:
    created = client.post("/api/v1/collections", json={"name": name})
    assert created.status_code == status

    existing = collection(client, "Research")
    renamed = client.patch(f"/api/v1/collections/{existing['id']}", json={"name": name})
    assert renamed.status_code == (200 if status == 201 else 422)


# --- a document's original file --------------------------------------------------------------------------------------


def stored_file(tmp_path: Path) -> Path:
    (path,) = list((tmp_path / "documents").iterdir())
    return path


def test_a_documents_original_file_is_served_inline_whatever_its_ingestion(client: TestClient) -> None:
    document_id = upload(client, "Notes on Évora.md")["id"]  # queued: nothing ingested yet

    response = client.get(f"/api/v1/documents/{document_id}/file")

    assert response.status_code == 200 and response.content == MARKDOWN
    assert response.headers["content-type"] == "text/markdown; charset=utf-8"
    assert response.headers["content-disposition"].startswith("inline;")
    assert "filename*=utf-8''Notes%20on%20%C3%89vora.md" in response.headers["content-disposition"]
    assert response.headers["accept-ranges"] == "bytes"


def test_byte_ranges_of_the_original_file_are_served(client: TestClient) -> None:
    document_id = upload(client)["id"]
    path = f"/api/v1/documents/{document_id}/file"

    first = client.get(path, headers={"Range": "bytes=0-6"})
    tail = client.get(path, headers={"Range": "bytes=-5"})
    beyond = client.get(path, headers={"Range": f"bytes={len(MARKDOWN) + 10}-"})

    assert (first.status_code, first.content) == (206, MARKDOWN[:7])
    assert first.headers["content-range"] == f"bytes 0-6/{len(MARKDOWN)}"
    assert (tail.status_code, tail.content) == (206, MARKDOWN[-5:])
    assert beyond.status_code == 416


def test_a_pdf_is_served_as_a_pdf(client: TestClient) -> None:
    content = b"%PDF-1.7\n%stub\n"
    document_id = upload(client, "paper.pdf", content)["id"]

    response = client.get(f"/api/v1/documents/{document_id}/file")

    assert (response.headers["content-type"], response.content) == ("application/pdf", content)


def test_an_unknown_document_or_a_missing_file_is_not_found(client: TestClient, tmp_path: Path) -> None:
    document_id = upload(client)["id"]
    stored_file(tmp_path).unlink()

    missing = client.get(f"/api/v1/documents/{document_id}/file")

    assert missing.status_code == 404 and "original file" in missing.json()["detail"]
    assert client.get("/api/v1/documents/nope/file").status_code == 404


def test_an_unreadable_file_is_a_server_error(client: TestClient, tmp_path: Path) -> None:
    document_id = upload(client)["id"]
    stored = stored_file(tmp_path)
    stored.chmod(0)
    try:
        response = client.get(f"/api/v1/documents/{document_id}/file")
    finally:
        stored.chmod(0o600)

    assert response.status_code == 500 and "permission denied" in response.json()["detail"]


# --- name search (ADR 0009) ---------------------------------------------------------------------------------------


def listed(client: TestClient, path: str) -> tuple[list[str], int]:
    response = client.get(f"/api/v1/{path}")
    assert response.status_code == 200, response.text
    body = response.json()
    return [item["name"] for item in body["items"]], body["total"]


def test_documents_are_searched_by_name_alone_or_with_statuses(
    client: TestClient, worker: Worker, embedder: FakeEmbedder
) -> None:
    ready(client, worker, "Quarterly Financial Report.md")
    embedder.fail = True
    ready(client, worker, "quarterly-plan.md")  # its ingestion fails
    upload(client, "Straße.md")  # stays queued

    assert listed(client, "documents?name=QUARTERLY") == (["quarterly-plan.md", "Quarterly Financial Report.md"], 2)
    assert listed(client, "documents?name=financial%20report") == (["Quarterly Financial Report.md"], 1)
    assert listed(client, "documents?name=quarterly&status=ready") == (["Quarterly Financial Report.md"], 1)
    assert listed(client, "documents?name=quarterly&status=failed&status=queued") == (["quarterly-plan.md"], 1)
    assert listed(client, "documents?name=strasse") == (["Straße.md"], 1)
    assert listed(client, "documents?name=quaterly") == ([], 0)
    assert listed(client, "documents?name=quarterly&limit=1&offset=1") == (["Quarterly Financial Report.md"], 2)
    assert listed(client, "documents?name=")[1] == 3  # blank: every document


def test_collections_and_a_collections_documents_are_searched_by_name(client: TestClient, worker: Worker) -> None:
    notes, report = ready(client, worker, "notes.md"), ready(client, worker, "Annual Report.md")
    research = collection(client, "Market Research", [notes, report])
    collection(client, "Reading list")
    collection(client, "research archive")

    assert listed(client, "collections?name=RESEARCH") == (["research archive", "Market Research"], 2)
    assert listed(client, "collections?name=research&limit=1") == (["research archive"], 2)
    assert listed(client, "collections?name=list") == (["Reading list"], 1)
    members = f"collections/{research['id']}/documents"
    assert listed(client, f"{members}?name=report") == (["Annual Report.md"], 1)
    assert listed(client, f"{members}?name=.md") == listed(client, members)  # the collection's own order
    assert client.get("/api/v1/collections/nope/documents?name=x").status_code == 404


def test_only_collections_with_documents_are_eligible_filtered_before_pagination(
    client: TestClient, worker: Worker
) -> None:
    notes, report = ready(client, worker, "notes.md"), ready(client, worker, "Annual Report.md")
    collection(client, "Market Research", [notes])
    collection(client, "Empty research")
    reading = collection(client, "Reading list", [notes, report])
    collection(client, "Empty list")

    # The default collection holds both documents (they joined it as they became ready): it is eligible, and first.
    assert listed(client, "collections?eligible=true") == (["All docs", "Reading list", "Market Research"], 3)
    assert listed(client, "collections?eligible=true&limit=1") == (["All docs"], 3)  # the total: eligible only
    assert listed(client, "collections?eligible=true&offset=2") == (["Market Research"], 3)
    assert listed(client, "collections?eligible=true&name=research") == (["Market Research"], 1)
    assert listed(client, "collections")[1] == 5  # without it: every collection, as before
    assert listed(client, "collections?eligible=false")[1] == 5

    for document_id in (notes, report):  # emptied: no longer eligible
        client.delete(f"/api/v1/collections/{reading['id']}/documents/{document_id}")
    assert listed(client, "collections?eligible=true") == (["All docs", "Market Research"], 2)


def test_an_empty_collection_refused_to_a_session_is_a_conflict() -> None:
    from fastapi import FastAPI

    from yada.api.errors import install
    from yada.services.session_service import CollectionNotEligibleError

    app = FastAPI()
    install(app)

    @app.get("/refused")
    def refused() -> None:
        raise CollectionNotEligibleError("collection 'Empty' has no documents: add documents to it to analyse it")

    response = TestClient(app).get("/refused")

    assert (response.status_code, response.json()) == (
        409,
        {"detail": "collection 'Empty' has no documents: add documents to it to analyse it"},
    )


# --- a document's collections (ADR 0009) --------------------------------------------------------------------------


def test_a_documents_collections_are_paged_newest_first_with_their_counts(client: TestClient, worker: Worker) -> None:
    shared, other = ready(client, worker, "shared.md"), ready(client, worker, "other.md")
    research = collection(client, "Research", [shared, other])
    collection(client, "Unrelated", [other])
    legal = collection(client, "Legal", [shared])
    empty_handed = ready(client, worker, "alone.md")

    first = client.get(f"/api/v1/documents/{shared}/collections?limit=1").json()
    rest = client.get(f"/api/v1/documents/{shared}/collections?offset=1").json()

    # The default collection first (every ready document joined it), then newest first.
    default = first["items"][0]
    assert (default["name"], default["is_default"], default["document_count"]) == ("All docs", True, 3)
    assert [(c["id"], c["document_count"]) for c in rest["items"]] == [(legal["id"], 1), (research["id"], 2)]
    assert (first["total"], first["limit"], rest["offset"]) == (3, 1, 1)
    alone = client.get(f"/api/v1/documents/{empty_handed}/collections").json()
    assert ([c["id"] for c in alone["items"]], alone["total"]) == ([default["id"]], 1)
    assert client.get("/api/v1/documents/nope/collections").status_code == 404
    assert client.get(f"/api/v1/documents/{shared}/collections?limit=0").status_code == 422


def test_a_documents_collections_follow_its_memberships(client: TestClient, worker: Worker) -> None:
    document_id = ready(client, worker)
    research = collection(client, "Research")

    def ids() -> list[str]:
        return [c["id"] for c in client.get(f"/api/v1/documents/{document_id}/collections").json()["items"]]

    default = ids()  # the default collection, which it joined as it became ready
    client.post(f"/api/v1/collections/{research['id']}/documents", json={"document_ids": [document_id]})
    assert ids() == [*default, research["id"]]
    client.delete(f"/api/v1/collections/{research['id']}/documents/{document_id}")
    assert ids() == default


# --- sessions --------------------------------------------------------------------------------------------------------


def research(client: TestClient, worker: Worker) -> dict[str, Any]:
    """A collection with a ready document: one a session can investigate."""
    return collection(client, "Research", [ready(client, worker)])


def create_session(client: TestClient, collection_id: str) -> dict[str, Any]:
    response = client.post("/api/v1/sessions", json={"collection_id": collection_id})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def sessions_listed(client: TestClient, query: str = "") -> tuple[list[str], int]:
    body = client.get(f"/api/v1/sessions{query}").json()
    return [item["title"] for item in body["items"]], body["total"]


def test_a_session_is_created_for_a_collection_with_documents_and_titled_from_its_number(
    client: TestClient, worker: Worker
) -> None:
    investigated = research(client, worker)

    first, second = create_session(client, investigated["id"]), create_session(client, investigated["id"])

    assert set(first) == {
        "id",
        "title",
        "collection_id",
        "collection_name",
        "created_at",
        "last_active_at",
        "investigation",
    }
    assert first["investigation"] is None  # nothing asked yet
    assert (first["title"], first["collection_id"], first["collection_name"]) == (
        "Session 1",
        investigated["id"],
        "Research",
    )
    assert first["last_active_at"] == first["created_at"]  # creation is activity
    assert second["title"] == "Session 2"
    assert client.get(f"/api/v1/sessions/{first['id']}").json() == first


def test_a_session_is_refused_for_a_missing_or_empty_collection(client: TestClient) -> None:
    empty = collection(client, "Empty")

    missing = client.post("/api/v1/sessions", json={"collection_id": "nope"})
    refused = client.post("/api/v1/sessions", json={"collection_id": empty["id"]})

    assert missing.status_code == 404
    assert (refused.status_code, refused.json()["detail"]) == (
        409,
        "collection 'Empty' has no documents: add documents to it to analyse it",
    )
    assert client.post("/api/v1/sessions", json={}).status_code == 422
    assert sessions_listed(client) == ([], 0)


def test_sessions_are_listed_most_recently_active_first_with_ties_by_id(
    client: TestClient, worker: Worker, settings: Settings
) -> None:
    investigated = research(client, worker)
    first, second, third = (create_session(client, investigated["id"]) for _ in range(3))
    repository = SessionRepository(create_db_engine(settings))
    later = datetime.now(UTC) + timedelta(minutes=1)
    for created in (first, second):  # active at the same instant, after the third
        repository.record_activity(SessionId(created["id"]), later)
    tied = sorted((first, second), key=lambda s: s["id"], reverse=True)  # by ID, descending

    page = client.get("/api/v1/sessions?limit=2").json()
    rest = client.get("/api/v1/sessions?offset=2").json()

    assert [s["id"] for s in page["items"] + rest["items"]] == [tied[0]["id"], tied[1]["id"], third["id"]]
    assert (page["total"], page["offset"], page["limit"], rest["total"]) == (3, 0, 2, 3)
    assert {s["collection_name"] for s in page["items"]} == {"Research"}
    assert client.get("/api/v1/sessions?limit=201").status_code == 422


def test_a_session_is_renamed_without_counting_as_activity_and_titles_may_repeat(
    client: TestClient, worker: Worker
) -> None:
    investigated = research(client, worker)
    first, second = create_session(client, investigated["id"]), create_session(client, investigated["id"])

    renamed = client.patch(f"/api/v1/sessions/{first['id']}", json={"title": "  Privacy questions  "})
    again = client.patch(f"/api/v1/sessions/{second['id']}", json={"title": "Privacy questions"})

    assert renamed.status_code == 200 and again.status_code == 200
    assert renamed.json() == {**first, "title": "Privacy questions"}  # last_active_at unchanged
    assert sessions_listed(client)[0] == ["Privacy questions", "Privacy questions"]  # still in their order of activity
    for title in ("  ", "ab", "x" * 101):
        assert client.patch(f"/api/v1/sessions/{first['id']}", json={"title": title}).status_code == 422
    assert client.patch("/api/v1/sessions/nope", json={"title": "A title"}).status_code == 404
    assert client.get("/api/v1/sessions/nope").status_code == 404


def test_a_session_is_deleted_with_its_history_never_its_collection_or_documents(
    client: TestClient, worker: Worker, settings: Settings
) -> None:
    investigated = research(client, worker)
    session = create_session(client, investigated["id"])
    repository = SessionRepository(create_db_engine(settings))
    now = datetime.now(UTC)
    repository.acquire(SessionId(session["id"]), "run", now, now + timedelta(seconds=30))
    repository.append(SessionId(session["id"]), "run", 1, TurnStarted("Q?", "Research", RefChanges()), now, now)
    repository.release(SessionId(session["id"]), "run")

    deleted = client.delete(f"/api/v1/sessions/{session['id']}")

    assert deleted.status_code == 204
    assert client.get(f"/api/v1/sessions/{session['id']}").status_code == 404
    assert repository.events(SessionId(session["id"])) == []
    assert client.get(f"/api/v1/collections/{investigated['id']}").json()["document_count"] == 1  # kept, with its own
    assert client.delete(f"/api/v1/sessions/{session['id']}").status_code == 404
    assert create_session(client, investigated["id"])["title"] == "Session 2"  # its number is not given again


def test_a_session_is_not_deleted_while_a_run_holds_it(client: TestClient, worker: Worker, settings: Settings) -> None:
    session = create_session(client, research(client, worker)["id"])
    repository = SessionRepository(create_db_engine(settings))
    now = datetime.now(UTC)
    repository.acquire(SessionId(session["id"]), "run", now, now + timedelta(minutes=5))  # a run holds it

    refused = client.delete(f"/api/v1/sessions/{session['id']}")

    assert refused.status_code == 409 and "cannot be deleted until that ends" in refused.json()["detail"]
    assert client.get(f"/api/v1/sessions/{session['id']}").status_code == 200
    repository.acquire(SessionId(session["id"]), "run", now, now - timedelta(seconds=1))  # its lease has expired
    assert client.delete(f"/api/v1/sessions/{session['id']}").status_code == 204


def _answered(settings: Settings, session_id: str, block_id: str) -> None:
    """Record in session ``session_id``'s log a turn whose answer cites block ``block_id`` as ``S1``."""
    repository = SessionRepository(create_db_engine(settings))
    now = datetime.now(UTC)
    shown = RefChanges((Ref("S1", RefKind.PASSAGE, Entity.BLOCK, block_id),))
    repository.acquire(SessionId(session_id), "run", now, now + timedelta(seconds=30))
    for recorded in (
        TurnStarted("What are the notes about?", "Research", shown),
        TurnFinished("They are notes [S1].", ("S1",), ("S1",), Validation.VALID, ()),
    ):
        repository.append(SessionId(session_id), "run", 1, recorded, now, now + timedelta(seconds=30))
    repository.release(SessionId(session_id), "run")


def test_a_sessions_conversation_describes_its_sources_and_keeps_them_once_their_document_is_gone(
    client: TestClient, worker: Worker, settings: Settings
) -> None:
    investigated = research(client, worker)
    document_id = client.get(f"/api/v1/collections/{investigated['id']}/documents").json()["items"][0]["id"]
    with create_db_engine(settings).connect() as connection:
        block_id = connection.execute(
            text("select id from blocks where document_id = :d and type != 'section' order by id limit 1"),
            {"d": document_id},
        ).scalar_one()
    session = create_session(client, investigated["id"])
    _answered(settings, session["id"], block_id)

    read = client.get(f"/api/v1/sessions/{session['id']}/conversation")

    assert read.status_code == 200, read.text
    body = read.json()
    assert body["session"] == client.get(f"/api/v1/sessions/{session['id']}").json()
    (turn,) = body["turns"]
    assert (turn["question"], turn["state"], turn["outcome"], turn["answer"], turn["validation"]) == (
        "What are the notes about?",
        "finished",
        "answered",
        "They are notes [S1].",
        "valid",
    )
    (source,) = turn["sources"]
    assert (source["key"], source["entity"], source["id"], source["available"]) == ("S1", "block", block_id, True)
    assert (source["document_id"], source["document_name"], source["block_ids"], source["pages"]) == (
        document_id,
        "notes.md",
        [block_id],
        [],  # Markdown has no pages: the block identifies the evidence
    )

    client.delete(f"/api/v1/collections/{investigated['id']}/documents/{document_id}")  # it leaves the collection
    assert client.get(f"/api/v1/sessions/{session['id']}/conversation").json()["turns"][0]["sources"] == [source]
    assert client.delete(f"/api/v1/documents/{document_id}").status_code == 204  # deleted
    (gone,) = client.get(f"/api/v1/sessions/{session['id']}/conversation").json()["turns"][0]["sources"]
    assert gone == {
        **source,
        "available": False,
        "document_id": None,
        "document_name": None,
        "block_ids": [],
        "section": None,
        "document_file_type": None,  # its type and path went with it
        "section_path": None,
    }
    assert client.get("/api/v1/sessions/nope/conversation").status_code == 404


def test_a_conversation_stays_readable_with_its_section_names_when_its_source_files_are_missing(
    client: TestClient, worker: Worker, settings: Settings, tmp_path: Path
) -> None:
    investigated = research(client, worker)
    document_id = client.get(f"/api/v1/collections/{investigated['id']}/documents").json()["items"][0]["id"]
    with create_db_engine(settings).connect() as connection:
        section_id, block_id = connection.execute(
            text(
                "select section.id, block.id from blocks section join blocks block on block.parent_id = section.id"
                " where section.document_id = :d and section.type = 'section' and block.type != 'section' limit 1"
            ),
            {"d": document_id},
        ).one()
    session = create_session(client, investigated["id"])
    repository = SessionRepository(create_db_engine(settings))
    now = datetime(2026, 12, 4, 9, tzinfo=UTC)
    repository.acquire(SessionId(session["id"]), "run", now, now + timedelta(days=1))
    keyed = RefChanges(
        (Ref("H1", RefKind.SECTION, Entity.BLOCK, section_id), Ref("S1", RefKind.PASSAGE, Entity.BLOCK, block_id))
    )
    for recorded in (
        TurnStarted("What are the notes about?", "Research", keyed),
        ToolStarted(ToolCall("c1", "read_section", {"section": "H1"})),
        ToolFinished("c1", "the section", False, RefChanges(), ()),
        TurnFinished("They are notes [S1].", ("S1",), ("S1",), Validation.VALID, ()),
    ):
        repository.append(SessionId(session["id"]), "run", 1, recorded, now, now + timedelta(days=1))
    repository.release(SessionId(session["id"]), "run")
    conversation = f"/api/v1/sessions/{session['id']}/conversation"
    progress = f"/api/v1/sessions/{session['id']}/progress?cursor=0"
    read, followed = client.get(conversation).json(), client.get(progress).json()
    (turn,) = read["turns"]
    assert [step["text"] for step in turn["activity"]] == ["Read Notes."]  # the section by its heading
    (source,) = turn["sources"]
    assert (source["available"], source["document_name"], source["section"]) == (True, "notes.md", "Notes")

    stored_file(tmp_path).unlink()  # the library's document store, without the document's source

    without = client.get(conversation)  # nothing of it is read from the source: the same, still readable
    assert without.status_code == 200, without.text
    assert without.json()["turns"] == read["turns"]
    assert client.get(progress).json()["updates"] == followed["updates"]


def test_a_turns_details_measure_what_was_presented_and_name_its_sources_as_stored_now(
    client: TestClient, worker: Worker, settings: Settings, tmp_path: Path
) -> None:
    investigated = research(client, worker)
    document_id = client.get(f"/api/v1/collections/{investigated['id']}/documents").json()["items"][0]["id"]
    with create_db_engine(settings).connect() as connection:
        block_id = connection.execute(
            text("select id from blocks where document_id = :d and type != 'section' order by id limit 1"),
            {"d": document_id},
        ).scalar_one()
    session = create_session(client, investigated["id"])
    repository = SessionRepository(create_db_engine(settings))
    now = datetime(2026, 12, 4, 9, tzinfo=UTC)
    search = ToolCall("c1", "search_collection", {"query": "notes"})
    presented = (Shown(DocumentId(document_id), (BlockId(block_id),), Extent.COMPLETE),)
    repository.acquire(SessionId(session["id"]), "run", now, now + timedelta(days=1))
    keyed = RefChanges((Ref("S1", RefKind.PASSAGE, Entity.BLOCK, block_id),))
    log: list[TurnEvent] = [
        TurnStarted("What are the notes about?", "Research", RefChanges()),
        ToolStarted(search),
        ToolFinished("c1", "a result", False, keyed, presented),
        TurnFinished("They are notes [S1].", ("S1",), ("S1",), Validation.VALID, ()),
    ]
    for at, recorded in enumerate(log):
        moment = now + timedelta(minutes=at)
        repository.append(SessionId(session["id"]), "run", 1, recorded, moment, moment + timedelta(days=1))
    repository.release(SessionId(session["id"]), "run")
    url = f"/api/v1/sessions/{session['id']}/turns/1/details"

    read = client.get(url)

    assert read.status_code == 200, read.text
    body = read.json()
    assert (body["number"], body["state"], body["outcome"], body["validation"]) == (1, "finished", "answered", "valid")
    assert (body["elapsed_seconds"], body["pauses"], body["models"], body["tool_calls"]) == (180.0, [], [], 1)
    (step,) = body["activity"]
    assert (step["kind"], step["text"], step["returned"]) == ("tool", "Searched the collection for “notes”.", None)
    (document,) = body["presented"]
    assert (document["document_id"], document["document_name"]) == (document_id, "notes.md")
    assert document["blocks"]["presented_in_full"] == 1 and document["blocks"]["presented_in_part"] == 0
    assert [section["heading"] for section in document["sections"]] == ["Notes"]
    (source,) = body["sources"]
    assert (source["key"], source["available"], source["presented_in_turn"]) == ("S1", True, True)
    assert "excerpt" not in source  # a source names where its content is; its text is not read

    for stored in (tmp_path / "documents").rglob("*"):  # the library's document store, emptied
        if stored.is_file():
            stored.unlink()
    degraded = client.get(url)  # nothing of the details is read from the source
    assert degraded.status_code == 200, degraded.text
    assert degraded.json()["sources"] == body["sources"]
    (measured,) = degraded.json()["presented"]
    assert measured["blocks"] == document["blocks"]  # measured from the blocks, as stored
    assert [section["heading"] for section in measured["sections"]] == ["Notes"]  # stored, not read from the source
    assert degraded.json()["activity"] == body["activity"]

    assert client.get(f"/api/v1/sessions/{session['id']}/turns/2/details").status_code == 404
    assert client.get("/api/v1/sessions/nope/turns/1/details").status_code == 404
    assert client.get(f"/api/v1/sessions/{session['id']}/turns/0/details").status_code == 422


def test_a_session_this_version_cannot_read_is_a_conflict_and_is_kept(
    client: TestClient, worker: Worker, settings: Settings
) -> None:
    session = create_session(client, research(client, worker)["id"])
    with create_db_engine(settings).begin() as connection:  # a key from before keys had entities
        connection.execute(
            text(
                "insert into session_events (session_id, position, turn, kind, payload, created_at)"
                " values (:s, 0, 1, 'TurnStarted', :p, '2026-11-24')"
            ),
            {
                "s": session["id"],
                "p": '{"type": "TurnStarted", "question": "Q?", "documents": "R", '
                '"changes": {"refs": [{"key": "S1"}]}}',
            },
        )

    refused = client.get(f"/api/v1/sessions/{session['id']}/conversation")

    assert refused.status_code == 409
    assert "recorded by an earlier version of YADA" in refused.json()["detail"]
    assert client.get(f"/api/v1/sessions/{session['id']}").status_code == 200  # listed and readable as a summary
    for cursor in (0, 1):  # followed from any cursor, also with nothing new: refused alike
        assert client.get(f"/api/v1/sessions/{session['id']}/progress?cursor={cursor}").status_code == 409
    assert client.get(f"/api/v1/sessions/{session['id']}/turns/1/details").status_code == 409


def test_a_question_must_name_its_models_and_without_them_nothing_is_queued(client: TestClient, worker: Worker) -> None:
    session = create_session(client, research(client, worker)["id"])

    refused = client.post(f"/api/v1/sessions/{session['id']}/turns", json={"question": "What is it about?"})

    assert refused.status_code == 422 and "investigator" in refused.text and "curator" in refused.text
    assert client.get(f"/api/v1/sessions/{session['id']}").json() == session  # no investigation, no activity
    assert not worker.run_next()


def test_a_question_with_a_selection_is_queued_with_it_with_no_model_configured(
    client: TestClient, worker: Worker, settings: Settings
) -> None:
    session = create_session(client, research(client, worker)["id"])

    asked = client.post(
        f"/api/v1/sessions/{session['id']}/turns",
        json={"question": "What is it about?", "investigator": "qwen3.8-27b", "curator": "gemma4-31b"},
    )

    assert asked.status_code == 202, asked.text
    job = JobQueue(create_db_engine(settings)).latest("session", [session["id"]])[session["id"]]
    assert {k: job.input.get(k) for k in ("investigator", "curator")} == {
        "investigator": "qwen3.8-27b",
        "curator": "gemma4-31b",
    }


@pytest.mark.parametrize(
    ("selection", "message"),
    [
        ({"investigator": "qwen3.8-27b"}, "curator"),
        ({"curator": "gemma4-31b"}, "investigator"),
        ({"investigator": "no-such-model", "curator": "gemma4-31b"}, "model profile 'no-such-model' not found"),
        ({"investigator": "gemma4-31b", "curator": "qwen3.8-27b"}, "'qwen3.8-27b' cannot curate"),
    ],
    ids=["investigator-alone", "curator-alone", "unknown-profile", "curator-that-does-not-curate"],
)
def test_a_selection_that_cannot_be_used_is_refused_and_nothing_is_queued(
    client: TestClient, worker: Worker, selection: dict[str, str], message: str
) -> None:
    session = create_session(client, research(client, worker)["id"])

    refused = client.post(f"/api/v1/sessions/{session['id']}/turns", json={"question": "What is it?", **selection})

    assert refused.status_code == 422 and message in refused.text
    assert client.get(f"/api/v1/sessions/{session['id']}").json() == session  # no investigation, no activity
    assert not worker.run_next()


def scripted_worker(client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Worker:
    """A worker whose agents' model is scripted: a question pauses at its step limit, a resume answers. A model is
    configured (as far as the API checks)."""
    investigations = client.app.state.services.investigations  # type: ignore[attr-defined]
    monkeypatch.setattr(investigations, "_check_settings", lambda: None)
    monkeypatch.setattr(investigations, "_check_resume", lambda _recorded, _substitution: None)
    llm = ScriptedLlm(says("", call("c1", "a")), answers("They are notes [S1]."))

    def agents(collection_id: CollectionId, observer: Observer, models: ResolvedModels | None = None) -> Agent:
        return Agent(llm, FakeToolbox(), AgentLimits(max_steps=1), observer)

    engine = create_db_engine(settings)
    return Worker(
        JobQueue(engine),
        Executor(settings, SessionService(SessionRepository(engine), CollectionRepository(engine), agents)),
        settings.data_dir / "worker.lock",
    )


def test_a_resume_names_the_models_to_substitute_and_a_legacy_turn_needs_both(
    client: TestClient, worker: Worker, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = create_session(client, research(client, worker)["id"])
    run = scripted_worker(client, settings, monkeypatch)
    client.post(
        f"/api/v1/sessions/{session['id']}/turns",
        json={"question": "What are the notes about?", "investigator": "gemma4-31b", "curator": "gemma4-31b"},
    )
    assert run.run_next()  # paused at its step limit, with no run recorded (a legacy turn, as far as resuming goes)
    investigations = client.app.state.services.investigations  # type: ignore[attr-defined]
    investigations._check_resume = lambda recorded, substitution: resolve_resume(recorded, substitution, settings)
    resume = f"/api/v1/sessions/{session['id']}/resume"

    nothing = client.post(resume)
    one = client.post(resume, json={"investigator": "qwen3.8-27b"})
    unknown = client.post(resume, json={"investigator": "no-such-model", "curator": "gemma4-31b"})
    both = client.post(resume, json={"investigator": "qwen3.8-27b", "curator": "gemma4-31b"})

    assert one.status_code == 422 and "name both the investigator and the curator" in one.text
    assert nothing.status_code == 422 and "no recorded configuration to resume with" in nothing.text
    assert unknown.status_code == 422 and "model profile 'no-such-model' not found" in unknown.text
    assert both.status_code == 202, both.text
    job = JobQueue(create_db_engine(settings)).latest("session", [session["id"]])[session["id"]]
    assert job.input == {"turn": 1, "recorded": True, "investigator": "qwen3.8-27b", "curator": "gemma4-31b"}


def test_a_question_and_a_resume_are_queued_run_by_the_worker_and_shown_on_the_session(
    client: TestClient, worker: Worker, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = create_session(client, research(client, worker)["id"])
    run = scripted_worker(client, settings, monkeypatch)
    asked = client.post(
        f"/api/v1/sessions/{session['id']}/turns",
        json={"question": " What are the notes about? ", "investigator": "gemma4-31b", "curator": "gemma4-31b"},
    )

    assert asked.status_code == 202, asked.text
    queued = asked.json()["investigation"]
    assert {k: queued[k] for k in ("operation", "status", "turn", "question", "started", "unstarted_question")} == {
        "operation": "ask",
        "status": "queued",
        "turn": 1,
        "question": "What are the notes about?",
        "started": False,
        "unstarted_question": "What are the notes about?",
    }
    assert asked.json()["last_active_at"] > session["last_active_at"]  # accepted: active
    busy = client.post(
        f"/api/v1/sessions/{session['id']}/turns",
        json={"question": "Another?", "investigator": "gemma4-31b", "curator": "gemma4-31b"},
    )
    assert busy.status_code == 409 and "already being analysed" in busy.json()["detail"]
    assert client.delete(f"/api/v1/sessions/{session['id']}").status_code == 409
    assert (
        client.post(
            f"/api/v1/sessions/{session['id']}/turns",
            json={"question": "  ", "investigator": "gemma4-31b", "curator": "gemma4-31b"},
        ).status_code
        == 422
    )

    assert run.run_next()  # the turn pauses at its step limit: the job succeeded
    paused = client.get(f"/api/v1/sessions/{session['id']}/conversation").json()
    assert (paused["session"]["investigation"]["status"], paused["session"]["investigation"]["started"]) == (
        "succeeded",
        True,
    )
    assert (paused["turns"][0]["state"], paused["turns"][0]["outcome"]) == ("paused", "step_limit")
    unfinished = client.post(
        f"/api/v1/sessions/{session['id']}/turns",
        json={"question": "Another?", "investigator": "gemma4-31b", "curator": "gemma4-31b"},
    )
    assert unfinished.status_code == 409 and "resume it first" in unfinished.json()["detail"]

    resumed = client.post(f"/api/v1/sessions/{session['id']}/resume")
    assert resumed.status_code == 202, resumed.text
    assert (resumed.json()["investigation"]["operation"], resumed.json()["investigation"]["turn"]) == ("resume", 1)
    assert resumed.json()["investigation"]["id"] != queued["id"]  # another job
    assert run.run_next()

    listed = client.get("/api/v1/sessions").json()["items"][0]
    assert (listed["investigation"]["operation"], listed["investigation"]["status"]) == ("resume", "succeeded")
    answered = client.get(f"/api/v1/sessions/{session['id']}/conversation").json()["turns"][0]
    assert (answered["state"], answered["answer"]) == ("finished", "They are notes [S1].")
    assert client.post(f"/api/v1/sessions/{session['id']}/resume").status_code == 409  # nothing to resume
    assert client.post("/api/v1/sessions/nope/resume").status_code == 404
    assert client.delete(f"/api/v1/sessions/{session['id']}").status_code == 204


def test_a_running_investigation_is_followed_from_the_conversations_cursor_each_update_once(
    client: TestClient, worker: Worker, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = create_session(client, research(client, worker)["id"])
    run = scripted_worker(client, settings, monkeypatch)
    progress = f"/api/v1/sessions/{session['id']}/progress"
    cursor = client.get(f"/api/v1/sessions/{session['id']}/conversation").json()["cursor"]
    assert cursor == 0
    client.post(
        f"/api/v1/sessions/{session['id']}/turns",
        json={"question": "What are the notes about?", "investigator": "gemma4-31b", "curator": "gemma4-31b"},
    )

    queued = client.get(f"{progress}?cursor={cursor}").json()
    assert (queued["cursor"], queued["updates"], queued["investigation"]["status"]) == (0, [], "queued")

    run.run_next()  # the turn runs, and pauses at its step limit
    ran = client.get(f"{progress}?cursor={cursor}").json()

    assert ran["investigation"]["status"] == "succeeded"  # no longer running: every update is in
    assert [(u["kind"], u["turn"], u["question"], u["outcome"]) for u in ran["updates"]] == [
        ("started", 1, "What are the notes about?", None),
        ("activity", 1, None, None),
        ("paused", 1, None, "step_limit"),
    ]
    (activity,) = [u["activity"] for u in ran["updates"] if u["activity"]]
    conversation = client.get(f"/api/v1/sessions/{session['id']}/conversation").json()
    assert [activity] == conversation["turns"][0]["activity"]  # as the conversation tells it
    assert ran["cursor"] == conversation["cursor"] > ran["updates"][-1]["position"]
    again = client.get(f"{progress}?cursor={ran['cursor']}").json()
    assert (again["cursor"], again["updates"]) == (ran["cursor"], [])  # each update once

    assert client.get(f"{progress}?cursor={ran['cursor'] + 1}").status_code == 422  # past the end
    assert client.get(f"{progress}?cursor=-1").status_code == 422
    assert client.get(f"{progress}").status_code == 422  # a cursor is required
    assert client.get("/api/v1/sessions/nope/progress?cursor=0").status_code == 404


def test_a_queued_investigation_is_stopped_on_request_cancelled_and_never_run(
    client: TestClient, worker: Worker, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = create_session(client, research(client, worker)["id"])
    run = scripted_worker(client, settings, monkeypatch)
    stop = f"/api/v1/sessions/{session['id']}/stop"
    assert client.post(stop).status_code == 409  # nothing to stop
    client.post(
        f"/api/v1/sessions/{session['id']}/turns",
        json={"question": "What are the notes about?", "investigator": "gemma4-31b", "curator": "gemma4-31b"},
    )

    stopped = client.post(stop)
    again = client.post(stop)

    assert stopped.status_code == 202, stopped.text
    cancelled = stopped.json()["investigation"]
    assert (cancelled["status"], cancelled["started"], cancelled["unstarted_question"]) == (
        "cancelled",
        False,
        "What are the notes about?",
    )
    assert cancelled["stop_requested_at"] is not None
    assert again.status_code == 409  # cancelled: nothing is queued or running any more (a running one: 202, as before)
    assert client.get(f"/api/v1/sessions/{session['id']}").json()["investigation"] == cancelled  # nothing changed
    assert not run.run_next()  # never run
    assert client.delete(f"/api/v1/sessions/{session['id']}").status_code == 204  # no longer being investigated
    assert client.post("/api/v1/sessions/nope/stop").status_code == 404


EVIDENCE = Path(__file__).parent / "fixtures" / "markdown-evidence"


def test_block_locations_give_the_lines_that_show_each_block_and_list_those_that_are_not_the_documents(
    client: TestClient, worker: Worker, settings: Settings
) -> None:
    document_id = upload(client, "evidence.md", (EVIDENCE / "document.md").read_bytes())["id"]
    assert worker.run_next()
    other = ready(client, worker)
    with create_db_engine(settings).connect() as connection:
        rows = connection.execute(
            text("select id, document_id, type, source_location from blocks where document_id in (:d, :o)"),
            {"d": document_id, "o": other},
        ).all()
    ours = {row.type: row.id for row in rows if row.document_id == document_id and row.type in ("code", "table")}
    heading = next(
        row.id for row in rows if row.document_id == document_id and '"heading_end_line": 5' in row.source_location
    )
    theirs = next(row.id for row in rows if row.document_id == other)

    asked = [ours["code"], heading, "unknown", theirs, ours["table"], ours["code"]]
    response = client.get(f"/api/v1/documents/{document_id}/locations", params={"block": asked})

    assert response.status_code == 200, response.text
    assert response.json() == {
        "blocks": [  # in the order asked, each once
            {"block_id": ours["code"], "type": "code", "lines": [19, 22], "paragraphs": None, "regions": None},
            # a section: its heading alone
            {"block_id": heading, "type": "section", "lines": [5, 5], "paragraphs": None, "regions": None},
            {"block_id": ours["table"], "type": "table", "lines": [24, 26], "paragraphs": None, "regions": None},
        ],
        "missing": ["unknown", theirs],
    }
    assert client.get("/api/v1/documents/unknown/locations", params={"block": [heading]}).status_code == 404
    assert client.get(f"/api/v1/documents/{document_id}/locations").status_code == 422  # no block asked for


def test_a_docx_marked_copy_is_made_on_request_and_leaves_the_original_as_it_was(
    client: TestClient, worker: Worker
) -> None:
    document_id = upload(client, "report.docx", docx(BODY).getvalue())["id"]
    assert worker.run_next()
    original = client.get(f"/api/v1/documents/{document_id}/file").content

    marked = client.get(f"/api/v1/documents/{document_id}/file", params={"view": "marked"})

    assert marked.status_code == 200, marked.text
    assert marked.headers["content-type"] == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert marked.headers["x-yada-paragraph-marker"] == "_yada_p_"
    part = zipfile.ZipFile(io.BytesIO(marked.content)).read("word/document.xml")
    assert b'w:name="_yada_p_0"' in part
    assert client.get(f"/api/v1/documents/{document_id}/file").content == original  # the original, unchanged
    markdown = ready(client, worker)
    assert client.get(f"/api/v1/documents/{markdown}/file", params={"view": "marked"}).status_code == 422
    assert client.get("/api/v1/documents/unknown/file", params={"view": "marked"}).status_code == 404


def test_docx_block_locations_give_the_marked_paragraphs_a_sections_heading_alone_and_none_for_furniture(
    client: TestClient, worker: Worker, settings: Settings
) -> None:
    document_id = upload(client, "report.docx", docx(BODY).getvalue())["id"]
    assert worker.run_next()
    with create_db_engine(settings).connect() as connection:
        rows = connection.execute(
            text("select id, type, source_location from blocks where document_id = :d"), {"d": document_id}
        ).all()
    section = next(row for row in rows if row.type == "section")
    furniture = next(row for row in rows if row.type == "furniture")
    heading = json.loads(section.source_location)["heading_paragraph"]

    located = client.get(
        f"/api/v1/documents/{document_id}/locations", params={"block": [section.id, furniture.id]}
    ).json()

    assert located == {
        "blocks": [
            {
                "block_id": section.id,
                "type": "section",
                "lines": None,
                "paragraphs": [heading, heading],
                "regions": None,
            },
            {"block_id": furniture.id, "type": "furniture", "lines": None, "paragraphs": None, "regions": None},
        ],
        "missing": [],
    }


def test_pdf_block_locations_give_their_regions_or_none_for_blocks_stored_before_them(
    client: TestClient, worker: Worker, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf, regions = heading_and_body_pdf()
    monkeypatch.setattr(
        "yada.services.document_service.create_parser", lambda file_type, settings=None: PdfParser(FixedModel(regions))
    )
    document_id = upload(client, "report.pdf", pdf)["id"]
    assert worker.run_next()
    with create_db_engine(settings).begin() as connection:
        rows = connection.execute(
            text("select id, type, source_location from blocks where document_id = :d order by type desc"),
            {"d": document_id},
        ).all()
        section, body = rows  # "section", then "body"
        stored = json.loads(body.source_location)
        older = {key: value for key, value in stored.items() if key != "regions"}  # as stored before regions were
        connection.execute(
            text("update blocks set source_location = :l where id = :b"), {"l": json.dumps(older), "b": body.id}
        )

    located = client.get(f"/api/v1/documents/{document_id}/locations", params={"block": [section.id, body.id]}).json()

    assert [(b["type"], b["regions"], b["lines"], b["paragraphs"]) for b in located["blocks"]] == [
        ("section", json.loads(section.source_location)["regions"], None, None),
        ("body", None, None, None),
    ]
    assert located["blocks"][0]["regions"][0][0] == 0  # on page 0, as [page, x0, y0, x1, y1]


# --- the default collection ------------------------------------------------------------------------------------------


def default_collection(client: TestClient) -> dict[str, Any]:
    """The library's default collection: the first of every page of collections."""
    first: dict[str, Any] = client.get("/api/v1/collections?limit=1").json()["items"][0]
    assert first["is_default"]
    return first


def default_members(client: TestClient) -> list[str]:
    default = default_collection(client)
    page = client.get(f"/api/v1/collections/{default['id']}/documents").json()
    return sorted(document["id"] for document in page["items"])


def test_a_fresh_library_has_one_default_collection_named_all_docs_and_empty(client: TestClient) -> None:
    page = client.get("/api/v1/collections").json()

    assert [(c["name"], c["is_default"], c["document_count"]) for c in page["items"]] == [("All docs", True, 0)]


def test_documents_join_the_default_collection_as_they_become_ready(client: TestClient, worker: Worker) -> None:
    first, second = upload(client, "a.md")["id"], upload(client, "b.md")["id"]
    assert default_members(client) == []  # not ready yet: not in it

    worker.run_next()
    worker.run_next()

    assert default_members(client) == sorted([first, second])
    assert default_collection(client)["document_count"] == 2


def test_a_failed_document_joins_the_default_collection_once_a_retry_succeeds(
    client: TestClient, worker: Worker, embedder: FakeEmbedder
) -> None:
    document_id = upload(client)["id"]
    embedder.fail = True
    worker.run_next()
    assert status(client, document_id)["status"] == "failed"
    assert default_members(client) == []  # only ready documents belong to collections

    embedder.fail = False
    client.post(f"/api/v1/documents/{document_id}/ingestion")
    worker.run_next()

    assert default_members(client) == [document_id]


def test_a_document_taken_out_of_the_default_collection_stays_out(
    client: TestClient, worker: Worker, settings: Settings
) -> None:
    document_id = ready(client, worker)
    other = collection(client, "Research", [document_id])
    default = default_collection(client)

    removed = client.delete(f"/api/v1/collections/{default['id']}/documents/{document_id}")
    assert removed.status_code == 204
    assert default_members(client) == []

    # Reprocessing it (its ingestion run again), or a restart (new services, a new client), never adds it back.
    create_ingestion_service(settings).ingest(DocumentId(document_id))
    with TestClient(create_app()) as restarted:
        assert default_members(restarted) == []
    other_members = client.get(f"/api/v1/collections/{other['id']}/documents").json()["items"]
    assert [d["id"] for d in other_members] == [document_id]  # its other collections are kept
    # It can still be added back by hand, like any ready document.
    client.post(f"/api/v1/collections/{default['id']}/documents", json={"document_ids": [document_id]})
    assert default_members(client) == [document_id]


def test_the_default_collection_can_be_renamed_but_not_deleted(client: TestClient) -> None:
    default = default_collection(client)

    renamed = client.patch(f"/api/v1/collections/{default['id']}", json={"name": "Everything"})
    deleted = client.delete(f"/api/v1/collections/{default['id']}")

    assert renamed.status_code == 200 and renamed.json()["name"] == "Everything"
    assert default_collection(client)["id"] == default["id"]  # still the default: by designation, not by name
    assert deleted.status_code == 409 and "default collection" in deleted.json()["detail"]
    assert client.get(f"/api/v1/collections/{default['id']}").status_code == 200


def test_a_first_analysis_starts_from_the_default_collection_after_one_upload(
    client: TestClient, worker: Worker
) -> None:
    ready(client, worker)

    session = create_session(client, default_collection(client)["id"])

    assert session["collection_name"] == "All docs"
