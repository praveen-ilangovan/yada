"""Embeddings: the Ollama provider's model checks and requests, the embedding service and specs.

The provider is tested through a fake transport (and its HTTP transport against a local stub
server), so no Ollama server or model is needed.
"""

import json
import math
import socket
import threading
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine

from yada.embeddings import (
    EmbeddingError,
    EmbeddingModel,
    EmbeddingModelUnavailableError,
    EmbeddingSpec,
    create_embedder,
)
from yada.ids import DocumentId
from yada.models import SourceType
from yada.providers.embeddings.ollama import OllamaEmbedder, OllamaRequestError
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.repositories.embedding_repository import EmbeddingRepository, EmbeddingsNotFoundError
from yada.repositories.unit_repository import UnitRepository
from yada.services.document_service import DocumentService
from yada.services.embedding_service import AmbiguousEmbeddingsError, EmbeddingService
from yada.services.unit_service import UnitService
from yada.settings import Settings

DIGEST = "f2d9809d46a6617dd16a95de1ec0f39565c3160343368b279211c9ce70c4b147"
QWEN = {
    "name": "qwen3-embedding:0.6b",
    "digest": DIGEST,
    "details": {"format": "gguf", "family": "qwen3", "parameter_size": "595.78M", "quantization_level": "Q8_0"},
}


class FakeOllama:
    """Answers the API paths the provider uses, and records the requests."""

    def __init__(self, models: Sequence[Mapping[str, Any]] = (QWEN,), capabilities: Sequence[str] = ("embedding",)):
        self.models = list(models)
        self.capabilities = list(capabilities)
        self.info = {"qwen3.embedding_length": 8, "qwen3.context_length": 4096}
        self.requests: list[tuple[str, str, Any]] = []
        self.vectors: Any = None  # replaces the response's embeddings when set
        self.error: OllamaRequestError | None = None  # raised by /api/embed when set

    def __call__(self, method: str, path: str, body: Mapping[str, Any] | None) -> Any:
        self.requests.append((method, path, body))
        if path == "/api/tags":
            return {"models": self.models}
        if path == "/api/show":
            return {"capabilities": self.capabilities, "model_info": self.info}
        if path == "/api/embed":
            assert body is not None
            if self.error is not None:
                raise self.error
            size = body.get("dimensions", 8)
            vectors = [[float(len(text)), *[0.5] * (size - 1)] for text in body["input"]]
            return {"embeddings": self.vectors if self.vectors is not None else vectors}
        raise AssertionError(f"unexpected request {method} {path}")

    def paths(self) -> list[str]:
        return [path for _, path, _ in self.requests]


def embedder(fake: FakeOllama, **options: Any) -> OllamaEmbedder:
    return OllamaEmbedder(options.pop("model", "qwen3-embedding:0.6b"), transport=fake, **options)


# --- the Ollama provider ----------------------------------------------------------------


def test_the_model_is_identified_by_the_servers_digest_and_details() -> None:
    model = embedder(FakeOllama(), max_input_tokens=1024).model()

    assert model == EmbeddingModel(
        provider="ollama",
        name="qwen3-embedding:0.6b",
        revision=DIGEST,
        dimensions=8,  # the model's own, from /api/show
        max_input_tokens=1024,
        properties={
            "family": "qwen3",
            "parameter_size": "595.78M",
            "quantization_level": "Q8_0",
            "format": "gguf",
            "native_dimensions": "8",
        },
    )


def test_a_model_named_without_a_tag_is_ollamas_latest() -> None:
    fake = FakeOllama([{**QWEN, "name": "bge-m3:latest"}])

    assert embedder(fake, model="bge-m3").model().name == "bge-m3:latest"


def test_a_missing_model_is_reported_with_how_to_get_it_and_never_downloaded() -> None:
    fake = FakeOllama(models=[])

    with pytest.raises(EmbeddingModelUnavailableError, match=r"does not download models: run `ollama pull qwen3"):
        embedder(fake).embed(["text"])
    assert fake.paths() == ["/api/tags"]  # in particular, no /api/pull


