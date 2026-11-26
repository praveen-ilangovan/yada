"""Reading coverage: how much of a document, or of one of its sections, has been examined, and what remains.

Coverage is measured in content blocks: every block that is not a section (body text, tables, images,
code, furniture...), since a section's own content is only its heading. Given what an investigation
examined (``InvestigationMemory.examined``: each block ``READ`` or only ``GLIMPSED``), it reports for a
document, or for a section's subtree:

- the totals: content blocks, how many were read, and how many more were only glimpsed;
- each section one level down (the scope's subsections, or a document's top-level sections) with its
  own totals, so what is read and what is not can be seen across the structure;
- the unread stretches: runs of consecutive content blocks, in reading order, not read in full, each
  with its first and last block and its pages, so reading can resume exactly where it stopped.

It uses only the stored block hierarchy (``DocumentService.walk``), read once per document and kept,
so a coverage report does not read the documents' content.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from yada.ids import BlockId, DocumentId
from yada.investigation import Exposure
from yada.models import Block, BlockType, Document
from yada.repositories.block_repository import BlockNotFoundError
from yada.services.document_service import DocumentService, create_document_service
from yada.settings import Settings


@dataclass(frozen=True, slots=True)
class Tally:
    """Content blocks, and how many of them were read in full or only glimpsed."""

    total: int = 0
    read: int = 0
    glimpsed: int = 0

    @property
    def unread(self) -> int:
        """Not read in full (glimpsed ones included)."""
        return self.total - self.read

    @property
    def untouched(self) -> bool:
        """Nothing of it was presented at all."""
        return self.read == 0 and self.glimpsed == 0


@dataclass(frozen=True, slots=True)
class SectionCoverage:
    section: Block
    tally: Tally
    pages: tuple[int, int] | None
    """The first and last 0-based page of the section, where the format has pages."""


@dataclass(frozen=True, slots=True)
class UnreadStretch:
    """Consecutive content blocks, in reading order, none read in full."""

    first: Block
    last: Block
    blocks: int
    pages: tuple[int, int] | None


@dataclass(frozen=True, slots=True)
class Coverage:
    document: Document
    scope: Block | None
    """The section reported on, or ``None`` for the whole document."""
    tally: Tally
    sections: tuple[SectionCoverage, ...]
    """The sections one level down from the scope, in reading order."""
    unread: tuple[UnreadStretch, ...]
    """The scope's unread stretches, in reading order."""


@dataclass(frozen=True, slots=True)
class _Structure:
    """A document's blocks in reading order, each block's depth, and each block's nearest enclosing section."""

    blocks: tuple[Block, ...]
    index: dict[BlockId, int]
    depths: tuple[int, ...]
    enclosing: tuple[BlockId | None, ...]


class CoverageService:
    """Measures what was examined of documents against their structure."""

    def __init__(self, documents: DocumentService) -> None:
        self._documents = documents
        self._structures: dict[DocumentId, _Structure] = {}

    def tally(self, document_id: DocumentId, examined: Mapping[BlockId, Exposure]) -> Tally:
        """The whole document's totals. Raises ``DocumentNotFoundError``."""
        structure = self._structure(document_id)
        return _tally(structure.blocks, examined)

    def coverage(
        self, document_id: DocumentId, examined: Mapping[BlockId, Exposure], section_id: BlockId | None = None
    ) -> Coverage:
        """The coverage of document ``document_id``, or of section ``section_id``'s subtree in it, given what
        was ``examined``. Raises ``DocumentNotFoundError``, or ``BlockNotFoundError`` if ``section_id`` is not a
        section of the document."""
        document = self._documents.get_document(document_id)
        structure = self._structure(document.id)
        if section_id is None:
            scope, start, end = None, 0, len(structure.blocks)
        else:
            at = structure.index.get(section_id)
            if at is None or structure.blocks[at].type is not BlockType.SECTION:
                raise BlockNotFoundError(f"{section_id!r} is not a section of document {document.id!r}")
            scope, start, end = structure.blocks[at], at, _subtree_end(structure, at)
        within = structure.blocks[start:end]
        sections = []
        for offset, block in enumerate(within):
            at = start + offset
            if (
                block.type is BlockType.SECTION
                and block is not scope
                and structure.enclosing[at] == (scope.id if scope else None)
            ):
                subtree = structure.blocks[at : _subtree_end(structure, at)]
                sections.append(SectionCoverage(block, _tally(subtree, examined), _pages(subtree)))
        return Coverage(document, scope, _tally(within, examined), tuple(sections), _stretches(within, examined))

    def _structure(self, document_id: DocumentId) -> _Structure:
        if document_id not in self._structures:
            blocks = tuple(self._documents.walk(document_id))
            index = {block.id: i for i, block in enumerate(blocks)}
            depths: list[int] = []
            enclosing: list[BlockId | None] = []
            for block in blocks:
                parent = index.get(block.parent_id) if block.parent_id is not None else None
                depths.append(depths[parent] + 1 if parent is not None else 0)
                if parent is None:
                    enclosing.append(None)
                elif blocks[parent].type is BlockType.SECTION:
                    enclosing.append(blocks[parent].id)
                else:
                    enclosing.append(enclosing[parent])
            self._structures[document_id] = _Structure(blocks, index, tuple(depths), tuple(enclosing))
        return self._structures[document_id]


def _subtree_end(structure: _Structure, at: int) -> int:
    """The index past block ``at``'s descendants (a subtree is contiguous in reading order)."""
    depth = structure.depths[at]
    end = at + 1
    while end < len(structure.blocks) and structure.depths[end] > depth:
        end += 1
    return end


def _tally(blocks: tuple[Block, ...], examined: Mapping[BlockId, Exposure]) -> Tally:
    total = read = glimpsed = 0
    for block in blocks:
        if block.type is BlockType.SECTION:
            continue
        total += 1
        exposure = examined.get(block.id)
        read += exposure is Exposure.READ
        glimpsed += exposure is Exposure.GLIMPSED
    return Tally(total, read, glimpsed)


def _stretches(blocks: tuple[Block, ...], examined: Mapping[BlockId, Exposure]) -> tuple[UnreadStretch, ...]:
    stretches: list[UnreadStretch] = []
    run: list[Block] = []
    for block in (*blocks, None):
        if block is not None and block.type is BlockType.SECTION:
            continue
        if block is not None and examined.get(block.id) is not Exposure.READ:
            run.append(block)
            continue
        if run:
            stretches.append(UnreadStretch(run[0], run[-1], len(run), _pages(tuple(run))))
            run = []
    return tuple(stretches)


def _pages(blocks: tuple[Block, ...]) -> tuple[int, int] | None:
    firsts, lasts = [], []
    for block in blocks:
        location: dict[str, Any] = block.source_location
        first, last = location.get("start_page"), location.get("end_page")
        if isinstance(first, int) and isinstance(last, int):
            firsts.append(first)
            lasts.append(last)
    return (min(firsts), max(lasts)) if firsts else None


def create_coverage_service(settings: Settings) -> CoverageService:
    """A ``CoverageService`` over the database and document storage configured in ``settings``."""
    return CoverageService(create_document_service(settings))
