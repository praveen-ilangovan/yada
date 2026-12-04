"""Text projection: the plain text of a block, derived from its retrieved content for embedding.

Content retrieval preserves the source (Markdown source lines, DOCX WordprocessingML, PDF
text); a ``TextProjector`` turns one format's content into the text an embedding unit is
made of. Projection is a derived view: the block and its content are unchanged. Two projections are stored: an
FEU's text (``units``), and a section's heading (``Block.heading``, projected when the document is parsed: ADR 0014).

Only section headings and body blocks are projected so far (``PROJECTED``). A section's
projection is its heading's text alone, its descendants being blocks of their own.

A projector also says which source pages its text comes from, where the format has pages
(PDF): ``PageRange`` s of the projected text, so any span of it can be traced to its pages.
"""

from typing import NamedTuple, Protocol

from yada.content import Content
from yada.exceptions import YadaException
from yada.models import Block, BlockType, FileType

PROJECTED = frozenset({BlockType.SECTION, BlockType.BODY})
"""The block types a projector turns into text."""


class ProjectionNotAvailableError(YadaException):
    """YADA cannot project text from documents of this file type, or from this block type, yet."""


class PageRange(NamedTuple):
    """Projected text ``[start:end]`` comes from source page ``page`` (0-based, as in ``source_location``)."""

    start: int
    end: int
    page: int


class TextProjector(Protocol):
    """Turns the retrieved content of one file type's blocks into plain text."""

    def project(self, block: Block, content: Content) -> str:
        """The text of ``block`` (a type in ``PROJECTED``) from its ``content``, without
        leading or trailing whitespace; ``""`` if it has none."""
        ...

    def pages(self, block: Block, content: Content) -> tuple[PageRange, ...]:
        """Which pages each part of ``project(block, content)`` comes from, in text order and
        not overlapping; ``()`` for a format without pages."""
        ...


def create_text_projector(file_type: FileType) -> TextProjector:
    """The text projector for ``file_type``. Raises ``ProjectionNotAvailableError`` if there is none yet."""
    # Imported here, like parsers and content readers: projectors depend on this module.
    if file_type is FileType.MD:
        from yada.providers.parsers.markdown.projection import MarkdownTextProjector

        return MarkdownTextProjector()
    if file_type is FileType.DOCX:
        from yada.providers.parsers.docx.projection import DocxTextProjector

        return DocxTextProjector()
    if file_type is FileType.PDF:
        from yada.providers.parsers.pdf.projection import PdfTextProjector

        return PdfTextProjector()
    raise ProjectionNotAvailableError(f"projecting text from {file_type.value!r} documents is not implemented yet")


def require_projected(block: Block, content: Content) -> str | bytes:
    """``content``'s data, checking that ``block`` is a projected type and has content."""
    if block.type not in PROJECTED:
        raise ProjectionNotAvailableError(f"block {block.id!r}: {block.type.value!r} blocks are not projected yet")
    if content.data is None:
        raise ProjectionNotAvailableError(f"block {block.id!r} has no content to project")
    return content.data
