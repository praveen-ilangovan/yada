"""The HTTP API's documents: upload and queue, processing status, retry and deletion, with the worker's executor
run in the test (no worker process)."""

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, text

from yada.api.app import create_app
from yada.database import create_db_engine
from yada.embeddings import EmbeddingError, EmbeddingModel
from yada.executor import Executor
from yada.ids import DocumentId
from yada.ingestion_events import IngestionProgressed, IngestionStarted, IngestionStep
from yada.jobs.queue import JobQueue
from yada.jobs.worker import INTERRUPTED, Worker
from yada.progress import ProgressEvent, Stage
from yada.repositories.document_event_repository import DocumentEventRepository
from yada.repositories.session_repository import SessionRepository
from yada.services.collection_service import create_collection_service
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


def test_a_failed_ingestion_shows_its_error_and_can_be_retried(
    client: TestClient, worker: Worker, embedder: FakeEmbedder
) -> None:
    document_id = upload(client)["id"]
    embedder.fail = True
    worker.run_next()

    failed = status(client, document_id)
    assert failed == {"status": "failed", "progress": None, "error": "the model crashed"}

    embedder.fail = False
    retried = client.post(f"/api/v1/documents/{document_id}/ingestion")
    assert retried.status_code == 202 and retried.json()["processing"]["status"] == "queued"
    worker.run_next()
    assert status(client, document_id)["status"] == "ready"


def test_only_a_failed_ingestion_can_be_retried(client: TestClient, worker: Worker) -> None:
    document_id = upload(client)["id"]

    assert client.post(f"/api/v1/documents/{document_id}/ingestion").status_code == 409  # queued
    worker.run_next()
    assert client.post(f"/api/v1/documents/{document_id}/ingestion").status_code == 409  # ready
    assert client.post("/api/v1/documents/nope/ingestion").status_code == 404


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
    session = sessions.create(collection.id)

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
