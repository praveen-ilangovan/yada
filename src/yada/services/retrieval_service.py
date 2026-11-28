"""Collection-scoped semantic retrieval: the FEUs of a collection's documents most similar to a query.

A query is embedded with the configured model (with the query instruction), which makes it
comparable with exactly one spec: the one documents are embedded under with that model and the
configured settings. Only vectors stored under that spec, of the collection's documents, are
searched; a document of the collection without vectors under it is not searched, and is reported
(``SearchResults.unsearched``) rather than silently missed. Vectors of other specs are never compared.

A search can be narrowed to some of the collection's documents, and to one section of a document: then
only the units within that section (whose section ancestry includes it) are compared, so the results
are the section's most similar units, not the collection's filtered afterwards.

The units found are the documents' stored units (generated when they were ingested: retrieval never
rebuilds them), looked up by the matched vectors' unit IDs, so every result carries the unit's full
provenance: its text, spans, pages and section ancestry.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from yada.database import create_db_engine
from yada.embeddings import EmbeddingSpec
from yada.exceptions import YadaException
from yada.ids import BlockId, CollectionId, DocumentId, UnitId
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
    """The search request is invalid: a blank query, a limit out of range, or a scope outside the collection."""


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
    """The documents in scope that were not searched, and why."""
    results: tuple[RetrievedUnit, ...]
    section_id: BlockId | None = None
    """The section the search was narrowed to, if any."""
    total: int = 0
    """How many units were ranked: every unit of the searched documents (of the section, if narrowed to one), the
    set ``results`` is a part of."""
    offset: int = 0
    """How many of the ranked units come before ``results``."""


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

    def search(
        self,
        collection_id: CollectionId,
        query: str,
        limit: int = 10,
        document_ids: Sequence[DocumentId] | None = None,
        section_id: BlockId | None = None,
        offset: int = 0,
    ) -> SearchResults:
        """The ``limit`` units of collection ``collection_id``'s documents most similar to ``query``, after the
        ``offset`` most similar (a later part of the same ranking), with how many were ranked in all: of
        ``document_ids`` only, when given (each must be in the collection); of section ``section_id`` only,
        when given (``document_ids`` must then be its one document).

        Raises ``CollectionNotFoundError``, ``InvalidSearchError``, ``NothingToSearchError`` (no document
        has comparable vectors), ``StaleEmbeddingsError``, ``EmbeddingModelUnavailableError``,
        ``EmbeddingError`` or ``VectorSearchError``.
        """
        if not query.strip():
            raise InvalidSearchError("the query is blank")
        if not 1 <= limit <= MAX_LIMIT:
            raise InvalidSearchError(f"the result limit must be from 1 to {MAX_LIMIT}, not {limit}")
        if offset < 0:
            raise InvalidSearchError(f"the offset must not be negative, not {offset}")
        collection = self._collections.get(collection_id)
        members = self._collections.document_ids(collection.id)
        scope = list(members)
        if document_ids is not None:
            outside = [d for d in document_ids if d not in members]
            if outside:
                raise InvalidSearchError(f"not in collection {collection.id!r}: {', '.join(map(repr, outside))}")
            scope = [d for d in members if d in set(document_ids)]
        if section_id is not None and len(scope) != 1:
            raise InvalidSearchError("a search within a section needs the section's document, and only it")
        embedded = self._embedding.embed_query(query.strip())
        spec = embedded.spec
        searched: list[DocumentId] = []
        unsearched: dict[DocumentId, str] = {}
        for document_id in scope:
            if self._embeddings.exists(document_id, spec.id):
                searched.append(document_id)
            else:
                unsearched[document_id] = _why_not(document_id, self._embeddings.specs_for_document(document_id))
        if not searched:
            raise NothingToSearchError(
                f"none of collection {collection.id!r}'s documents has embeddings under spec {spec.id!r} "
                f"({spec.model.name}, with the current settings): embed them with `yada embed <document>`"
            )
        unit_ids: set[UnitId] | None = None
        if section_id is not None:
            stored = self._units.get(searched[0]).units if searched else ()
            unit_ids = {unit.id for unit in stored if section_id in unit.section_ids}
        total = len(unit_ids) if unit_ids is not None else sum(self._units.counts(searched).values())
        ranked = (
            self._search.search(embedded.vector, spec.id, searched, offset + limit, unit_ids)
            if unit_ids != set() and offset < total
            else []
        )
        matches = ranked[offset:]

        units = self._units.get_many([match.unit_id for match in matches])
        documents = {d: self._documents.get(d) for d in dict.fromkeys(match.document_id for match in matches)}
        results = []
        for rank, match in enumerate(matches, start=offset + 1):
            unit = units.get(match.unit_id)
            if unit is None or unit.document_id != match.document_id or unit.position != match.position:
                raise StaleEmbeddingsError(
                    f"document {match.document_id!r}'s stored vectors do not match its stored units "
                    f"(unit {match.unit_id!r}); embed it again"
                )
            results.append(RetrievedUnit(rank, match.score, documents[match.document_id], unit))
        return SearchResults(
            collection,
            embedded.query,
            embedded.instruction,
            spec,
            tuple(searched),
            unsearched,
            tuple(results),
            section_id,
            total,
            offset,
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