@pytest.mark.parametrize("revision", [DIGEST, DIGEST[:12], f"sha256:{DIGEST}"])
def test_a_pinned_revision_accepts_the_matching_model(revision: str) -> None:
    assert embedder(FakeOllama(), revision=revision).model().revision == DIGEST


def test_a_pinned_revision_refuses_another_revision_of_the_model() -> None:
    with pytest.raises(EmbeddingModelUnavailableError, match="revision f2d9809d46a6, not the configured 0123456789ab"):
        embedder(FakeOllama(), revision="0123456789ab").model()


@pytest.mark.parametrize("revision", ["f2d9", "not-a-digest", ""])
def test_a_revision_must_look_like_a_digest(revision: str) -> None:
    with pytest.raises(ValueError, match="12 to 64 hex digits"):
        embedder(FakeOllama(), revision=revision)


def test_a_model_that_does_not_embed_is_refused() -> None:
    with pytest.raises(EmbeddingModelUnavailableError, match="not an embedding model"):
        embedder(FakeOllama(capabilities=["completion"])).model()


def test_configured_dimensions_and_context_must_suit_the_model() -> None:
    with pytest.raises(EmbeddingModelUnavailableError, match="produces 8-dimension vectors; 16 were configured"):
        embedder(FakeOllama(), dimensions=16).model()
    with pytest.raises(EmbeddingModelUnavailableError, match="at most 4096 tokens"):
        embedder(FakeOllama(), max_input_tokens=8192).model()


def test_texts_are_embedded_in_batches_without_truncation_in_order() -> None:
    fake = FakeOllama()
    texts = ["a", "bb", "ccc", "dddd", "eeeee"]

    vectors = embedder(fake, batch_size=2, max_input_tokens=1024, dimensions=4).embed(texts)

    assert [vector[0] for vector in vectors] == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert all(len(vector) == 4 for vector in vectors)
    embeds = [body for _, path, body in fake.requests if path == "/api/embed"]
    assert [body["input"] for body in embeds] == [["a", "bb"], ["ccc", "dddd"], ["eeeee"]]
    assert all(
        body["truncate"] is False and body["options"] == {"num_ctx": 1024} and body["dimensions"] == 4
        for body in embeds
    )


def test_the_models_own_dimensions_are_not_requested() -> None:
    fake = FakeOllama()

    embedder(fake).embed(["a"])

    assert "dimensions" not in fake.requests[-1][2]


def test_an_input_longer_than_the_context_is_an_error_not_truncated() -> None:
    fake = FakeOllama()
    fake.error = OllamaRequestError(400, "the input length exceeds the context length")

    with pytest.raises(EmbeddingError, match=r"longer than 2048 tokens of qwen3-embedding:0\.6b"):
        embedder(fake).embed(["long"])


@pytest.mark.parametrize(
    ("vectors", "message"),
    [
        ([[0.0] * 8], "1 embeddings for 2 texts"),
        ([[0.0] * 8, [0.0] * 7], "not 8 finite numbers"),
        ([[0.0] * 8, [math.nan] * 8], "not 8 finite numbers"),
        (None, None),
    ],
    ids=["count", "length", "nan", "valid"],
)
def test_every_response_is_checked(vectors: Any, message: str | None) -> None:
    fake = FakeOllama()
    if vectors is not None:
        fake.vectors = vectors
        with pytest.raises(EmbeddingError, match=message):
            embedder(fake).embed(["a", "b"])
    else:
        assert len(embedder(fake).embed(["a", "b"])) == 2


class StubHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.answer(200, {"models": []})

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers["Content-Length"]))
        self.answer(404, {"error": "model 'x' not found"})

    def answer(self, status: int, body: Any) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_: Any) -> None:
        pass


