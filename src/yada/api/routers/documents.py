"""``/api/v1/documents``: upload, list, read and delete documents, and retry their ingestion."""

from pathlib import PurePath
from typing import Annotated, Any, Literal

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse

from yada.api.collections_view import collection_out
from yada.api.dependencies import ServicesDep
from yada.api.documents_view import documents_with_status, read_document
from yada.api.errors import ConflictError
from yada.api.filters import NameQuery
from yada.api.pagination import PageQuery
from yada.api.schemas import BlockLocationOut, BlockLocationsOut, CollectionPage, DocumentOut, DocumentPage, ErrorOut
from yada.executor import ingestion_job
from yada.ids import BlockId, DocumentId
from yada.models import FileType, JobStatus
from yada.parsers import ParseError
from yada.processing_status import DOCUMENT, ProcessingStatus
from yada.providers.parsers.docx.marking import evidence_paragraphs
from yada.providers.parsers.markdown.blocks import evidence_lines
from yada.services.document_service import MEDIA_TYPES

router = APIRouter(prefix="/documents", tags=["documents"])

NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorOut}}
CONFLICT: dict[int | str, dict[str, Any]] = {409: {"model": ErrorOut}}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={415: {"model": ErrorOut}},
    summary="Upload a document and queue its ingestion",
)
def upload_document(services: ServicesDep, file: Annotated[UploadFile, File()]) -> DocumentOut:
    """Store the file, create its document and queue its ingestion (one transaction for the document and the job).
    Every upload is a new document. PDF, DOCX and Markdown (``.md``) are accepted."""
    name = PurePath(file.filename or "").name  # a browser sends the name alone; keep nothing else
    if not name:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "the file has no name")
    document = services.documents.store(file.file, name)
    services.jobs.submit(ingestion_job(DocumentId(document.id)), with_rows=[document])
    return read_document(services, DocumentId(document.id))


@router.get("", summary="A page of the documents, newest first, with their processing status")
def list_documents(
    services: ServicesDep,
    page: PageQuery,
    statuses: Annotated[
        list[ProcessingStatus] | None,
        Query(
            alias="status",
            description="Only the documents with one of these statuses (repeat it for several, e.g. queued and "
            "running). All documents when it is not given.",
        ),
    ] = None,
    name: NameQuery = None,
) -> DocumentPage:
    """``total`` counts the matching documents: with ``status`` and ``name`` together, those that match both.
    Statuses are filtered and shown by the one rule (ADR 0011); details are worked out for the page's documents
    only, in a fixed number of queries."""
    documents = services.statuses.page(page, statuses or (), name)
    return DocumentPage.of(documents.map(lambda rows: documents_with_status(services, rows)))


@router.get("/{document_id}", responses=NOT_FOUND, summary="A document and its processing status")
def get_document(document_id: str, services: ServicesDep) -> DocumentOut:
    return read_document(services, DocumentId(document_id))


@router.get(
    "/{document_id}/collections",
    responses=NOT_FOUND,
    summary="A page of the collections a document is in, newest first, with their numbers of documents",
)
def list_document_collections(document_id: str, services: ServicesDep, page: PageQuery) -> CollectionPage:
    """The collections the document belongs to, paged as every list is (ADR 0008), in the order of
    ``GET /collections``. 404 when the document is unknown."""
    collections = services.collections.page_collections_of(DocumentId(document_id), page)
    return CollectionPage.of(collections.map(lambda items: [collection_out(s) for s in items]))


