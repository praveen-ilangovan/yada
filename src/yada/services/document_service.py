"""Documents: ingesting a source, parsing it into stored blocks, traversing them and retrieving their content."""

import hashlib
import io
import platform
from collections import defaultdict
from collections.abc import Buffer, Callable, Iterator, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path, PurePath
from typing import BinaryIO, assert_never

from yada.content import Content, ContentReader, create_content_reader
from yada.database import create_db_engine
from yada.document_metadata import retained
from yada.exceptions import YadaException
from yada.ids import BlockId, DocumentId, YadaId, new_id
from yada.models import Block, BlockType, Document, FileType, SourceType
from yada.names import document_name
from yada.parsers import DocumentParser, ParsedBlock, create_parser, library_versions, retrievable_block_types
from yada.progress import Progress, ProgressEvent, Stage, no_progress
from yada.projection import TextProjector, create_text_projector
from yada.providers.parsers.docx.marking import MarkedDocx, marked_copy
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.settings import Settings
from yada.storage import DocumentStorage, StorageObjectNotFoundError, create_document_storage


class InvalidSourceError(YadaException):
    """The document source does not exist or cannot be read."""


class UnsupportedFileTypeError(YadaException):
    """The document is not one of the supported file types."""


class DocumentAlreadyParsedError(YadaException):
    """The document's blocks have already been stored."""


class SourceFileMissingError(YadaException):
    """The document exists, but its original file is no longer in storage."""


MEDIA_TYPES = {
    FileType.PDF: "application/pdf",
    FileType.DOCX: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    FileType.MD: "text/markdown; charset=utf-8",
}
"""The media type each document format is served with."""


@dataclass(frozen=True, slots=True)
class SourceFile:
    """A document's original file, where it can be read: its path, media type and name."""

    path: Path
    media_type: str
    name: str


