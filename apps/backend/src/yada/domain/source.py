"""Source documents: the location and content identity of an input to YADA.

A source model *describes* a document; it never parses, persists, modifies or
fetches it. Freezing the Python object does not make the underlying file
immutable: the identity recorded here reflects the bytes observed when the
source was created.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Annotated, BinaryIO, Self

from pydantic import BaseModel, ConfigDict, StringConstraints

DocumentId = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
"""Content-based document identity: ``sha256:<64 lowercase hex digits>``.

Identical bytes produce identical identities, regardless of filename or location.
This is source identity, not ingestion-instance identity.
"""

MediaType = Annotated[
    str,
    StringConstraints(pattern=r"^[a-z0-9][a-z0-9!#$&^_.+-]*/[a-z0-9][a-z0-9!#$&^_.+-]*$"),
]
"""A lowercase ``type/subtype`` media type without parameters, e.g. ``text/markdown``."""

DEFAULT_CHUNK_SIZE = 1024 * 1024  # 1 MiB


def sha256_document_id(stream: BinaryIO, chunk_size: int = DEFAULT_CHUNK_SIZE) -> str:
    """Hash a binary stream incrementally and return a ``DocumentId``.

    Reads at most ``chunk_size`` bytes at a time, so memory use is bounded by the
    chunk size, not the stream length.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    digest = hashlib.sha256()
    while chunk := stream.read(chunk_size):
        digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


class LocalFileSource(BaseModel):
    """A source document stored on the local filesystem.

    Construct with :meth:`from_path`, which resolves the path and hashes the file.
    Direct construction is allowed (e.g. for deserialisation) but does not verify
    that ``document_id`` matches the file's current contents.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    path: Path
    media_type: MediaType
    document_id: DocumentId

    @classmethod
    def from_path(
        cls, path: str | Path, media_type: str, *, chunk_size: int = DEFAULT_CHUNK_SIZE
    ) -> Self:
        """Create a source from a local file, hashing its contents incrementally.

        The stored path is absolute and resolved. Standard ``OSError`` subclasses
        propagate unchanged: ``FileNotFoundError`` for a missing path,
        ``IsADirectoryError`` for a directory, ``PermissionError`` for an
        unreadable file.
        """
        resolved = Path(path).resolve(strict=True)
        with resolved.open("rb") as stream:
            document_id = sha256_document_id(stream, chunk_size)
        return cls(path=resolved, media_type=media_type, document_id=document_id)
