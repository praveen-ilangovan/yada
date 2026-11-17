"""Document storage on the local filesystem.

Each object is a file named by its storage key, directly inside the storage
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
from yada.storage import InvalidSourceError, InvalidStorageKeyError, StorageError, StorageKeyExistsError

_KEY_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,254}")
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

    def store(self, source: Path, key: str) -> str:
        if not _KEY_PATTERN.fullmatch(key):
            raise InvalidStorageKeyError(
                f"storage key {key!r} must be 1-255 letters, digits, '.', '_' or '-', not starting with '.', '_' or '-'"
            )
        destination = self.root / key
        with _open_source(source) as reader:
            try:
                self.root.mkdir(parents=True, exist_ok=True)
            except OSError as error:
                raise StorageError(f"cannot create storage directory {str(self.root)!r}: {_reason(error)}") from error
            if destination.exists(follow_symlinks=False):  # fail fast before copying; the link below decides races
                raise StorageKeyExistsError(f"an object is already stored under key {key!r}")
            self._publish(reader, destination, key)
        return key

    def _publish(self, reader: BinaryIO, destination: Path, key: str) -> None:
        try:
            descriptor, temp_name = tempfile.mkstemp(dir=self.root, prefix=_TEMP_PREFIX)
        except OSError as error:
            raise StorageError(f"cannot write to storage directory {str(self.root)!r}: {_reason(error)}") from error
        temp = Path(temp_name)
        try:
            with os.fdopen(descriptor, "wb") as writer:
                shutil.copyfileobj(reader, writer)
                writer.flush()
                os.fsync(writer.fileno())
            try:
                os.link(temp, destination)
            except FileExistsError as error:
                raise StorageKeyExistsError(f"an object is already stored under key {key!r}") from error
        except OSError as error:
            raise StorageError(f"could not store key {key!r}: {_reason(error)}") from error
        finally:
            with suppress(OSError):
                temp.unlink(missing_ok=True)


def _open_source(source: Path) -> BinaryIO:
    # Checked before opening so that a FIFO or device is rejected rather than blocking.
    if not source.is_file():
        raise InvalidSourceError(f"source {str(source)!r} is not an existing regular file")
    try:
        return source.open("rb")
    except OSError as error:
        raise InvalidSourceError(f"source {str(source)!r} cannot be read: {_reason(error)}") from error


def _reason(error: OSError) -> str:
    return error.strerror or str(error)
