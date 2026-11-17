"""YADA's identifiers: opaque, random strings shared by every kind of entity.

A ``YadaId`` carries no prefix, type or embedded meaning; it is 21 characters
from ``0-9a-z``, generated with NanoID from the operating system's secure random
source. Lowercase only, so IDs stay distinct on case-insensitive filesystems.
"""

from typing import NewType

from nanoid import generate

YadaId = NewType("YadaId", str)
"""An opaque identifier for documents, stored objects and other entities."""

DocumentId = YadaId
"""A document's ID (an alias that names the role; any ``YadaId`` is accepted)."""

BlockId = YadaId
"""A block's ID (an alias that names the role; any ``YadaId`` is accepted)."""

ID_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"
ID_LENGTH = 21  # about 108 bits of randomness


def new_id() -> YadaId:
    """A new, random ``YadaId``."""
    return YadaId(generate(ID_ALPHABET, ID_LENGTH))
