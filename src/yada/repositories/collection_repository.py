"""Database operations for collections and their documents."""

from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, Engine, delete, exists, func, true
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select
from sqlmodel.sql.expression import Select

from yada.database import read_transaction
from yada.exceptions import YadaException
from yada.ids import CollectionId, DocumentId
from yada.models import Collection, CollectionDocument, Document
from yada.names import document_name, matching_page, needle
from yada.pagination import Page, PageRequest
from yada.repositories.document_repository import DocumentNotFoundError


class CollectionNotFoundError(YadaException):
    """No collection has the requested ID."""


class CollectionInUseError(YadaException):
    """The collection cannot be deleted: agent sessions investigate it."""


class DefaultCollectionError(YadaException):
    """The collection cannot be deleted: it is the library's default collection."""


class MissingReferenceError(YadaException):
    """A membership could not be saved: its collection, or some of its documents, no longer exist (e.g. deleted
    after they were checked)."""

    def __init__(self, collection_missing: bool, missing_documents: list[DocumentId]) -> None:
        super().__init__("the collection or some of its documents no longer exist")
        self.collection_missing = collection_missing
        self.missing_documents = missing_documents


NEWEST_FIRST = (col(Collection.is_default).desc(), col(Collection.created_at).desc(), col(Collection.id).desc())
"""The order of collection pages: the default collection first, then newest first, by ID (descending) among those
created at the same instant."""

LATEST_ADDED_FIRST = (col(CollectionDocument.added_at).desc(), col(CollectionDocument.document_id).desc())
"""The order of a collection's document pages: the most recently added first, by document ID among ties."""


