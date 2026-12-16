"""Bounded, resumable content reads: a block's content, a whole section's, or a document's, a page at a time.

A read starts at any block. For a section it covers the section and all its descendants (nested
subsections included) in reading order, as ``DocumentService.get_content`` does; for any other
block, that block alone. A read *on* (``read_on``) instead continues from the block in reading
order to the end of its document, across section boundaries, so a document can be read through.
A read of a source page (``read_page``) covers exactly the blocks with content on that page, in
reading order, each whole. Each request returns at most a size limit of content and a block limit
of blocks, and a cursor to continue from where it stopped: content is never repeated nor skipped.

Reads are content-agnostic: each item carries the ``Block`` itself, so its ID, type, place in the
tree and source location are kept, whatever it holds. What an item's ``data`` is depends on the
read's ``ReadMode``:

- ``text`` (the default): readable text for the blocks a ``TextProjector`` projects (sections and
  body blocks), exactly as FEUs are made of: a heading's text without its markers, a body's text
  (Markdown keeps its inline syntax); ``text/plain``. Where the format has pages (PDF), the
  item's ``metadata["pages"]`` says which page each ``[start, end)`` of the text comes from.
  Every other block is returned as in ``source`` mode, for now.
- ``source``: a block's own content as its format's ``ContentReader`` retrieves it (Markdown
  source, DOCX WordprocessingML, PDF text), unchanged.

A block YADA cannot retrieve the content of yet (images, tables of some formats...) keeps its place
with no data. Size is the length of what is returned: characters of text, bytes of binary data.

A block that fits the size limit is never split: if it does not fit what is left of a page, the
next page starts with it. Only a block larger than the whole limit is returned in parts
(``offset``), on as many pages as it needs.

Reads move through the tree with ``NavigationService`` (a few small queries per block), so a page
costs the same however large the document; each page reads the stored source once per batch of
blocks it looks at.
"""

import base64
import binascii
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from yada.content import Content
from yada.database import create_db_engine
from yada.exceptions import YadaException
from yada.ids import BlockId, DocumentId
from yada.models import Block, Document, FileType
from yada.projection import PROJECTED, TextProjector, create_text_projector
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.repositories.document_repository import DocumentNotFoundError
from yada.services.document_service import DocumentService, create_document_service
from yada.services.navigation_service import NavigationService, PagesNotAvailableError
from yada.settings import Settings

CURSOR_VERSION = 2
TEXT_MEDIA_TYPE = "text/plain"
BATCH = 32
"""How many blocks a page reads the content of at once (the source is read once per batch)."""


class ReadMode(StrEnum):
    """What a read returns for each block."""

    TEXT = "text"
    """Readable text for sections and body blocks (as projected for FEUs); other blocks as ``SOURCE``."""
    SOURCE = "source"
    """Each block's content as retrieved from the original, unchanged."""


class InvalidReadError(YadaException):
    """The read request is invalid: a limit is not positive."""


class InvalidCursorError(YadaException):
    """The cursor is malformed, or no longer fits the document it was made for."""


@dataclass(frozen=True, slots=True)
class ReadLimits:
    """How much one read returns at most."""

    size: int
    """Content length: characters of text, bytes of binary content."""
    blocks: int

    def __post_init__(self) -> None:
        if self.size < 1 or self.blocks < 1:
            raise InvalidReadError(f"read limits must be positive, not size {self.size} and blocks {self.blocks}")


@dataclass(frozen=True, slots=True)
class BlockContent:
    """A block's own content, or the part of it a read returned."""

    block: Block
    """The block itself: its ID, type, parent, position and source location."""
    depth: int
    """How deep the block is below the block the read started at (0 for that block); in a read on
    (``read_on``), its depth in the document (0 for a top-level block)."""
    media_type: str | None
    data: str | bytes | None
    """``None`` for a block whose content YADA cannot retrieve yet."""
    form: ReadMode = ReadMode.SOURCE
    """What ``data`` is: readable ``TEXT``, or the original ``SOURCE`` content."""
    offset: int = 0
    """Where ``data`` starts in the block's whole content (0 unless the block was split)."""
    size: int = 0
    """The length of the block's whole content (in its ``form``)."""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def complete(self) -> bool:
        """Whether ``data`` is the block's whole content."""
        return self.offset == 0 and _size(self.data) == self.size

    @property
    def continues(self) -> bool:
        """Whether the rest of the block's content is on the next page."""
        return self.offset + _size(self.data) < self.size


