"""DOCX block content: the block's original WordprocessingML, exactly as stored.

A block's content is the bytes of its elements, cut from its part unchanged: nothing is
interpreted, joined or reformatted, so tracked changes, ``mc:AlternateContent`` branches,
text boxes, fields, run properties and relationship references (``r:id``) are all as they
are in the source, and resolving them is the consumer's choice. By block type:

- **section:** its heading paragraph's ``w:p`` (its body is its descendants' content);
- **body, contents:** from its first top-level ``w:p`` to its last one, with everything
  between them (e.g. empty paragraphs and bookmarks), so possibly several elements;
- **table:** its ``w:tbl``, nested tables included;
- **furniture:** a footnote's ``w:footnote`` or endnote's ``w:endnote``; a header's ``w:hdr``
  or footer's ``w:ftr``.

The media type is ``application/xml-external-parsed-entity`` (RFC 7303: XML that may hold
several top-level elements). ``data`` is bytes in the part's encoding. The fragment's prefixes
are declared outside it, on the elements enclosing it, so ``metadata`` carries
``namespaces``: the declarations in scope where it starts (prefix, ``""`` for the default,
to URI); and ``encoding``: the part's declared encoding, if it declares one.

Each part is read once, through ``reading.PartReader``, so a location's raw paragraph indexes
are counted as the parser counted them, and a block's elements are found by the parser's
structure: top-level paragraphs and tables, notes. A location that does not match an
element boundary (e.g. a block whose paragraphs are in different containers) is reported,
never widened or narrowed.
"""

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, BinaryIO

from yada.content import Content, ContentUnavailableError
from yada.models import Block, BlockType
from yada.parsers import ParseError
from yada.providers.parsers.docx.package import (
    ENDNOTES,
    FOOTER,
    FOOTNOTES,
    HEADER,
    DocxPackage,
    LocatedEvent,
    LocatedXml,
    PackageLimits,
    XmlEvent,
    seekable,
)
from yada.providers.parsers.docx.reading import TBL, P, PartReader
from yada.providers.parsers.docx.styles import W

MEDIA_TYPE = "application/xml-external-parsed-entity"

_NOTES = frozenset({f"{W}footnote", f"{W}endnote"})


@dataclass(slots=True)
class _Open:
    """An open element: where its start tag begins, and the namespaces in scope inside it."""

    start: int
    namespaces: Mapping[str, str]


@dataclass(slots=True)
class _Span:
    """An element of interest: where it starts and ends in the part, and what encloses it."""

    start: int
    parent: _Open | None
    end: int = -1
    last: int = -1  # the last raw paragraph index in it (-1 if it has none)


@dataclass(slots=True)
class _Part:
    located: LocatedXml
    paragraphs: dict[int, _Span] = field(default_factory=dict)  # top-level w:p, by raw index
    ending: dict[int, int] = field(default_factory=dict)  # top-level paragraph by the last raw index in it
    tables: dict[int, _Span] = field(default_factory=dict)  # top-level w:tbl, by its first paragraph
    notes: dict[int, _Span] = field(default_factory=dict)  # w:footnote and w:endnote, by their first paragraph
    root: _Span | None = None


class DocxContentReader:
    """Reads DOCX blocks' original WordprocessingML from the stored document."""

    def __init__(self, limits: PackageLimits | None = None) -> None:
        self._limits = limits or PackageLimits()

    def read(self, stream: BinaryIO, blocks: Sequence[Block]) -> Iterator[Content]:
        ranges = [_range(block) for block in blocks]
        last: dict[str, int] = {}  # the last paragraph needed, by part
        for block, (_, end) in zip(blocks, ranges, strict=True):
            name = block.source_location.get("part", "")
            last[name] = max(last.get(name, -1), end)
        try:
            with seekable(stream) as file, DocxPackage(file, self._limits) as package:
                notes = {n for kind in (FOOTNOTES, ENDNOTES) if (n := package.related_part(kind)) is not None}
                known = {package.document_part, *notes, *package.related_parts(HEADER), *package.related_parts(FOOTER)}
                for block in blocks:  # the parser puts only furniture outside the main document
                    if block.type is not BlockType.FURNITURE and block.source_location["part"] != package.document_part:
                        raise ContentUnavailableError(f"block {block.id!r} is not in {package.document_part!r}")
                parts: dict[str, _Part] = {}
                for name, end in last.items():
                    if name not in known:
                        raise ContentUnavailableError(f"{name!r} is not one of the document's parts")
                    located = LocatedXml(bytearray())
                    parts[name] = _read(package.iter_located_xml(name, located), located, end)
        except ParseError as error:
            raise ContentUnavailableError(f"the stored DOCX cannot be read: {error}") from error
        contents = []
        for block, (first, end) in zip(blocks, ranges, strict=True):
            name = block.source_location["part"]
            part = parts[name]
            start, stop, parent = _span(block, first, end, part, name in notes)
            metadata: dict[str, Any] = {
                "namespaces": dict(parent.namespaces) if parent is not None else {},
                "encoding": part.located.encoding,
            }
            contents.append(Content(block.id, MEDIA_TYPE, bytes(part.located.source[start:stop]), metadata))
        return iter(contents)


