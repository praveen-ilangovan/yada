"""Fundamental Embedding Units (FEUs): the pieces of a document's text that are embedded.

An FEU is derived from a document's blocks, and leaves the blocks unchanged. A document's FEUs
are generated once, when it is ingested, by one ``UnitConfig`` (the rules, the token budget and
how tokens are counted), and stored with it (``UnitService``, ``UnitRepository``): embedding and
retrieval use the stored units, never generating them again. Its ``text`` is what is embedded:
consecutive section headings and body text of one section, in reading order, joined by
``BLOCK_SEPARATOR``.

Built from the blocks in reading order (``DocumentService.walk``), each with its projected
text (see ``projection``):

- **Headings are content, once.** A section's heading is in exactly one unit, the first of
  the section's content, like any body text; nothing is repeated, so no unit is prefixed
  with its ancestors' headings. A heading with no text is not content.
- **Scope.** Every unit holds the content of one section, its *scope*: the section's heading
  and the body blocks directly in it (the document's top level, before any heading). A
  section's start ends the unit before it, unless that unit holds only headings and the new
  section is directly inside the last of them: a heading with no content of its own leads
  into its first subsection's content (``3 BERT`` + ``3.1 Pre-training`` + its first text).
  So a unit never crosses a section boundary: it never leaves a section, and enters one
  only from a parent's heading.
- **Packing:** content of one scope is packed, in order, while the unit's text fits the
  token budget. A block that is not projected (a table, image, code block, ...) ends the
  unit before it. A body block with no text is skipped without ending a unit.
- **Tables** with a representation (``tables``) have FEUs of their own, in place: the unit
  before the table is closed, and the table's FEUs follow it. A table is one FEU if its
  representation fits the budget; otherwise its connected row groups, then its rows, are
  packed in order while they fit; a row too large for a unit is cut between cells, and a
  cell too large by the splitting below. A table without rows (PDF) is split as text.
  Their spans are of the block's stored content: a whole table's, its rows' (first to last)
  for rows, the row's for a piece of a row (several FEUs may share one), the piece's for text.
- **Splitting:** a block too large for a unit of its own is split at the most natural
  boundary: blank lines, then line breaks that end a sentence or start a list item, then
  sentences, then any line break, then whitespace, then (for a single word longer than the
  budget) characters. Its pieces pack like whole blocks: the first fills what room the unit
  before it has, and the last stays open for the content after it. A piece joins a unit
  that already holds content only if it ends at a sentence or a more natural boundary; a
  cut at a word or character starts a unit of its own. A heading whose following text does
  not fit beside it keeps that text's first sentences rather than standing alone.

Metadata: each unit has an opaque, random ``id`` (``new_id``: identity is independent of
provenance), its ``document_id`` and its ``position`` in document order, and records the
spans of the blocks' projected text it is made of (joining their text with
``BLOCK_SEPARATOR`` gives its text exactly; pieces of a split block lose only the whitespace
between them; a table FEU's spans are of the stored content instead, above), each with the
source pages its text is on where the format has pages, and the section ancestry of its
scope. Everything else about its blocks (types, parents, siblings, source locations) is in
their ``Block`` s, reached through the spans' block IDs: the unit does not copy the
document's structure.

Tokens are counted by a ``TokenCounter``; ``approximate_tokens`` is a model-free estimate
until an embedding model (and its tokenizer) is chosen. Building is deterministic apart from
IDs: the same blocks, texts, tables, budget and counter give the same units, with new IDs.
"""

import math
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any

from yada.ids import BlockId, DocumentId, UnitId, new_id
from yada.models import Block, BlockType
from yada.projection import PageRange
from yada.tables import TableRepresentation

TokenCounter = Callable[[str], int]

DEFAULT_BUDGET = 512
"""The default token budget of a unit."""

RULES_VERSION = "0.2"
"""The version of the rules units are built by (this module's docstring). Recorded with
embeddings, so vectors of units built by other rules are never mixed with them."""

