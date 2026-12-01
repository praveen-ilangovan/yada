"""``YadaException``s as HTTP responses: one status per kind of error, the message as ``detail``."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from yada.exceptions import YadaException
from yada.pagination import InvalidPageError
from yada.repositories.document_repository import DocumentNotFoundError
from yada.services.document_service import UnsupportedFileTypeError


class ConflictError(YadaException):
    """The request conflicts with the resource's current state (e.g. its ingestion is running)."""


STATUS: dict[type[YadaException], int] = {
    DocumentNotFoundError: 404,
    UnsupportedFileTypeError: 415,
    ConflictError: 409,
    InvalidPageError: 422,
}


def install(app: FastAPI) -> None:
    @app.exception_handler(YadaException)
    async def yada_exception(request: Request, error: YadaException) -> JSONResponse:
        status = next((code for kind, code in STATUS.items() if isinstance(error, kind)), 400)
        return JSONResponse({"detail": str(error)}, status_code=status)
