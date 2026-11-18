"""Document parsing: the contract every format parser fulfils, its errors, and parser selection.

A parser reads a stored document's bytes and returns its metadata and its
blocks: an in-memory tree of YADA's canonical block types, not yet saved.
"""

from dataclasses import dataclass, field
from typing import Any, BinaryIO, Protocol

from yada.exceptions import YadaException
from yada.models import BlockType, FileType
from yada.settings import Settings


class ParseError(YadaException):
    """The document could not be parsed, e.g. invalid encoding or front matter."""


class ParserNotAvailableError(YadaException):
    """YADA has no parser for the document's file type yet."""


@dataclass
class ParsedBlock:
    """A block found by a parser, before it is given IDs or saved.

    A block's position is its index in its parent's ``children`` (or in the
    document's ``blocks`` for a top-level block).
    """

    type: BlockType
    source_location: dict[str, Any]
    """Where the block is in the source, in the format's own terms (e.g. Markdown line numbers)."""

    children: list["ParsedBlock"] = field(default_factory=list)


@dataclass(frozen=True)
class ParsedDocument:
    """The result of parsing one document."""

    metadata: dict[str, Any]
    """Document-level metadata, such as Markdown front matter. Empty if there is none."""

    blocks: list[ParsedBlock]
    """Top-level blocks, in document order."""


class DocumentParser(Protocol):
    """Parses documents of one file type."""

    def parse(self, stream: BinaryIO) -> ParsedDocument:
        """Parse the document read from ``stream``. Raises ``ParseError`` if it is malformed."""
        ...


def create_parser(file_type: FileType, settings: Settings | None = None) -> DocumentParser:
    """The parser for ``file_type``.

    The PDF parser loads the layout model from ``settings`` (YADA's configured settings when
    omitted) and raises ``LayoutUnavailableError`` if its runtime or weights are missing.
    """
    # Imported here, like storage providers: parsers depend on this module.
    if file_type is FileType.MD:
        from yada.providers.parsers.markdown import MarkdownParser

        return MarkdownParser()
    if file_type is FileType.DOCX:
        from yada.providers.parsers.docx import DocxParser

        return DocxParser()
    if file_type is FileType.PDF:
        from yada.providers.parsers.pdf import PdfParser
        from yada.providers.parsers.pdf.layout import PPDocLayoutV3, model_directory

        return PdfParser(PPDocLayoutV3(model_directory(settings or Settings())))
    raise ParserNotAvailableError(f"parsing {file_type.value!r} documents is not implemented yet")
