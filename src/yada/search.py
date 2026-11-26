"""Vector search: the contract every vector-search provider fulfils, and provider selection.

A ``VectorSearch`` ranks stored unit vectors by their similarity to a query vector. It is
independent of embedding providers: it knows vectors only by the ID of the spec they were made
under, and compares a query only with vectors of that one spec (the caller's guarantee that the
query vector was made by the same model, see ``EmbeddingService.embed_query``). It searches only
the documents it is given, and of those only the units it is given when it is given any: the caller
decides the scope (e.g. a collection's documents, or one section's units).
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Protocol

from yada.exceptions import YadaException
from yada.ids import DocumentId, SpecId, UnitId
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.settings import Settings, VectorSearchProvider


class VectorSearchError(YadaException):
    """A search could not be made, e.g. the query vector does not fit the stored vectors."""


@dataclass(frozen=True, slots=True)
class VectorMatch:
    """A stored unit vector and how similar it is to the query (cosine similarity, -1 to 1)."""

    document_id: DocumentId
    unit_id: UnitId
    position: int
    score: float


class VectorSearch(Protocol):
    """Finds the stored unit vectors most similar to a query vector."""

    def search(
        self,
        query: Sequence[float],
        spec_id: SpecId,
        document_ids: Sequence[DocumentId],
        limit: int,
        unit_ids: Collection[UnitId] | None = None,
    ) -> list[VectorMatch]:
        """At most ``limit`` of ``document_ids``' vectors stored under spec ``spec_id`` (only those of
        ``unit_ids``, when given), most similar to ``query`` first. Raises ``VectorSearchError`` if ``query``
        cannot be compared with them."""
        ...


def create_vector_search(settings: Settings, embeddings: EmbeddingRepository) -> VectorSearch:
    """The vector-search provider selected by ``settings.vector_search_provider``."""
    if settings.vector_search_provider is VectorSearchProvider.EXACT:
        # Imported here: providers depend on this module for the contract above.
        from yada.providers.search.exact import ExactCosineSearch

        return ExactCosineSearch(embeddings)
    raise VectorSearchError(f"vector search provider {settings.vector_search_provider.value!r} is not implemented yet")