@dataclass(frozen=True, slots=True)
class ContentPage:
    """One read: content in reading order, and where to continue."""

    document: Document
    root: Block
    """The block the read started at (the section, for a section read)."""
    mode: ReadMode
    contents: tuple[BlockContent, ...]
    size: int
    """The length of the content returned (at most the size limit)."""
    cursor: str | None
    """Pass to ``ReadingService.resume`` for the next page; ``None`` when the read is complete."""
    through: bool = False
    """Whether the read goes on past ``root`` to the end of the document (``read_on``)."""

    @property
    def done(self) -> bool:
        return self.cursor is None


@dataclass(frozen=True, slots=True)
class _Position:
    """Where a page starts: in the read of ``root``, at ``offset`` in ``block``'s content."""

    root: Block
    block: Block
    lineage: tuple[BlockId, ...]
    """The blocks from ``root`` down to ``block``'s parent (empty when ``block`` is ``root``); in a read
    on, all of ``block``'s ancestors."""
    offset: int
    mode: ReadMode
    through: bool = False
    """A read on: from ``root`` to the end of the document."""


@dataclass(frozen=True, slots=True)
class _Read:
    """A block's content in the form a read returns it."""

    media_type: str | None
    data: str | bytes | None
    form: ReadMode
    metadata: dict[str, Any]


@dataclass(frozen=True, slots=True)
class _Cursor:
    """A cursor's contents."""

    document_id: DocumentId
    root_id: BlockId
    block_id: BlockId
    offset: int
    mode: ReadMode
    through: bool
    page: int | None
    """For a read of a source page, its 0-based number."""


