"""The HTTP API's documents: upload and queue, processing status, retry and deletion, with the worker's executor
run in the test (no worker process)."""

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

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
    assert [document["id"] for document in client.get("/api/v1/documents").json()] == [created["id"]]


def test_documents_are_listed_newest_first(client: TestClient) -> None:
    first, second = upload(client, "a.md"), upload(client, "b.md")

    listed = client.get("/api/v1/documents").json()

    assert [document["id"] for document in listed] == [second["id"], first["id"]]
    assert {document["processing"]["status"] for document in listed} == {"queued"}


def test_every_upload_is_a_new_document(client: TestClient) -> None:
    assert upload(client)["id"] != upload(client)["id"]


def test_an_unsupported_file_is_refused_and_nothing_is_stored(client: TestClient, tmp_path: Path) -> None:
    response = client.post("/api/v1/documents", files={"file": ("notes.txt", b"text")})

    assert response.status_code == 415 and ".pdf, .docx, .md" in response.json()["detail"]
    assert client.get("/api/v1/documents").json() == []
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
