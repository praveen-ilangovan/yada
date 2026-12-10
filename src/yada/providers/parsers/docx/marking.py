"""A DOCX with every paragraph of its main part marked, for a viewer to find a block's paragraphs by the parser's own
numbering: a transient copy, made on request from the stored original, which is never changed.

Paragraph *k* (the raw paragraph index of ``reading``: every ``<w:p>`` start tag in the part counts, from 0, those in
tables, text boxes, tracked changes and skipped ``mc:Choice`` branches included) gets a bookmark named
``<marker><k>``, inserted in place: just after its start tag, or after its properties (``w:pPr``) when they come
first. Nothing else in the part changes, byte for byte; every other part is copied as it is. The events are the
parser's (``DocxPackage.iter_located_xml``: Expat, with the package's limits and integrity checks), so the numbering
cannot differ from the one source locations are written in.

- The marker (``_yada_p_`` at first; names beginning with ``_`` are Word's hidden bookmarks) is chosen so that no
  bookmark already in the part has a name beginning with it, and the bookmarks' IDs start above every ``w:id`` in the
  part (bookmarks, comments and tracked changes share their numbers), so neither can collide.
- A paragraph written empty (``<w:p/>``) is counted but not marked: it is never content.
- The bookmark is written with the prefix the paragraph's own start tag uses for the WordprocessingML namespace, or,
  where that namespace is the default one, with a prefix of its own declared on it.
- Only parts in an ASCII-compatible encoding (UTF-8, as Word writes them) can be marked.
"""

import codecs
import re
from dataclasses import dataclass
from typing import BinaryIO

from yada.models import Block, BlockType
from yada.parsers import ParseError
from yada.providers.parsers.docx.package import DocxPackage, LocatedXml, PackageLimits
from yada.providers.parsers.docx.reading import P
from yada.providers.parsers.docx.styles import W

MARKER = "_yada_p_"
W_URI = W[1:-1]
_PROPERTIES = f"{W}pPr"
_BOOKMARK_START = f"{W}bookmarkStart"
_NAME, _ID = f"{W}name", f"{W}id"
_START_TAG = re.compile(rb"<((?:[^\s:/>]+:)?)[^\s/>]+(?:[^>\"']|\"[^\"]*\"|'[^']*')*>")
"""A start tag (quoted attribute values may hold ">"), its prefix and colon in group 1."""


@dataclass(frozen=True, slots=True)
class MarkedDocx:
    """The marked copy's bytes, and the marker: paragraph *k*'s bookmark is named ``f"{marker}{k}"``."""

    data: bytes
    marker: str


@dataclass(slots=True)
class _Paragraph:
    index: int
    at: int  # where its bookmark goes in the part's bytes
    prefix: str
    depth: int
    first_child: bool = True


def marked_copy(stream: BinaryIO, limits: PackageLimits | None = None) -> MarkedDocx:
    """``stream``'s DOCX with every paragraph of its main part marked. Raises ``ParseError`` for a package the parser
    would refuse, or a main part not in an ASCII-compatible encoding."""
    with DocxPackage(stream, limits) as package:
        part = package.document_part
        located = LocatedXml(bytearray())
        marks: list[_Paragraph] = []
        open_paragraphs: list[_Paragraph] = []
        names: set[str] = set()
        top_id = 0
        depth = 0
        index = 0
        for item in package.iter_located_xml(part, located):
            event = item.event
            if event.kind == "start":
                depth += 1
                if (number := event.attributes.get(_ID, "")).isdigit():
                    top_id = max(top_id, int(number))
                if event.name == _BOOKMARK_START and _NAME in event.attributes:
                    names.add(event.attributes[_NAME])
                parent = open_paragraphs[-1] if open_paragraphs else None
                if parent is not None and parent.depth == depth - 1 and parent.first_child:
                    parent.first_child = False
                    if event.name == _PROPERTIES:
                        parent.at = -1  # after the properties: set when they end
                if event.name == P:
                    tag = _START_TAG.match(located.source, item.start)
                    assert tag is not None  # Expat has just read it
                    if not tag.group().endswith(b"/>"):
                        paragraph = _Paragraph(index, tag.end(), tag.group(1).decode().rstrip(":"), depth)
                        marks.append(paragraph)
                        open_paragraphs.append(paragraph)
                    index += 1
            elif event.kind == "end":
                if (
                    open_paragraphs
                    and event.name == _PROPERTIES
                    and open_paragraphs[-1].at == -1
                    and open_paragraphs[-1].depth == depth - 1
                ):
                    open_paragraphs[-1].at = item.end
                if open_paragraphs and event.name == P and open_paragraphs[-1].depth == depth:
                    open_paragraphs.pop()
                depth -= 1
        encoding = located.encoding or "utf-8"
        try:
            ascii_compatible = codecs.lookup(encoding).name in {"utf-8", "ascii", "latin-1", "cp1252", "iso8859-1"}
        except LookupError:
            ascii_compatible = False
        if not ascii_compatible:
            raise ParseError(f"the main part is encoded in {encoding!r}: only ASCII-compatible parts can be marked")
        marker = _unused(MARKER, names)
        source = bytes(located.source)
        pieces: list[bytes] = []
        previous = 0
        for offset, paragraph in enumerate(marks):
            pieces += [source[previous : paragraph.at], _bookmark(paragraph, marker, top_id + 1 + offset)]
            previous = paragraph.at
        pieces.append(source[previous:])
        return MarkedDocx(package.rewritten(part, b"".join(pieces)), marker)


def _unused(marker: str, names: set[str]) -> str:
    """``marker``, or the first of ``_yada1_p_``, ``_yada2_p_``… that no name in ``names`` begins with."""
    candidate, number = marker, 0
    while any(name.startswith(candidate) for name in names):
        number += 1
        candidate = f"_yada{number}_p_"
    return candidate


def _bookmark(paragraph: _Paragraph, marker: str, number: int) -> bytes:
    """Paragraph ``paragraph``'s bookmark, as XML in the part's namespace prefixes (or a prefix of its own)."""
    if paragraph.prefix:
        p, declaration = paragraph.prefix, ""
    else:
        p, declaration = "yada", f' xmlns:yada="{W_URI}"'
    name = f"{marker}{paragraph.index}"
    return (
        f'<{p}:bookmarkStart{declaration} {p}:id="{number}" {p}:name="{name}"/>'
        f'<{p}:bookmarkEnd{declaration} {p}:id="{number}"/>'
    ).encode("ascii")


def evidence_paragraphs(block: Block) -> tuple[int, int] | None:
    """The raw paragraphs of the main part that show ``block`` as evidence (first and last, inclusive): a section's
    heading paragraph alone, any other block's whole range; ``None`` for furniture (footnotes, endnotes, headers and
    footers, in parts that are not marked) or a location without paragraphs."""
    location = block.source_location
    if block.type is BlockType.FURNITURE:
        return None
    first = location.get("heading_paragraph" if block.type is BlockType.SECTION else "start_paragraph")
    last = location.get("heading_paragraph" if block.type is BlockType.SECTION else "end_paragraph")
    return (first, last) if isinstance(first, int) and isinstance(last, int) else None
