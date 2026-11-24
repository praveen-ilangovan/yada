"""PDF block content: the text of a section's heading, a body block, a table or a table of contents,
as ``text/plain``.

A block's text is its ``fragments`` (see ``canonical.to_parsed_blocks``) joined as the parser
joined them: a section's heading with single spaces, as E+ joins a heading's units; any other
block with newlines, as reconciliation joins a block's parts. Each fragment is a slice of one
PyMuPDF block's text, found by its page and native block number. Only the pages the blocks'
fragments are on are extracted, with the same per-page extraction as parsing
(``extractor.page_blocks``), so the text is exactly what the parser read: PyMuPDF's lines,
stripped and joined with single spaces; no de-hyphenation or other repair. Furniture is not in
the tree, so never in any content. A block without text has ``""``.

**Known limitation: tables are flattened.** A table's text is its region's text in reading
order, with any caption or label grouped with it. PyMuPDF joins each text block's lines with
spaces, so a table's rows and columns run together (e.g. a header row and its values on one
line) and the row/column relationships are lost: the content is searchable text, not
structured data. How tables are embedded and presented is to be revisited with the embedder
and the agent; recovering their structure needs a different extraction (e.g. a table finder on
the region), which is not done.

The stored PDF is opened as parsing opens it (``document.open_pdf``: size and page limits).
Fragments index PyMuPDF's output, so they are only valid with the extraction that parsed the
document, whose versions each block records (``pymupdf`` and, where known, ``mupdf``): a block
parsed with other versions, or before fragments and versions were recorded, is not read (the
document must be parsed again).
"""

from collections.abc import Iterator, Sequence
from typing import Any, BinaryIO

from yada.content import Content, ContentUnavailableError
from yada.models import Block, BlockType
from yada.parsers import ParseError
from yada.providers.parsers.pdf.document import PdfLimits, open_pdf, read_pdf
from yada.providers.parsers.pdf.extractor import MUPDF_VERSION, PYMUPDF_VERSION, page_blocks

MEDIA_TYPE = "text/plain"
HEADING_JOINER = " "  # between a heading's fragments, as E+ joins a heading's units
JOINER = "\n"  # between any other block's fragments, as reconciliation joins a block's parts

Fragment = tuple[int, int, int, int]  # page, page_block, start, end


class PdfContentReader:
    """Reads PDF section headings' and body blocks' text from the original document."""

    def __init__(self, limits: PdfLimits | None = None) -> None:
        self._limits = limits or PdfLimits()

    def read(self, stream: BinaryIO, blocks: Sequence[Block]) -> Iterator[Content]:
        wanted = [_fragments(block) for block in blocks]
        pages = sorted({fragment[0] for fragments in wanted for fragment in fragments})
        texts: dict[tuple[int, int], str] = {}
        try:
            data = read_pdf(stream, self._limits)
            with open_pdf(data, self._limits) as (document, _):
                for number in pages:
                    if number >= document.page_count:
                        raise ContentUnavailableError(f"page {number} is beyond the PDF's {document.page_count}")
                    found, _images = page_blocks(document[number], number, 0)
                    texts.update(((number, block.page_block), block.text) for block in found)
        except ParseError as error:
            raise ContentUnavailableError(f"the stored PDF cannot be read: {error}") from error
        contents = [
            Content(block.id, MEDIA_TYPE, joiner(block).join(_slice(block, fragment, texts) for fragment in fragments))
            for block, fragments in zip(blocks, wanted, strict=True)
        ]
        return iter(contents)


def _fragments(block: Block) -> list[Fragment]:
    location: dict[str, Any] = block.source_location
    fragments = location.get("fragments")
    if not (
        isinstance(fragments, list)
        and all(isinstance(f, list) and len(f) == 4 and all(isinstance(n, int) for n in f) for f in fragments)
    ):
        raise ContentUnavailableError(
            f"block {block.id!r}: location {location!r} has no text fragments (parsed before they were recorded?)"
        )
    for name, recorded, running in (
        ("PyMuPDF", location.get("pymupdf"), PYMUPDF_VERSION),
        ("MuPDF", location.get("mupdf"), MUPDF_VERSION),
    ):
        if recorded != running:
            raise ContentUnavailableError(
                f"block {block.id!r} was parsed with {name} {recorded or '(unrecorded)'}, but this is {name} "
                f"{running or '(unknown)'}: its fragments may not match; parse the document again"
            )
    return [(page, page_block, start, end) for page, page_block, start, end in fragments]


def joiner(block: Block) -> str:
    """What a block's fragments are joined with in its text: spaces for a heading, newlines otherwise."""
    return HEADING_JOINER if block.type is BlockType.SECTION else JOINER


def _slice(block: Block, fragment: Fragment, texts: dict[tuple[int, int], str]) -> str:
    page, page_block, start, end = fragment
    text = texts.get((page, page_block))
    if text is None or not 0 <= start <= end <= len(text):
        raise ContentUnavailableError(f"block {block.id!r}: fragment {list(fragment)} does not fit the stored PDF")
    return text[start:end]
