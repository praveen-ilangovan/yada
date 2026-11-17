"""Document parsing: the contract every format parser fulfils, its errors, and parser selection.

A parser reads a stored document's bytes and returns its metadata and a
format-specific syntax tree. Turning trees into YADA's blocks is a later step.
"""

from dataclasses import dataclass
from typing import Any, BinaryIO, Protocol

from yada.exceptions import YadaException
from yada.models import FileType


class ParseError(YadaException):
    """The document could not be parsed, e.g. invalid encoding or front matter."""


class ParserNotAvailableError(YadaException):
    """YADA has no parser for the document's file type yet."""


@dataclass(frozen=True)
class ParsedDocument[TreeT]:
    """The result of parsing one document."""

    metadata: dict[str, Any]
    """Document-level metadata, such as Markdown front matter. Empty if there is none."""

    tree: TreeT
    """The format's syntax tree, excluding the metadata."""


class DocumentParser[TreeT](Protocol):
    """Parses documents of one file type."""

    def parse(self, stream: BinaryIO) -> ParsedDocument[TreeT]:
        """Parse the document read from ``stream``. Raises ``ParseError`` if it is malformed."""
        ...


def create_parser(file_type: FileType) -> DocumentParser[Any]:
    """The parser for ``file_type``."""
    if file_type is FileType.MD:
        # Imported here, like storage providers: parsers depend on this module.
        from yada.providers.parsers.markdown import MarkdownParser

        return MarkdownParser()
    raise ParserNotAvailableError(f"parsing {file_type.value!r} documents is not implemented yet")
