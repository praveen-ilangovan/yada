"""Document storage on the local filesystem.

Each object is a file named by its storage ID, directly inside the storage
directory. A copy is written to a hidden temporary file in that directory and
then published with a hard link, which the operating system creates atomically
and refuses if the name already exists. So a stored object is either complete or
absent, and concurrent writers cannot replace one another's objects.
"""

import os
import re
import shutil
import tempfile
from contextlib import suppress
from pathlib import Path
from typing import BinaryIO, Self
from urllib.request import url2pathname

from yada.settings import Settings
from yada.storage import InvalidStorageIdError, StorageError, StorageIdExistsError, StorageObjectNotFoundError

_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,254}")
"""A single file name: no separators, no "..", and no leading dot (reserved for temporary files)."""

_TEMP_PREFIX = ".incoming-"


class LocalDocumentStorage:
    """Stores documents as files in one local directory, created on first use."""

    def __init__(self, root: Path) -> None:
        self.root = root

    @classmethod
    def from_settings(cls, settings: Settings) -> Self:
        """Storage in the directory named by ``settings.storage_url`` (a validated ``file:///`` URL)."""
        url = settings.storage_url
        if url is None or url.scheme != "file" or not url.path:
            raise StorageError(f"local storage requires a file:/// storage_url, got {str(url)!r}")
        return cls(Path(url2pathname(url.path)))

    def store(self, stream: BinaryIO, storage_id: str) -> None:
        destination = self._path(storage_id)
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise StorageError(f"cannot create storage directory {str(self.root)!r}: {_reason(error)}") from error
        if destination.exists(follow_symlinks=False):  # fail fast before copying; the link below decides races
            raise StorageIdExistsError(f"an object is already stored under ID {storage_id!r}")
        try:
            descriptor, temp_name = tempfile.mkstemp(dir=self.root, prefix=_TEMP_PREFIX)
        except OSError as error:
            raise StorageError(f"cannot write to storage directory {str(self.root)!r}: {_reason(error)}") from error
        temp = Path(temp_name)
        try:
            with os.fdopen(descriptor, "wb") as writer:
                shutil.copyfileobj(stream, writer)
                writer.flush()
                os.fsync(writer.fileno())
            try:
                os.link(temp, destination)
            except FileExistsError as error:
                raise StorageIdExistsError(f"an object is already stored under ID {storage_id!r}") from error
        except OSError as error:
            raise StorageError(f"could not store ID {storage_id!r}: {_reason(error)}") from error
        finally:
            with suppress(OSError):
                temp.unlink(missing_ok=True)

    def get(self, storage_id: str) -> BinaryIO:
        path = self._path(storage_id)
        try:
            return path.open("rb")
        except FileNotFoundError as error:
            raise StorageObjectNotFoundError(f"no object is stored under ID {storage_id!r}") from error
        except OSError as error:
            raise StorageError(f"could not read ID {storage_id!r}: {_reason(error)}") from error

    def path(self, storage_id: str) -> Path:
        path = self._path(storage_id)
        if not path.is_file():
            raise StorageObjectNotFoundError(f"no object is stored under ID {storage_id!r}")
        if not os.access(path, os.R_OK):
            raise StorageError(f"could not read ID {storage_id!r}: permission denied")
        return path

    def delete(self, storage_id: str) -> None:
        path = self._path(storage_id)
        try:
            path.unlink(missing_ok=True)
        except OSError as error:
            raise StorageError(f"could not delete ID {storage_id!r}: {_reason(error)}") from error

    def _path(self, storage_id: str) -> Path:
        if not _ID_PATTERN.fullmatch(storage_id):
            raise InvalidStorageIdError(
                f"storage ID {storage_id!r} must be 1-255 letters, digits, '.', '_' or '-', "
                "not starting with '.', '_' or '-'"
            )
        return self.root / storage_id


def _reason(error: OSError) -> str:
    return error.strerror or str(error)
