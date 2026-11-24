"""Bounded, resumable content reads: a block's content, or a whole section's, a page at a time.

A read starts at any block. For a section it covers the section and all its descendants (nested
subsections included) in reading order, as ``DocumentService.get_content`` does; for any other
block, that block alone. Each request returns at most a size limit of content and a block limit of
blocks, and a cursor to continue from where it stopped: content is never repeated nor skipped.

Reads are content-agnostic. Each item is a block's own content as its format's ``ContentReader``
retrieves it (Markdown source, DOCX WordprocessingML, PDF text), with the ``Block`` itself, so its
ID, type, place in the tree and source location are kept. A block YADA cannot retrieve the content
of yet (images, tables of some formats...) keeps its place with no data. Size is the content's
length: characters of text, bytes of binary data.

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
from dataclasses import dataclass, field
from typing import Any

from yada.content import Content
from yada.database import create_db_engine
from yada.exceptions import YadaException
from yada.ids import BlockId
from yada.models import Block, Document
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.services.document_service import DocumentService, create_document_service
from yada.services.navigation_service import NavigationService
from yada.settings import Settings

CURSOR_VERSION = 1
BATCH = 32
"""How many blocks a page reads the content of at once (the source is read once per batch)."""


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
    """How deep the block is below the block the read started at (0 for that block)."""
    media_type: str | None
    data: str | bytes | None
    """``None`` for a block whose content YADA cannot retrieve yet."""
    offset: int = 0
    """Where ``data`` starts in the block's whole content (0 unless the block was split)."""
    size: int = 0
    """The length of the block's whole content."""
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
    contents: tuple[BlockContent, ...]
    size: int
    """The length of the content returned (at most the size limit)."""
    cursor: str | None
    """Pass to ``ReadingService.resume`` for the next page; ``None`` when the read is complete."""

    @property
    def done(self) -> bool:
        return self.cursor is None


@dataclass(frozen=True, slots=True)
class _Position:
    """Where a page starts: in the read of ``root``, at ``offset`` in ``block``'s content."""

    root: Block
    block: Block
    lineage: tuple[BlockId, ...]
    """The blocks from ``root`` down to ``block``'s parent (empty when ``block`` is ``root``)."""
    offset: int


