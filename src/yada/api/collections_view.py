"""Collections as the API shows them: each with its number of documents. Shared by every endpoint that returns
collections (``/collections``, a document's collections)."""

from yada.api.schemas import CollectionOut
from yada.services.collection_service import CollectionSummary


def collection_out(summary: CollectionSummary) -> CollectionOut:
    collection = summary.collection
    return CollectionOut(
        id=collection.id,
        name=collection.name,
        created_at=collection.created_at,
        document_count=summary.document_count,
        is_default=collection.is_default,
    )
