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


class CollectionOut(BaseModel):
    """A collection: a named set of documents, the scope of an investigation. Names need not be unique."""

    id: str
    name: str
    created_at: datetime
    document_count: int


class CollectionPage(Paginated[CollectionOut]):
    """A page of collections, newest first."""


class CollectionCreate(BaseModel):
    """A new collection: its name, and optionally its first documents (each must be ready)."""

    name: str
    document_ids: list[str] = []


class CollectionRename(BaseModel):
    """A collection's new name."""

    name: str


class DocumentIds(BaseModel):
    """Documents to add to a collection (each must be ready); those already in it are left as they are."""

    document_ids: list[str]


class AddedDocuments(BaseModel):
    """The documents that were added: those given that were not in the collection already."""

    added: list[str]