class ReadingService:
    """Reads blocks' and sections' content in bounded pages, through navigation and content retrieval."""

    def __init__(self, documents: DocumentService, navigation: NavigationService, limits: ReadLimits) -> None:
        self._documents = documents
        self._navigation = navigation
        self._limits = limits

    def read(self, block_id: BlockId, size: int | None = None, blocks: int | None = None) -> ContentPage:
        """The first page of block ``block_id``'s content: for a section, its heading then all its
        descendants'; any other block's alone. ``size`` and ``blocks`` override the default limits.

        Raises ``BlockNotFoundError``, ``InvalidReadError`` or the errors of content retrieval.
        """
        limits = self._with(size, blocks)
        root = self._navigation.get_block(block_id)
        return self._page(_Position(root, root, (), 0), limits)

    def resume(self, cursor: str, size: int | None = None, blocks: int | None = None) -> ContentPage:
        """The page after the one ``cursor`` came from. The limits can differ from the earlier pages'.

        Raises ``InvalidCursorError``, ``InvalidReadError`` or the errors of content retrieval.
        """
        limits = self._with(size, blocks)
        return self._page(self._decode(cursor), limits)

    def _with(self, size: int | None, blocks: int | None) -> ReadLimits:
        return ReadLimits(
            self._limits.size if size is None else size, self._limits.blocks if blocks is None else blocks
        )

    def _page(self, start: _Position, limits: ReadLimits) -> ContentPage:
        root = start.root
        end = self._navigation.after(root.id)  # the first block past the read
        depths: dict[BlockId | None, int] = {block_id: depth for depth, block_id in enumerate(start.lineage)}
        depths[start.block.id] = len(start.lineage)
        contents: list[BlockContent] = []
        used = 0
        offset = start.offset
        block: Block | None = start.block
        while block is not None:
            batch = self._step(block, end, min(BATCH, limits.blocks - len(contents)), depths)
            following = self._following(batch[-1], end, depths)
            for candidate, content in zip(batch, self._documents.get_contents(batch), strict=True):
                whole = _size(content.data)
                if offset > whole or (offset and offset == whole):
                    raise InvalidCursorError(f"the cursor's offset {offset} is past block {candidate.id!r}'s content")
                remaining, room = whole - offset, limits.size - used
                if remaining > room and contents and (remaining <= limits.size or room == 0):
                    return self._result(root, contents, used, (candidate, offset))
                taken = min(remaining, room)
                contents.append(_content(candidate, depths[candidate.id], content, offset, taken))
                used += taken
                if taken < remaining:  # a block larger than the limit: the rest of it is next
                    return self._result(root, contents, used, (candidate, offset + taken))
                offset = 0
            if len(contents) == limits.blocks:
                rest = None if following is None else (following, 0)
                return self._result(root, contents, used, rest)
            block = following
        return self._result(root, contents, used, None)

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

    def _result(
        self, root: Block, contents: list[BlockContent], used: int, rest: tuple[Block, int] | None
    ) -> ContentPage:
        """The page, with a cursor to the rest of the read (at an offset in a block), if any."""
        document = self._documents.get_document(root.document_id)
        cursor = None if rest is None else _encode(root, *rest)
        return ContentPage(document, root, tuple(contents), used, cursor)

    def _decode(self, cursor: str) -> _Position:
        try:
            raw = json.loads(base64.urlsafe_b64decode(cursor.encode("ascii") + b"=" * (-len(cursor) % 4)))
            version, document_id, root_id, block_id, offset = (raw[k] for k in ("v", "d", "r", "b", "o"))
        except (ValueError, KeyError, TypeError, binascii.Error, UnicodeError) as error:
            raise InvalidCursorError("the cursor is malformed") from error
        if version != CURSOR_VERSION or not isinstance(offset, int) or offset < 0:
            raise InvalidCursorError("the cursor is malformed")
        try:
            root, block = self._navigation.get_blocks([BlockId(root_id), BlockId(block_id)])
        except BlockNotFoundError as error:
            raise InvalidCursorError(f"the cursor no longer fits its document: {error}") from error
        if root.document_id != document_id or block.document_id != document_id:
            raise InvalidCursorError("the cursor no longer fits its document")
        if block.id == root.id:
            return _Position(root, block, (), offset)
        ancestors = [a.id for a in self._navigation.ancestors(block.id)]
        if root.id not in ancestors:
            raise InvalidCursorError(f"block {block.id!r} is not in the read of block {root.id!r}")
        return _Position(root, block, tuple(ancestors[ancestors.index(root.id) :]), offset)


def _content(block: Block, depth: int, content: Content, offset: int, length: int) -> BlockContent:
    data = None if content.data is None else content.data[offset : offset + length]
    return BlockContent(block, depth, content.media_type, data, offset, _size(content.data), content.metadata)


def _size(data: str | bytes | None) -> int:
    return 0 if data is None else len(data)


def _encode(root: Block, block: Block, offset: int) -> str:
    """An opaque cursor: the read's root, and the block and offset its next page starts at."""
    raw = {"v": CURSOR_VERSION, "d": root.document_id, "r": root.id, "b": block.id, "o": offset}
    return base64.urlsafe_b64encode(json.dumps(raw, separators=(",", ":")).encode()).decode().rstrip("=")


def create_reading_service(settings: Settings) -> ReadingService:
    """A ``ReadingService`` over the configured database and storage, with the configured default limits."""
    documents = create_document_service(settings)
    navigation = NavigationService(documents, BlockRepository(create_db_engine(settings)))
    return ReadingService(documents, navigation, ReadLimits(settings.read_size_limit, settings.read_block_limit))
