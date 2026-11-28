"""Content coverage: how much of a document, or of one of its sections, has been presented to the model.

Coverage is measured in content blocks: every block that is not a section (body text, tables, images, code,
furniture...); a section's own content is only its heading. Given what was presented
(``InvestigationMemory.shown``: each block presented, completely or partially, whichever tool presented it), each
content block is:

- **covered**: its complete content was presented;
- **partially covered**: some of its content was presented;
- **uncovered**: none of it was presented;
- **unavailable**: YADA cannot retrieve content of its type from its document's format (the parser does not declare
  it ``retrievable``), so it can never be presented. Reported apart, never covered.

Whether a block is complete is the tools' conservative judgement when they present it; nothing here reads content.
Coverage uses only stored block records: a document's totals come from its block counts by type (one query for all
the documents asked about), and a document's or section's breakdown from its block tree (``DocumentService.walk``,
read on request and kept). For a document or a section's subtree, it reports:

- the totals of each state;
- each section one level down (the scope's subsections, or a document's top-level sections) with its own totals;
- the stretches not covered: runs of consecutive content blocks, in reading order, partially covered or
  uncovered, each with its first and last block, its totals and its pages. Unavailable blocks and section
  headings neither belong to a stretch nor end one.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from yada.database import create_db_engine
from yada.ids import BlockId, DocumentId
from yada.investigation import Extent
from yada.models import Block, BlockType, Document, FileType
from yada.parsers import retrievable_block_types
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.services.document_service import DocumentService, create_document_service
from yada.settings import Settings

Shown = Mapping[BlockId, Extent]
"""Each block presented, with how much of it was."""


class State(StrEnum):
    """How much of one content block has been presented to the model."""

    COVERED = "covered"
    PARTIAL = "partially covered"
    UNCOVERED = "uncovered"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class Tally:
    """Content blocks, by state."""

    covered: int = 0
    partial: int = 0
    uncovered: int = 0
    unavailable: int = 0

    @property
    def total(self) -> int:
        return self.covered + self.partial + self.uncovered + self.unavailable

    @property
    def untouched(self) -> bool:
        """Nothing of it has been presented."""
        return self.covered == 0 and self.partial == 0

    def __add__(self, other: "Tally") -> "Tally":
        return Tally(
            self.covered + other.covered,
            self.partial + other.partial,
            self.uncovered + other.uncovered,
            self.unavailable + other.unavailable,
        )


@dataclass(frozen=True, slots=True)
class SectionCoverage:
    section: Block
    tally: Tally
    pages: tuple[int, int] | None
    """The first and last 0-based page of the section, where the format has pages."""


@dataclass(frozen=True, slots=True)
class Stretch:
    """Consecutive content blocks, in reading order, none covered (unavailable ones left out)."""

    first: Block
    last: Block
    tally: Tally
    pages: tuple[int, int] | None


@dataclass(frozen=True, slots=True)
class Coverage:
    document: Document
    scope: Block | None
    """The section reported on, or ``None`` for the whole document."""
    tally: Tally
    sections: tuple[SectionCoverage, ...]
    """The sections one level down from the scope, in reading order."""
    stretches: tuple[Stretch, ...]
    """The scope's stretches not covered, in reading order."""


@dataclass(frozen=True, slots=True)
class _Structure:
    """A document's blocks in reading order, each block's depth, its nearest enclosing section, and the block types
    whose content can be retrieved."""

    blocks: tuple[Block, ...]
    index: dict[BlockId, int]
    depths: tuple[int, ...]
    enclosing: tuple[BlockId | None, ...]
    retrievable: frozenset[BlockType]


