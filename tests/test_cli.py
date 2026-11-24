"""The CLI's commands: output, exit codes and error reporting."""

from collections.abc import Sequence
from pathlib import Path

import pytest
from sqlalchemy import Engine
from typer.testing import CliRunner

from yada.cli import app
from yada.embeddings import EmbeddingError, EmbeddingModel, EmbeddingModelUnavailableError
from yada.ids import DocumentId, YadaId
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.services.document_service import create_document_service
from yada.services.unit_service import UnitService
from yada.settings import Settings

runner = CliRunner()


MODEL = EmbeddingModel("fake", "fake-embedder", "0" * 64, 4, 2048)


class FakeEmbedder:
    """Stands in for the configured provider: no Ollama is needed."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error

    def model(self) -> EmbeddingModel:
        if self.error is not None:
            raise self.error
        return MODEL

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        return [(float(len(text)), 0.5, -0.25, 1.0) for text in texts]


@pytest.fixture
def embedder(monkeypatch: pytest.MonkeyPatch) -> FakeEmbedder:
    """The embedder every command gets from its settings."""
    fake = FakeEmbedder()
    monkeypatch.setattr("yada.services.embedding_service.create_embedder", lambda settings: fake)
    return fake


@pytest.fixture
def configured(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, embedder: FakeEmbedder) -> Engine:
    """Point YADA's settings at a migrated database and local storage in tmp_path, with a fake embedder."""
    monkeypatch.setenv("YADA_DATA_DIR", str(tmp_path / "data"))  # no layout model here
    monkeypatch.setenv("YADA_STORAGE_PROVIDER", "local")
    monkeypatch.setenv("YADA_STORAGE_URL", (tmp_path / "documents").as_uri())
    return engine


def test_ingest_parses_and_embeds_the_document_and_prints_only_its_id(configured: Engine, tmp_path: Path) -> None:
    source = tmp_path / "notes.md"
    source.write_text("# Notes\n\nText.\n")

    result = runner.invoke(app, ["ingest", str(source)])

    assert result.exit_code == 0, result.stderr
    document_id = YadaId(result.stdout.strip())
    assert result.stdout == f"{document_id}\n"
    assert DocumentRepository(configured).get(document_id).location == str(source)
    assert BlockRepository(configured).exists_for_document(document_id)
    assert EmbeddingRepository(configured).exists_for_document(document_id)


def test_a_document_that_cannot_be_parsed_is_reported_with_its_id(configured: Engine, tmp_path: Path) -> None:
    source = tmp_path / "acl.pdf"
    source.write_bytes(b"%PDF-1.7")

    result = runner.invoke(app, ["ingest", str(source)])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "was stored but not parsed" in result.stderr and "PP-DocLayoutV3" in result.stderr
    assert "Traceback" not in result.stderr