BLOCK_SEPARATOR = "\n\n"
"""Between the texts of a unit's spans."""


def approximate_tokens(text: str) -> int:
    """An estimate of ``text``'s length in tokens: one per four characters, rounded up.

    Close to subword tokenizers for English prose; it underestimates dense non-English or
    symbol-heavy text. Replace it with the embedding model's tokenizer once one is chosen.
    """
    return math.ceil(len(text) / 4)


class UnitKind(StrEnum):
    """How a unit was made from its blocks."""

    BLOCK = "block"
    """One whole block."""
    PACKED = "packed"
    """Several whole, consecutive blocks."""
    SPLIT = "split"
    """Part of a block that was too large for a unit, alone or packed with other content."""

    # A table FEU is ``BLOCK`` (the whole table) or ``SPLIT`` (a part); its knowledge type is its block's type.


@dataclass(frozen=True, slots=True)
class SourceSpan:
    """A range of one block's projected text, ``text[start:end]`` (of its stored content, for a table), and the
    source pages it is on."""

    block_id: BlockId
    start: int
    end: int
    pages: tuple[int, ...] = ()
    """The 0-based source pages (as in ``source_location``) the range's text comes from, in
    order; ``()`` where the format has no pages (Markdown, DOCX)."""


@dataclass(frozen=True, slots=True)
class EmbeddingUnit:
    """One FEU: its text, its identity and where it comes from."""

    id: UnitId
    """Opaque and random (``new_id``); not derived from the document, spans, text or position."""
    document_id: DocumentId
    position: int
    """0-based, in document order among the document's units."""
    text: str
    """What is embedded."""
    spans: tuple[SourceSpan, ...]
    """The block text the unit's text is made of, in order, joined by ``BLOCK_SEPARATOR``."""
    section_ids: tuple[BlockId, ...]
    """The unit's scope and the sections containing it, outermost first (the scope last);
    empty for content before any heading. Navigation only: no heading text is added."""
    kind: UnitKind
    tokens: int
    """The token count of ``text``."""

    @property
    def block_ids(self) -> tuple[BlockId, ...]:
        """The blocks contributing to the unit, in order (each once)."""
        return tuple(dict.fromkeys(span.block_id for span in self.spans))

    @property
    def pages(self) -> tuple[int, ...]:
        """The 0-based source pages the unit's text is on, in order; ``()`` where there are none."""
        return tuple(sorted({page for span in self.spans for page in span.pages}))


@dataclass(frozen=True, slots=True)
class UnitConfig:
    """How a document's FEUs are generated. Independent of any embedding model."""

    rules: str = RULES_VERSION
    """The version of the rules the units are built by (``RULES_VERSION``)."""
    token_budget: int = DEFAULT_BUDGET
    token_counter: str = "approximate_tokens"
    """The name of the function the budget is counted with."""
    table_strategy: str | None = None
    """The representation the document's tables are indexed by (``tables.MARKDOWN``, ...); ``None`` when none is
    (by rules before "0.2", or for a format without one)."""
    table_converter: str | None = None
    """The converter and version that made the table representation, where one did (e.g. ``docling-slim 2.154.0``)."""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "UnitConfig":
        """The config ``to_dict`` gave ``data`` for. Raises ``ValueError`` if ``data`` is not one."""
        try:
            strategy, converter = data.get("table_strategy"), data.get("table_converter")
            return cls(
                str(data["rules"]),
                int(data["token_budget"]),
                str(data["token_counter"]),
                None if strategy is None else str(strategy),
                None if converter is None else str(converter),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"not a unit config: {error!r}") from error


@dataclass(frozen=True, slots=True)
class DocumentUnits:
    """A document's FEUs, in position order, and the config they were generated by."""

    document_id: DocumentId
    config: UnitConfig
    units: tuple[EmbeddingUnit, ...]