class DocumentService:
    """Adds and parses documents, using whichever repositories and storage it is given."""

    def __init__(
        self,
        repository: DocumentRepository,
        blocks: BlockRepository,
        storage: DocumentStorage,
        parsers: Callable[[FileType], DocumentParser] = create_parser,
        readers: Callable[[FileType], ContentReader] = create_content_reader,
        projectors: Callable[[FileType], TextProjector] = create_text_projector,
    ) -> None:
        self._repository = repository
        self._blocks = blocks
        self._storage = storage
        self._parsers = parsers
        self._readers = readers
        self._projectors = projectors

    def ingest(self, location: str, source_type: SourceType, progress: Progress = no_progress) -> YadaId:
        """Store the document at ``location`` and record it. Returns the new document's ID.

        The source is stored before the record is created, so a document never
        refers to a missing stored source. Reports ``STORE`` finished to ``progress``.
        """
        _file_type(location)  # an unsupported type is refused before the source is opened
        with _open_source(location, source_type) as stream:
            document = self.store(stream, location, source_type)
        document_id = self._repository.create(document).id
        progress(ProgressEvent(Stage.STORE, finished=True))
        return document_id

    def store(self, stream: BinaryIO, location: str, source_type: SourceType = SourceType.FILE) -> Document:
        """Store the bytes read from ``stream`` as the source of a new document from ``location``, and return the
        document's record, not yet saved: the caller saves it (as ``ingest`` does, or in the same transaction as
        whatever must be saved with it). Its type is ``location``'s extension.

        The record holds the stored bytes' SHA-256 and size (ADR 0016), computed as they are stored.

        Raises ``UnsupportedFileTypeError`` before anything is stored, or a ``StorageError``.
        """
        file_type = _file_type(location)
        storage_id = new_id()
        counted = _Digesting(stream)  # its SHA-256 and size, from the bytes as they are stored: no second read
        self._storage.store(io.BufferedReader(counted), storage_id)
        return Document(
            storage_id=storage_id,
            source_type=source_type,
            location=location,
            file_type=file_type,
            sha256=counted.digest.hexdigest(),
            byte_size=counted.size,
        )

    def list_documents(self) -> list[Document]:
        """Every document, newest first."""
        return self._repository.list()

    def delete(self, document_id: DocumentId) -> None:
        """Delete document ``document_id``: its record with everything stored of it (blocks, units, embeddings,
        events) and its collection memberships, then its stored source. Raises ``DocumentNotFoundError``.

        A collection may be left empty. Sessions are kept: their logs still name the document, so their citations
        of it no longer resolve. The record goes first, so a failure to remove the source leaves at worst an
        unreferenced stored file, never a document without its source.
        """
        document = self._repository.delete(document_id)
        self._storage.delete(document.storage_id)

    def is_parsed(self, document_id: DocumentId) -> bool:
        """Whether document ``document_id``'s blocks are stored."""
        return self._blocks.exists_for_document(document_id)

    def parse(self, document_id: DocumentId, progress: Progress = no_progress) -> list[Block]:
        """Parse the stored source of document ``document_id`` and store its blocks, each section with its heading
        (``headings``), its page count (``Document.page_count``, as the parser counted the pages), its own metadata
        (``Document.source_metadata``: what ``document_metadata.retained`` keeps of the parser's) and what produced it
        (``Document.parse_provenance``: the YADA and Python versions with the parser's provenance). Returns the stored
        blocks.

        Blocks, page count, metadata and provenance are stored all together or not at all, parents before children.
        Raises ``DocumentNotFoundError``, ``DocumentAlreadyParsedError``, ``ParserNotAvailableError``,
        ``LayoutUnavailableError`` (PDF), ``ParseError``, or the errors of ``headings`` (a section whose heading cannot
        be read back from the source the parser located it in); nothing is stored in those cases.

        Reports to ``progress``: ``LOAD_PARSER``, ``PARSE`` (finished with the number of blocks
        stored), and the parser's own stages in between.
        """
        document = self._repository.get(document_id)
        if self._blocks.exists_for_document(document.id):
            raise DocumentAlreadyParsedError(f"document {document.id!r} has already been parsed")
        progress(ProgressEvent(Stage.LOAD_PARSER))
        parser = self._parsers(document.file_type)
        progress(ProgressEvent(Stage.LOAD_PARSER, finished=True))
        progress(ProgressEvent(Stage.PARSE))
        with self._storage.get(document.storage_id) as stream:
            parsed = parser.parse(stream, progress)
        rows = _to_rows(parsed.blocks, document.id, parent_id=None)
        for section, heading in self.headings(document, [row for row in rows if row.type is BlockType.SECTION]):
            section.heading = heading
        metadata = retained(parsed.metadata)  # best-effort: what cannot be kept is dropped, never an error
        provenance = retained({**_running(), **parsed.provenance})  # serialised as metadata is, best-effort too
        blocks = self._repository.record_parse(document.id, parsed.pages, metadata, provenance, rows)  # all together
        progress(ProgressEvent(Stage.PARSE, len(blocks), finished=True))
        return blocks

    def headings(self, document: Document, sections: Sequence[Block]) -> list[tuple[Block, str | None]]:
        """Each of ``sections`` (all of ``document``) with its heading's text, read from the stored source and
        projected as an FEU's text is (``TextProjector.project``): what ``Block.heading`` holds (ADR 0014). ``None`` for
        a section whose content the format cannot retrieve.

        Reads the stored source once (not at all for no sections); raises ``ContentUnavailableError``,
        ``ProjectionNotAvailableError`` or a ``StorageError``.
        """
        if not sections:
            return []
        projector = self._projectors(document.file_type)
        return [
            (block, projector.project(block, content) if content.data is not None else None)
            for block, content in self._contents(document, list(sections), frozenset({BlockType.SECTION}))
        ]

    def walk(self, document_id: DocumentId) -> Iterator[Block]:
        """Document ``document_id``'s blocks in reading order: each block, then its children, by position.

        Uses only the stored hierarchy (no source content). The blocks are read when this is
        called, in one query; a document not yet parsed has none. Raises ``DocumentNotFoundError``.
        """
        document = self._repository.get(document_id)
        children: dict[BlockId | None, list[Block]] = defaultdict(list)
        for block in self._blocks.list_for_document(document.id):
            children[block.parent_id].append(block)
        for siblings in children.values():
            siblings.sort(key=lambda block: block.position)
        return _preorder(children)

    def walk_subtree(self, block_id: BlockId) -> Iterator[Block]:
        """Block ``block_id`` and all its descendants in reading order, as ``walk`` visits them.

        Uses only the stored hierarchy. The blocks are read when this is called; raises
        ``BlockNotFoundError``.
        """
        root = self._blocks.get(block_id)
        children: dict[BlockId | None, list[Block]] = defaultdict(list)
        for block in self._blocks.list_for_document(root.document_id):
            if block.parent_id is not None:
                children[block.parent_id].append(block)
        for siblings in children.values():
            siblings.sort(key=lambda block: block.position)
        return _preorder(children, start=[root])

    def get_content(self, block_id: BlockId) -> Iterator[Content]:
        """The content of block ``block_id``: a section's heading and then all its descendants'
        content, in reading order (as ``walk_subtree``); any other block's content alone.

        One ``Content`` per block. A block whose type the document's parser does not declare
        ``retrievable`` keeps its place, with ``media_type`` and ``data`` ``None``.

        The blocks are looked up and the stored source is read once, when this is called (not
        at all if no block is retrievable); raises ``BlockNotFoundError``,
        ``ContentUnavailableError`` or a ``StorageError``.
        """
        root = self._blocks.get(block_id)
        blocks = list(self.walk_subtree(root.id)) if root.type is BlockType.SECTION else [root]
        document = self._repository.get(root.document_id)
        return (content for _, content in self._contents(document, blocks, None))

    def get_contents(self, blocks: Sequence[Block]) -> list[Content]:
        """The own content of each of ``blocks`` (all of one document), in their order: for a section,
        its heading alone (unlike ``get_content``). Non-retrievable blocks get ``media_type`` and
        ``data`` ``None``.

        Reads the stored source once (not at all if no block is retrievable); raises
        ``ValueError`` if the blocks are of several documents, ``DocumentNotFoundError``,
        ``ContentUnavailableError`` or a ``StorageError``.
        """
        if not blocks:
            return []
        documents = {block.document_id for block in blocks}
        if len(documents) > 1:
            raise ValueError(f"blocks of one document only, not of {sorted(documents)}")
        document = self._repository.get(blocks[0].document_id)
        return [content for _, content in self._contents(document, list(blocks), None)]

    def walk_content(
        self, document_id: DocumentId, types: frozenset[BlockType] | None = None
    ) -> Iterator[tuple[Block, Content]]:
        """Every block of document ``document_id`` with its content, in reading order (as ``walk``).

        Only blocks whose type is in ``types`` (all types when ``None``) and that the parser
        declares ``retrievable`` are read; every other block keeps its place, with
        ``media_type`` and ``data`` ``None``. The blocks are looked up and the stored source is
        read once, when this is called (not at all if no block is wanted); raises
        ``DocumentNotFoundError``, ``ContentUnavailableError`` or a ``StorageError``.
        """
        document = self._repository.get(document_id)
        return self._contents(document, list(self.walk(document.id)), types)

    def document_ids_with_blocks(self) -> list[DocumentId]:
        """The documents that have been parsed (have blocks)."""
        return self._blocks.document_ids()

    def source_file(self, document_id: DocumentId) -> SourceFile:
        """Document ``document_id``'s original file, unchanged, whatever its ingestion's state. Raises
        ``DocumentNotFoundError``, ``SourceFileMissingError`` (the stored file is gone), or ``StorageError`` (it
        cannot be read)."""
        document = self._repository.get(document_id)
        try:
            path = self._storage.path(document.storage_id)
        except StorageObjectNotFoundError as error:
            raise SourceFileMissingError(f"the original file of document {document_id!r} is missing") from error
        return SourceFile(path, MEDIA_TYPES[document.file_type], document_name(document.location))

    def get_document(self, document_id: DocumentId) -> Document:
        """The document with ``document_id``. Raises ``DocumentNotFoundError`` if there is none."""
        return self._repository.get(document_id)

    def located_blocks(
        self, document_id: DocumentId, block_ids: Sequence[BlockId]
    ) -> tuple[list[Block], list[BlockId]]:
        """Document ``document_id``'s blocks among ``block_ids`` (each once, in the order asked), with their stored
        source locations, in one query; and the IDs asked for that are not its blocks (unknown, another document's, or
        gone since it was processed again). Raises ``DocumentNotFoundError`` if there is no such document."""
        document = self.get_document(document_id)
        found = self._blocks.get_many(block_ids)
        blocks: list[Block] = []
        missing: list[BlockId] = []
        for block_id in dict.fromkeys(block_ids):
            block = found.get(block_id)
            if block is not None and block.document_id == document.id:
                blocks.append(block)
            else:
                missing.append(block_id)
        return blocks, missing

    def marked_docx(self, document_id: DocumentId) -> MarkedDocx:
        """DOCX document ``document_id``'s original with every paragraph of its main part marked (``marking``), made
        now and kept nowhere: the original is not changed. Raises ``DocumentNotFoundError``, ``SourceFileMissingError``,
        ``StorageError``, ``ValueError`` for a document that is not a DOCX, and ``ParseError`` for one that cannot be
        marked."""
        document = self.get_document(document_id)
        if document.file_type is not FileType.DOCX:
            raise ValueError(f"document {document_id!r} is a {document.file_type.value}, not a DOCX")
        with self.source_file(document_id).path.open("rb") as stream:
            return marked_copy(stream)

    def get_block(self, block_id: BlockId) -> Block:
        """The block with ``block_id``. Raises ``BlockNotFoundError`` if there is none."""
        return self._blocks.get(block_id)

    def _contents(
        self, document: Document, blocks: list[Block], types: frozenset[BlockType] | None
    ) -> Iterator[tuple[Block, Content]]:
        """``blocks`` (all of ``document``) with their content, reading the stored source once, now."""
        readable = retrievable_block_types(document.file_type)
        if types is not None:
            readable &= types
        wanted = [block for block in blocks if block.type in readable]
        read: Iterator[Content] = iter(())
        if wanted:
            reader = self._readers(document.file_type)
            with self._storage.get(document.storage_id) as stream:
                read = reader.read(stream, wanted)
        return ((block, next(read) if block.type in readable else Content(block.id, None, None)) for block in blocks)


