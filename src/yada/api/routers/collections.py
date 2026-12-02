"""``/api/v1/collections``: collections and the documents in them (ADR 0009). The rules are CollectionService's;
these routes only translate them to HTTP."""

from typing import Any

from fastapi import APIRouter, Response, status

from yada.api.dependencies import ServicesDep
from yada.api.documents_view import document_outs
from yada.api.filters import NameQuery
from yada.api.pagination import PageQuery
from yada.api.schemas import (
    AddedDocuments,
    CollectionCreate,
    CollectionOut,
    CollectionPage,
    CollectionRename,
    DocumentIds,
    DocumentPage,
    ErrorOut,
)
from yada.ids import CollectionId, DocumentId
from yada.services.collection_service import CollectionSummary

router = APIRouter(prefix="/collections", tags=["collections"])

NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorOut}}
CONFLICT: dict[int | str, dict[str, Any]] = {409: {"model": ErrorOut}}
INVALID: dict[int | str, dict[str, Any]] = {422: {"model": ErrorOut}}


@router.get("", summary="A page of the collections, newest first, with their numbers of documents")
def list_collections(services: ServicesDep, page: PageQuery, name: NameQuery = None) -> CollectionPage:
    return CollectionPage.of(
        services.collections.page_collections(page, name).map(lambda items: [_out(s) for s in items])
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses=CONFLICT | INVALID,
    summary="Create a collection, optionally with documents",
)
def create_collection(body: CollectionCreate, services: ServicesDep) -> CollectionOut:
    """The name must not be blank (422). Every document given must be ready to search; otherwise nothing is created
    and each problem is reported (409). Collections may be empty."""
    collection = services.collections.create(body.name, [DocumentId(d) for d in body.document_ids])
    return _out(services.collections.summary(CollectionId(collection.id)))


@router.get("/{collection_id}", responses=NOT_FOUND, summary="A collection")
def get_collection(collection_id: str, services: ServicesDep) -> CollectionOut:
    return _out(services.collections.summary(CollectionId(collection_id)))


@router.patch("/{collection_id}", responses=NOT_FOUND | INVALID, summary="Rename a collection")
def rename_collection(collection_id: str, body: CollectionRename, services: ServicesDep) -> CollectionOut:
    """It keeps its ID, documents and sessions. The name must not be blank (422)."""
    services.collections.rename(CollectionId(collection_id), body.name)
    return _out(services.collections.summary(CollectionId(collection_id)))


@router.delete(
    "/{collection_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND | CONFLICT,
    summary="Delete a collection",
)
def delete_collection(collection_id: str, services: ServicesDep) -> Response:
    """Its documents are kept. Refused (409) while investigation sessions belong to it."""
    services.collections.delete(CollectionId(collection_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{collection_id}/documents",
    responses=NOT_FOUND,
    summary="A page of a collection's documents, the most recently added first",
)
def list_collection_documents(
    collection_id: str, services: ServicesDep, page: PageQuery, name: NameQuery = None
) -> DocumentPage:
    """Each with its processing status, as ``GET /documents`` gives it."""
    documents = services.collections.page_documents(CollectionId(collection_id), page, name)
    return DocumentPage.of(documents.map(lambda items: document_outs(services, items)))


@router.post(
    "/{collection_id}/documents",
    responses=NOT_FOUND | CONFLICT,
    summary="Add documents to a collection",
)
def add_documents(collection_id: str, body: DocumentIds, services: ServicesDep) -> AddedDocuments:
    """Those already in it are left as they are. Every document must be ready to search; otherwise nothing is added
    and each problem is reported (409)."""
    added = services.collections.add_documents(CollectionId(collection_id), [DocumentId(d) for d in body.document_ids])
    return AddedDocuments(added=added)


@router.delete(
    "/{collection_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND,
    summary="Remove a document from a collection",
)
def remove_document(collection_id: str, document_id: str, services: ServicesDep) -> Response:
    """The document itself is kept; the collection may be left empty. 404 if it is not in the collection."""
    services.collections.remove_documents(CollectionId(collection_id), [DocumentId(document_id)])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _out(summary: CollectionSummary) -> CollectionOut:
    collection = summary.collection
    return CollectionOut(
        id=collection.id, name=collection.name, created_at=collection.created_at, document_count=summary.document_count
    )