def build_units(
    blocks: Iterable[tuple[Block, str | None]],
    budget: int = DEFAULT_BUDGET,
    count_tokens: TokenCounter = approximate_tokens,
    pages: Mapping[BlockId, Sequence[PageRange]] | None = None,
    tables: Mapping[BlockId, TableRepresentation] | None = None,
) -> list[EmbeddingUnit]:
    """The FEUs of one document's ``blocks``, in reading order, for a token ``budget``.

    ``blocks`` are all the document's blocks in reading order (as ``DocumentService.walk``
    gives them), each with its projected text, or ``None`` if it is not projected (not content
    an FEU holds, which ends the unit before it). ``pages`` are the projected texts' page
    ranges, for blocks that have them (for a table, its stored content's). ``tables`` are the
    representations of the table blocks to index. Every unit fits the budget. Raises ``ValueError`` if the
    blocks are from more than one document.
    """
    if budget < 1:
        raise ValueError(f"the token budget must be positive, not {budget}")
    builder = _Builder(budget, count_tokens, pages or {})
    ancestry: dict[BlockId, tuple[BlockId, ...]] = {}
    for block, text in blocks:
        if builder.document_id is None:
            builder.document_id = block.document_id
        elif block.document_id != builder.document_id:
            raise ValueError(f"block {block.id!r} is not in document {builder.document_id!r}")
        if block.type is BlockType.SECTION:
            parent = ancestry.get(block.parent_id, ()) if block.parent_id is not None else ()
            ancestry[block.id] = (*parent, block.id)
            heading = text if text and text.strip() else None
            leads_in = builder.scoped and builder.headings_only and builder.scope == block.parent_id
            if not leads_in or (heading is not None and not builder.fits(heading.strip())):
                builder.flush()  # with the scope it had: the new heading is not added to it
            builder.enter(ancestry[block.id])
            if heading is not None:
                builder.add(block.id, heading, heading=True)
        elif block.type is BlockType.BODY and text is not None:
            if not text.strip():
                continue  # no content: skipped, not a barrier
            if not builder.scoped or builder.scope != block.parent_id:
                builder.flush()
                parent = ancestry.get(block.parent_id, ()) if block.parent_id is not None else ()
                builder.enter(parent)
            builder.add(block.id, text, heading=False)
        elif tables is not None and block.id in tables:
            builder.flush()
            parent = ancestry.get(block.parent_id, ()) if block.parent_id is not None else ()
            builder.add_table(block.id, tables[block.id], parent)
        else:
            builder.flush()  # not projected: a barrier
    builder.flush()
    return builder.units


