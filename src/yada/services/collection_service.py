"""Collections: named sets of ingested, embedded documents that define the scope of retrieval.

Collections and documents are many-to-many: a collection refers to its documents, and a document
may be in any number of collections; nothing of a document's (blocks, units, embeddings) is copied.
A collection always has at least one document.

Only *available* documents can join a collection: ingested, parsed, and with stored embeddings
(under any spec: a collection is not tied to an embedding model). Every problem with the documents
given is reported together, and nothing is changed when there is one.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from yada.database import create_db_engine
from yada.exceptions import YadaException
from yada.ids import CollectionId, DocumentId
from yada.models import Collection, Document
from yada.repositories.block_repository import BlockRepository
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.document_repository import DocumentNotFoundError, DocumentRepository
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.settings import Settings


class InvalidCollectionError(YadaException):
    """The collection would be invalid: a blank name, or no documents."""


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

        Raises ``InvalidCollectionError`` (blank name, no documents) or ``DocumentsNotAvailableError``.
        """
        name = name.strip()
        if not name:
            raise InvalidCollectionError("a collection needs a name")
        if not document_ids:
            raise InvalidCollectionError("a collection needs at least one document")
        self._check_available(document_ids)
        return self._collections.create(Collection(name=name), document_ids)

    def get(self, collection_id: CollectionId) -> Collection:
        """The collection with ``collection_id``. Raises ``CollectionNotFoundError``."""
        return self._collections.get(collection_id)

    def list_collections(self) -> list[CollectionSummary]:
        """Every collection, oldest first, with its number of documents."""
        return [CollectionSummary(collection, count) for collection, count in self._collections.list_collections()]

    def documents(self, collection_id: CollectionId) -> list[Document]:
        """Collection ``collection_id``'s documents, in the order added. Raises ``CollectionNotFoundError``."""
        self._collections.get(collection_id)
        return [self._documents.get(document_id) for document_id in self._collections.document_ids(collection_id)]

    def collections_of(self, document_id: DocumentId) -> list[Collection]:
        """The collections document ``document_id`` is in. Raises ``DocumentNotFoundError``."""
        self._documents.get(document_id)
        return [self._collections.get(collection_id) for collection_id in self._collections.collection_ids(document_id)]

    def add_documents(self, collection_id: CollectionId, document_ids: Sequence[DocumentId]) -> list[DocumentId]:
        """Add ``document_ids`` to collection ``collection_id``; returns those that were not already in it.

        Raises ``CollectionNotFoundError`` or ``DocumentsNotAvailableError`` (nothing is added then).
        """
        self._collections.get(collection_id)
        self._check_available(document_ids)
        return self._collections.add_documents(collection_id, document_ids)

    def remove_documents(self, collection_id: CollectionId, document_ids: Sequence[DocumentId]) -> None:
        """Remove ``document_ids`` from collection ``collection_id``; the documents themselves stay.

        Raises ``CollectionNotFoundError``, ``DocumentNotInCollectionError``, or ``InvalidCollectionError``
        if it would leave the collection empty (delete the collection instead). Nothing is removed then.
        """
        self._collections.get(collection_id)
        members = set(self._collections.document_ids(collection_id))
        outside = [document_id for document_id in dict.fromkeys(document_ids) if document_id not in members]
        if outside:
            raise DocumentNotInCollectionError(f"not in collection {collection_id!r}: {', '.join(outside)}")
        if members <= set(document_ids):
            raise InvalidCollectionError(
                f"removing them would leave collection {collection_id!r} empty: delete the collection instead"
            )
        self._collections.remove_documents(collection_id, document_ids)

    def delete(self, collection_id: CollectionId) -> None:
        """Delete collection ``collection_id``; its documents stay. Raises ``CollectionNotFoundError``, or
        ``CollectionInUseError`` while agent sessions investigate it."""
        self._collections.delete(collection_id)

    def availability(self, document_id: DocumentId) -> str | None:
        """Why document ``document_id`` cannot be in a collection, or ``None`` if it can."""
        try:
            self._documents.get(document_id)
        except DocumentNotFoundError:
            return "no such document"
        if not self._blocks.exists_for_document(document_id):
            return "not parsed (its ingestion failed): ingest the file again"
        if not self._embeddings.exists_for_document(document_id):
            return f"not embedded: run `yada embed {document_id}`"
        return None

    def _check_available(self, document_ids: Sequence[DocumentId]) -> None:
        problems = {
            document_id: problem
            for document_id in dict.fromkeys(document_ids)
            if (problem := self.availability(document_id)) is not None
        }
        if problems:
            raise DocumentsNotAvailableError(problems)


def create_collection_service(settings: Settings) -> CollectionService:
    """A ``CollectionService`` using the database configured in ``settings``."""
    engine = create_db_engine(settings)
    return CollectionService(
        CollectionRepository(engine), DocumentRepository(engine), BlockRepository(engine), EmbeddingRepository(engine)
    )
