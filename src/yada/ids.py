"""YADA's identifiers: opaque, random strings shared by every kind of entity.

A ``YadaId`` carries no prefix, type or embedded meaning; it is 21 characters
from ``0-9a-z``, generated with NanoID from the operating system's secure random
source. Lowercase only, so IDs stay distinct on case-insensitive filesystems.
"""

import hashlib
from typing import NewType

from nanoid import generate

YadaId = NewType("YadaId", str)
"""An opaque identifier for documents, stored objects and other entities."""

DocumentId = YadaId
"""A document's ID (an alias that names the role; any ``YadaId`` is accepted)."""

BlockId = YadaId
"""A block's ID (an alias that names the role; any ``YadaId`` is accepted)."""

CollectionId = YadaId
"""A collection's ID (an alias that names the role; any ``YadaId`` is accepted)."""

UnitId = YadaId
"""An embedding unit's ID (an alias that names the role; derived, not random: see ``units.unit_id``)."""

SpecId = YadaId
"""An embedding spec's ID (an alias that names the role; derived, not random: see ``embeddings.EmbeddingSpec``)."""

SessionId = YadaId
"""An agent session's ID (an alias that names the role; any ``YadaId`` is accepted)."""

ID_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"
ID_LENGTH = 21  # about 108 bits of randomness


def new_id() -> YadaId:
    """A new, random ``YadaId``."""
    return YadaId(generate(ID_ALPHABET, ID_LENGTH))


def derived_id(*parts: str) -> YadaId:
    """A ``YadaId``-shaped digest of ``parts``: the same parts always give the same ID.

    For entities identified by what they are made of rather than created (e.g. embedding
    units). About 108 bits of a SHA-256 digest, so distinct parts practically never collide.
    """
    number = int.from_bytes(hashlib.sha256("\x1f".join(parts).encode()).digest())
    digits = []
    for _ in range(ID_LENGTH):
        number, digit = divmod(number, len(ID_ALPHABET))
        digits.append(ID_ALPHABET[digit])
    return YadaId("".join(digits))