class CollectionRepository:
    """Reads and writes collections and their memberships.

    Each operation runs in its own session and transaction, like the other repositories: it
    commits on success and rolls back on failure. It checks nothing the database does not:
    which documents may join a collection is ``CollectionService``'s business.
    """

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def create(self, collection: Collection, document_ids: Sequence[DocumentId]) -> Collection:
        """Save ``collection`` with ``document_ids`` as its documents: all of it, or nothing if this raises.

        Raises ``MissingReferenceError`` if a document does not exist (the database checks, within the write)."""
        try:
            with self._session() as session, session.begin():
                session.add(collection)
                session.flush()  # the collection before the memberships that refer to it
                session.add_all(
                    CollectionDocument(collection_id=collection.id, document_id=document_id)
                    for document_id in dict.fromkeys(document_ids)
                )
        except IntegrityError as error:
            raise self._missing(None, document_ids) from error
        return collection

    def rename(self, collection_id: CollectionId, name: str) -> Collection:
        """Give collection ``collection_id`` the name ``name``; its ID, documents and sessions are unchanged.
        Raises ``CollectionNotFoundError``."""
        with self._session() as session, session.begin():
            collection = session.get(Collection, collection_id)
            if collection is None:
                raise CollectionNotFoundError(f"no collection has ID {collection_id!r}")
            collection.name = name
        return collection

    def get(self, collection_id: CollectionId) -> Collection:
        """The collection with ``collection_id``. Raises ``CollectionNotFoundError`` if there is none."""
        with self._session() as session:
            collection = session.get(Collection, collection_id)
        if collection is None:
            raise CollectionNotFoundError(f"no collection has ID {collection_id!r}")
        return collection

    def summary(self, collection_id: CollectionId) -> tuple[Collection, int]:
        """Collection ``collection_id`` and how many documents it has. Raises ``CollectionNotFoundError``."""
        with self._session() as session:
            found = session.exec(_with_counts().where(col(Collection.id) == collection_id)).first()
        if found is None:
            raise CollectionNotFoundError(f"no collection has ID {collection_id!r}")
        return found[0], found[1]

    def page(
        self, request: PageRequest, name: str | None = None, non_empty: bool = False
    ) -> Page[tuple[Collection, int]]:
        """A page of the collections, newest first, each with how many documents it has, and how many there are;
        with ``name``, only the collections whose name contains it (``yada.names``); with ``non_empty``, only those
        with at least one document. The total counts the collections that match, before pagination."""
        wanted = needle(name)
        kept = _has_documents() if non_empty else true()
        with read_transaction(self._engine) as session:
            if wanted is None:
                total = session.exec(select(func.count()).select_from(Collection).where(kept)).one()
                query = _with_counts().where(kept).order_by(*NEWEST_FIRST).offset(request.offset).limit(request.limit)
            else:
                candidates = select(Collection.id, Collection.name).where(kept).order_by(*NEWEST_FIRST)
                ids, total = matching_page(session, candidates, wanted, request)
                query = _with_counts().where(col(Collection.id).in_(ids)).order_by(*NEWEST_FIRST)
            return Page.of([(collection, number) for collection, number in session.exec(query)], total, request)

    def page_documents(
        self, collection_id: CollectionId, request: PageRequest, name: str | None = None
    ) -> Page[Document]:
        """A page of collection ``collection_id``'s documents, the most recently added first, and how many it has;
        with ``name``, only the documents whose file name contains it (``yada.names``), and the total counts those.
        Raises ``CollectionNotFoundError``."""
        wanted = needle(name)
        with read_transaction(self._engine) as session:
            if session.get(Collection, collection_id) is None:
                raise CollectionNotFoundError(f"no collection has ID {collection_id!r}")
            members = (
                select(Document)
                .join(CollectionDocument, col(CollectionDocument.document_id) == col(Document.id))
                .where(CollectionDocument.collection_id == collection_id)
                .order_by(*LATEST_ADDED_FIRST)
            )
            if wanted is None:
                total = session.exec(
                    select(func.count())
                    .select_from(CollectionDocument)
                    .where(CollectionDocument.collection_id == collection_id)
                ).one()
                query = members.offset(request.offset).limit(request.limit)
            else:
                candidates = (
                    select(Document.id, Document.location)
                    .join(CollectionDocument, col(CollectionDocument.document_id) == col(Document.id))
                    .where(CollectionDocument.collection_id == collection_id)
                    .order_by(*LATEST_ADDED_FIRST)
                )
                ids, total = matching_page(session, candidates, wanted, request, document_name)
                query = members.where(col(Document.id).in_(ids))
            return Page.of(list(session.exec(query).all()), total, request)

    def page_collections_of(self, document_id: DocumentId, request: PageRequest) -> Page[tuple[Collection, int]]:
        """A page of the collections document ``document_id`` is in, newest first (the order of every collection
        page), each with how many documents it has, and how many there are. Raises ``DocumentNotFoundError``."""
        member = select(CollectionDocument.collection_id).where(CollectionDocument.document_id == document_id)
        with read_transaction(self._engine) as session:
            if session.get(Document, document_id) is None:
                raise DocumentNotFoundError(f"no document has ID {document_id!r}")
            total = session.exec(select(func.count()).select_from(member.subquery())).one()
            query = (
                _with_counts()
                .where(col(Collection.id).in_(member))
                .order_by(*NEWEST_FIRST)
                .offset(request.offset)
                .limit(request.limit)
            )
            return Page.of([(collection, number) for collection, number in session.exec(query)], total, request)

    def documents(self, collection_id: CollectionId) -> list[Document]:
        """The documents of collection ``collection_id``, in the order they were added, in one query."""
        with self._session() as session:
            query = (
                select(Document)
                .join(CollectionDocument, col(CollectionDocument.document_id) == col(Document.id))
                .where(CollectionDocument.collection_id == collection_id)
                .order_by(col(CollectionDocument.added_at), col(CollectionDocument.document_id))
            )
            return list(session.exec(query).all())

    def collections_of(self, document_id: DocumentId) -> list[Collection]:
        """The collections document ``document_id`` is in, in the order it joined them, in one query."""
        with self._session() as session:
            query = (
                select(Collection)
                .join(CollectionDocument, col(CollectionDocument.collection_id) == col(Collection.id))
                .where(CollectionDocument.document_id == document_id)
                .order_by(col(CollectionDocument.added_at), col(CollectionDocument.collection_id))
            )
            return list(session.exec(query).all())

    def list_collections(self) -> list[tuple[Collection, int]]:
        """Every collection, the default first and then oldest first, with how many documents it has."""
        with self._session() as session:
            query = _with_counts().order_by(
                col(Collection.is_default).desc(), col(Collection.created_at), col(Collection.id)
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

        Returns the documents added, in order. All are added, or none if this raises: ``MissingReferenceError`` if the
        collection or a document does not exist (the database checks, within the write).
        """
        try:
            with self._session() as session, session.begin():
                present = set(
                    session.exec(
                        select(CollectionDocument.document_id).where(CollectionDocument.collection_id == collection_id)
                    )
                )
                added = [document_id for document_id in dict.fromkeys(document_ids) if document_id not in present]
                session.add_all(CollectionDocument(collection_id=collection_id, document_id=d) for d in added)
        except IntegrityError as error:
            raise self._missing(collection_id, document_ids) from error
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

    def admit_to_default(self, document_id: DocumentId) -> bool:
        """Add document ``document_id`` to the default collection, once: the first time it is asked for this document,
        which is then marked as admitted (``Document.default_admitted_at``). Later calls change nothing, so a document
        taken out of the default collection is never added back; one already in it stays as it is. Returns whether it
        was admitted now. Raises ``DocumentNotFoundError``. In one transaction: the mark and the membership together.
        """
        with self._session() as session, session.begin():
            document = session.get(Document, document_id)
            if document is None:
                raise DocumentNotFoundError(f"no document has ID {document_id!r}")
            if document.default_admitted_at is not None:
                return False
            default = session.exec(select(Collection.id).where(col(Collection.is_default))).first()
            if default is not None and session.get(CollectionDocument, (default, document_id)) is None:
                session.add(CollectionDocument(collection_id=CollectionId(default), document_id=document_id))
            document.default_admitted_at = datetime.now(UTC)
            session.add(document)
            return True

    def delete(self, collection_id: CollectionId) -> None:
        """Delete collection ``collection_id`` and its memberships; its documents stay. Raises
        ``CollectionNotFoundError``, ``DefaultCollectionError`` for the default collection, or
        ``CollectionInUseError`` while sessions investigate it."""
        try:
            with self._session() as session, session.begin():
                collection = session.get(Collection, collection_id)
                if collection is None:
                    raise CollectionNotFoundError(f"no collection has ID {collection_id!r}")
                if collection.is_default:
                    raise DefaultCollectionError(
                        f"collection {collection_id!r} is the library's default collection: it can be renamed and "
                        "emptied, not deleted"
                    )
                session.delete(collection)
        except IntegrityError as error:
            raise CollectionInUseError(
                f"collection {collection_id!r} has agent sessions; it is kept with their history"
            ) from error

    def _missing(self, collection_id: CollectionId | None, document_ids: Sequence[DocumentId]) -> MissingReferenceError:
        """What a failed membership write referred to that does not exist (read after the failure)."""
        with self._session() as session:
            collection_missing = collection_id is not None and session.get(Collection, collection_id) is None
            existing = set(session.exec(select(Document.id).where(col(Document.id).in_(document_ids))))
        return MissingReferenceError(collection_missing, [d for d in dict.fromkeys(document_ids) if d not in existing])

    def _session(self) -> Session:
        # Keep attributes loaded after commit, so returned collections work without a session.
        return Session(self._engine, expire_on_commit=False)


def _has_documents() -> ColumnElement[bool]:
    """Whether a collection has at least one document."""
    return exists().where(col(CollectionDocument.collection_id) == col(Collection.id))


def _with_counts() -> Select[Collection, int]:
    """Collections, each with how many documents it has, counted by a subquery per collection: unlike a GROUP BY,
    it lets a page be read in index order and counts only the page's collections."""
    count = (
        select(func.count())
        .select_from(CollectionDocument)
        .where(col(CollectionDocument.collection_id) == col(Collection.id))
        .scalar_subquery()
    )
    return select(Collection, count)