class _Builder:
    """Collects the open unit's parts and closes units."""

    def __init__(self, budget: int, count_tokens: TokenCounter, pages: Mapping[BlockId, Sequence[PageRange]]) -> None:
        self.budget = budget
        self.count_tokens = count_tokens
        self.pages = pages
        self.document_id: DocumentId | None = None
        self.units: list[EmbeddingUnit] = []
        self.parts: list[tuple[BlockId, str, int, int]] = []  # block, its text, start, end
        self.headings_only = True  # the open unit holds no body text (perhaps nothing)
        self.section_ids: tuple[BlockId, ...] = ()
        self.scoped = False  # whether the open unit's scope is set (since the last flush)

    @property
    def scope(self) -> BlockId | None:
        return self.section_ids[-1] if self.section_ids else None

    def enter(self, section_ids: tuple[BlockId, ...]) -> None:
        """Make ``section_ids[-1]`` (or the top level) the open unit's scope."""
        self.section_ids, self.scoped = section_ids, True

    def fits(self, extra: str) -> bool:
        return self.count_tokens(BLOCK_SEPARATOR.join([*(t[s:e] for _, t, s, e in self.parts), extra])) <= self.budget

    def flush(self) -> None:
        if self.parts:
            text = BLOCK_SEPARATOR.join(t[s:e] for _, t, s, e in self.parts)
            spans = tuple(SourceSpan(b, s, e, self._pages(b, s, e)) for b, _, s, e in self.parts)
            whole = all((s, e) == _trim(t, 0, len(t)) for _, t, s, e in self.parts)
            kind = UnitKind.SPLIT if not whole else UnitKind.PACKED if len(spans) > 1 else UnitKind.BLOCK
            assert self.document_id is not None  # set by the first block, before any part
            unit = EmbeddingUnit(
                new_id(),
                self.document_id,
                len(self.units),
                text,
                spans,
                self.section_ids,
                kind,
                self.count_tokens(text),
            )
            self.units.append(unit)
        self.parts, self.headings_only, self.scoped = [], True, False

    def add_table(self, block_id: BlockId, table: TableRepresentation, section_ids: tuple[BlockId, ...]) -> None:
        """Add the FEUs of table ``block_id`` in ``section_ids``' scope, by its representation ``table``."""
        text = table.text
        offset = table.source[0]

        def fits(start: int, end: int) -> bool:
            a, b = _trim(text, start, end)
            return self.count_tokens(text[a:b]) <= self.budget

        def emit(unit_text: str, source: tuple[int, int], kind: UnitKind) -> None:
            assert self.document_id is not None
            span = SourceSpan(block_id, source[0], source[1], self._pages(block_id, *source))
            self.units.append(
                EmbeddingUnit(
                    new_id(),
                    self.document_id,
                    len(self.units),
                    unit_text,
                    (span,),
                    section_ids,
                    kind,
                    self.count_tokens(unit_text),
                )
            )

        def split(start: int, end: int, boundaries: Sequence[int], source: tuple[int, int] | None) -> None:
            """``text[start:end]`` in pieces cut at ``boundaries`` (the longest that fits), and inside a stretch
            between two of them too large for a unit by the text boundaries; each piece's span is ``source``, or
            the piece's own range when ``None``."""
            ends = [*(b for b in boundaries if start < b < end), end]
            while start < end:
                cut: int | None = None
                for candidate in ends:
                    if candidate <= start:
                        continue
                    if not fits(start, candidate):
                        break
                    cut = candidate
                if cut is None:
                    stretch = next(e for e in ends if e > start)
                    cut = _prefix(text, start, stretch, fits, len(_BOUNDARIES))
                    assert cut is not None
                a, b = _trim(text, start, cut)
                if a < b:
                    emit(text[a:b], source or (offset + a, offset + b), UnitKind.SPLIT)
                start = _trim(text, cut, end)[0]

        if not text:
            return
        if fits(0, len(text)):
            emit(text, table.source, UnitKind.BLOCK)
            return
        if not table.rows:
            split(0, len(text), (), None)
            return
        rows = table.rows

        def joined(first: int, last: int) -> str:
            return table.prefix + text[rows[first].start : rows[last].end] + table.suffix

        def fit(first: int, last: int) -> bool:
            return self.count_tokens(joined(first, last)) <= self.budget

        atoms: list[tuple[int, int]] = []
        for first, last in table.groups:
            atoms.extend([(first, last)] if fit(first, last) else ((i, i) for i in range(first, last + 1)))
        packed: tuple[int, int] | None = None

        def close() -> None:
            if packed is not None:
                first, last = packed
                emit(joined(first, last), (rows[first].source[0], rows[last].source[1]), UnitKind.SPLIT)

        for first, last in atoms:
            if packed is not None and fit(packed[0], last):
                packed = (packed[0], last)
                continue
            close()
            packed = None
            if fit(first, last):
                packed = (first, last)
            else:  # one row, too large for a unit: cut between its cells
                row = rows[first]
                split(row.start, row.end, row.cuts, row.source)
        close()

    def _pages(self, block_id: BlockId, start: int, end: int) -> tuple[int, ...]:
        """The pages of ``block_id``'s text ``[start:end]``, in order, each once."""
        found = (r.page for r in self.pages.get(block_id, ()) if r.start < end and r.end > start)
        return tuple(dict.fromkeys(found))

    def add(self, block_id: BlockId, text: str, *, heading: bool) -> None:
        """Add ``block_id``'s ``text`` to the open unit, closing units and splitting it as needed."""

        def append(start: int, end: int) -> None:
            self.parts.append((block_id, text, start, end))
            self.headings_only &= heading

        def reopen() -> None:  # a new unit in the same scope
            section_ids = self.section_ids
            self.flush()
            self.enter(section_ids)

        start, end = _trim(text, 0, len(text))
        if self.fits(text[start:end]):
            append(start, end)
            return
        alone = self.count_tokens(text[start:end]) <= self.budget
        if alone and (heading or not self.headings_only):
            reopen()  # fits a unit of its own: not split (body text is split only to keep a heading company)
            append(start, end)
            return
        while start < end:  # split: too large for a unit, or would leave headings alone
            if self.parts:
                cut = _prefix(text, start, end, lambda s, e: self.fits(text[s:e]), _SENTENCE)
                if cut is not None:
                    append(start, cut)
                    start = _trim(text, cut, end)[0]
                reopen()
                continue
            if self.fits(text[start:end]):
                append(start, end)  # the last piece: left open for what follows
                return
            cut = _prefix(text, start, end, lambda s, e: self.fits(text[s:e]), len(_BOUNDARIES))
            assert cut is not None  # alone, a cut always fits (one character at least)
            append(start, cut)
            start = _trim(text, cut, end)[0]
            reopen()


