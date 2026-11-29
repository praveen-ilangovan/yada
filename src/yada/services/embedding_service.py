"""Embedding documents: their FEUs' vectors, stored with the spec that made them."""

from collections.abc import Sequence

from yada.database import create_db_engine
from yada.embeddings import (
    DocumentEmbeddings,
    Embedder,
    EmbeddingError,
    EmbeddingModel,
    EmbeddingSpec,
    QueryEmbedding,
    UnitEmbedding,
    create_embedder,
)
from yada.exceptions import YadaException
from yada.ids import DocumentId, SpecId
from yada.progress import Progress, ProgressEvent, Stage, no_progress
from yada.repositories.embedding_repository import EmbeddingRepository, EmbeddingsNotFoundError
from yada.services.unit_service import UnitService, create_unit_service
from yada.settings import Settings
from yada.units import EmbeddingUnit


class EmbeddingsMismatchError(YadaException):
    """A document's stored vectors are not of the units they are checked against."""


class AmbiguousEmbeddingsError(EmbeddingsNotFoundError):
    """The document has embeddings under several specs, and none was named."""


class EmbeddingService:
    """Embeds documents' FEUs with an ``Embedder`` and keeps the vectors in an ``EmbeddingRepository``."""

    def __init__(
        self,
        units: UnitService,
        embedder: Embedder,
        repository: EmbeddingRepository,
        *,
        document_instruction: str = "",
        query_instruction: str = "",
        batch_size: int = 32,
    ) -> None:
        self._units = units
        self._embedder = embedder
        self._repository = repository
        self._instruction = document_instruction
        self._query_instruction = query_instruction
        self._batch_size = batch_size

    @property
    def units(self) -> UnitService:
        """The ``UnitService`` documents' stored units are read with."""
        return self._units

    def embed_document(self, document_id: DocumentId, progress: Progress = no_progress) -> DocumentEmbeddings:
        """Document ``document_id``'s FEU vectors under the configured spec, stored.

        The document's stored units are embedded (they were generated when it was ingested: embedding never
        generates them). The model is checked first (so nothing is embedded with a model that is unavailable or
        not the pinned revision) and the spec it makes is looked up: vectors already stored under it are returned
        as they are, without embedding again. Otherwise the units are embedded, the model is checked again (so
        all the vectors are known to be the spec's), and the vectors are stored and returned as stored. Raises
        ``DocumentNotFoundError``, ``UnitsNotFoundError`` (the document has no stored units),
        ``EmbeddingModelUnavailableError`` or ``EmbeddingError``. Reports to ``progress``: ``REUSE`` (stored
        vectors used), or ``EMBED`` (unit by unit, a batch of ``batch_size`` at a time) and ``PERSIST``.
        """
        model = self._embedder.model()
        spec = self._spec(model)
        if self._repository.exists(document_id, spec.id):
            stored = self._repository.get(document_id, spec.id)
            progress(ProgressEvent(Stage.REUSE, len(stored.units), finished=True))
            return stored
        units = self._units.get(document_id).units
        if not units:
            return DocumentEmbeddings(document_id, spec, ())  # nothing to store
        texts = [self._instruction + unit.text for unit in units]
        vectors: list[tuple[float, ...]] = []
        progress(ProgressEvent(Stage.EMBED, 0, len(texts)))
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            embedded_batch = self._embedder.embed(batch)
            if len(embedded_batch) != len(batch):
                raise EmbeddingError(f"the embedder returned {len(embedded_batch)} vectors for {len(batch)} texts")
            vectors += embedded_batch
            progress(ProgressEvent(Stage.EMBED, len(vectors), len(texts)))
        if self._embedder.model() != model:
            raise EmbeddingError(f"the embedding model changed while document {document_id!r} was embedded")
        progress(ProgressEvent(Stage.EMBED, len(vectors), len(texts), finished=True))
        embedded = tuple(
            UnitEmbedding(unit.id, unit.position, vector) for unit, vector in zip(units, vectors, strict=True)
        )
        progress(ProgressEvent(Stage.PERSIST))
        self._repository.save(DocumentEmbeddings(document_id, spec, embedded))
        stored = self._repository.get(document_id, spec.id)
        progress(ProgressEvent(Stage.PERSIST, len(stored.units), finished=True))
        return stored

    def embed_query(self, query: str) -> QueryEmbedding:
        """The vector of search ``query`` (with the query instruction put before it), and the spec it is
        comparable with: the one documents are embedded under with the configured model and settings.

        The model is checked before and after, so the vector is known to be that spec's model's. Raises
        ``EmbeddingModelUnavailableError`` or ``EmbeddingError`` (e.g. a query longer than the model takes).
        """
        model = self._embedder.model()
        vectors = self._embedder.embed([self._query_instruction + query])
        if len(vectors) != 1:
            raise EmbeddingError(f"the embedder returned {len(vectors)} vectors for one query")
        vector = vectors[0]
        if self._embedder.model() != model:
            raise EmbeddingError("the embedding model changed while the query was embedded")
        return QueryEmbedding(query, self._query_instruction, self._spec(model), vector)

    def get_embeddings(self, document_id: DocumentId, spec_id: SpecId | None = None) -> DocumentEmbeddings:
        """Document ``document_id``'s stored FEU vectors, without contacting the embedding provider.

        Under spec ``spec_id``, or, when it is omitted, the only spec the document has embeddings
        under. Raises ``EmbeddingsNotFoundError`` (``AmbiguousEmbeddingsError`` if the document has
        embeddings under several specs and none was named).
        """
        if spec_id is None:
            specs = self._repository.specs_for_document(document_id)
            if not specs:
                raise EmbeddingsNotFoundError(f"document {document_id!r} has no stored embeddings")
            if len(specs) > 1:
                names = ", ".join(spec.id for spec in specs)
                raise AmbiguousEmbeddingsError(f"document {document_id!r} has embeddings under specs {names}: name one")
            spec_id = specs[0].id
        return self._repository.get(document_id, spec_id)

    def check_units(self, document_id: DocumentId, units: Sequence[EmbeddingUnit]) -> None:
        """Check that ``units`` are those document ``document_id``'s stored vectors were made of, under every spec it
        has vectors under: the same unit at each position, and no more or fewer. Raises
        ``EmbeddingsMismatchError`` if not (nothing to check: no vectors)."""
        expected = [(unit.id, unit.position) for unit in units]
        for spec in self._repository.specs_for_document(document_id):
            stored = [(unit.unit_id, unit.position) for unit in self._repository.get(document_id, spec.id).units]
            if stored != expected:
                differ = next((i for i, (a, b) in enumerate(zip(stored, expected, strict=False)) if a != b), None)
                where = (
                    f"first at position {differ}"
                    if differ is not None
                    else f"{len(stored)} stored vs {len(expected)} given"
                )
                raise EmbeddingsMismatchError(
                    f"document {document_id!r}'s vectors under spec {spec.id!r} are not of these units ({where})"
                )

    def current_spec(self) -> EmbeddingSpec:
        """The spec documents are embedded under, and queries compared with, with the configured model and settings:
        the one a semantic search uses. Raises ``EmbeddingModelUnavailableError``."""
        return self._spec(self._embedder.model())

    def _spec(self, model: EmbeddingModel) -> EmbeddingSpec:
        """The spec of documents embedded with ``model`` and this service's settings."""
        return EmbeddingSpec(model=model, document_instruction=self._instruction)

    def stored_specs(self, document_id: DocumentId) -> list[EmbeddingSpec]:
        """The specs document ``document_id`` has stored embeddings under, oldest first."""
        return self._repository.specs_for_document(document_id)


def create_embedding_service(settings: Settings) -> EmbeddingService:
    """An ``EmbeddingService`` using the database, documents and embedding provider configured in ``settings``."""
    return EmbeddingService(
        create_unit_service(settings),
        create_embedder(settings),
        EmbeddingRepository(create_db_engine(settings)),
        document_instruction=settings.embedding_document_instruction,
        query_instruction=settings.embedding_query_instruction,
        batch_size=settings.embedding_batch_size,
    )
