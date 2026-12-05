"""Document parsing: the contract every format parser fulfils, its errors, and parser selection.

A parser reads a stored document's bytes and returns its metadata and its
blocks: an in-memory tree of YADA's canonical block types, not yet saved.

Each parser also declares which block types are ``retrievable``: those whose original
content can be rebuilt from the ``source_location`` it writes. Every block it finds is
stored and traversable whether or not its type is retrievable.
"""

import importlib.metadata
from dataclasses import dataclass, field
from typing import Any, BinaryIO, ClassVar, Protocol

from yada.exceptions import YadaException
from yada.models import BlockType, FileType
from yada.progress import Progress, no_progress
from yada.settings import Settings


class ParseError(YadaException):
    """The document could not be parsed, e.g. invalid encoding. Never for its metadata alone (ADR 0015)."""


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
    """The document's own metadata as its format has it (ADR 0015): PDF document information as PyMuPDF reads it, DOCX
    document properties, Markdown front matter. Native names, values and structure, no common schema, nothing
    inferred; values as the format's reader gives them (a YAML date is a ``date``). Empty if there is none, or if
    none could be read: metadata is best-effort, and alone never makes parsing fail. What of it is stored is what
    ``document_metadata.retained`` keeps."""

    blocks: list[ParsedBlock]
    """Top-level blocks, in document order."""

    pages: int | None = None
    """How many pages the source has, every page counted (blank ones too, though no block is on them): the format's
    own pagination. ``None`` for a format without intrinsic pages (Markdown; DOCX, whose pages depend on rendering)."""

    provenance: dict[str, Any] = field(default_factory=dict)
    """What produced this result (ADR 0016): the parser (``parser``), the version of its rules (``rules``: what it
    writes to blocks and locations; bumped when that changes), the libraries that read the source, by distribution
    name (``libraries``), and any model (PDF: ``layout_model``). A version that cannot be looked up is left out."""


class DocumentParser(Protocol):
    """Parses documents of one file type."""

    retrievable: ClassVar[frozenset[BlockType]]
    """Block types whose original content can be rebuilt from the ``source_location`` this
    parser writes. Every other block type is not retrievable."""

    def parse(self, stream: BinaryIO, progress: Progress = no_progress) -> ParsedDocument:
        """Parse the document read from ``stream``. Raises ``ParseError`` if it is malformed.

        A parser with slow stages reports them to ``progress`` (e.g. PDF layout, page by page)."""
        ...


def library_versions(*names: str) -> dict[str, str]:
    """The installed versions of the distributions ``names``; one that cannot be looked up is left out."""
    versions = {}
    for name in names:
        try:
            versions[name] = importlib.metadata.version(name)
        except Exception:  # best-effort (ADR 0016): not installed as a distribution, or its metadata unreadable
            continue
    return versions


def create_parser(file_type: FileType, settings: Settings | None = None) -> DocumentParser:
    """The parser for ``file_type``.

    The PDF parser loads the layout model from ``settings`` (YADA's configured settings when
    omitted) and raises ``LayoutUnavailableError`` if its runtime or weights are missing.
    """
    if file_type is FileType.PDF:
        from yada.providers.parsers.pdf import PdfParser
        from yada.providers.parsers.pdf.layout import PPDocLayoutV3, model_directory

        return PdfParser(PPDocLayoutV3(model_directory(settings or Settings())))
    return _parser_class(file_type)()


def retrievable_block_types(file_type: FileType) -> frozenset[BlockType]:
    """The block types whose content can be retrieved for ``file_type`` documents.

    Read from the parser's class: no parser is built, so no PDF layout model is needed.
    """
    return _parser_class(file_type).retrievable


def _parser_class(file_type: FileType) -> type[DocumentParser]:
    # Imported here, like storage providers: parsers depend on this module.
    if file_type is FileType.MD:
        from yada.providers.parsers.markdown import MarkdownParser

        return MarkdownParser
    if file_type is FileType.DOCX:
        from yada.providers.parsers.docx import DocxParser

        return DocxParser
    if file_type is FileType.PDF:
        from yada.providers.parsers.pdf import PdfParser

        return PdfParser
    raise ParserNotAvailableError(f"parsing {file_type.value!r} documents is not implemented yet")