@pytest.fixture
def stub_url() -> Iterator[str]:
    server = HTTPServer(("127.0.0.1", 0), StubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def test_the_http_transport_decodes_responses_and_ollamas_errors(stub_url: str) -> None:
    ollama = OllamaEmbedder("qwen3-embedding:0.6b", url=stub_url)

    with pytest.raises(EmbeddingModelUnavailableError, match=r"does not have 'qwen3-embedding:0\.6b'"):
        ollama.model()  # /api/tags answered: no models
    with pytest.raises(OllamaRequestError, match="404: model 'x' not found") as raised:
        ollama._send("POST", "/api/show", {"model": "x"})  # an error response, decoded
    assert (raised.value.status, raised.value.message) == (404, "model 'x' not found")
    with pytest.raises(EmbeddingModelUnavailableError, match="pull"):  # and while embedding: the model went away
        ollama._embed_batch(EmbeddingModel("ollama", "x:latest", DIGEST, 8, 2048), ["text"])


def test_an_unreachable_server_is_reported() -> None:
    with socket.socket() as probe:  # a port nothing listens on
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    with pytest.raises(EmbeddingModelUnavailableError, match=rf"not reachable at http://127.0.0.1:{port}"):
        OllamaEmbedder("m", url=f"http://127.0.0.1:{port}", timeout=5).model()


def test_the_configured_provider_is_created_without_contacting_it() -> None:
    settings = Settings(
        _env_file=None,
        embedding_model="bge-m3",
        embedding_url="http://127.0.0.1:1",
        embedding_dimensions=256,
        embedding_max_input_tokens=1024,
    )

    created = create_embedder(settings)

    assert isinstance(created, OllamaEmbedder)
    assert (created._name, created._url, created._dimensions, created._max_input_tokens) == (
        "bge-m3:latest",
        "http://127.0.0.1:1",
        256,
        1024,
    )


# --- specs ---------------------------------------------------------------------------------

MODEL = EmbeddingModel("ollama", "qwen3-embedding:0.6b", DIGEST, 8, 2048, {"quantization_level": "Q8_0"})
SPEC = EmbeddingSpec(MODEL, "")


def test_a_specs_id_is_stable_and_changes_with_anything_that_shapes_the_vectors() -> None:
    changed = [
        replace(SPEC, model=replace(MODEL, revision="0" * 64)),
        replace(SPEC, model=replace(MODEL, dimensions=4)),
        replace(SPEC, model=replace(MODEL, max_input_tokens=1024)),
        replace(SPEC, model=replace(MODEL, properties={"quantization_level": "F16"})),
        replace(SPEC, document_instruction="passage: "),
    ]

    assert SPEC.id == EmbeddingSpec(MODEL, "").id
    assert len(SPEC.id) == 21
    assert len({SPEC.id, *(spec.id for spec in changed)}) == len(changed) + 1


# --- the embedding service -----------------------------------------------------------------


class FakeEmbedder:
    def __init__(self, models: Sequence[EmbeddingModel] = (MODEL,)) -> None:
        self.models = list(models)  # what model() answers, call by call (the last one repeats)
        self.texts: list[str] = []

    def model(self) -> EmbeddingModel:
        return self.models.pop(0) if len(self.models) > 1 else self.models[0]

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        self.texts += texts
        return [(float(index),) * 8 for index in range(len(texts))]


@pytest.fixture
def documents(engine: Engine, tmp_path: Path) -> DocumentService:
    return DocumentService(DocumentRepository(engine), BlockRepository(engine), LocalDocumentStorage(tmp_path / "docs"))


def markdown(
    documents: DocumentService, engine: Engine, tmp_path: Path, text: str, name: str = "guide.md"
) -> DocumentId:
    """Ingested as ``yada ingest`` does it, up to embedding: stored, parsed, its units generated and stored."""
    source = tmp_path / name
    source.write_text(text)
    document_id = documents.ingest(str(source), SourceType.FILE)
    documents.parse(document_id)
    UnitService(documents, UnitRepository(engine)).generate(document_id)
    return document_id


def service(documents: DocumentService, engine: Engine, embedder: Any, instruction: str = "") -> EmbeddingService:
    return EmbeddingService(
        UnitService(documents, UnitRepository(engine)),
        embedder,
        EmbeddingRepository(engine),
        document_instruction=instruction,
    )


GUIDE = "# Guide\n\nIntro.\n\n## Setup\n\nSteps.\n"


def test_a_documents_units_are_embedded_in_order_and_stored_with_their_spec(
    documents: DocumentService, engine: Engine, tmp_path: Path
) -> None:
    document_id = markdown(documents, engine, tmp_path, GUIDE)
    fake = FakeEmbedder()

    embedded = service(documents, engine, fake, "passage: ").embed_document(document_id)

    units = UnitRepository(engine).get(document_id).units
    assert embedded.document_id == document_id
    assert [(entry.unit_id, entry.position) for entry in embedded.units] == [(u.id, u.position) for u in units]
    assert [entry.vector[0] for entry in embedded.units] == [0.0, 1.0]
    assert fake.texts == ["passage: Guide\n\nIntro.", "passage: Setup\n\nSteps."]
    assert embedded.spec == EmbeddingSpec(MODEL, "passage: ")
    assert EmbeddingRepository(engine).get(document_id, embedded.spec.id) == embedded  # what was returned is stored


def test_stored_vectors_are_reused_not_regenerated(documents: DocumentService, engine: Engine, tmp_path: Path) -> None:
    document_id = markdown(documents, engine, tmp_path, GUIDE)
    first = service(documents, engine, FakeEmbedder()).embed_document(document_id)
    again = FakeEmbedder()

    second = service(documents, engine, again).embed_document(document_id)  # a new service, as after a restart

    assert second == first
    assert again.texts == []  # the model was checked, but nothing was embedded


def test_stored_vectors_are_read_without_the_embedding_provider(
    documents: DocumentService, engine: Engine, tmp_path: Path
) -> None:
    document_id = markdown(documents, engine, tmp_path, GUIDE)
    embedded = service(documents, engine, FakeEmbedder()).embed_document(document_id)

    class Offline(FakeEmbedder):
        def model(self) -> EmbeddingModel:
            raise AssertionError("the provider is not needed to read stored vectors")

    assert service(documents, engine, Offline()).get_embeddings(document_id) == embedded


def test_another_spec_is_embedded_and_stored_beside_the_first(
    documents: DocumentService, engine: Engine, tmp_path: Path
) -> None:
    document_id = markdown(documents, engine, tmp_path, GUIDE)
    plain = service(documents, engine, FakeEmbedder()).embed_document(document_id)
    instructed = service(documents, engine, FakeEmbedder(), "passage: ").embed_document(document_id)
    reader = service(documents, engine, FakeEmbedder())

    assert plain.spec.id != instructed.spec.id
    assert [spec.id for spec in reader.stored_specs(document_id)] == [plain.spec.id, instructed.spec.id]
    with pytest.raises(AmbiguousEmbeddingsError, match="name one"):
        reader.get_embeddings(document_id)
    assert reader.get_embeddings(document_id, instructed.spec.id) == instructed


def test_nothing_is_embedded_or_stored_when_the_model_is_unavailable(
    documents: DocumentService, engine: Engine, tmp_path: Path
) -> None:
    document_id = markdown(documents, engine, tmp_path, "Text.\n")

    class Unavailable(FakeEmbedder):
        def model(self) -> EmbeddingModel:
            raise EmbeddingModelUnavailableError("no model")

    unavailable = Unavailable()
    with pytest.raises(EmbeddingModelUnavailableError):
        service(documents, engine, unavailable).embed_document(document_id)
    assert unavailable.texts == []
    assert EmbeddingRepository(engine).specs_for_document(document_id) == []


def test_a_model_that_changes_during_embedding_is_an_error_and_nothing_is_stored(
    documents: DocumentService, engine: Engine, tmp_path: Path
) -> None:
    document_id = markdown(documents, engine, tmp_path, "Text.\n")
    fake = FakeEmbedder([MODEL, replace(MODEL, revision="0" * 64)])

    with pytest.raises(EmbeddingError, match="model changed"):
        service(documents, engine, fake).embed_document(document_id)
    assert EmbeddingRepository(engine).specs_for_document(document_id) == []


def test_a_document_without_units_needs_no_embedding(
    documents: DocumentService, engine: Engine, tmp_path: Path
) -> None:
    document_id = markdown(documents, engine, tmp_path, "```\ncode only\n```\n")
    fake = FakeEmbedder()

    embedded = service(documents, engine, fake).embed_document(document_id)

    assert embedded.units == ()
    assert fake.texts == []
    with pytest.raises(EmbeddingsNotFoundError, match="no stored embeddings"):
        service(documents, engine, fake).get_embeddings(document_id)
