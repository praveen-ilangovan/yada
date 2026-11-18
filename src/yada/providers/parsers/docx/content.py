"""DOCX block content: a heading's or a body block's visible text, as ``text/plain``.

The main document part is read through ``reading.PartReader``, so the text follows the
parser's interpretation: tracked changes read as accepted, ``mc:Fallback`` read and
``mc:Choice`` skipped, and a text box belonging to the paragraph anchoring it.

A paragraph's visible text (the ``yada_research`` scanner's rules, plus equations):

- ``w:t`` text, including hyperlinks and displayed field results; field instructions are not text;
- ``w:tab`` and ``w:ptab``: a tab; ``w:cr``, and ``w:br`` without a type or of type
  ``textWrapping``: a newline; page and column breaks add nothing;
- ``w:noBreakHyphen``: U+2011; ``w:softHyphen``: U+00AD;
- ``w:sym``: its character, unless it is in the Private Use Area (a font-specific glyph);
- equations: their ``m:t`` text (the parser counts an equation as text);
- hidden (``w:vanish``) text is included, as the parser counts it.

A section's content is its heading paragraph's text, empty if it has none. A body block's
is the text of each top-level paragraph in its range, one per line, without the empty ones.
A paragraph's text boxes follow its own text, one paragraph per line. List numbers and
bullets generated from numbering definitions are not text and are left out.
"""

from collections.abc import Iterable, Iterator, Sequence
from typing import Any, BinaryIO

from yada.content import Content, ContentUnavailableError
from yada.models import Block, BlockType
from yada.parsers import ParseError
from yada.providers.parsers.docx.package import DocxPackage, PackageLimits, XmlEvent, seekable
from yada.providers.parsers.docx.reading import P, PartReader
from yada.providers.parsers.docx.styles import W

MEDIA_TYPE = "text/plain"

_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_TEXT = frozenset({f"{W}t", f"{_M}t"})
_CHARACTERS = {
    f"{W}tab": "\t",
    f"{W}ptab": "\t",
    f"{W}cr": "\n",
    f"{W}noBreakHyphen": chr(0x2011),  # non-breaking hyphen
    f"{W}softHyphen": chr(0x00AD),  # soft hyphen
}
_BR, _SYM = f"{W}br", f"{W}sym"
_PRIVATE_USE = range(0xE000, 0xF900)

_Paragraphs = dict[int, dict[int, list[str]]]
"""Top-level paragraph index → the text pieces of it and of each paragraph inside it, by index."""


class DocxContentReader:
    """Reads DOCX section headings' and body blocks' text from the original document."""

    def __init__(self, limits: PackageLimits | None = None) -> None:
        self._limits = limits or PackageLimits()

    def read(self, stream: BinaryIO, blocks: Sequence[Block]) -> Iterator[Content]:
        ranges = [_range(block) for block in blocks]
        wanted: set[int] = set()
        for first, last in ranges:
            wanted.update(range(first, last + 1))
        try:
            with seekable(stream) as file, DocxPackage(file, self._limits) as package:
                for block in blocks:
                    if block.source_location.get("part") != package.document_part:
                        raise ContentUnavailableError(f"block {block.id!r} is not in {package.document_part!r}")
                found = _read(package.iter_xml(package.document_part), wanted, max(wanted, default=-1))
        except ParseError as error:
            raise ContentUnavailableError(f"the stored DOCX cannot be read: {error}") from error
        contents = [
            Content(block.id, MEDIA_TYPE, _text(block, first, last, found))
            for block, (first, last) in zip(blocks, ranges, strict=True)
        ]
        return iter(contents)


def _range(block: Block) -> tuple[int, int]:
    """The raw indexes of the top-level paragraphs a block's text comes from: first and last."""
    location: dict[str, Any] = block.source_location
    if block.type is BlockType.SECTION:
        first = last = location.get("heading_paragraph")
    else:
        first, last = location.get("start_paragraph"), location.get("end_paragraph")
    if not (isinstance(first, int) and isinstance(last, int) and 0 <= first <= last):
        raise ContentUnavailableError(f"block {block.id!r}: location {location!r} is not a paragraph range")
    return first, last


def _read(events: Iterable[XmlEvent], wanted: set[int], last: int) -> _Paragraphs:
    """The text of the ``wanted`` top-level paragraphs (and of the paragraphs inside them)."""
    found: _Paragraphs = {}
    reader = PartReader(events)
    for event in reader:
        owner, paragraph = reader.owner, reader.paragraph
        if event.kind == "start" and reader.element == P and paragraph is not None:
            if paragraph.top_level:
                if paragraph.index > last:
                    break  # every wanted paragraph has been read
                if paragraph.index in wanted:
                    found[paragraph.index] = {paragraph.index: []}
            elif owner is not None and owner.index in found:
                found[owner.index][paragraph.index] = []
            continue
        if owner is None or owner.index not in found or paragraph is None or reader.removed:
            continue
        pieces = found[owner.index][paragraph.index]
        if event.kind == "text":
            if reader.element in _TEXT:
                pieces.append(event.text)
        elif event.kind == "start":
            name = reader.element
            if name in _CHARACTERS:
                pieces.append(_CHARACTERS[name])
            elif name == _BR and event.attributes.get(f"{W}type", "textWrapping") == "textWrapping":
                pieces.append("\n")
            elif name == _SYM:
                pieces.append(_symbol(event.attributes.get(f"{W}char", "")))
    return found


def _symbol(code: str) -> str:
    try:
        point = int(code, 16)
    except ValueError:
        return ""
    return "" if point in _PRIVATE_USE or not 0 < point <= 0x10FFFF else chr(point)


def _text(block: Block, first: int, last: int, found: _Paragraphs) -> str:
    if first not in found:
        raise ContentUnavailableError(f"block {block.id!r}: paragraph {first} is not a top-level paragraph")
    lines = [
        text
        for index in range(first, last + 1)
        if index in found
        for text in ("".join(pieces) for pieces in found[index].values())
        if text.strip()
    ]
    return "\n".join(lines)
