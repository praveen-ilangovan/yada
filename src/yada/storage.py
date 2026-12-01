"""Document storage: the contract every storage provider fulfils, its errors, and provider selection.

A storage ID names a stored object within the configured provider. The caller
chooses it; it is not necessarily a document ID. Callers depend only on
``DocumentStorage`` and never on a particular provider.
"""

from pathlib import Path
from typing import BinaryIO, Protocol

from yada.exceptions import YadaException
from yada.settings import Settings, StorageProvider


class StorageError(YadaException):
    """A storage operation failed. Raised in place of raw filesystem or service errors."""


class InvalidStorageIdError(StorageError):
    """The storage ID is not acceptable to the provider."""


class StorageIdExistsError(StorageError):
    """An object is already stored under the ID. Stored objects are never overwritten."""


class StorageObjectNotFoundError(StorageError):
    """No object is stored under the ID."""


class DocumentStorage(Protocol):
    """Somewhere original documents are kept."""

    def store(self, stream: BinaryIO, storage_id: str) -> None:
        """Store the bytes read from ``stream`` (from its current position to the end) under ``storage_id``.

        The object becomes visible only once it is complete, and an existing
        object is never replaced. The stream is not closed.
        """
        ...

    def get(self, storage_id: str) -> BinaryIO:
        """A readable binary stream of the object stored under ``storage_id``. The caller closes it."""
        ...

    def delete(self, storage_id: str) -> None:
        """Remove the object stored under ``storage_id``; nothing if there is none."""
        ...

    def path(self, storage_id: str) -> Path:
        """Where the object stored under ``storage_id`` can be read in place, as a local file: e.g. to serve ranges
        of its bytes. Raises ``StorageObjectNotFoundError``, or ``StorageError`` if it cannot be read."""
        ...


def create_document_storage(settings: Settings) -> DocumentStorage:
    """The storage provider selected by ``settings.storage_provider``."""
    if settings.storage_provider is StorageProvider.LOCAL:
        # Imported here: providers depend on this module for the errors above.
        from yada.providers.storage.local import LocalDocumentStorage

        return LocalDocumentStorage.from_settings(settings)
    raise StorageError(f"storage provider {settings.storage_provider.value!r} is not implemented yet")