class CoverageService:
    """Measures what was presented of documents against their stored blocks."""

    def __init__(self, documents: DocumentService, blocks: BlockRepository) -> None:
        self._documents = documents
        self._blocks = blocks
        self._file_types: dict[DocumentId, FileType] = {}
        self._structures: dict[DocumentId, _Structure] = {}

    def tallies(self, shown: Mapping[DocumentId, Shown]) -> dict[DocumentId, Tally]:
        """Each document's totals, given what was ``shown`` of it: from its block counts by type, and the types of
        the blocks presented (a section's heading, presented with an FEU, is not content). Raises
        ``DocumentNotFoundError``."""
        counts = self._blocks.type_counts(list(shown))
        presented = [block_id for blocks in shown.values() for block_id in blocks]
        types = {block_id: block.type for block_id, block in self._blocks.get_many(presented).items()}
        tallies = {}
        for document_id, extents in shown.items():
            by_type = counts.get(document_id, {})
            retrievable = self._retrievable(document_id)
            content = sum(n for t, n in by_type.items() if t is not BlockType.SECTION)
            unavailable = sum(n for t, n in by_type.items() if t is not BlockType.SECTION and t not in retrievable)
            states = [
                State.COVERED if extent is Extent.COMPLETE else State.PARTIAL
                for block_id, extent in extents.items()
                if (kind := types.get(block_id)) is not None and kind is not BlockType.SECTION and kind in retrievable
            ]
            covered, partial = states.count(State.COVERED), states.count(State.PARTIAL)
            tallies[document_id] = Tally(covered, partial, content - unavailable - covered - partial, unavailable)
        return tallies

    def state(self, document_id: DocumentId, block_id: BlockId, shown: Shown) -> State:
        """The state of block ``block_id`` of the document, given what was ``shown``. Raises ``BlockNotFoundError``
        or ``DocumentNotFoundError``."""
        block = self._blocks.get(block_id)
        return _state(block, self._retrievable(document_id), shown)

    def coverage(self, document_id: DocumentId, shown: Shown, section_id: BlockId | None = None) -> Coverage:
        """The coverage of document ``document_id``, or of section ``section_id``'s subtree in it, given what was
        ``shown``. Raises ``DocumentNotFoundError``, or ``BlockNotFoundError`` if ``section_id`` is not a section of
        the document."""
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
        retrievable = structure.retrievable
        sections = []
        for offset, block in enumerate(within):
            at = start + offset
            if (
                block.type is BlockType.SECTION
                and block is not scope
                and structure.enclosing[at] == (scope.id if scope else None)
            ):
                subtree = structure.blocks[at : _subtree_end(structure, at)]
                sections.append(SectionCoverage(block, _tally(subtree, retrievable, shown), _pages(subtree)))
        return Coverage(
            document,
            scope,
            _tally(within, retrievable, shown),
            tuple(sections),
            _stretches(within, retrievable, shown),
        )

    def _retrievable(self, document_id: DocumentId) -> frozenset[BlockType]:
        if document_id not in self._file_types:
            self._file_types[document_id] = self._documents.get_document(document_id).file_type
        return retrievable_block_types(self._file_types[document_id])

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
            self._structures[document_id] = _Structure(
                blocks, index, tuple(depths), tuple(enclosing), self._retrievable(document_id)
            )
        return self._structures[document_id]


def _state(block: Block, retrievable: frozenset[BlockType], shown: Shown) -> State:
    if block.type not in retrievable:
        return State.UNAVAILABLE
    extent = shown.get(block.id)
    if extent is None:
        return State.UNCOVERED
    return State.COVERED if extent is Extent.COMPLETE else State.PARTIAL


def _subtree_end(structure: _Structure, at: int) -> int:
    """The index past block ``at``'s descendants (a subtree is contiguous in reading order)."""
    depth = structure.depths[at]
    end = at + 1
    while end < len(structure.blocks) and structure.depths[end] > depth:
        end += 1
    return end


def _count(states: Sequence[State]) -> Tally:
    return Tally(
        states.count(State.COVERED),
        states.count(State.PARTIAL),
        states.count(State.UNCOVERED),
        states.count(State.UNAVAILABLE),
    )


def _tally(blocks: Sequence[Block], retrievable: frozenset[BlockType], shown: Shown) -> Tally:
    return _count([_state(b, retrievable, shown) for b in blocks if b.type is not BlockType.SECTION])


def _stretches(blocks: Sequence[Block], retrievable: frozenset[BlockType], shown: Shown) -> tuple[Stretch, ...]:
    stretches: list[Stretch] = []
    run: list[Block] = []
    states: list[State] = []

    def close() -> None:
        if run:
            stretches.append(Stretch(run[0], run[-1], _count(states), _pages(run)))
            run.clear()
            states.clear()

    for block in blocks:
        if block.type is BlockType.SECTION:
            continue
        state = _state(block, retrievable, shown)
        if state is State.COVERED:
            close()
        elif state is not State.UNAVAILABLE:
            run.append(block)
            states.append(state)
    close()
    return tuple(stretches)


def _pages(blocks: Sequence[Block]) -> tuple[int, int] | None:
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
    return CoverageService(create_document_service(settings), BlockRepository(create_db_engine(settings)))
