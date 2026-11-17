"""The CLI's ingest command: output, exit codes and error reporting."""

from pathlib import Path

import pytest
from sqlalchemy import Engine
from typer.testing import CliRunner

from yada.cli import app
from yada.ids import YadaId
from yada.repositories.document_repository import DocumentRepository

runner = CliRunner()


@pytest.fixture
def configured(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Engine:
    """Point YADA's settings at a migrated database and local storage in tmp_path."""
    monkeypatch.setenv("YADA_STORAGE_PROVIDER", "local")
    monkeypatch.setenv("YADA_STORAGE_URL", (tmp_path / "documents").as_uri())
    return engine


def test_ingest_prints_only_the_document_id(configured: Engine, tmp_path: Path) -> None:
    source = tmp_path / "acl.pdf"
    source.write_bytes(b"%PDF-1.7")

    result = runner.invoke(app, ["ingest", str(source)])

    assert result.exit_code == 0, result.stderr
    document_id = YadaId(result.stdout.strip())
    assert result.stdout == f"{document_id}\n"
    assert DocumentRepository(configured).get(document_id).location == str(source)


def test_application_error_is_a_one_line_message(configured: Engine, tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("plain text")

    result = runner.invoke(app, ["ingest", str(tmp_path / "notes.txt")])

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
