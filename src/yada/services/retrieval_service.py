"""Collection-scoped semantic retrieval: the FEUs of a collection's documents most similar to a query.

A query is embedded with the configured model (with the query instruction), which makes it
comparable with exactly one spec: the one documents are embedded under with that model and the
configured settings. Only vectors stored under that spec, of the collection's documents, are
searched; a document of the collection without vectors under it is not searched, and is reported
(``SearchResults.unsearched``) rather than silently missed. Vectors of other specs are never compared.

The units found are rebuilt from the documents' stored structure (as ``UnitService`` builds them,
with the spec's budget) and must have the stored vectors' unit IDs, so every result carries the
unit's full provenance: its text, spans, pages and section ancestry.
"""

from collections import defaultdict
from dataclasses import dataclass

from yada.database import create_db_engine
from yada.embeddings import EmbeddingSpec
from yada.exceptions import YadaException
from yada.ids import CollectionId, DocumentId
from yada.models import Collection, Document
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.document_repository import DocumentRepository
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.search import VectorSearch, create_vector_search
from yada.services.embedding_service import EmbeddingService, create_embedding_service
from yada.services.unit_service import UnitService
from yada.settings import Settings
from yada.units import EmbeddingUnit

MAX_LIMIT = 100


class InvalidSearchError(YadaException):
    """The search request is invalid: a blank query, or a limit out of range."""


class NothingToSearchError(YadaException):
    """None of the collection's documents has vectors comparable with the query."""


class StaleEmbeddingsError(YadaException):
    """Stored vectors do not match the units their document now has: the document must be embedded again."""


@dataclass(frozen=True, slots=True)
class RetrievedUnit:
    """One result: a unit, its document, and its similarity to the query (cosine, -1 to 1)."""

    rank: int
    """1 for the most similar."""
    score: float
    document: Document
    unit: EmbeddingUnit


@dataclass(frozen=True, slots=True)
class SearchResults:
    """The results of searching a collection, and what they were found with."""

    collection: Collection
    query: str
    query_instruction: str
    spec: EmbeddingSpec
    """The spec of every vector compared (and of the query's model)."""
    searched: tuple[DocumentId, ...]
    unsearched: dict[DocumentId, str]
    """The collection's documents that were not searched, and why."""
    results: tuple[RetrievedUnit, ...]


class RetrievalService:
    """Searches collections, with an ``EmbeddingService`` for queries and a ``VectorSearch`` for vectors."""

    def __init__(
        self,
        collections: CollectionRepository,
        documents: DocumentRepository,
        embeddings: EmbeddingRepository,
        units: UnitService,
        embedding: EmbeddingService,
        search: VectorSearch,
    ) -> None:
        self._collections = collections
        self._documents = documents
        self._embeddings = embeddings
        self._units = units
        self._embedding = embedding
        self._search = search

    def search(self, collection_id: CollectionId, query: str, limit: int = 10) -> SearchResults:
        """The ``limit`` units of collection ``collection_id``'s documents most similar to ``query``.

        Raises ``CollectionNotFoundError``, ``InvalidSearchError``, ``NothingToSearchError`` (no document
        has comparable vectors), ``StaleEmbeddingsError``, ``EmbeddingModelUnavailableError``,
        ``EmbeddingError`` or ``VectorSearchError``.
        """
        if not query.strip():
            raise InvalidSearchError("the query is blank")
        if not 1 <= limit <= MAX_LIMIT:
            raise InvalidSearchError(f"the result limit must be from 1 to {MAX_LIMIT}, not {limit}")
        collection = self._collections.get(collection_id)
        embedded = self._embedding.embed_query(query.strip())
        spec = embedded.spec
        searched: list[DocumentId] = []
        unsearched: dict[DocumentId, str] = {}
        for document_id in self._collections.document_ids(collection.id):
            if self._embeddings.exists(document_id, spec.id):
                searched.append(document_id)
            else:
                unsearched[document_id] = _why_not(document_id, self._embeddings.specs_for_document(document_id))
        if not searched:
            raise NothingToSearchError(
                f"none of collection {collection.id!r}'s documents has embeddings under spec {spec.id!r} "
                f"({spec.model.name}, with the current settings): embed them with `yada embed <document>`"
            )
        matches = self._search.search(embedded.vector, spec.id, searched, limit)

        units: dict[DocumentId, dict[str, EmbeddingUnit]] = defaultdict(dict)
        for document_id in dict.fromkeys(match.document_id for match in matches):
            built = self._units.units(document_id, spec.unit_token_budget)
            units[document_id] = {unit.id: unit for unit in built}
        documents = {document_id: self._documents.get(document_id) for document_id in units}
        results = []
        for rank, match in enumerate(matches, start=1):
            unit = units[match.document_id].get(match.unit_id)
            if unit is None or unit.position != match.position:
                raise StaleEmbeddingsError(
                    f"document {match.document_id!r}'s stored vectors do not match its units "
                    f"(unit {match.unit_id!r}); embed it again"
                )
            results.append(RetrievedUnit(rank, match.score, documents[match.document_id], unit))
        return SearchResults(
            collection, embedded.query, embedded.instruction, spec, tuple(searched), unsearched, tuple(results)
        )


def _why_not(document_id: DocumentId, specs: list[EmbeddingSpec]) -> str:
    if not specs:
        return f"not embedded: run `yada embed {document_id}`"
    models = ", ".join(sorted({f"{spec.model.name} ({spec.id})" for spec in specs}))
    return f"embedded only under other specs: {models}; run `yada embed {document_id}` with the current settings"


def create_retrieval_service(settings: Settings) -> RetrievalService:
    """A ``RetrievalService`` using the database, embedding provider and vector search configured in ``settings``."""
    engine = create_db_engine(settings)
    embedding = create_embedding_service(settings)
    embeddings = EmbeddingRepository(engine)
    return RetrievalService(
        CollectionRepository(engine),
        DocumentRepository(engine),
        embeddings,
        embedding.units,
        embedding,
        create_vector_search(settings, embeddings),
    )