class ReadingService:
    """Reads blocks' and sections' content in bounded pages, through navigation and content retrieval."""

    def __init__(
        self,
        documents: DocumentService,
        navigation: NavigationService,
        limits: ReadLimits,
        projectors: Callable[[FileType], TextProjector] = create_text_projector,
    ) -> None:
        self._documents = documents
        self._navigation = navigation
        self._limits = limits
        self._projectors = projectors

    def read(
        self,
        block_id: BlockId,
        size: int | None = None,
        blocks: int | None = None,
        mode: ReadMode = ReadMode.TEXT,
    ) -> ContentPage:
        """The first page of block ``block_id``'s content: for a section, its heading then all its
        descendants'; any other block's alone. ``size`` and ``blocks`` override the default limits;
        ``mode`` chooses readable text (the default) or the original source.

        Raises ``BlockNotFoundError``, ``InvalidReadError`` or the errors of content retrieval and
        projection.
        """
        limits = self._with(size, blocks)
        root = self._navigation.get_block(block_id)
        return self._page(_Position(root, root, (), 0, ReadMode(mode)), limits)

    def read_on(
        self,
        block_id: BlockId,
        size: int | None = None,
        blocks: int | None = None,
        mode: ReadMode = ReadMode.TEXT,
        offset: int = 0,
    ) -> ContentPage:
        """The first page of a read from block ``block_id`` on, in reading order, to the end of its
        document: across section boundaries, so a document is read through from any block (from its
        first top-level block, all of it). Items' depths are their depths in the document. ``offset``
        enters the block part-way: at that character of its content in ``mode`` (where an FEU's span
        starts, for a span's offsets in the block's readable text, or its stored content for a block
        without readable text).

        Raises ``BlockNotFoundError``, ``InvalidReadError`` (also for an offset not inside the block's
        content), ``InvalidCursorError`` or the errors of content retrieval and projection.
        """
        if offset < 0:
            raise InvalidReadError(f"the offset must not be negative, not {offset}")
        limits = self._with(size, blocks)
        start = self._navigation.get_block(block_id)
        lineage = tuple(a.id for a in self._navigation.ancestors(start.id))
        return self._page(_Position(start, start, lineage, offset, ReadMode(mode), through=True), limits)

    def read_page(
        self,
        document_id: DocumentId,
        page: int,
        size: int | None = None,
        blocks: int | None = None,
        mode: ReadMode = ReadMode.TEXT,
    ) -> ContentPage:
        """The first page of a read of 0-based source ``page`` of document ``document_id``: exactly the blocks
        with content on it (``NavigationService.blocks_on_page``), in reading order, each whole (a block that
        runs over several source pages too), split across pages of the read as any read's. Items' depths are
        their depths in the document.

        Raises ``PagesNotAvailableError``, ``InvalidReadError`` (also when nothing is on the page) or the
        errors of content retrieval and projection.
        """
        limits = self._with(size, blocks)
        on_page = self._navigation.blocks_on_page(document_id, page)
        if not on_page:
            raise InvalidReadError(f"document {document_id!r} has nothing on page {page}")
        return self._page_of(on_page, page, 0, 0, ReadMode(mode), limits)

    def texts(self, blocks: list[Block], mode: ReadMode = ReadMode.TEXT) -> list[str | bytes | None]:
        """Each of ``blocks``' own content in ``mode`` (all of one document), whole, reading the source
        once: for short views such as previews. A section's is its heading."""
        if not blocks:
            return []
        document = self._documents.get_document(blocks[0].document_id)
        return [read.data for read in self._contents(document, blocks, ReadMode(mode))]

    def resume(self, cursor: str, size: int | None = None, blocks: int | None = None) -> ContentPage:
        """The page after the one ``cursor`` came from, in the read's mode. The limits can differ
        from the earlier pages'.

        Raises ``InvalidCursorError``, ``InvalidReadError`` or the errors of content retrieval.
        """
        limits = self._with(size, blocks)
        raw = _parse(cursor)
        if raw.page is not None:
            return self._resume_page(raw, limits)
        return self._page(self._position(raw), limits)

    def _with(self, size: int | None, blocks: int | None) -> ReadLimits:
        return ReadLimits(
            self._limits.size if size is None else size, self._limits.blocks if blocks is None else blocks
        )

    def _page(self, start: _Position, limits: ReadLimits) -> ContentPage:
        root, mode, through = start.root, start.mode, start.through
        document = self._documents.get_document(root.document_id)
        end = None if through else self._navigation.after(root.id)  # the first block past the read
        depths: dict[BlockId | None, int] = {block_id: depth for depth, block_id in enumerate(start.lineage)}
        depths[start.block.id] = len(start.lineage)
        if through:
            depths[None] = -1  # top-level blocks are at depth 0
        contents: list[BlockContent] = []
        used = 0
        offset = start.offset
        block: Block | None = start.block
        while block is not None:
            batch = self._step(block, end, min(BATCH, limits.blocks - len(contents)), depths)
            following = self._following(batch[-1], end, depths)
            for candidate, content in zip(batch, self._contents(document, batch, mode), strict=True):
                used, split = _fit(contents, used, limits, candidate, depths[candidate.id], content, offset)
                if split is not None:
                    return self._result(document, root, mode, contents, used, through, (candidate, split))
                offset = 0
            if len(contents) == limits.blocks:
                rest = None if following is None else (following, 0)
                return self._result(document, root, mode, contents, used, through, rest)
            block = following
        return self._result(document, root, mode, contents, used, through, None)

    def _page_of(
        self, on_page: list[Block], page: int, index: int, offset: int, mode: ReadMode, limits: ReadLimits
    ) -> ContentPage:
        """A page of the read of source ``page``, whose blocks are ``on_page``: from block ``index``, at
        ``offset`` in its content."""
        root = on_page[0]
        document = self._documents.get_document(root.document_id)
        contents: list[BlockContent] = []
        used = 0
        while index < len(on_page):
            batch = on_page[index : index + min(BATCH, limits.blocks - len(contents))]
            for candidate, content in zip(batch, self._contents(document, batch, mode), strict=True):
                depth = len(self._navigation.ancestors(candidate.id))
                used, split = _fit(contents, used, limits, candidate, depth, content, offset)
                if split is not None:
                    cursor = _encode(root, candidate, split, mode, page=page)
                    return ContentPage(document, root, mode, tuple(contents), used, cursor)
                offset = 0
            index += len(batch)
            if len(contents) == limits.blocks and index < len(on_page):
                cursor = _encode(root, on_page[index], 0, mode, page=page)
                return ContentPage(document, root, mode, tuple(contents), used, cursor)
        return ContentPage(document, root, mode, tuple(contents), used, None)

    def _resume_page(self, raw: _Cursor, limits: ReadLimits) -> ContentPage:
        assert raw.page is not None
        try:
            on_page = self._navigation.blocks_on_page(raw.document_id, raw.page)
        except (PagesNotAvailableError, DocumentNotFoundError) as error:
            raise InvalidCursorError(f"the cursor no longer fits its document: {error}") from error
        ids = [block.id for block in on_page]
        if not ids or ids[0] != raw.root_id or raw.block_id not in ids:
            raise InvalidCursorError("the cursor no longer fits its document")
        return self._page_of(on_page, raw.page, ids.index(raw.block_id), raw.offset, raw.mode, limits)

    def _step(self, block: Block, end: Block | None, count: int, depths: dict[BlockId | None, int]) -> list[Block]:
        """``block`` and up to ``count - 1`` blocks after it in reading order, stopping before ``end``."""
        batch = [block]
        while len(batch) < count and (following := self._following(batch[-1], end, depths)) is not None:
            batch.append(following)
        return batch

    def _following(self, block: Block, end: Block | None, depths: dict[BlockId | None, int]) -> Block | None:
        """The block after ``block`` in reading order, unless it is ``end`` (the read is over).
        Records its depth in ``depths``: its parent, in the read, came first."""
        following = self._navigation.next(block.id)
        if following is None or (end is not None and following.id == end.id):
            return None
        depths[following.id] = depths[following.parent_id] + 1
        return following

    def _contents(self, document: Document, blocks: list[Block], mode: ReadMode) -> list[_Read]:
        """``blocks``' content in ``mode``: their source content, with sections' and body blocks'
        projected to readable text in ``TEXT`` mode."""
        contents = self._documents.get_contents(blocks)
        if mode is ReadMode.SOURCE or not any(_readable(b, c) for b, c in zip(blocks, contents, strict=True)):
            return [_Read(c.media_type, c.data, ReadMode.SOURCE, c.metadata) for c in contents]
        projector = self._projectors(document.file_type)
        return [
            _text(projector, block, content)
            if _readable(block, content)
            else _Read(content.media_type, content.data, ReadMode.SOURCE, content.metadata)
            for block, content in zip(blocks, contents, strict=True)
        ]

    @staticmethod
    def _result(
        document: Document,
        root: Block,
        mode: ReadMode,
        contents: list[BlockContent],
        used: int,
        through: bool,
        rest: tuple[Block, int] | None,
    ) -> ContentPage:
        """The page, with a cursor to the rest of the read (at an offset in a block), if any."""
        cursor = None if rest is None else _encode(root, *rest, mode, through)
        return ContentPage(document, root, mode, tuple(contents), used, cursor, through)

    def _position(self, raw: _Cursor) -> _Position:
        """Where the page of a section read or a read on that ``raw`` continues starts."""
        try:
            root, block = self._navigation.get_blocks([raw.root_id, raw.block_id])
        except BlockNotFoundError as error:
            raise InvalidCursorError(f"the cursor no longer fits its document: {error}") from error
        if root.document_id != raw.document_id or block.document_id != raw.document_id:
            raise InvalidCursorError("the cursor no longer fits its document")
        if raw.through:
            lineage = tuple(a.id for a in self._navigation.ancestors(block.id))
            return _Position(root, block, lineage, raw.offset, raw.mode, through=True)
        if block.id == root.id:
            return _Position(root, block, (), raw.offset, raw.mode)
        ancestors = [a.id for a in self._navigation.ancestors(block.id)]
        if root.id not in ancestors:
            raise InvalidCursorError(f"block {block.id!r} is not in the read of block {root.id!r}")
        return _Position(root, block, tuple(ancestors[ancestors.index(root.id) :]), raw.offset, raw.mode)


