"""Document navigation: moving around a document's block tree, whatever the blocks hold.

Navigation works on the stored hierarchy only (``Block``: type, parent, position, source
location, assets), so it is the same for sections, body text, tables, images, code, charts and
furniture, and every result is the block itself with its type and provenance unchanged. Reading
order is ``DocumentService.walk``'s: each block, then its children, by position.

Each step is a small query (a block, its parent, or the child at a position), so moving one block
never loads the whole document. Two operations need more:

- ``blocks_on_page`` reads the document's block records (not its source), as ``walk`` does;
- ``outline`` reads the document's section blocks, with the headings stored with them (ADR 0014).

Nothing here reads a document's source.

Pages are the 0-based source pages of ``source_location`` (``start_page``/``end_page``), which only
paged formats (PDF) record; how many there are is the document's stored ``page_count`` (blank pages too). Asking
for a page of a document without pages is an error.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from yada.database import create_db_engine
from yada.exceptions import YadaException
from yada.ids import BlockId, DocumentId
from yada.models import Block, BlockType, Document
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.services.document_service import DocumentService, create_document_service
from yada.settings import Settings
from yada.units import EmbeddingUnit

UNKNOWN_HEADING = "(heading unavailable)"
"""How a section whose heading is not known (``Block.heading`` is ``None``) is named where a name must be shown."""

UNTITLED = "(untitled)"
"""How a section whose heading is empty is named."""


def section_title(section: Block) -> str | None:
    """Section ``section``'s heading on one line (whitespace runs made one space), ``UNTITLED`` if it is empty; ``None``
    if it is not known."""
    if section.heading is None:
        return None
    return " ".join(section.heading.split()) or UNTITLED


class PagesNotAvailableError(YadaException):
    """The document's blocks record no source pages (its format has none), or the page is out of range."""


@dataclass(frozen=True, slots=True)
class OutlineSection:
    """A section in a document's outline: its block, its heading text, and its subsections."""

    block: Block
    heading: str | None
    """The heading's text, as stored (``Block.heading``): ``""`` for an empty heading, ``None`` if it is not known."""
    subsections: tuple["OutlineSection", ...]


@dataclass(frozen=True, slots=True)
class UnitLocation:
    """Where a retrieved unit (FEU) is in its document."""

    document: Document
    blocks: tuple[Block, ...]
    """The blocks the unit's text comes from, in order (its spans' blocks)."""
    sections: tuple[Block, ...]
    """The unit's section ancestry, outermost first: the last is its scope. Empty before any heading."""

    @property
    def scope(self) -> Block | None:
        """The section whose content the unit holds (``None`` for content before any heading)."""
        return self.sections[-1] if self.sections else None


