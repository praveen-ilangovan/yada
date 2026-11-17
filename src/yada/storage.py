"""Document storage: the contract every storage provider fulfils, its errors, and provider selection.

A storage key names a stored object within the configured provider. The caller
chooses the key; it is not necessarily a document ID.
"""

from pathlib import Path
from typing import Protocol

from yada.exceptions import YadaException
from yada.settings import Settings, StorageProvider


class StorageError(YadaException):
    """Storing a document failed. Raised in place of raw filesystem or service errors."""


class InvalidSourceError(StorageError):
    """The file to store is missing, is not a regular file, or cannot be read."""


class InvalidStorageKeyError(StorageError):
    """The storage key is not acceptable to the provider."""


class StorageKeyExistsError(StorageError):
    """An object is already stored under the key. Stored objects are never overwritten."""


class DocumentStorage(Protocol):
    """Somewhere original documents are kept."""

    def store(self, source: Path, key: str) -> str:
        """Store an exact copy of the file ``source`` under ``key`` and return ``key``.

        The object becomes visible only once it is complete, and an existing
        object is never replaced. Raises ``StorageError`` (or a subclass) on failure.
        """
        ...


def create_document_storage(settings: Settings) -> DocumentStorage:
    """The storage provider selected by ``settings.storage_provider``."""
    if settings.storage_provider is StorageProvider.LOCAL:
        # Imported here: providers depend on this module for the errors above.
        from yada.providers.storage.local import LocalDocumentStorage

        return LocalDocumentStorage.from_settings(settings)
    raise StorageError(f"storage provider {settings.storage_provider.value!r} is not implemented yet")
