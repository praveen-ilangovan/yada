"""Ingestion: the steps run in order, every event is recorded and passed on, and a failed ingestion continues from
the stored data."""

from collections.abc import Sequence
from pathlib import Path

import pytest
from sqlalchemy import Engine

from yada.database import create_db_engine
from yada.embeddings import EmbeddingError, EmbeddingModel
from yada.ids import DocumentId
from yada.ingestion_events import (
    IngestionFailed,
    IngestionProgressed,
    IngestionStarted,
    IngestionStep,
    IngestionSucceeded,
)
from yada.models import SourceType
from yada.processing_status import ProcessingStatus, ProcessingStatuses
from yada.progress import ProgressEvent, Stage
from yada.services.document_service import create_document_service
from yada.services.ingestion_service import (
    IngestionError,
    IngestionService,
    NoTextToEmbedError,
    create_ingestion_service,
)
from yada.settings import Settings

MODEL = EmbeddingModel("fake", "fake-embedder", "0" * 64, 4, 2048)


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
def service(settings: Settings) -> IngestionService:
    return create_ingestion_service(settings)


def stored(settings: Settings, tmp_path: Path, text: str = "# Notes\n\nSome text.\n") -> DocumentId:
    source = tmp_path / "notes.md"
    source.write_text(text)
    return DocumentId(create_document_service(settings).ingest(str(source), SourceType.FILE))


def test_every_step_runs_and_every_event_is_recorded_and_passed_on(
    service: IngestionService, settings: Settings, tmp_path: Path
) -> None:
    document_id = stored(settings, tmp_path)
    seen: list[ProgressEvent] = []

    embedded = service.ingest(document_id, seen.append)

    events = service.events(document_id)
    assert events[0] == IngestionStarted((IngestionStep.PARSE, IngestionStep.UNITS, IngestionStep.EMBED))
    assert [e.progress for e in events[1:-1] if isinstance(e, IngestionProgressed)] == seen
    assert len(events) == len(seen) + 2
    assert {event.stage for event in seen} >= {Stage.PARSE, Stage.BUILD_UNITS, Stage.EMBED, Stage.PERSIST}
    assert events[-1] == IngestionSucceeded(len(embedded.units))
    assert status(settings, document_id) is ProcessingStatus.READY
    assert service.last_events([document_id]) == {document_id: events[-1]}


def test_a_failed_step_is_recorded_and_a_retry_continues_from_the_stored_steps(
    service: IngestionService, settings: Settings, tmp_path: Path, embedder: FakeEmbedder
) -> None:
    document_id = stored(settings, tmp_path)
    embedder.fail = True

    with pytest.raises(IngestionError) as raised:
        service.ingest(document_id)

    assert raised.value.step is IngestionStep.EMBED and str(raised.value) == "embedding failed: the model crashed"
    assert service.events(document_id)[-1] == IngestionFailed(
        IngestionStep.EMBED, "EmbeddingError", "the model crashed"
    )
    assert create_document_service(settings).is_parsed(document_id)
    assert status(settings, document_id) is ProcessingStatus.FAILED  # parsed, not embedded

    embedder.fail = False
    service.ingest(document_id)

    events = service.events(document_id)
    retried = max(i for i, event in enumerate(events) if isinstance(event, IngestionStarted))
    assert events[retried] == IngestionStarted((IngestionStep.EMBED,))
    assert isinstance(events[-1], IngestionSucceeded) and status(settings, document_id) is ProcessingStatus.READY


def test_a_document_without_text_fails_at_embedding(
    service: IngestionService, settings: Settings, tmp_path: Path
) -> None:
    document_id = stored(settings, tmp_path, "```\ncode only\n```\n")

    with pytest.raises(IngestionError) as raised:
        service.ingest(document_id)

    assert isinstance(raised.value.cause, NoTextToEmbedError)
    assert isinstance(service.events(document_id)[-1], IngestionFailed)


def test_an_interrupted_run_is_recorded_as_failed(
    service: IngestionService, settings: Settings, tmp_path: Path
) -> None:
    document_id = stored(settings, tmp_path)

    def interrupt(event: ProgressEvent) -> None:
        if event.stage is Stage.BUILD_UNITS:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        service.ingest(document_id, interrupt)

    last = service.events(document_id)[-1]
    assert last == IngestionFailed(IngestionStep.UNITS, "KeyboardInterrupt", "interrupted")


def status(settings: Settings, document_id: DocumentId) -> ProcessingStatus:
    """The document's processing status: with no job (the service is called directly), its stored data decides."""
    return ProcessingStatuses(create_db_engine(settings)).of([document_id])[document_id]
