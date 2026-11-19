"""Content retrieval: rebuilding blocks' content from a stored original document.

``Content`` is a retrieval result, never stored. A ``ContentReader`` rebuilds the content
of one document's blocks from their ``source_location``, reading the stored original once.
Which block types a reader is given is decided by the parser's ``retrievable`` declaration;
the reader reads whatever blocks it is given. Readers are lightweight: building one never
builds a parser (so never loads a PDF layout model).
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any, BinaryIO, Protocol

from yada.exceptions import YadaException
from yada.ids import BlockId
from yada.models import Block, FileType


class ContentUnavailableError(YadaException):
    """A retrievable block's content cannot be rebuilt: its location does not fit the stored source."""


class ContentReaderNotAvailableError(YadaException):
    """YADA cannot read content from documents of this file type yet."""


@dataclass(frozen=True, slots=True)
class Content:
    """The complete content of one block.

    ``media_type`` and ``data`` are ``None`` for a block whose type is not retrievable. The
    block's structure (type, parent, position) is in its ``Block``, not here.
    """

    block_id: BlockId
    media_type: str | None
    data: str | bytes | None
    metadata: dict[str, Any] = field(default_factory=dict)


class ContentReader(Protocol):
    """Rebuilds block content for documents of one file type."""

    def read(self, stream: BinaryIO, blocks: Sequence[Block]) -> Iterator[Content]:
        """The content of ``blocks`` (all from the document in ``stream``), one per block, in their order.

        Reads all it needs from ``stream`` before returning, so the stream can be closed while
        the contents are consumed; only ``blocks`` need be read (a reader may read selectively).
        Raises ``ContentUnavailableError`` before returning if a block's location does not fit
        the source.
        """
        ...


def create_content_reader(file_type: FileType) -> ContentReader:
    """The content reader for ``file_type``. Raises ``ContentReaderNotAvailableError`` if there is none yet."""
    # Imported here, like parsers: readers depend on this module.
    if file_type is FileType.MD:
        from yada.providers.parsers.markdown.content import MarkdownContentReader

        return MarkdownContentReader()
    if file_type is FileType.DOCX:
        from yada.providers.parsers.docx.content import DocxContentReader

        return DocxContentReader()
    if file_type is FileType.PDF:
        from yada.providers.parsers.pdf.content import PdfContentReader

        return PdfContentReader()
    raise ContentReaderNotAvailableError(f"reading content from {file_type.value!r} documents is not implemented yet")