def test_application_error_is_a_one_line_message(configured: Engine, tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("plain text")

    result = runner.invoke(app, ["ingest", "--quiet", str(tmp_path / "notes.txt")])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr.startswith("Error: ") and "not a supported file type" in result.stderr
    assert "Traceback" not in result.stderr


def test_invalid_configuration_is_reported_without_a_traceback(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("YADA_DATA_DIR", "relative/data")

    result = runner.invoke(app, ["ingest", str(tmp_path / "acl.pdf")])

    assert result.exit_code == 1
    assert result.stderr.startswith("Error: invalid configuration:") and "data_dir" in result.stderr
    assert "Traceback" not in result.stderr


def ingest(tmp_path: Path, text: str = "# Notes\n\nText.\n", name: str = "notes.md") -> DocumentId:
    source = tmp_path / name
    source.write_text(text)
    result = runner.invoke(app, ["ingest", str(source)])
    assert result.exit_code == 0, result.stderr
    return DocumentId(result.stdout.strip())


def test_a_document_that_cannot_be_embedded_is_reported_with_its_id(
    configured: Engine, embedder: FakeEmbedder, tmp_path: Path
) -> None:
    embedder.error = EmbeddingModelUnavailableError("Ollama is not reachable")
    source = tmp_path / "notes.md"
    source.write_text("# Notes\n\nText.\n")

    result = runner.invoke(app, ["ingest", str(source)])

    assert result.exit_code == 1 and result.stdout == ""
    assert "was parsed but not embedded: Ollama is not reachable; then run `yada embed " in result.stderr
    assert "Traceback" not in result.stderr


def test_a_document_without_text_to_embed_is_reported(configured: Engine, tmp_path: Path) -> None:
    source = tmp_path / "code.md"
    source.write_text("```\ncode only\n```\n")

    result = runner.invoke(app, ["ingest", str(source)])

    assert result.exit_code == 1
    assert "has no text to embed, so it cannot be in a collection" in result.stderr


def test_stored_embeddings_are_shown_without_the_embedding_provider(
    configured: Engine, embedder: FakeEmbedder, tmp_path: Path
) -> None:
    document_id = ingest(tmp_path)
    unit = UnitService(create_document_service(Settings())).units(document_id, 512)[0]
    embedder.error = EmbeddingModelUnavailableError("Ollama is not reachable")  # the provider is gone

    shown = runner.invoke(app, ["embeddings", document_id])
    embedded = runner.invoke(app, ["embed", "--quiet", document_id])

    assert shown.exit_code == 0, shown.stderr
    assert "1 unit vectors under spec" in shown.stdout
    assert f"unit 0 {unit.id}: [{len(unit.text)}.0000, 0.5000, -0.2500, 1.0000, ...]" in shown.stdout
    assert embedded.exit_code == 1  # embedding needs the provider, to check the model
    assert embedded.stderr == "Error: Ollama is not reachable\n"


def test_collections_are_created_listed_shown_changed_and_deleted(configured: Engine, tmp_path: Path) -> None:
    first, second = ingest(tmp_path, name="a.md"), ingest(tmp_path, name="b.md")

    created = runner.invoke(app, ["collection", "create", "Research", first])
    collection_id = created.stdout.strip()
    added = runner.invoke(app, ["collection", "add", collection_id, second, first])
    listed = runner.invoke(app, ["collection", "list"])
    shown = runner.invoke(app, ["collection", "show", collection_id])
    removed = runner.invoke(app, ["collection", "remove", collection_id, first])
    deleted = runner.invoke(app, ["collection", "delete", collection_id])

    assert created.exit_code == 0 and len(collection_id) == 21
    assert added.stdout == f"added 1 document(s); already in it: {first}\n"
    assert listed.stdout == f"{collection_id}     2 document(s)  Research\n"
    assert shown.stdout.splitlines()[0] == f"{collection_id}  Research  (2 document(s))"
    assert [line.split()[0] for line in shown.stdout.splitlines()[1:]] == [first, second]
    assert removed.stdout == "removed 1 document(s)\n"
    assert deleted.exit_code == 0
    assert runner.invoke(app, ["collection", "list"]).stdout == ""
    assert DocumentRepository(configured).get(first)  # documents outlive their collections


def test_documents_not_yet_available_are_reported_and_nothing_is_created(configured: Engine, tmp_path: Path) -> None:
    available = ingest(tmp_path)

    result = runner.invoke(app, ["collection", "create", "Research", available, "missing"])

    assert result.exit_code == 1
    assert result.stderr == "Error: 1 document(s) cannot be in a collection: missing: no such document\n"
    assert runner.invoke(app, ["collection", "list"]).stdout == ""


def test_ingest_shows_its_progress_on_stderr_and_only_the_id_on_stdout(configured: Engine, tmp_path: Path) -> None:
    source = tmp_path / "notes.md"
    source.write_text("# Notes\n\nText.\n\n## More\n\nMore text.\n")

    result = runner.invoke(app, ["ingest", str(source)])

    assert result.exit_code == 0, result.stderr
    document_id = result.stdout.strip()
    assert result.stdout == f"{document_id}\n"
    assert result.stderr.splitlines() == [  # not a terminal: plain lines, no spinner or redrawing
        "Ingesting notes.md",
        "",
        "✓ Document stored",
        "✓ Document parsed            4 blocks",
        "✓ Embedding units            2 FEUs",
        "✓ Embeddings generated       2 vectors",
        "✓ Embeddings persisted",
        "",
        "Document ready!",
        f"ID: {document_id}",
    ]


def test_quiet_shows_no_progress(configured: Engine, tmp_path: Path) -> None:
    source = tmp_path / "notes.md"
    source.write_text("# Notes\n\nText.\n")

    result = runner.invoke(app, ["ingest", "--quiet", str(source)])

    assert result.exit_code == 0
    assert result.stderr == ""


def test_a_failed_stage_is_marked_before_the_error(
    configured: Engine, embedder: FakeEmbedder, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    document_id = ingest(tmp_path)

    def fail(texts: Sequence[str]) -> list[tuple[float, ...]]:
        raise EmbeddingError("the model crashed")

    monkeypatch.setattr(embedder, "embed", fail)
    monkeypatch.setenv("YADA_UNIT_TOKEN_BUDGET", "256")  # another spec: the stored vectors do not apply
    result = runner.invoke(app, ["embed", document_id])

    assert result.exit_code == 1
    assert result.stderr.splitlines()[-2:] == ["✗ Generating embeddings", "Error: the model crashed"]


def test_embed_shows_stored_embeddings_being_reused(configured: Engine, tmp_path: Path) -> None:
    document_id = ingest(tmp_path)

    result = runner.invoke(app, ["embed", document_id])

    assert result.exit_code == 0, result.stderr
    assert "✓ Embeddings already stored  1 vectors" in result.stderr
    assert result.stdout.startswith(f"document {document_id}: 1 unit vectors")


def test_search_shows_a_collections_ranked_passages_and_warns_of_documents_not_searched(
    configured: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    near = ingest(tmp_path, "# Near\n\n" + "x" * 30 + "\n", name="near.md")
    far = ingest(tmp_path, "# Far\n\n" + "x" * 300 + "\n", name="far.md")
    created = runner.invoke(app, ["collection", "create", "Research", near, far])
    collection_id = created.stdout.strip()
    monkeypatch.setenv("YADA_EMBEDDING_QUERY_INSTRUCTION", "")  # the fake embeds a text's length: keep it the query's
    query = "q" * 40  # as long as the near document's unit text ("Near\n\n" + 30 x's)

    result = runner.invoke(app, ["search", collection_id, query, "--limit", "2"])

    assert result.exit_code == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0].startswith(f"2 result(s) from 2 document(s) of collection {collection_id} (Research); spec ")
    assert lines[2].startswith("1. 1.0000  near.md") and lines[3] == "   Near " + "x" * 30
    assert lines[5].startswith("2. ") and "far.md" in lines[5]
    assert result.stderr == ""