class _Digesting(io.RawIOBase):
    """``stream`` as it is read, counting its bytes and their SHA-256."""

    def __init__(self, stream: BinaryIO) -> None:
        super().__init__()
        self._stream = stream
        self.digest = hashlib.sha256()
        self.size = 0

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Buffer) -> int:
        view = memoryview(buffer).cast("B")
        data = self._stream.read(len(view))
        view[: len(data)] = data
        self.digest.update(data)
        self.size += len(data)
        return len(data)


def _running() -> dict[str, str]:
    """The versions of YADA and Python running a parse (ADR 0016); one that cannot be looked up is left out."""
    return {**library_versions("yada"), "python": platform.python_version()}


def _preorder(children: dict[BlockId | None, list[Block]], start: list[Block] | None = None) -> Iterator[Block]:
    """``start`` (the top-level blocks by default) and their descendants, each block before its children."""
    pending = list(reversed(children[None] if start is None else start))
    while pending:
        block = pending.pop()
        yield block
        pending.extend(reversed(children[block.id]))


def create_document_service(settings: Settings) -> DocumentService:
    """A ``DocumentService`` using the database and storage provider configured in ``settings``."""
    engine = create_db_engine(settings)
    return DocumentService(
        DocumentRepository(engine),
        BlockRepository(engine),
        create_document_storage(settings),
        partial(create_parser, settings=settings),
    )


