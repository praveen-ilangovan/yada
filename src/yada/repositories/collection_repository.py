"""Database operations for collections and their documents."""

from collections.abc import Sequence

from sqlalchemy import Engine, delete, func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from yada.exceptions import YadaException
from yada.ids import CollectionId, DocumentId
from yada.models import Collection, CollectionDocument


class CollectionNotFoundError(YadaException):
    """No collection has the requested ID."""


class CollectionInUseError(YadaException):
    """The collection cannot be deleted: agent sessions investigate it."""


class CollectionRepository:
    """Reads and writes collections and their memberships.

    Each operation runs in its own session and transaction, like the other repositories: it
    commits on success and rolls back on failure. It checks nothing the database does not:
    which documents may join a collection is ``CollectionService``'s business.
    """

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def create(self, collection: Collection, document_ids: Sequence[DocumentId]) -> Collection:
        """Save ``collection`` with ``document_ids`` as its documents: all of it, or nothing if this raises."""
        with self._session() as session, session.begin():
            session.add(collection)
            session.flush()  # the collection before the memberships that refer to it
            session.add_all(
                CollectionDocument(collection_id=collection.id, document_id=document_id)
                for document_id in dict.fromkeys(document_ids)
            )
        return collection

    def get(self, collection_id: CollectionId) -> Collection:
        """The collection with ``collection_id``. Raises ``CollectionNotFoundError`` if there is none."""
        with self._session() as session:
            collection = session.get(Collection, collection_id)
        if collection is None:
            raise CollectionNotFoundError(f"no collection has ID {collection_id!r}")
        return collection

    def list_collections(self) -> list[tuple[Collection, int]]:
        """Every collection, oldest first, with how many documents it has."""
        with self._session() as session:
            count = func.count(col(CollectionDocument.document_id))
            query = (
                select(Collection, count)
                .join(CollectionDocument, isouter=True)
                .group_by(col(Collection.id))
                .order_by(col(Collection.created_at), col(Collection.id))
            )
            return [(collection, number) for collection, number in session.exec(query)]

    def document_ids(self, collection_id: CollectionId) -> list[DocumentId]:
        """The documents of collection ``collection_id``, in the order they were added."""
        with self._session() as session:
            query = (
                select(CollectionDocument.document_id)
                .where(CollectionDocument.collection_id == collection_id)
                .order_by(col(CollectionDocument.added_at), col(CollectionDocument.document_id))
            )
            found: list[str] = list(session.exec(query))
        return [DocumentId(document_id) for document_id in found]

    def collection_ids(self, document_id: DocumentId) -> list[CollectionId]:
        """The collections document ``document_id`` is in, in the order it joined them."""
        with self._session() as session:
            query = (
                select(CollectionDocument.collection_id)
                .where(CollectionDocument.document_id == document_id)
                .order_by(col(CollectionDocument.added_at), col(CollectionDocument.collection_id))
            )
            found: list[str] = list(session.exec(query))
        return [CollectionId(collection_id) for collection_id in found]

    def add_documents(self, collection_id: CollectionId, document_ids: Sequence[DocumentId]) -> list[DocumentId]:
        """Add ``document_ids`` to collection ``collection_id``; those already in it are left as they are.

        Returns the documents added, in order. All are added, or none if this raises.
        """
        with self._session() as session, session.begin():
            present = set(
                session.exec(
                    select(CollectionDocument.document_id).where(CollectionDocument.collection_id == collection_id)
                )
            )
            added = [document_id for document_id in dict.fromkeys(document_ids) if document_id not in present]
            session.add_all(CollectionDocument(collection_id=collection_id, document_id=d) for d in added)
        return added

    def remove_documents(self, collection_id: CollectionId, document_ids: Sequence[DocumentId]) -> None:
        """Remove ``document_ids`` from collection ``collection_id`` (only the memberships: the documents stay)."""
        with self._session() as session, session.begin():
            session.exec(
                delete(CollectionDocument).where(
                    col(CollectionDocument.collection_id) == collection_id,
                    col(CollectionDocument.document_id).in_(document_ids),
                )
            )

    def delete(self, collection_id: CollectionId) -> None:
        """Delete collection ``collection_id`` and its memberships; its documents stay. Raises
        ``CollectionNotFoundError``, or ``CollectionInUseError`` while sessions investigate it."""
        try:
            with self._session() as session, session.begin():
                collection = session.get(Collection, collection_id)
                if collection is None:
                    raise CollectionNotFoundError(f"no collection has ID {collection_id!r}")
                session.delete(collection)
        except IntegrityError as error:
            raise CollectionInUseError(
                f"collection {collection_id!r} has agent sessions; it is kept with their history"
            ) from error

    def _session(self) -> Session:
        # Keep attributes loaded after commit, so returned collections work without a session.
        return Session(self._engine, expire_on_commit=False)