# --- splitting ------------------------------------------------------------------------

# Boundaries from most to least natural; each pattern's "sep" (or "sep2") group is the text between pieces.
_LIST_ITEM = r"(?:[-*+]|\d{1,9}[.)])[ \t]"
_CLOSING = "\"')\\]\u201d\u2019"  # quotes and brackets that may follow a sentence's end
_OPENING = "\"'(\\[\u201c\u2018"  # ... or open the next sentence
_BOUNDARIES = (
    re.compile(r"(?P<sep>\n[ \t]*\n\s*)"),  # blank lines
    re.compile(  # a line break after a sentence (or a colon/semicolon), or before a list item, quote or table row
        rf"(?:(?<=[.!?:;])|(?<=[.!?][{_CLOSING}]))(?P<sep>[ \t]*\n\s*)"
        rf"|(?P<sep2>\n\s*)(?=[ \t]*(?:{_LIST_ITEM}|>|\|))"
    ),
    re.compile(rf"[.!?\u2026][{_CLOSING}]*(?P<sep>\s+)(?=[{_OPENING}]?[A-Z0-9])"),  # sentences
    re.compile(r"(?P<sep>\n\s*)"),  # any line break
    re.compile(r"(?P<sep>\s+)"),  # words
)
_SENTENCE = 3
"""How many of ``_BOUNDARIES`` end a piece at a sentence or a more natural boundary."""


def _prefix(text: str, start: int, end: int, fits: Callable[[int, int], bool], levels: int) -> int | None:
    """Where to end the longest piece starting at ``start`` that fits, cutting at the most natural of
    the first ``levels`` boundaries (and at a character if ``levels`` takes them all); ``None`` if none fits."""
    for boundary in _BOUNDARIES[:levels]:
        best: int | None = None
        for match in boundary.finditer(text, start, end):
            group = "sep" if match.group("sep") is not None else "sep2"  # only _BOUNDARIES[1] has "sep2"
            cut = _trim(text, start, match.start(group))[1]
            if cut <= start:
                continue
            if not fits(start, cut):
                break  # fitting is monotonic: no later cut fits either
            best = cut
        if best is not None:
            return best
    if levels < len(_BOUNDARIES):
        return None
    low, high = start + 1, end  # a character cut: the longest that fits, at least one character
    while low < high:
        middle = (low + high + 1) // 2
        if fits(start, middle):
            low = middle
        else:
            high = middle - 1
    return low


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end
