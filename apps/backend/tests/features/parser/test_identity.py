import hashlib
from pathlib import Path

import pytest

from yada.domain import LocalFileSource
from yada.features.parser.errors import SourceIdentityError
from yada.features.parser.identity import verify_source_identity


def source_for(tmp_path: Path, data: bytes) -> LocalFileSource:
    path = tmp_path / "doc.bin"
    path.write_bytes(data)
    return LocalFileSource.from_path(path, "application/octet-stream")


@pytest.mark.parametrize("data", [b"", b"# Title\n", bytes(range(256)) * 1000], ids=["empty", "text", "binary"])
def test_matching_identity_passes(tmp_path: Path, data: bytes) -> None:
    verify_source_identity(source_for(tmp_path, data))


def test_mismatch_raises_with_expected_actual_and_path(tmp_path: Path) -> None:
    source = source_for(tmp_path, b"original")
    source.path.write_bytes(b"changed")

    with pytest.raises(SourceIdentityError) as caught:
        verify_source_identity(source)

    assert caught.value.expected == source.document_id
    assert caught.value.actual == f"sha256:{hashlib.sha256(b'changed').hexdigest()}"
    assert caught.value.path == source.path


def test_missing_file_propagates_unchanged(tmp_path: Path) -> None:
    source = source_for(tmp_path, b"x")
    source.path.unlink()

    with pytest.raises(FileNotFoundError):
        verify_source_identity(source)


def test_hashes_in_bounded_chunks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The file is read chunk by chunk, never in one unbounded read."""
    data = b"y" * 100_000
    source = source_for(tmp_path, data)
    reads: list[int] = []
    original_open = Path.open

    def recording_open(self: Path, *args: object, **kwargs: object):  # noqa: ANN202
        stream = original_open(self, *args, **kwargs)
        original_read = stream.read

        def read(size: int = -1) -> bytes:
            reads.append(size)
            return original_read(size)

        stream.read = read  # type: ignore[method-assign]
        return stream

    monkeypatch.setattr(Path, "open", recording_open)

    verify_source_identity(source, chunk_size=4_096)

    assert reads and all(0 < size <= 4_096 for size in reads)
    assert len(reads) == 100_000 // 4_096 + 2  # full chunks, the remainder, then EOF
