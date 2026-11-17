"""Document ingestion: stores a document's source and records the document."""

from pathlib import Path, PurePath
from typing import Any, BinaryIO, assert_never

from yada.database import create_db_engine
from yada.exceptions import YadaException
from yada.ids import YadaId, new_id
from yada.models import Document, FileType, SourceType
from yada.parsers import ParsedDocument, create_parser
from yada.repositories.document_repository import DocumentRepository
from yada.settings import Settings
from yada.storage import DocumentStorage, create_document_storage


class InvalidSourceError(YadaException):
    """The document source does not exist or cannot be read."""


class UnsupportedFileTypeError(YadaException):
    """The document is not one of the supported file types."""


class DocumentService:
    """Adds documents to YADA, using whichever repository and storage it is given."""

    def __init__(self, repository: DocumentRepository, storage: DocumentStorage) -> None:
        self._repository = repository
        self._storage = storage

    def ingest(self, location: str, source_type: SourceType) -> YadaId:
        """Store the document at ``location`` and record it. Returns the new document's ID.

        The source is stored before the record is created, so a document never
        refers to a missing stored source.
        """
        file_type = _file_type(location)
        storage_id = new_id()
        with _open_source(location, source_type) as stream:
            self._storage.store(stream, storage_id)
        document = Document(storage_id=storage_id, source_type=source_type, location=location, file_type=file_type)
        return self._repository.create(document).id

    def parse(self, document_id: YadaId) -> ParsedDocument[Any]:
        """Parse the stored source of document ``document_id`` with the parser for its file type.

        Raises ``DocumentNotFoundError``, ``ParserNotAvailableError`` or ``ParseError``.
        """
        document = self._repository.get(document_id)
        parser = create_parser(document.file_type)
        with self._storage.get(document.storage_id) as stream:
            return parser.parse(stream)


def create_document_service(settings: Settings) -> DocumentService:
    """A ``DocumentService`` using the database and storage provider configured in ``settings``."""
    return DocumentService(DocumentRepository(create_db_engine(settings)), create_document_storage(settings))


def _file_type(location: str) -> FileType:
    """The file type named by the location's extension, ignoring case (``Report.PDF`` is a PDF)."""
    extension = PurePath(location).suffix.lower().removeprefix(".")
    try:
        return FileType(extension)
    except ValueError:
        supported = ", ".join(f".{file_type.value}" for file_type in FileType)
        raise UnsupportedFileTypeError(f"{location!r} is not a supported file type ({supported})") from None


def _open_source(location: str, source_type: SourceType) -> BinaryIO:
    match source_type:
        case SourceType.FILE:
            return _open_file(Path(location))
        case _:
            assert_never(source_type)


def _open_file(path: Path) -> BinaryIO:
    # Checked before opening, so a FIFO or device is rejected rather than blocking.
    if not path.is_file():
        raise InvalidSourceError(f"{str(path)!r} is not an existing file")
    try:
        return path.open("rb")
    except OSError as error:
        raise InvalidSourceError(f"{str(path)!r} cannot be read: {error.strerror or error}") from error