def _parse(cursor: str) -> _Cursor:
    try:
        raw = json.loads(base64.urlsafe_b64decode(cursor.encode("ascii") + b"=" * (-len(cursor) % 4)))
        version, document_id, root_id, block_id, offset = (raw[k] for k in ("v", "d", "r", "b", "o"))
        mode = ReadMode(raw["m"])
        through = bool(raw.get("t", False))
        page = raw.get("p")
    except (ValueError, KeyError, TypeError, binascii.Error, UnicodeError) as error:
        raise InvalidCursorError("the cursor is malformed") from error
    if version != CURSOR_VERSION or not isinstance(offset, int) or offset < 0:
        raise InvalidCursorError("the cursor is malformed")
    if page is not None and (not isinstance(page, int) or page < 0):
        raise InvalidCursorError("the cursor is malformed")
    return _Cursor(DocumentId(document_id), BlockId(root_id), BlockId(block_id), offset, mode, through, page)


def _fit(
    contents: list[BlockContent], used: int, limits: ReadLimits, block: Block, depth: int, content: _Read, offset: int
) -> tuple[int, int | None]:
    """Add as much of ``block``'s content, from ``offset``, as the page has room for. Returns how much the page
    holds then, and where in the block the next page starts (``None`` when the rest of the block was added). A
    block that fits on a page of its own starts the next page rather than being split; a larger one fills it."""
    whole = _size(content.data)
    if offset > whole or (offset and offset == whole):
        raise InvalidCursorError(f"the cursor's offset {offset} is past block {block.id!r}'s content")
    remaining, room = whole - offset, limits.size - used
    if remaining > room and contents and (remaining <= limits.size or room == 0):
        return used, offset
    taken = min(remaining, room)
    contents.append(_content(block, depth, content, offset, taken))
    return used + taken, (offset + taken if taken < remaining else None)


