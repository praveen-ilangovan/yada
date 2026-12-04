"""Exact cosine similarity over the stored vectors: every candidate vector is compared, no index.

Exact, so it is the reference other providers can be checked against: every candidate is scored, and the ranking is
complete and deterministic. Ties are broken by document ID, then unit position, so a search always gives the same
ranking.

Scoring is vectorised (NumPy): the candidates' stored 32-bit floats are decoded into one matrix of 64-bit floats, and
each score is the dot product of its vector with the query over the product of their norms, in 64-bit arithmetic. Each
vector's score is computed from that vector alone (``einsum`` per row, unlike a BLAS matrix product, whose summation
order can depend on where a row sits), so the same vector gets the same score whichever other vectors are searched
with it, and identical vectors score exactly alike: their order is the tie-break's.

Precision: the sums are not correctly rounded, as ``math.fsum``'s were. On the benchmark library (30 queries, 6,466
vectors) scores differed from correctly rounded ones by at most 1.2e-15, while neighbouring distinct scores differ by
1.8e-9 or more, and every ranking was the same (measured 2026-12-04). Two distinct vectors whose scores differ by less
than about 1e-15 could be ordered differently than correctly rounded sums would order them.

Memory: everything is built for each search and freed after, linear in the number of vectors searched: the stored
bytes read (4 per dimension per vector), one contiguous copy of them (4) and the 64-bit matrix (8), about 16 bytes per
dimension per vector at the peak. For 6,466 vectors of 1,024 dimensions the peak traced was 103 MiB (82 MiB before,
when vectors were decoded one by one into tuples).
"""

import math
from collections.abc import Collection, Sequence

import numpy as np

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
        stored = self._embeddings.packed_vectors(spec_id, document_ids)
        wanted = set(unit_ids) if unit_ids is not None else None
        kept = [
            (key, vector)
            for key, vector in zip(stored.keys, stored.vectors, strict=True)
            if wanted is None or key[1] in wanted
        ]
        if not kept:
            return []
        if stored.dimensions != len(query):
            raise VectorSearchError(
                f"the query has {len(query)} dimensions, the vectors of spec {spec_id!r} {stored.dimensions}"
            )
        keys = [key for key, _ in kept]
        matrix = (
            np.frombuffer(b"".join(vector for _, vector in kept), dtype="<f4")
            .reshape(len(kept), stored.dimensions)
            .astype(np.float64)
        )
        dots = np.einsum("ij,j->i", matrix, np.asarray(query, dtype=np.float64))
        norms = np.sqrt(np.einsum("ij,ij->i", matrix, matrix))
        scores = np.zeros(len(kept))
        np.divide(dots, query_norm * norms, out=scores, where=norms != 0)  # a zero vector: no direction, score 0
        candidates: Sequence[int] = range(len(kept))
        if limit < len(kept):  # every unit scoring at least the limit-th best: ties at the cut are ranked too
            cut = np.partition(scores, len(kept) - limit)[len(kept) - limit]
            candidates = np.flatnonzero(scores >= cut).tolist()
        best = sorted(candidates, key=lambda i: (-scores[i], keys[i][0], keys[i][2]))[:limit]
        return [VectorMatch(keys[i][0], keys[i][1], keys[i][2], float(scores[i])) for i in best]
