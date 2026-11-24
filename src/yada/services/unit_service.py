"""Embedding units: a document's FEUs, derived from its stored blocks and original content."""

from collections.abc import Callable

from yada.ids import BlockId, DocumentId
from yada.models import Block
from yada.projection import PROJECTED, PageRange, TextProjector, create_text_projector
from yada.services.document_service import DocumentService
from yada.units import DEFAULT_BUDGET, EmbeddingUnit, TokenCounter, approximate_tokens, build_units


class UnitService:
    """Builds documents' FEUs (see ``units``) from what a ``DocumentService`` gives."""

    def __init__(
        self,
        documents: DocumentService,
        projectors: Callable[..., TextProjector] = create_text_projector,
        count_tokens: TokenCounter = approximate_tokens,
    ) -> None:
        self._documents = documents
        self._projectors = projectors
        self._count_tokens = count_tokens

    @property
    def token_counter_name(self) -> str:
        """The name of the function unit budgets are counted with (e.g. ``approximate_tokens``)."""
        return getattr(self._count_tokens, "__qualname__", repr(self._count_tokens))

    def units(self, document_id: DocumentId, budget: int = DEFAULT_BUDGET) -> list[EmbeddingUnit]:
        """Document ``document_id``'s FEUs for a token ``budget``, in reading order, with their
        metadata (and, for formats with pages, each span's source pages).

        Its section headings and body blocks are projected into text; every other block is a
        boundary no unit spans. The stored source is read once. Raises ``DocumentNotFoundError``,
        ``ContentUnavailableError``, ``ProjectionNotAvailableError`` or a ``StorageError``.
        """
        document = self._documents.get_document(document_id)
        projector = self._projectors(document.file_type)
        blocks: list[tuple[Block, str | None]] = []
        pages: dict[BlockId, tuple[PageRange, ...]] = {}
        for block, content in self._documents.walk_content(document.id, PROJECTED):
            if content.data is None:
                blocks.append((block, None))
                continue
            blocks.append((block, projector.project(block, content)))
            if ranges := projector.pages(block, content):
                pages[block.id] = ranges
        return build_units(blocks, budget, self._count_tokens, pages)
