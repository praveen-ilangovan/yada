"""Database operations for blocks."""

from collections.abc import Sequence

from sqlalchemy import Engine, func
from sqlmodel import Session, col, select
from sqlmodel.sql.expression import SelectOfScalar

from yada.exceptions import YadaException
from yada.ids import BlockId, DocumentId
from yada.models import Block, BlockType

IN_CHUNK = 500
"""The most IDs one ``IN (...)`` query binds: longer lists are queried in chunks, well within SQLite's limit on bound
parameters, however many are asked for."""


class BlockNotFoundError(YadaException):
    """No block has the requested ID."""


class BlockRepository:
    """Reads and writes ``Block`` records.

    Each operation runs in its own session and transaction, like ``DocumentRepository``:
    it commits on success and rolls back on failure. Returned blocks are detached
    from any session and remain fully readable.
    """

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def create_all(self, blocks: Sequence[Block]) -> list[Block]:
        """Save ``blocks`` together and return them: all are saved, or none if this raises.

        Blocks are inserted in the given order, so a parent must come before its children.
        """
        with self._session() as session, session.begin():
            session.add_all(blocks)
        return list(blocks)

    def get(self, block_id: BlockId) -> Block:
        """The block with ``block_id``. Raises ``BlockNotFoundError`` if there is none."""
        with self._session() as session:
            block = session.get(Block, block_id)
        if block is None:
            raise BlockNotFoundError(f"no block has ID {block_id!r}")
        return block

    def get_many(self, block_ids: Sequence[BlockId]) -> dict[BlockId, Block]:
        """The blocks with ``block_ids`` that exist, by ID, in one query per ``IN_CHUNK`` of them."""
        found: dict[BlockId, Block] = {}
        with self._session() as session:
            for chunk in _chunks(list(dict.fromkeys(block_ids))):
                found.update((b.id, b) for b in session.exec(select(Block).where(col(Block.id).in_(chunk))))
        return found

    def children(self, document_id: DocumentId, parent_id: BlockId | None) -> list[Block]:
        """The children of block ``parent_id`` (``None``: document ``document_id``'s top-level blocks), by position."""
        with self._session() as session:
            return list(session.exec(_siblings(document_id, parent_id).order_by(col(Block.position))))

    def at(self, document_id: DocumentId, parent_id: BlockId | None, position: int) -> Block | None:
        """The child of block ``parent_id`` (``None``: the top level) at ``position``, if there is one."""
        if position < 0:
            return None
        with self._session() as session:
            return session.exec(_siblings(document_id, parent_id).where(Block.position == position)).first()

    def last_child(self, document_id: DocumentId, parent_id: BlockId | None) -> Block | None:
        """The last child of block ``parent_id`` (``None``: the top level), if it has any."""
        with self._session() as session:
            query = _siblings(document_id, parent_id).order_by(col(Block.position).desc()).limit(1)
            return session.exec(query).first()

    def list_for_document(self, document_id: DocumentId) -> list[Block]:
        """All of document ``document_id``'s blocks, in one query, in no particular order."""
        with self._session() as session:
            return list(session.exec(select(Block).where(Block.document_id == document_id)))

    def sections(self, document_id: DocumentId) -> list[Block]:
        """Document ``document_id``'s section blocks, with their headings, in one query, in no particular order."""
        with self._session() as session:
            query = select(Block).where(Block.document_id == document_id, Block.type == BlockType.SECTION)
            return list(session.exec(query))

    def type_counts(self, document_ids: Sequence[DocumentId]) -> dict[DocumentId, dict[BlockType, int]]:
        """How many blocks of each type each of ``document_ids`` has, counted in one query per ``IN_CHUNK`` of them (a
        document without blocks is left out)."""
        counts: dict[DocumentId, dict[BlockType, int]] = {}
        with self._session() as session:
            for chunk in _chunks(list(dict.fromkeys(document_ids))):
                query = (
                    select(Block.document_id, Block.type, func.count())
                    .where(col(Block.document_id).in_(chunk))
                    .group_by(col(Block.document_id), col(Block.type))
                )
                for document_id, block_type, count in session.exec(query):
                    counts.setdefault(DocumentId(document_id), {})[BlockType(block_type)] = count
        return counts

    def exists_for_document(self, document_id: DocumentId) -> bool:
        """Whether any block belongs to document ``document_id``."""
        with self._session() as session:
            return session.exec(select(Block.id).where(Block.document_id == document_id).limit(1)).first() is not None

    def parsed_among(self, document_ids: Sequence[DocumentId]) -> set[DocumentId]:
        """Which of ``document_ids`` have blocks (were parsed), in one query."""
        if not document_ids:
            return set()
        query = select(Block.document_id).where(col(Block.document_id).in_(document_ids)).distinct()
        with self._session() as session:
            return {DocumentId(document_id) for document_id in session.exec(query).all()}

    def document_ids(self) -> list[DocumentId]:
        """The documents that have blocks (were parsed), in no particular order."""
        with self._session() as session:
            return [DocumentId(d) for d in session.exec(select(Block.document_id).distinct()).all()]

    def _session(self) -> Session:
        # Keep attributes loaded after commit, so returned blocks work without a session.
        return Session(self._engine, expire_on_commit=False)


def _siblings(document_id: DocumentId, parent_id: BlockId | None) -> SelectOfScalar[Block]:
    """Blocks of document ``document_id`` whose parent is ``parent_id`` (top-level blocks for ``None``).

    Both are served by the table's (parent_id, position) and top-level (document_id, position) indexes.
    """
    query = select(Block).where(Block.document_id == document_id)
    return (
        query.where(col(Block.parent_id).is_(None)) if parent_id is None else query.where(Block.parent_id == parent_id)
    )


def _chunks[T](items: list[T]) -> list[list[T]]:
    return [items[i : i + IN_CHUNK] for i in range(0, len(items), IN_CHUNK)]
