"""Collections: named sets of ingested, embedded documents that define the scope of retrieval.

Collections and documents are many-to-many: a collection refers to its documents, and a document
may be in any number of collections; nothing of a document's (blocks, units, embeddings) is copied.
A collection may be empty: it can be created without documents and lose its last one (removed, or deleted).
Whether a collection is ready to be investigated is a separate concern.

Only *available* documents can join a collection: ingested, parsed, and with stored embeddings
(under any spec: a collection is not tied to an embedding model). Every problem with the documents
given is reported together, and nothing is changed when there is one. A document can stop being available only by
being deleted; one deleted between the check and the write is caught by the database's foreign key, within the
write, and reported the same way.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from yada.database import create_db_engine
from yada.exceptions import YadaException
from yada.ids import CollectionId, DocumentId
from yada.models import Collection, Document
from yada.pagination import Page, PageRequest
from yada.repositories.block_repository import BlockRepository
from yada.repositories.collection_repository import (
    CollectionNotFoundError,
    CollectionRepository,
    MissingReferenceError,
)
from yada.repositories.document_repository import DocumentRepository
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.settings import Settings


class InvalidCollectionError(YadaException):
    """The collection would be invalid: its name is blank, or shorter or longer than allowed."""


MIN_NAME_LENGTH = 3
MAX_NAME_LENGTH = 100
"""A collection's name, without surrounding whitespace, has 3 to 100 characters. Characters are Unicode code points
(``len`` of the string), so the web app counts the same way; a name is never truncated."""


class DocumentsNotAvailableError(YadaException):
    """Some of the documents given cannot be in a collection (unknown, not parsed or not embedded)."""

    def __init__(self, problems: dict[DocumentId, str]) -> None:
        listed = "; ".join(f"{document_id}: {problem}" for document_id, problem in problems.items())
        super().__init__(f"{len(problems)} document(s) cannot be in a collection: {listed}")
        self.problems = problems


class DocumentNotInCollectionError(YadaException):
    """A document to remove is not in the collection."""


@dataclass(frozen=True, slots=True)
class CollectionSummary:
    collection: Collection
    document_count: int


class CollectionService:
    """Creates collections and manages their documents."""

    def __init__(
        self,
        collections: CollectionRepository,
        documents: DocumentRepository,
        blocks: BlockRepository,
        embeddings: EmbeddingRepository,
    ) -> None:
        self._collections = collections
        self._documents = documents
        self._blocks = blocks
        self._embeddings = embeddings

    def create(self, name: str, document_ids: Sequence[DocumentId]) -> Collection:
        """A new collection named ``name`` (surrounding whitespace removed) of ``document_ids``.

        Raises ``InvalidCollectionError`` (a blank name, or one shorter or longer than allowed) or
        ``DocumentsNotAvailableError``.
        """
        name = _name(name)
        self._check_available(document_ids)
        try:
            return self._collections.create(Collection(name=name), document_ids)
        except MissingReferenceError as missing:
            raise _unavailable(missing) from missing

    def rename(self, collection_id: CollectionId, name: str) -> Collection:
        """Give collection ``collection_id`` the name ``name`` (surrounding whitespace removed); it keeps its ID, its
        documents and its sessions. Raises ``InvalidCollectionError`` (a name blank, too short or too long) or
        ``CollectionNotFoundError``."""
        return self._collections.rename(collection_id, _name(name))

    def get(self, collection_id: CollectionId) -> Collection:
        """The collection with ``collection_id``. Raises ``CollectionNotFoundError``."""
        return self._collections.get(collection_id)

    def summary(self, collection_id: CollectionId) -> CollectionSummary:
        """Collection ``collection_id`` with its number of documents. Raises ``CollectionNotFoundError``."""
        collection, count = self._collections.summary(collection_id)
        return CollectionSummary(collection, count)

    def list_collections(self) -> list[CollectionSummary]:
        """Every collection, oldest first, with its number of documents."""
        return [CollectionSummary(collection, count) for collection, count in self._collections.list_collections()]

    def page_collections(self, request: PageRequest, name: str | None = None) -> Page[CollectionSummary]:
        """A page of the collections, newest first, each with its number of documents, and how many there are; with
        ``name``, only those whose name contains it (``yada.names``)."""
        return self._collections.page(request, name).map(lambda rows: [CollectionSummary(c, n) for c, n in rows])

    def documents(self, collection_id: CollectionId) -> list[Document]:
        """Collection ``collection_id``'s documents, in the order added. Raises ``CollectionNotFoundError``."""
        self._collections.get(collection_id)
        return self._collections.documents(collection_id)

    def page_documents(
        self, collection_id: CollectionId, request: PageRequest, name: str | None = None
    ) -> Page[Document]:
        """A page of collection ``collection_id``'s documents, the most recently added first, and how many it has;
        with ``name``, only those whose file name contains it (``yada.names``). Raises ``CollectionNotFoundError``."""
        return self._collections.page_documents(collection_id, request, name)

    def collections_of(self, document_id: DocumentId) -> list[Collection]:
        """The collections document ``document_id`` is in. Raises ``DocumentNotFoundError``."""
        self._documents.get(document_id)
        return self._collections.collections_of(document_id)

    def page_collections_of(self, document_id: DocumentId, request: PageRequest) -> Page[CollectionSummary]:
        """A page of the collections document ``document_id`` is in, newest first, each with its number of
        documents, and how many there are. Raises ``DocumentNotFoundError``."""
        page = self._collections.page_collections_of(document_id, request)
        return page.map(lambda rows: [CollectionSummary(c, n) for c, n in rows])

    def add_documents(self, collection_id: CollectionId, document_ids: Sequence[DocumentId]) -> list[DocumentId]:
        """Add ``document_ids`` to collection ``collection_id``; returns those that were not already in it.

        Raises ``CollectionNotFoundError`` or ``DocumentsNotAvailableError`` (nothing is added then).
        """
        self._collections.get(collection_id)
        self._check_available(document_ids)
        try:
            return self._collections.add_documents(collection_id, document_ids)
        except MissingReferenceError as missing:
            if missing.collection_missing:
                raise CollectionNotFoundError(f"no collection has ID {collection_id!r}") from missing
            raise _unavailable(missing) from missing

    def remove_documents(self, collection_id: CollectionId, document_ids: Sequence[DocumentId]) -> None:
        """Remove ``document_ids`` from collection ``collection_id``; the documents themselves stay.

        Raises ``CollectionNotFoundError`` or ``DocumentNotInCollectionError``; nothing is removed then. The
        collection may be left empty.
        """
        self._collections.get(collection_id)
        members = set(self._collections.document_ids(collection_id))
        outside = [document_id for document_id in dict.fromkeys(document_ids) if document_id not in members]
        if outside:
            raise DocumentNotInCollectionError(f"not in collection {collection_id!r}: {', '.join(outside)}")
        self._collections.remove_documents(collection_id, document_ids)

    def delete(self, collection_id: CollectionId) -> None:
        """Delete collection ``collection_id``; its documents stay. Raises ``CollectionNotFoundError``, or
        ``CollectionInUseError`` while agent sessions investigate it."""
        self._collections.delete(collection_id)

    def availability(self, document_id: DocumentId) -> str | None:
        """Why document ``document_id`` cannot be in a collection, or ``None`` if it can."""
        return self._problems([document_id]).get(document_id)

    def _problems(self, document_ids: Sequence[DocumentId]) -> dict[DocumentId, str]:
        """Why each of ``document_ids`` that cannot be in a collection cannot, in three queries whatever their
        number."""
        wanted = list(dict.fromkeys(document_ids))
        existing = self._documents.ids_among(wanted)
        parsed = self._blocks.parsed_among(wanted)
        embedded = self._embeddings.embedded_among(wanted)
        problems: dict[DocumentId, str] = {}
        for document_id in wanted:
            if document_id not in existing:
                problems[document_id] = NO_SUCH_DOCUMENT
            elif document_id not in parsed:
                problems[document_id] = "not ready: its ingestion has not finished, or it failed and can be retried"
            elif document_id not in embedded:
                problems[document_id] = f"not embedded: run `yada embed {document_id}`"
        return problems

    def _check_available(self, document_ids: Sequence[DocumentId]) -> None:
        problems = self._problems(document_ids)
        if problems:
            raise DocumentsNotAvailableError(problems)


