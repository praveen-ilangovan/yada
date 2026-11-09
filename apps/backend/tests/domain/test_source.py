import hashlib
import io
import os
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from yada.domain.source import LocalFileSource, sha256_document_id

MEDIA_TYPE = "text/markdown"


def write(path: Path, data: bytes) -> Path:
    path.write_bytes(data)
    return path


def expected_id(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


# --- identity -----------------------------------------------------------------


@pytest.mark.parametrize("data", [b"", b"# Title\n\nBody\n"], ids=["empty", "text"])
def test_identity_is_sha256_of_content(tmp_path: Path, data: bytes) -> None:
    path = write(tmp_path / "a.md", data)

    first = LocalFileSource.from_path(path, MEDIA_TYPE)
    second = LocalFileSource.from_path(path, MEDIA_TYPE)

    assert first.document_id == expected_id(data)
    assert first == second


def test_identity_depends_on_content_not_filename(tmp_path: Path) -> None:
    a = LocalFileSource.from_path(write(tmp_path / "a.md", b"same"), MEDIA_TYPE)
    b = LocalFileSource.from_path(write(tmp_path / "b.markdown", b"same"), MEDIA_TYPE)
    c = LocalFileSource.from_path(write(tmp_path / "c.md", b"different"), MEDIA_TYPE)

    assert a.document_id == b.document_id
    assert a.document_id != c.document_id


def test_stores_resolved_path_and_no_content(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write(tmp_path / "a.md", b"body")
    monkeypatch.chdir(tmp_path)

    source = LocalFileSource.from_path("a.md", MEDIA_TYPE)

    assert source.path == (tmp_path / "a.md").resolve()
    assert set(source.model_dump()) == {"path", "media_type", "document_id"}


# --- incremental hashing -------------------------------------------------------


class RecordingReader:
    """Wraps a byte stream and records the size of every read request."""

    def __init__(self, data: bytes) -> None:
        self._stream = io.BytesIO(data)
        self.read_sizes: list[int] = []

    def read(self, size: int = -1) -> bytes:
        self.read_sizes.append(size)
        return self._stream.read(size)


def test_hashing_reads_in_bounded_chunks() -> None:
    data = os.urandom(1024 * 1024 + 123)  # not a multiple of the chunk size
    reader = RecordingReader(data)

    document_id = sha256_document_id(reader, chunk_size=64 * 1024)  # type: ignore[arg-type]

    assert document_id == expected_id(data)
    assert set(reader.read_sizes) == {64 * 1024}  # never an unbounded read
    assert len(reader.read_sizes) == 16 + 2  # full chunks, remainder, EOF


def test_from_path_hashes_large_file_in_chunks(tmp_path: Path) -> None:
    data = os.urandom(3 * 1024 * 1024 + 7)
    path = write(tmp_path / "big.bin", data)

    source = LocalFileSource.from_path(path, "application/octet-stream", chunk_size=4096)

    assert source.document_id == expected_id(data)


@pytest.mark.parametrize("chunk_size", [0, -1])
def test_chunk_size_must_be_positive(chunk_size: int) -> None:
    """read(0) would hash nothing and read(-1) would load everything."""
    with pytest.raises(ValueError):
        sha256_document_id(io.BytesIO(b"x"), chunk_size=chunk_size)


# --- failure modes ---------------------------------------------------------------


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        LocalFileSource.from_path(tmp_path / "missing.md", MEDIA_TYPE)


def test_directory_raises(tmp_path: Path) -> None:
    with pytest.raises(IsADirectoryError):
        LocalFileSource.from_path(tmp_path, MEDIA_TYPE)


@pytest.mark.skipif(sys.platform == "win32" or os.geteuid() == 0, reason="needs POSIX non-root")
def test_unreadable_file_raises(tmp_path: Path) -> None:
    path = write(tmp_path / "locked.md", b"x")
    path.chmod(0)
    try:
        with pytest.raises(PermissionError):
            LocalFileSource.from_path(path, MEDIA_TYPE)
    finally:
        path.chmod(0o600)


@pytest.mark.parametrize("media_type", ["", "markdown", "Text/Markdown", "text/markdown; charset=utf-8"])
def test_invalid_media_type_is_rejected(tmp_path: Path, media_type: str) -> None:
    with pytest.raises(ValidationError):
        LocalFileSource.from_path(write(tmp_path / "a.md", b"x"), media_type)


@pytest.mark.parametrize(
    "document_id",
    ["", "abc", "sha256:", "sha256:" + "A" * 64, "md5:" + "a" * 64, "sha256:" + "a" * 63],
)
def test_invalid_document_id_is_rejected(tmp_path: Path, document_id: str) -> None:
    with pytest.raises(ValidationError):
        LocalFileSource(path=tmp_path, media_type=MEDIA_TYPE, document_id=document_id)


# --- immutability and serialisation ----------------------------------------------


def test_source_is_immutable_and_round_trips_through_json(tmp_path: Path) -> None:
    source = LocalFileSource.from_path(write(tmp_path / "a.md", b"x"), MEDIA_TYPE)

    with pytest.raises(ValidationError):
        source.document_id = expected_id(b"")  # type: ignore[misc]
    assert LocalFileSource.model_validate_json(source.model_dump_json()) == source