def _range(block: Block) -> tuple[int, int]:
    """The raw indexes of the paragraphs a block's content comes from: first and last."""
    location: dict[str, Any] = block.source_location
    if block.type is BlockType.SECTION:
        first = last = location.get("heading_paragraph")
    else:
        first, last = location.get("start_paragraph"), location.get("end_paragraph")
    if not (isinstance(first, int) and isinstance(last, int) and 0 <= first <= last):
        raise ContentUnavailableError(f"block {block.id!r}: location {location!r} is not a paragraph range")
    return first, last


class _Positions:
    """Passes located events on as plain ``XmlEvent`` s, keeping, for the event last passed on, its
    element (as ``_Open``), the element enclosing it, and where an ending element ends."""

    def __init__(self, located: Iterable[LocatedEvent]) -> None:
        self._located = located
        self._stack: list[_Open] = []
        self.element: _Open | None = None
        self.parent: _Open | None = None
        self.end = -1

    def __iter__(self) -> Iterator[XmlEvent]:
        stack = self._stack
        for located in self._located:
            event = located.event
            if event.kind == "start":
                parent = stack[-1] if stack else None
                inherited = parent.namespaces if parent is not None else {}
                namespaces = {**inherited, **located.namespaces} if located.namespaces else inherited
                self.element, self.parent = _Open(located.start, namespaces), parent
                stack.append(self.element)
            elif event.kind == "end":
                self.element = stack.pop()
                self.parent = stack[-1] if stack else None
                self.end = located.end
            yield event


def _read(events: Iterable[LocatedEvent], located: LocatedXml, last: int) -> _Part:
    """Where the part's top-level paragraphs and tables, notes and root are, up to paragraph ``last``."""
    part = _Part(located)
    positions = _Positions(events)
    reader = PartReader(positions)
    table: _Span | None = None
    note: _Span | None = None
    for event in reader:
        name, paragraph = reader.element, reader.paragraph
        if event.kind == "start":
            assert positions.element is not None  # a start event's element is open
            span = _Span(positions.element.start, positions.parent)
            if name == P and paragraph is not None and paragraph.top_level:
                if paragraph.index > last:
                    break  # every paragraph needed has been read
                part.paragraphs[paragraph.index] = span
            elif name == TBL and reader.tables == 1 and not reader.paragraphs:
                table = part.tables[reader.index + 1] = span
            elif name in _NOTES and reader.depth == 2:
                note = part.notes[reader.index + 1] = span
            elif reader.depth == 1:
                part.root = span
        elif event.kind == "end":
            ending: _Span | None = None
            if name == P and paragraph is not None and paragraph.top_level:
                ending = part.paragraphs[paragraph.index]
                part.ending[reader.index] = paragraph.index
            elif name == TBL and reader.tables == 1 and not reader.paragraphs:
                ending, table = table, None
            elif name in _NOTES and reader.depth == 2:
                ending, note = note, None
            elif reader.depth == 1:
                ending = part.root
            if ending is not None:
                ending.end, ending.last = positions.end, reader.index
    return part


def _span(block: Block, first: int, last: int, part: _Part, in_notes: bool) -> tuple[int, int, _Open | None]:
    """Where the block's elements start and end in its part, and the element enclosing them."""

    def unavailable(what: str) -> ContentUnavailableError:
        return ContentUnavailableError(f"block {block.id!r}: {what}")

    if block.type is BlockType.TABLE:
        found = part.tables.get(first)
        if found is None or found.last != last:
            raise unavailable(f"no top-level table holds exactly paragraphs {first}-{last}")
        return found.start, found.end, found.parent
    if block.type is BlockType.FURNITURE:
        found = part.notes.get(first) if in_notes else part.root if first == 0 else None
        if found is None or found.last != last:
            raise unavailable(f"no note or header/footer holds exactly paragraphs {first}-{last}")
        return found.start, found.end, found.parent
    opening = part.paragraphs.get(first)
    if opening is None or opening.end < 0:
        raise unavailable(f"paragraph {first} is not a top-level paragraph")
    if block.type is BlockType.SECTION:
        return opening.start, opening.end, opening.parent
    closing_index = part.ending.get(last)
    if closing_index is None:
        raise unavailable(f"no top-level paragraph ends with paragraph {last}")
    closing = part.paragraphs[closing_index]
    if closing.parent is not opening.parent:
        raise unavailable(f"paragraphs {first} and {closing_index} are in different elements")
    return opening.start, closing.end, opening.parent
