"""Content coverage: how much of a document, or of one of its sections, has reached the model, and what has not.

Coverage is measured in content blocks: every block that is not a section (body text, tables, images, code,
furniture...); a section's own content is only its heading. Given what was shown
(``InvestigationMemory.shown``: for each block, the ranges of its characters that reached the model, whichever
tool showed them), each content block is:

- **covered**: the ranges span its whole content;
- **partially covered**: some of its content was shown, not all;
- **uncovered**: none of its content was shown;
- **unavailable**: it has no content that can be shown to the model (YADA cannot retrieve it, or it is empty),
  so it can never be covered.

A block's content is what a ``text`` read shows of it (``ReadingService.texts``), and its length is measured in
the same characters as the spans. For a document, or a section's subtree, it reports:

- the totals of each state;
- each section one level down (the scope's subsections, or a document's top-level sections) with its own totals;
- the stretches not covered: runs of consecutive content blocks, in reading order, partially covered or
  uncovered, each with its first and last block, its totals and its pages. Unavailable blocks and section
  headings neither belong to a stretch nor end one.

The block hierarchy (``DocumentService.walk``) and each block's content length are read once per document and kept.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from yada.exceptions import YadaException
from yada.ids import BlockId, DocumentId
from yada.investigation import Range, covers
from yada.models import Block, BlockType, Document
from yada.repositories.block_repository import BlockNotFoundError
from yada.services.document_service import DocumentService, create_document_service
from yada.services.reading_service import ReadingService, create_reading_service
from yada.settings import Settings

Shown = Mapping[BlockId, tuple[Range, ...]]
"""For each block shown, the merged ranges of its characters that were shown."""


class State(StrEnum):
    """How much of one content block has reached the model."""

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
        """Nothing of it has reached the model."""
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
    """A document's blocks in reading order, each block's depth, its nearest enclosing section, and each content
    block's content length (0: unavailable)."""

    blocks: tuple[Block, ...]
    index: dict[BlockId, int]
    depths: tuple[int, ...]
    enclosing: tuple[BlockId | None, ...]
    lengths: dict[BlockId, int]


class CoverageService:
    """Measures what was shown of documents against their content."""

    def __init__(self, documents: DocumentService, reading: ReadingService) -> None:
        self._documents = documents
        self._reading = reading
        self._structures: dict[DocumentId, _Structure] = {}

    def state(self, document_id: DocumentId, block_id: BlockId, shown: Shown) -> State:
        """The state of block ``block_id`` of the document, given what was ``shown``. Raises
        ``DocumentNotFoundError``."""
        return _state(self._structure(document_id).lengths.get(block_id, 0), shown.get(block_id))

    def tally(self, document_id: DocumentId, shown: Shown) -> Tally:
        """The whole document's totals. Raises ``DocumentNotFoundError``."""
        structure = self._structure(document_id)
        return _tally(structure.blocks, structure.lengths, shown)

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
        lengths = structure.lengths
        sections = []
        for offset, block in enumerate(within):
            at = start + offset
            if (
                block.type is BlockType.SECTION
                and block is not scope
                and structure.enclosing[at] == (scope.id if scope else None)
            ):
                subtree = structure.blocks[at : _subtree_end(structure, at)]
                sections.append(SectionCoverage(block, _tally(subtree, lengths, shown), _pages(subtree)))
        return Coverage(
            document, scope, _tally(within, lengths, shown), tuple(sections), _stretches(within, lengths, shown)
        )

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
            lengths = self._lengths([b for b in blocks if b.type is not BlockType.SECTION])
            self._structures[document_id] = _Structure(blocks, index, tuple(depths), tuple(enclosing), lengths)
        return self._structures[document_id]

    def _lengths(self, blocks: list[Block]) -> dict[BlockId, int]:
        """Each content block's content length as a ``text`` read shows it; 0 for one with none to show (its
        content cannot be retrieved, is empty, or cannot be made readable)."""
        if not blocks:
            return {}
        try:
            texts = self._reading.texts(blocks)
        except YadaException:  # one block failing fails the batch: measure each alone
            texts = []
            for block in blocks:
                try:
                    texts.extend(self._reading.texts([block]))
                except YadaException:
                    texts.append(None)
        return {block.id: (len(text) if text is not None else 0) for block, text in zip(blocks, texts, strict=True)}


def _state(length: int, ranges: tuple[Range, ...] | None) -> State:
    if length == 0:
        return State.UNAVAILABLE
    if ranges is None:
        return State.UNCOVERED
    return State.COVERED if covers(ranges, length) else State.PARTIAL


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


def _tally(blocks: Sequence[Block], lengths: Mapping[BlockId, int], shown: Shown) -> Tally:
    return _count([_state(lengths.get(b.id, 0), shown.get(b.id)) for b in blocks if b.type is not BlockType.SECTION])


def _stretches(blocks: Sequence[Block], lengths: Mapping[BlockId, int], shown: Shown) -> tuple[Stretch, ...]:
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
        state = _state(lengths.get(block.id, 0), shown.get(block.id))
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
    return CoverageService(create_document_service(settings), create_reading_service(settings))