def _to_rows(blocks: list[ParsedBlock], document_id: DocumentId, parent_id: BlockId | None) -> list[Block]:
    """``Block`` rows for a parsed block tree, each parent before its children; positions are sibling indexes."""
    rows: list[Block] = []
    for position, parsed in enumerate(blocks):
        row = Block(
            document_id=document_id,
            parent_id=parent_id,
            type=parsed.type,
            position=position,
            source_location=parsed.source_location,
        )
        rows.append(row)
        rows.extend(_to_rows(parsed.children, document_id, parent_id=row.id))
    return rows


def _file_type(location: str) -> FileType:
    """The file type named by the location's extension, ignoring case (``Report.PDF`` is a PDF)."""
    extension = PurePath(location).suffix.lower().removeprefix(".")
    try:
        return FileType(extension)
    except ValueError:
        supported = ", ".join(f".{file_type.value}" for file_type in FileType)
        raise UnsupportedFileTypeError(f"{location!r} is not a supported file type ({supported})") from None


def _open_source(location: str, source_type: SourceType) -> BinaryIO:
    match source_type:
        case SourceType.FILE:
            return _open_file(Path(location))
        case _:
            assert_never(source_type)


def _open_file(path: Path) -> BinaryIO:
    # Checked before opening, so a FIFO or device is rejected rather than blocking.
    if not path.is_file():
        raise InvalidSourceError(f"{str(path)!r} is not an existing file")
    try:
        return path.open("rb")
    except OSError as error:
        raise InvalidSourceError(f"{str(path)!r} cannot be read: {error.strerror or error}") from error
