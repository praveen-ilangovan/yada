"""The CLI's ingest command: output, exit codes and error reporting."""

from pathlib import Path

import pytest
from sqlalchemy import Engine
from typer.testing import CliRunner

from yada.cli import app
from yada.ids import YadaId
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository

runner = CliRunner()


@pytest.fixture
def configured(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Engine:
    """Point YADA's settings at a migrated database and local storage in tmp_path."""
    monkeypatch.setenv("YADA_DATA_DIR", str(tmp_path / "data"))  # no layout model here
    monkeypatch.setenv("YADA_STORAGE_PROVIDER", "local")
    monkeypatch.setenv("YADA_STORAGE_URL", (tmp_path / "documents").as_uri())
    return engine


def test_ingest_parses_the_document_and_prints_only_its_id(configured: Engine, tmp_path: Path) -> None:
    source = tmp_path / "notes.md"
    source.write_text("# Notes\n\nText.\n")

    result = runner.invoke(app, ["ingest", str(source)])

    assert result.exit_code == 0, result.stderr
    document_id = YadaId(result.stdout.strip())
    assert result.stdout == f"{document_id}\n"
    assert DocumentRepository(configured).get(document_id).location == str(source)
    assert BlockRepository(configured).exists_for_document(document_id)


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
