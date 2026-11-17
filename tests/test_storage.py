"""Document storage: the local provider's guarantees and provider selection."""

import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from yada.exceptions import YadaException
from yada.providers.storage.local import LocalDocumentStorage
from yada.settings import Settings
from yada.storage import (
    InvalidSourceError,
    InvalidStorageKeyError,
    StorageError,
    StorageKeyExistsError,
    create_document_storage,
)


def write(path: Path, data: bytes) -> Path:
    path.write_bytes(data)
    return path


@pytest.fixture
def storage(tmp_path: Path) -> LocalDocumentStorage:
    return LocalDocumentStorage(tmp_path / "documents")


def test_store_keeps_an_exact_copy(storage: LocalDocumentStorage, tmp_path: Path) -> None:
    data = bytes(range(256)) * 4096 + os.urandom(1000)  # every byte value; not a multiple of any buffer size
    source = write(tmp_path / "original.pdf", data)

    assert storage.store(source, "abc123.pdf") == "abc123.pdf"

    assert (storage.root / "abc123.pdf").read_bytes() == data
    assert source.read_bytes() == data
    assert os.listdir(storage.root) == ["abc123.pdf"]  # no temporary files left behind


@pytest.mark.parametrize("problem", ["missing", "directory", "unreadable"])
def test_invalid_source_is_rejected(storage: LocalDocumentStorage, tmp_path: Path, problem: str) -> None:
    source = tmp_path / "source.pdf"
    if problem == "directory":
        source.mkdir()
    elif problem == "unreadable":
        if os.geteuid() == 0:
            pytest.skip("root can read any file")
        write(source, b"%PDF").chmod(0)

    with pytest.raises(InvalidSourceError):
        storage.store(source, "key")

    assert not storage.root.exists()


@pytest.mark.parametrize("key", ["../escape", "nested/key", ".hidden", ""])
def test_key_must_be_a_plain_name_in_the_storage_directory(
    storage: LocalDocumentStorage, tmp_path: Path, key: str
) -> None:
    with pytest.raises(InvalidStorageKeyError):
        storage.store(write(tmp_path / "source.pdf", b"%PDF"), key)

    assert not (tmp_path / "escape").exists()


def test_existing_object_is_never_overwritten(storage: LocalDocumentStorage, tmp_path: Path) -> None:
    storage.store(write(tmp_path / "first", b"first"), "key")

    with pytest.raises(StorageKeyExistsError):
        storage.store(write(tmp_path / "second", b"second"), "key")

    assert (storage.root / "key").read_bytes() == b"first"


def test_concurrent_writers_to_one_key_store_exactly_one_object(storage: LocalDocumentStorage, tmp_path: Path) -> None:
    contents = [bytes([n]) * 4_000_000 for n in range(8)]  # large enough that the copies overlap
    sources = [write(tmp_path / f"source-{n}", data) for n, data in enumerate(contents)]

    def attempt(source: Path) -> bool:
        try:
            storage.store(source, "key")
        except StorageKeyExistsError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=len(sources)) as pool:
        succeeded = list(pool.map(attempt, sources))

    assert succeeded.count(True) == 1
    assert (storage.root / "key").read_bytes() == contents[succeeded.index(True)]
    assert os.listdir(storage.root) == ["key"]


def test_failed_copy_leaves_nothing_behind(
    storage: LocalDocumentStorage, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def copy_then_fail(reader: object, writer: object) -> None:
        writer.write(b"partial")  # type: ignore[attr-defined]
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(shutil, "copyfileobj", copy_then_fail)

    with pytest.raises(StorageError, match="No space left on device"):
        storage.store(write(tmp_path / "source.pdf", b"%PDF-1.7"), "key")

    assert os.listdir(storage.root) == []


def test_provider_is_selected_from_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    data_dir = tmp_path / "my data"
    source = write(tmp_path / "original.pdf", b"%PDF-1.7 configured")

    storage = create_document_storage(Settings(_env_file=None, data_dir=data_dir))  # type: ignore[call-arg]
    storage.store(source, "doc.pdf")

    assert isinstance(storage, LocalDocumentStorage)
    assert (data_dir / "documents" / "doc.pdf").read_bytes() == source.read_bytes()

    s3 = Settings(_env_file=None, storage_provider="s3", storage_url="s3://bucket")  # type: ignore[call-arg]
    with pytest.raises(StorageError, match="not implemented"):
        create_document_storage(s3)


def test_storage_errors_are_yada_exceptions() -> None:
    for error in (StorageError, InvalidSourceError, InvalidStorageKeyError, StorageKeyExistsError):
        assert issubclass(error, YadaException)
