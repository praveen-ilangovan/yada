"""Source-identity verification shared by format parsers.

Parsers call this before interpreting any content, so a file that is not the
recorded source is never parsed.
"""

from yada.domain import LocalFileSource
from yada.domain.source import DEFAULT_CHUNK_SIZE, sha256_document_id
from yada.features.parser.errors import SourceIdentityError


def verify_source_identity(source: LocalFileSource, *, chunk_size: int = DEFAULT_CHUNK_SIZE) -> None:
    """Check that the file's SHA-256 matches ``source.document_id``.

    Hashes incrementally (``chunk_size`` bytes at a time), never holding the
    file in memory. Raises ``SourceIdentityError`` on a mismatch; filesystem
    errors (``FileNotFoundError``, ``PermissionError``, ...) propagate unchanged.
    """
    with source.path.open("rb") as stream:
        actual = sha256_document_id(stream, chunk_size)
    if actual != source.document_id:
        raise SourceIdentityError(source.document_id, actual, source.path)
