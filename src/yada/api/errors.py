"""``YadaException``s as HTTP responses: one status per kind of error, the message as ``detail``."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from yada.exceptions import YadaException
from yada.executor import NothingToStopError
from yada.model_profile import ModelProfileError
from yada.pagination import InvalidPageError
from yada.repositories.collection_repository import (
    CollectionInUseError,
    CollectionNotFoundError,
    DefaultCollectionError,
)
from yada.repositories.document_repository import DocumentNotFoundError
from yada.repositories.session_repository import SessionBusyError, SessionNotFoundError
from yada.run_configuration import SelectionError
from yada.services.collection_service import (
    DocumentNotInCollectionError,
    DocumentsNotAvailableError,
    InvalidCollectionError,
)
from yada.services.document_service import SourceFileMissingError, UnsupportedFileTypeError
from yada.services.session_service import (
    CollectionNotEligibleError,
    InvalidCursorError,
    InvalidQuestionError,
    InvalidSessionTitleError,
    NothingToResumeError,
    SessionUnreadableError,
    TurnNotFoundError,
    UnfinishedTurnError,
)
from yada.storage import StorageError


class ConflictError(YadaException):
    """The request conflicts with the resource's current state (e.g. its ingestion is running)."""


STATUS: dict[type[YadaException], int] = {
    DocumentNotFoundError: 404,
    SourceFileMissingError: 404,
    UnsupportedFileTypeError: 415,
    ConflictError: 409,
    InvalidPageError: 422,
    CollectionNotFoundError: 404,
    DocumentNotInCollectionError: 404,
    InvalidCollectionError: 422,
    DocumentsNotAvailableError: 409,
    CollectionInUseError: 409,
    DefaultCollectionError: 409,
    CollectionNotEligibleError: 409,
    SessionNotFoundError: 404,
    InvalidSessionTitleError: 422,
    SessionBusyError: 409,
    SessionUnreadableError: 409,
    TurnNotFoundError: 404,
    InvalidQuestionError: 422,
    InvalidCursorError: 422,
    UnfinishedTurnError: 409,
    NothingToResumeError: 409,
    NothingToStopError: 409,
    SelectionError: 422,
    ModelProfileError: 503,
    StorageError: 500,
}


def install(app: FastAPI) -> None:
    @app.exception_handler(YadaException)
    async def yada_exception(request: Request, error: YadaException) -> JSONResponse:
        status = next((code for kind, code in STATUS.items() if isinstance(error, kind)), 400)
        return JSONResponse({"detail": str(error)}, status_code=status)