def _readable(block: Block, content: Content) -> bool:
    """Whether the block has readable text: a projected type, with content to project."""
    return block.type in PROJECTED and content.data is not None


def _text(projector: TextProjector, block: Block, content: Content) -> _Read:
    text = projector.project(block, content)
    pages = projector.pages(block, content)
    metadata: dict[str, Any] = {"pages": [tuple(page) for page in pages]} if pages else {}
    return _Read(TEXT_MEDIA_TYPE, text, ReadMode.TEXT, metadata)


def _content(block: Block, depth: int, content: _Read, offset: int, length: int) -> BlockContent:
    data = None if content.data is None else content.data[offset : offset + length]
    size = _size(content.data)
    return BlockContent(block, depth, content.media_type, data, content.form, offset, size, content.metadata)


def _size(data: str | bytes | None) -> int:
    return 0 if data is None else len(data)


def _encode(
    root: Block, block: Block, offset: int, mode: ReadMode, through: bool = False, page: int | None = None
) -> str:
    """An opaque cursor: the read's root and mode, and the block and offset its next page starts at
    (an offset in the block's content in that mode); ``t`` marks a read on to the document's end, ``p``
    a read of that source page (``root`` is its first block)."""
    raw: dict[str, Any] = {
        "v": CURSOR_VERSION,
        "d": root.document_id,
        "r": root.id,
        "b": block.id,
        "o": offset,
        "m": mode.value,
    }
    if through:
        raw["t"] = True
    if page is not None:
        raw["p"] = page
    return base64.urlsafe_b64encode(json.dumps(raw, separators=(",", ":")).encode()).decode().rstrip("=")


def create_reading_service(settings: Settings) -> ReadingService:
    """A ``ReadingService`` over the configured database and storage, with the configured default limits."""
    documents = create_document_service(settings)
    navigation = NavigationService(documents, BlockRepository(create_db_engine(settings)))
    return ReadingService(documents, navigation, ReadLimits(settings.read_size_limit, settings.read_block_limit))
