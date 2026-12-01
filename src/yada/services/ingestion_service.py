"""Ingestion: making a stored document ready — parsing it, generating its units and embedding them — and recording
what happened in the document's event log (ADR 0006).

``ingest`` is the one path for every caller: ``yada ingest`` runs it in its own process, and the worker runs it
for a document uploaded through the API. It does not know which. It runs the steps whose results are not stored
yet, in order, so a document whose ingestion stopped partway continues from the stored data; each step stores its
results all together or not at all. Every progress event is appended to the log and passed to the caller's
``progress``.

The stored blocks, units and embeddings say which steps are complete (``state``); the log says what the runs did.
"""

from dataclasses import dataclass

from yada.database import create_db_engine
from yada.embeddings import DocumentEmbeddings
from yada.exceptions import YadaException
from yada.ids import DocumentId
from yada.ingestion_events import (
    IngestionEvent,
    IngestionFailed,
    IngestionProgressed,
    IngestionStarted,
    IngestionStep,
    IngestionSucceeded,
)
from yada.progress import Progress, ProgressEvent, no_progress
from yada.repositories.document_event_repository import DocumentEventRepository
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.services.document_service import DocumentService, create_document_service
from yada.services.embedding_service import EmbeddingService, create_embedding_service
from yada.services.unit_service import UnitService, create_unit_service
from yada.settings import Settings


class NoTextToEmbedError(YadaException):
    """The document was parsed but has no text to embed, so it cannot be in a collection."""


class IngestionError(YadaException):
    """A step of ingesting a document failed. ``cause`` is the step's error; the steps before it are stored."""

    def __init__(self, document_id: DocumentId, step: IngestionStep, cause: YadaException) -> None:
        super().__init__(f"{_FAILED[step]}: {cause}")
        self.document_id = document_id
        self.step = step
        self.cause = cause


_FAILED = {
    IngestionStep.PARSE: "parsing failed",
    IngestionStep.UNITS: "generating units failed",
    IngestionStep.EMBED: "embedding failed",
}


@dataclass(frozen=True, slots=True)
class IngestionState:
    """How far a document's ingestion is, from its stored data, and the latest event of its log."""

    parsed: bool
    embedded: bool
    last_event: IngestionEvent | None

    @property
    def ready(self) -> bool:
        """Every step is stored: the document can be searched and join a collection."""
        return self.parsed and self.embedded


class IngestionService:
    """Ingests stored documents and reports their state."""

    def __init__(
        self,
        documents: DocumentService,
        units: UnitService,
        embeddings: EmbeddingService,
        stored_embeddings: EmbeddingRepository,
        events: DocumentEventRepository,
    ) -> None:
        self._documents = documents
        self._units = units
        self._embeddings = embeddings
        self._stored_embeddings = stored_embeddings
        self._events = events

    def ingest(self, document_id: DocumentId, progress: Progress = no_progress) -> DocumentEmbeddings:
        """Run the steps of document ``document_id``'s ingestion that are not stored yet, and return its embeddings.

        Records ``IngestionStarted``, every progress event (also passed to ``progress``), and then
        ``IngestionSucceeded`` or ``IngestionFailed``. Raises ``DocumentNotFoundError`` (nothing is recorded),
        ``IngestionError`` (a step failed; its cause is ``NoTextToEmbedError`` for a document without text), or
        whatever interrupted the run, after recording it as failed.
        """
        self._documents.get_document(document_id)
        steps = self._remaining(document_id)
        self._events.append(document_id, IngestionStarted(steps))

        def report(event: ProgressEvent) -> None:
            self._events.append(document_id, IngestionProgressed(event))
            progress(event)

        step = steps[0]
        try:
            if IngestionStep.PARSE in steps:
                step = IngestionStep.PARSE
                self._documents.parse(document_id, report)
            if IngestionStep.UNITS in steps:
                step = IngestionStep.UNITS
                self._units.generate(document_id, report)
            step = IngestionStep.EMBED
            embedded = self._embeddings.embed_document(document_id, report)
            if not embedded.units:
                raise NoTextToEmbedError("the document has no text to embed, so it cannot be in a collection")
        except YadaException as error:
            self._events.append(document_id, IngestionFailed(step, type(error).__name__, str(error)))
            raise IngestionError(document_id, step, error) from error
        except BaseException as error:  # a bug, or the run was interrupted: recorded, and not handled here
            self._events.append(document_id, IngestionFailed(step, type(error).__name__, str(error) or "interrupted"))
            raise
        self._events.append(document_id, IngestionSucceeded(len(embedded.units)))
        return embedded

    def state(self, document_id: DocumentId) -> IngestionState:
        """Document ``document_id``'s ingestion state (it need not exist: then nothing is stored)."""
        return self.states([document_id])[document_id]

    def states(self, document_ids: list[DocumentId]) -> dict[DocumentId, IngestionState]:
        """The ingestion state of each of ``document_ids``, in three queries whatever their number."""
        last = self._events.last(document_ids)
        parsed = self._documents.parsed_among(document_ids)
        embedded = self._stored_embeddings.embedded_among(document_ids)
        return {
            document_id: IngestionState(
                parsed=document_id in parsed,
                embedded=document_id in embedded,
                last_event=last.get(document_id),
            )
            for document_id in document_ids
        }

    def events(self, document_id: DocumentId) -> list[IngestionEvent]:
        """Document ``document_id``'s event log, in order."""
        return self._events.events(document_id)

    def _remaining(self, document_id: DocumentId) -> tuple[IngestionStep, ...]:
        # Embedding always runs: vectors already stored under the configured spec are reused, not recomputed.
        if not self._documents.is_parsed(document_id):
            return (IngestionStep.PARSE, IngestionStep.UNITS, IngestionStep.EMBED)
        if not self._units.exists(document_id):
            return (IngestionStep.UNITS, IngestionStep.EMBED)
        return (IngestionStep.EMBED,)


def create_ingestion_service(settings: Settings) -> IngestionService:
    """An ``IngestionService`` over the configured database, storage and embedding provider."""
    engine = create_db_engine(settings)
    return IngestionService(
        create_document_service(settings),
        create_unit_service(settings),
        create_embedding_service(settings),
        EmbeddingRepository(engine),
        DocumentEventRepository(engine),
    )