@router.get(
    "/{document_id}/file",
    response_class=FileResponse,
    responses=NOT_FOUND
    | {200: {"description": "The original file, unchanged", "content": {t: {} for t in MEDIA_TYPES.values()}}},
    summary="A document's original file",
)
def document_file(
    document_id: str,
    services: ServicesDep,
    view: Annotated[
        Literal["marked"] | None,
        Query(
            description="``marked``: for a DOCX, a copy with every paragraph of its main part marked by a bookmark "
            "named after its raw index, made now and kept nowhere, for a viewer to find blocks' paragraphs (``X-Yada-"
            "Paragraph-Marker`` gives the names' beginning); 422 for other formats."
        ),
    ] = None,
) -> Response:
    """The bytes as uploaded, whatever the document's ingestion state, shown inline. Byte ranges are supported
    (``Range: bytes=…`` gives ``206 Partial Content``), so a viewer can read a large PDF a part at a time. 404 when
    the document is unknown or its file is missing. With ``view=marked``, a DOCX's marked copy instead: the original
    is unchanged."""
    if view == "marked":
        try:
            marked = services.documents.marked_docx(DocumentId(document_id))
        except (ValueError, ParseError) as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
        source = services.documents.source_file(DocumentId(document_id))
        return Response(
            marked.data,
            media_type=source.media_type,
            headers={"Content-Disposition": "inline", "X-Yada-Paragraph-Marker": marked.marker},
        )
    source = services.documents.source_file(DocumentId(document_id))
    return FileResponse(
        source.path, media_type=source.media_type, filename=source.name, content_disposition_type="inline"
    )


@router.get("/{document_id}/locations", responses=NOT_FOUND, summary="Where blocks of a document are in its source")
def block_locations(
    document_id: str,
    services: ServicesDep,
    blocks: Annotated[list[str], Query(alias="block", description="A block's ID; repeat it for several.")],
) -> BlockLocationsOut:
    """Each block's location as stored when the document was parsed (read in one query; nothing is read from the
    source file), for a viewer to show the blocks as evidence: for Markdown, the source lines that show each; for
    DOCX, the paragraphs of the marked copy; for PDF, the regions on its pages. Blocks that are not the document's
    are listed as ``missing``. 404 when the document is unknown."""
    document = services.documents.get_document(DocumentId(document_id))
    found, missing = services.documents.located_blocks(document.id, [BlockId(b) for b in blocks])
    markdown, docx, pdf = (document.file_type is kind for kind in (FileType.MD, FileType.DOCX, FileType.PDF))
    return BlockLocationsOut(
        blocks=[
            BlockLocationOut(
                block_id=b.id,
                type=b.type,
                lines=_pair(evidence_lines(b)) if markdown else None,
                paragraphs=_pair(evidence_paragraphs(b)) if docx else None,
                regions=b.source_location.get("regions") if pdf else None,
            )
            for b in found
        ],
        missing=list(missing),
    )


def _pair(pair: tuple[int, int] | None) -> list[int] | None:
    return list(pair) if pair is not None else None


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND | CONFLICT,
    summary="Delete a document",
)
def delete_document(document_id: str, services: ServicesDep) -> Response:
    """Delete a document with everything stored of it, and remove it from its collections (which may be left
    empty). A queued ingestion is cancelled; a running one prevents deletion (409)."""
    id_ = DocumentId(document_id)
    services.documents.get_document(id_)
    services.jobs.cancel_queued(DOCUMENT, id_)  # first, so the worker cannot claim it any more
    job = services.jobs.latest(DOCUMENT, [id_]).get(id_)
    if job is not None and job.status is JobStatus.RUNNING:
        raise ConflictError("the document is being ingested: delete it once its ingestion has finished")
    services.documents.delete(id_)
    services.jobs.forget(DOCUMENT, id_)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{document_id}/ingestion",
    status_code=status.HTTP_202_ACCEPTED,
    responses=NOT_FOUND
    | {
        status.HTTP_200_OK: {"model": DocumentOut, "description": "The document is ready: nothing was done"},
        status.HTTP_202_ACCEPTED: {"description": "The document's ingestion is queued or running"},
    },
    summary="Request a document's ingestion (idempotent)",
)
def request_ingestion(document_id: str, services: ServicesDep, response: Response) -> DocumentOut:
    """A failed document's ingestion restarts from the beginning: what earlier runs stored is cleared and a new run
    is queued (202). A queued or running document is left as it is (202), and so is a ready one (200). The document,
    its ID, its source file and its event log are kept (ADR 0011)."""
    id_ = DocumentId(document_id)
    if services.ingestion_requests.request(id_) is ProcessingStatus.READY:
        response.status_code = status.HTTP_200_OK
    return read_document(services, id_)