class NavigationService:
    """Navigates documents' block trees, through the ``DocumentService`` and the block records."""

    def __init__(self, documents: DocumentService, blocks: BlockRepository) -> None:
        self._documents = documents
        self._blocks = blocks

    # --- finding blocks ---------------------------------------------------------------------

    def document(self, document_id: DocumentId) -> Document:
        """The document with ``document_id``. Raises ``DocumentNotFoundError``."""
        return self._documents.get_document(document_id)

    def get_block(self, block_id: BlockId) -> Block:
        """The block with ``block_id``. Raises ``BlockNotFoundError``."""
        return self._blocks.get(block_id)

    def get_blocks(self, block_ids: Sequence[BlockId]) -> list[Block]:
        """The blocks with ``block_ids``, in the order given (one query). Raises ``BlockNotFoundError``
        naming every ID that has no block."""
        found = self._blocks.get_many(block_ids)
        missing = [block_id for block_id in dict.fromkeys(block_ids) if block_id not in found]
        if missing:
            raise BlockNotFoundError(f"no block has ID {', '.join(repr(m) for m in missing)}")
        return [found[block_id] for block_id in block_ids]

    def type_counts(self, document_id: DocumentId) -> dict[BlockType, int]:
        """How many blocks of each type document ``document_id`` has (types it has none of left out), counted in one
        query. Raises ``DocumentNotFoundError``."""
        document = self._documents.get_document(document_id)
        return self._blocks.type_counts([document.id]).get(document.id, {})

    def blocks_on_page(self, document_id: DocumentId, page: int) -> list[Block]:
        """Document ``document_id``'s blocks whose own content is on 0-based source ``page``, in reading order (none
        on a page without content, a blank one say).

        A section's own content is its heading (its descendants are blocks of their own); any other
        block's is its whole extent. Raises ``DocumentNotFoundError`` or ``PagesNotAvailableError``.
        """
        if page < 0:
            raise PagesNotAvailableError(f"pages are numbered from 0, not {page}")
        document = self._documents.get_document(document_id)
        if document.page_count is None:
            raise PagesNotAvailableError(f"document {document_id!r} records no source pages")
        if page >= document.page_count:
            raise PagesNotAvailableError(
                f"document {document_id!r} has pages 0 to {document.page_count - 1}, not {page}"
            )
        walked = self._documents.walk(document.id)
        paged = [(block, pages) for block in walked if (pages := _own_pages(block)) is not None]
        return [block for block, (first, final) in paged if first <= page <= final]  # none on a blank page

    # --- moving around ----------------------------------------------------------------------

    def parent(self, block_id: BlockId) -> Block | None:
        """The block containing block ``block_id`` (``None`` for a top-level block)."""
        block = self._blocks.get(block_id)
        return self._blocks.get(block.parent_id) if block.parent_id is not None else None

    def ancestors(self, block_id: BlockId) -> list[Block]:
        """The blocks containing block ``block_id``, outermost first (for a nested block, its sections)."""
        chain: list[Block] = []
        block = self._blocks.get(block_id)
        while block.parent_id is not None:
            block = self._blocks.get(block.parent_id)
            chain.append(block)
        return chain[::-1]

    def children(self, block_id: BlockId) -> list[Block]:
        """The blocks directly inside block ``block_id``, by position."""
        block = self._blocks.get(block_id)
        return self._blocks.children(block.document_id, block.id)

    def top_level(self, document_id: DocumentId) -> list[Block]:
        """Document ``document_id``'s top-level blocks, by position. Raises ``DocumentNotFoundError``."""
        document = self._documents.get_document(document_id)
        return self._blocks.children(document.id, None)

    def previous_sibling(self, block_id: BlockId) -> Block | None:
        """The block before block ``block_id`` in the same parent, if any."""
        block = self._blocks.get(block_id)
        return self._blocks.at(block.document_id, block.parent_id, block.position - 1)

    def next_sibling(self, block_id: BlockId) -> Block | None:
        """The block after block ``block_id`` in the same parent, if any."""
        block = self._blocks.get(block_id)
        return self._blocks.at(block.document_id, block.parent_id, block.position + 1)

    def next(self, block_id: BlockId) -> Block | None:
        """The block after block ``block_id`` in reading order (``walk``'s): its first child, else the
        next sibling of it or of its nearest ancestor that has one. ``None`` at the end."""
        block = self._blocks.get(block_id)
        first_child = self._blocks.at(block.document_id, block.id, 0)
        return first_child if first_child is not None else self._after(block)

    def after(self, block_id: BlockId) -> Block | None:
        """The block after block ``block_id`` and all its descendants in reading order: for a section,
        the first block past its end. ``None`` if nothing follows."""
        return self._after(self._blocks.get(block_id))

    def _after(self, block: Block) -> Block | None:
        while True:
            following = self._blocks.at(block.document_id, block.parent_id, block.position + 1)
            if following is not None:
                return following
            if block.parent_id is None:
                return None
            block = self._blocks.get(block.parent_id)

    def previous(self, block_id: BlockId) -> Block | None:
        """The block before block ``block_id`` in reading order: the last descendant of its previous
        sibling (or that sibling), else its parent. ``None`` at the start."""
        block = self._blocks.get(block_id)
        before = self._blocks.at(block.document_id, block.parent_id, block.position - 1)
        if before is None:
            return self._blocks.get(block.parent_id) if block.parent_id is not None else None
        while (last := self._blocks.last_child(before.document_id, before.id)) is not None:
            before = last
        return before

    # --- the outline -------------------------------------------------------------------------

    def outline(self, document_id: DocumentId) -> tuple[OutlineSection, ...]:
        """Document ``document_id``'s sections as a tree, with their stored headings, in reading order.

        Reads the section blocks (one query), never the source; should a section's parent not be a section, the
        whole block tree is read to place it (``walk``). Raises ``DocumentNotFoundError``.
        """
        document = self._documents.get_document(document_id)
        sections = {block.id: block for block in self._blocks.sections(document.id)}
        if all(block.parent_id is None or block.parent_id in sections for block in sections.values()):
            children: dict[BlockId | None, list[Block]] = {}
            for block in sections.values():
                children.setdefault(block.parent_id, []).append(block)
            for siblings in children.values():
                siblings.sort(key=lambda block: block.position)

            def nested(parent: BlockId | None) -> tuple[OutlineSection, ...]:
                return tuple(OutlineSection(b, b.heading, nested(b.id)) for b in children.get(parent, []))

            return nested(None)
        return self._outline_in(list(self._documents.walk(document.id)))

    @staticmethod
    def _outline_in(walked: list[Block]) -> tuple[OutlineSection, ...]:
        """The outline of a whole block tree in reading order: each section under its nearest enclosing section."""
        subsections: dict[BlockId | None, list[Block]] = {}
        parents: dict[BlockId, BlockId | None] = {}
        sections: set[BlockId] = set()
        for block in walked:
            parents[block.id] = block.parent_id
            if block.type is BlockType.SECTION:
                sections.add(block.id)
                enclosing = block.parent_id  # the nearest enclosing section (all parents come first in walk)
                while enclosing is not None and enclosing not in sections:
                    enclosing = parents[enclosing]
                subsections.setdefault(enclosing, []).append(block)

        def tree(parent: BlockId | None) -> tuple[OutlineSection, ...]:
            return tuple(OutlineSection(b, b.heading, tree(b.id)) for b in subsections.get(parent, []))

        return tree(None)

    # --- from retrieval to the document ------------------------------------------------------

    def locate_unit(self, unit: EmbeddingUnit) -> UnitLocation:
        """Where retrieved ``unit`` is: its document, the blocks its text comes from and its sections.

        Raises ``BlockNotFoundError`` if any of them is gone (the unit no longer fits the document).
        """
        document = self._documents.get_document(unit.document_id)
        blocks = self.get_blocks(list(unit.block_ids))
        sections = self.get_blocks(list(unit.section_ids))
        strays = [b.id for b in (*blocks, *sections) if b.document_id != document.id]
        if strays:
            raise BlockNotFoundError(f"blocks {strays} are not in document {document.id!r}")
        return UnitLocation(document, tuple(blocks), tuple(sections))


def _own_pages(block: Block) -> tuple[int, int] | None:
    """The first and last 0-based page of the block's own content, if its location records pages.

    A section's own content is its heading: the pages of its text fragments when recorded, else
    its first page (a section starts with its heading)."""
    location: dict[str, Any] = block.source_location
    first, last = location.get("start_page"), location.get("end_page")
    if not (isinstance(first, int) and isinstance(last, int)):
        return None
    if block.type is BlockType.SECTION:
        pages = [f[0] for f in location.get("fragments") or [] if isinstance(f, list) and f and isinstance(f[0], int)]
        return (min(pages), max(pages)) if pages else (first, first)
    return first, last


def create_navigation_service(settings: Settings) -> NavigationService:
    """A ``NavigationService`` over the database and document storage configured in ``settings``."""
    return NavigationService(create_document_service(settings), BlockRepository(create_db_engine(settings)))
