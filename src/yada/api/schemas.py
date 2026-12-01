"""The API's request and response bodies. The web app's types are generated from them (``@yada/core``)."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel

from yada.api.pagination import Paginated
from yada.models import FileType
from yada.progress import Stage


class ProcessingStatus(StrEnum):
    """Where a document's processing is: ``queued`` and ``running`` while its ingestion job is active, then
    ``ready`` (every step stored) or ``failed`` (it can be retried)."""

    QUEUED = "queued"
    RUNNING = "running"
    READY = "ready"
    FAILED = "failed"


class Progress(BaseModel):
    """The latest progress of a running ingestion: its current stage, and how far it is when that is counted."""

    stage: Stage
    done: int
    total: int | None
    finished: bool


class Processing(BaseModel):
    status: ProcessingStatus
    progress: Progress | None = None
    """Only while ``running``, once the first stage has started."""
    error: str | None = None
    """Only when ``failed``."""


class DocumentOut(BaseModel):
    id: str
    name: str
    """The file's name."""
    file_type: FileType
    created_at: datetime
    processing: Processing


class ErrorOut(BaseModel):
    detail: str


class DocumentPage(Paginated[DocumentOut]):
    """A page of documents, newest first."""