NO_SUCH_DOCUMENT = "no such document"


def _name(name: str) -> str:
    """``name`` without surrounding whitespace, if it is a valid collection name. Raises ``InvalidCollectionError``."""
    stripped = name.strip()
    if not stripped:
        raise InvalidCollectionError("a collection needs a name")
    length = len(stripped)
    if length < MIN_NAME_LENGTH:
        raise InvalidCollectionError(
            f"a collection name needs at least {MIN_NAME_LENGTH} characters; {stripped!r} has {length}"
        )
    if length > MAX_NAME_LENGTH:
        raise InvalidCollectionError(
            f"a collection name may have at most {MAX_NAME_LENGTH} characters; it has {length}"
        )
    return stripped


def _unavailable(missing: MissingReferenceError) -> DocumentsNotAvailableError:
    """The documents deleted between the availability check and the write, reported like any unavailable one."""
    return DocumentsNotAvailableError({document_id: NO_SUCH_DOCUMENT for document_id in missing.missing_documents})


def create_collection_service(settings: Settings) -> CollectionService:
    """A ``CollectionService`` using the database configured in ``settings``."""
    engine = create_db_engine(settings)
    return CollectionService(
        CollectionRepository(engine), DocumentRepository(engine), BlockRepository(engine), EmbeddingRepository(engine)
    )
