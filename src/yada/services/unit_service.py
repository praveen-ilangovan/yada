"""Embedding units: a document's FEUs, generated once from its stored blocks and original content, and stored.

``generate`` builds a document's units by the service's ``UnitConfig`` and stores them, with the config; it runs
when the document is ingested (after it is parsed), and is never repeated: a document has one set of units.
Everything else (embedding, retrieval) reads the stored units (``get``, ``get_many``). ``build`` makes the units
without storing them, for inspection and for checking stored units against what the rules give.
"""

from collections.abc import Callable, Sequence

from yada.database import create_db_engine
from yada.ids import BlockId, DocumentId, UnitId
from yada.lexical import create_lexical_search
from yada.models import Block
from yada.progress import Progress, ProgressEvent, Stage, no_progress
from yada.projection import PROJECTED, PageRange, TextProjector, create_text_projector
from yada.repositories.unit_repository import UnitRepository, UnitsAlreadyStoredError, UnitsNotFoundError
from yada.services.document_service import DocumentService, create_document_service
from yada.settings import Settings
from yada.units import (
    DEFAULT_BUDGET,
    RULES_VERSION,
    DocumentUnits,
    EmbeddingUnit,
    TokenCounter,
    UnitConfig,
    approximate_tokens,
    build_units,
)


class UnitService:
    """Generates, stores and reads documents' FEUs (see ``units``)."""

    def __init__(
        self,
        documents: DocumentService,
        repository: UnitRepository,
        budget: int = DEFAULT_BUDGET,
        projectors: Callable[..., TextProjector] = create_text_projector,
        count_tokens: TokenCounter = approximate_tokens,
    ) -> None:
        self._documents = documents
        self._repository = repository
        self._budget = budget
        self._projectors = projectors
        self._count_tokens = count_tokens

    @property
    def config(self) -> UnitConfig:
        """The config this service generates units by."""
        counter = getattr(self._count_tokens, "__qualname__", repr(self._count_tokens))
        return UnitConfig(RULES_VERSION, self._budget, counter)

    def build(self, document_id: DocumentId) -> list[EmbeddingUnit]:
        """Document ``document_id``'s FEUs by this service's config, in reading order, with their metadata (and,
        for formats with pages, each span's source pages); not stored.

        Its section headings and body blocks are projected into text; every other block is a boundary no unit
        spans. The stored source is read once. Raises ``DocumentNotFoundError``, ``ContentUnavailableError``,
        ``ProjectionNotAvailableError`` or a ``StorageError``.
        """
        document = self._documents.get_document(document_id)
        projector = self._projectors(document.file_type)
        blocks: list[tuple[Block, str | None]] = []
        pages: dict[BlockId, tuple[PageRange, ...]] = {}
        for block, content in self._documents.walk_content(document.id, PROJECTED):
            if content.data is None:
                blocks.append((block, None))
                continue
            blocks.append((block, projector.project(block, content)))
            if ranges := projector.pages(block, content):
                pages[block.id] = ranges
        return build_units(blocks, self._budget, self._count_tokens, pages)

    def generate(
        self,
        document_id: DocumentId,
        progress: Progress = no_progress,
        check: Callable[[Sequence[EmbeddingUnit]], None] | None = None,
    ) -> DocumentUnits:
        """Build document ``document_id``'s units and store them with this service's config. ``check``, if given,
        sees the units first and may refuse them by raising (nothing is stored then).

        Raises ``UnitsAlreadyStoredError`` (a document's units are generated once), or the errors of ``build``.
        Reports ``BUILD_UNITS`` to ``progress``, finished with the number of units stored.
        """
        if self._repository.exists(document_id):
            raise UnitsAlreadyStoredError(f"document {document_id!r}'s units are already stored")
        progress(ProgressEvent(Stage.BUILD_UNITS))
        units = self.build(document_id)
        if check is not None:
            check(units)
        stored = DocumentUnits(document_id, self.config, tuple(units))
        self._repository.save(stored)
        progress(ProgressEvent(Stage.BUILD_UNITS, len(units), finished=True))
        return stored

    def get(self, document_id: DocumentId) -> DocumentUnits:
        """Document ``document_id``'s stored units. Raises ``UnitsNotFoundError`` (saying how to generate them)."""
        try:
            return self._repository.get(document_id)
        except UnitsNotFoundError as error:
            raise UnitsNotFoundError(f"{error}: generate them with `yada units {document_id}`") from error

    def get_many(self, unit_ids: Sequence[UnitId]) -> dict[UnitId, EmbeddingUnit]:
        """The stored units with ``unit_ids`` that exist, by ID."""
        return self._repository.get_many(unit_ids)

    def exists(self, document_id: DocumentId) -> bool:
        return self._repository.exists(document_id)

    def counts(self, document_ids: Sequence[DocumentId]) -> dict[DocumentId, int]:
        """How many units each of ``document_ids`` has stored (those with none are left out)."""
        return self._repository.counts(document_ids)


def create_unit_service(settings: Settings) -> UnitService:
    """A ``UnitService`` over the configured database and document storage, generating units by ``settings`` and
    keeping them in the lexical index (SQLite)."""
    engine = create_db_engine(settings)
    indexes = [create_lexical_search(settings, engine)] if engine.dialect.name == "sqlite" else []
    return UnitService(create_document_service(settings), UnitRepository(engine, indexes), settings.unit_token_budget)
