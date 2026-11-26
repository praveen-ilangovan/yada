"""Exact cosine similarity over the stored vectors: every candidate vector is compared, no index.

Exact, so it is the reference other providers can be checked against, and fast enough for local
collections (thousands of vectors: one database read, then a dot product per vector). Ties are
broken by document ID, then unit position, so a search always gives the same ranking.
"""

import heapq
import math
import operator
from collections.abc import Collection, Sequence

from yada.ids import DocumentId, SpecId, UnitId
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.search import VectorMatch, VectorSearchError


class ExactCosineSearch:
    """Ranks every candidate vector by its cosine similarity to the query."""

    def __init__(self, embeddings: EmbeddingRepository) -> None:
        self._embeddings = embeddings

    def search(
        self,
        query: Sequence[float],
        spec_id: SpecId,
        document_ids: Sequence[DocumentId],
        limit: int,
        unit_ids: Collection[UnitId] | None = None,
    ) -> list[VectorMatch]:
        if limit < 1:
            raise VectorSearchError(f"the result limit must be positive, not {limit}")
        query_norm = math.sqrt(math.fsum(x * x for x in query))
        if not math.isfinite(query_norm) or query_norm == 0:
            raise VectorSearchError("the query vector has no direction (zero or not finite)")
        scored: list[tuple[float, str, int, VectorMatch]] = []
        wanted = set(unit_ids) if unit_ids is not None else None
        for document_id, unit in self._embeddings.vectors(spec_id, document_ids):
            if wanted is not None and unit.unit_id not in wanted:
                continue
            if len(unit.vector) != len(query):
                raise VectorSearchError(
                    f"the query has {len(query)} dimensions, the vectors of spec {spec_id!r} {len(unit.vector)}"
                )
            norm = math.sqrt(math.fsum(x * x for x in unit.vector))
            dot = math.fsum(map(operator.mul, query, unit.vector))
            score = dot / (query_norm * norm) if norm else 0.0
            scored.append(
                (score, document_id, unit.position, VectorMatch(document_id, unit.unit_id, unit.position, score))
            )
        best = heapq.nsmallest(limit, scored, key=lambda item: (-item[0], item[1], item[2]))
        return [match for *_, match in best]
