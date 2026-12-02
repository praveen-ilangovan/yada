"""The executor: resolves a job's contract and calls the service that performs it (ADR 0006).

The only place where jobs meet the domain. The worker hands it each job; the API builds job requests with the
functions here, so the operation and resource names live in one place.
"""

from yada.exceptions import YadaException
from yada.ids import DocumentId
from yada.jobs.queue import JobRequest
from yada.models import Job
from yada.processing_status import DOCUMENT
from yada.services.ingestion_service import IngestionService, create_ingestion_service
from yada.settings import Settings

INGEST = "ingest"


class UnknownOperationError(YadaException):
    """The job names an operation the executor does not know."""


def ingestion_job(document_id: DocumentId) -> JobRequest:
    """The job that ingests document ``document_id`` (``IngestionService.ingest``)."""
    return JobRequest(INGEST, DOCUMENT, document_id)


class Executor:
    """Runs jobs with the services configured in ``settings``, made once, when first needed."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._ingestion: IngestionService | None = None

    def __call__(self, job: Job) -> None:
        if (job.operation, job.resource_type) == (INGEST, DOCUMENT):
            self.ingestion.ingest(DocumentId(job.resource_id))
        else:
            raise UnknownOperationError(f"no operation {job.operation!r} on a {job.resource_type!r}")

    @property
    def ingestion(self) -> IngestionService:
        if self._ingestion is None:
            self._ingestion = create_ingestion_service(self._settings)
        return self._ingestion
