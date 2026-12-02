"""The API's request and response bodies. The web app's types are generated from them (``@yada/core``)."""

from datetime import datetime

from pydantic import BaseModel

from yada.api.pagination import Paginated
from yada.models import FileType
from yada.processing_status import ProcessingStatus
from yada.progress import Stage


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


class SessionOut(BaseModel):
    """A session: the investigation of one collection (fixed), a conversation of questions. Its title is ``Session N``
    until renamed (titles need not be unique); sessions are listed by when they were last active: created, or a
    question or a resume of it accepted."""

    id: str
    title: str
    collection_id: str
    collection_name: str
    created_at: datetime
    last_active_at: datetime


class SessionPage(Paginated[SessionOut]):
    """A page of sessions, most recently active first."""


class SessionCreate(BaseModel):
    """A new session: the collection it investigates (one with documents), fixed for good."""

    collection_id: str


class SessionRename(BaseModel):
    """A session's new title: 3 to 100 characters once trimmed. A title given here is never replaced
    automatically."""

    title: str
