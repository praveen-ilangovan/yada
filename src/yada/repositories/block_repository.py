"""Database operations for blocks."""

from collections.abc import Sequence

from sqlalchemy import Engine
from sqlmodel import Session, select

from yada.exceptions import YadaException
from yada.ids import BlockId, DocumentId
from yada.models import Block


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

    def list_for_document(self, document_id: DocumentId) -> list[Block]:
        """All of document ``document_id``'s blocks, in one query, in no particular order."""
        with self._session() as session:
            return list(session.exec(select(Block).where(Block.document_id == document_id)))

    def exists_for_document(self, document_id: DocumentId) -> bool:
        """Whether any block belongs to document ``document_id``."""
        with self._session() as session:
            return session.exec(select(Block.id).where(Block.document_id == document_id).limit(1)).first() is not None

    def _session(self) -> Session:
        # Keep attributes loaded after commit, so returned blocks work without a session.
        return Session(self._engine, expire_on_commit=False)
