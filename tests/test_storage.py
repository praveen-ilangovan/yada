"""Document storage: the local provider's guarantees and provider selection."""

import io
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from yada.exceptions import YadaException
from yada.providers.storage.local import LocalDocumentStorage
from yada.settings import Settings
from yada.storage import (
    InvalidStorageIdError,
    StorageError,
    StorageIdExistsError,
    StorageObjectNotFoundError,
    create_document_storage,
)


@pytest.fixture
def storage(tmp_path: Path) -> LocalDocumentStorage:
    return LocalDocumentStorage(tmp_path / "documents")


def test_stored_content_is_returned_exactly(storage: LocalDocumentStorage) -> None:
    data = bytes(range(256)) * 4096 + os.urandom(1000)  # every byte value; not a multiple of any buffer size

    storage.store(io.BytesIO(data), "abc123.pdf")

    with storage.get("abc123.pdf") as stored:
        assert stored.read() == data
    assert os.listdir(storage.root) == ["abc123.pdf"]  # no temporary files left behind


def test_missing_object_is_reported(storage: LocalDocumentStorage) -> None:
    with pytest.raises(StorageObjectNotFoundError):
        storage.get("absent")


@pytest.mark.parametrize("storage_id", ["../escape", "nested/id", ".hidden", ""])
def test_id_must_be_a_plain_name_in_the_storage_directory(
    storage: LocalDocumentStorage, tmp_path: Path, storage_id: str
) -> None:
    (tmp_path / "escape").write_bytes(b"outside")

    with pytest.raises(InvalidStorageIdError):
        storage.store(io.BytesIO(b"%PDF"), storage_id)
    with pytest.raises(InvalidStorageIdError):
        storage.get(storage_id)

    assert (tmp_path / "escape").read_bytes() == b"outside"


def test_existing_object_is_never_overwritten(storage: LocalDocumentStorage) -> None:
    storage.store(io.BytesIO(b"first"), "id")

    with pytest.raises(StorageIdExistsError):
        storage.store(io.BytesIO(b"second"), "id")

    with storage.get("id") as stored:
        assert stored.read() == b"first"


def test_concurrent_writers_to_one_id_store_exactly_one_object(storage: LocalDocumentStorage) -> None:
    contents = [bytes([n]) * 4_000_000 for n in range(8)]  # large enough that the copies overlap

    def attempt(data: bytes) -> bool:
        try:
            storage.store(io.BytesIO(data), "id")
        except StorageIdExistsError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=len(contents)) as pool:
        succeeded = list(pool.map(attempt, contents))

    assert succeeded.count(True) == 1
    with storage.get("id") as stored:
        assert stored.read() == contents[succeeded.index(True)]
    assert os.listdir(storage.root) == ["id"]


class FailingStream(io.RawIOBase):
    """Yields some bytes, then fails as a broken disk or network would."""

    def __init__(self) -> None:
        self.reads = 0

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: bytearray) -> int:  # type: ignore[override]
        self.reads += 1
        if self.reads > 1:
            raise OSError(5, "Input/output error")
        buffer[:7] = b"partial"
        return 7


def test_failed_copy_leaves_nothing_behind(storage: LocalDocumentStorage) -> None:
    with pytest.raises(StorageError, match="Input/output error"):
        storage.store(FailingStream(), "id")  # type: ignore[arg-type]

    assert os.listdir(storage.root) == []


def test_provider_is_selected_from_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    data_dir = tmp_path / "my data"

    storage = create_document_storage(Settings(_env_file=None, data_dir=data_dir))
    storage.store(io.BytesIO(b"%PDF-1.7 configured"), "doc.pdf")

    assert (data_dir / "documents" / "doc.pdf").read_bytes() == b"%PDF-1.7 configured"
    with storage.get("doc.pdf") as stored:
        assert stored.read() == b"%PDF-1.7 configured"

    s3 = Settings(_env_file=None, storage_provider="s3", storage_url="s3://bucket")
    with pytest.raises(StorageError, match="not implemented"):
        create_document_storage(s3)


def test_storage_errors_are_yada_exceptions() -> None:
    for error in (StorageError, InvalidStorageIdError, StorageIdExistsError, StorageObjectNotFoundError):
        assert issubclass(error, YadaException)


def test_a_stored_object_is_readable_in_place_at_its_path(storage: LocalDocumentStorage) -> None:
    storage.store(io.BytesIO(b"original bytes"), "doc1")

    path = storage.path("doc1")

    assert path.read_bytes() == b"original bytes"
    with pytest.raises(StorageObjectNotFoundError):
        storage.path("absent")
    with pytest.raises(InvalidStorageIdError):
        storage.path("../escape")
    path.chmod(0)
    try:
        with pytest.raises(StorageError, match="permission denied"):
            storage.path("doc1")
    finally:
        path.chmod(0o600)
