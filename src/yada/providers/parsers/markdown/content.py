"""Markdown block content: the block's original source lines, exactly.

A block's lines are those of its ``source_location`` (see ``blocks``): ``start_line`` to
``end_line``, or, for a section, its heading's ``start_line`` to ``heading_end_line``. They
are returned as written, line endings included, as ``text/markdown``. Link reference and
footnote definitions elsewhere in the document are not added.

Lines are counted as the parser counts them: after decoding UTF-8 (a byte-order mark
dropped), split at ``\\r\\n``, ``\\r`` or ``\\n``.
"""

import re
from collections.abc import Iterator, Sequence
from typing import Any, BinaryIO

from yada.content import Content, ContentUnavailableError
from yada.models import Block, BlockType

MEDIA_TYPE = "text/markdown"

_LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+\Z")
"""One line with its ending; the last line may have none."""


class MarkdownContentReader:
    """Reads Markdown blocks' source lines from the original document."""

    def read(self, stream: BinaryIO, blocks: Sequence[Block]) -> Iterator[Content]:
        try:
            text = stream.read().decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ContentUnavailableError(f"the stored Markdown is not UTF-8: {error}") from error
        lines = _LINE.findall(text)
        ranges = [_range(block, len(lines)) for block in blocks]  # checked now, not while consumed
        return (
            Content(block.id, MEDIA_TYPE, "".join(lines[start - 1 : end]))
            for block, (start, end) in zip(blocks, ranges, strict=True)
        )


def _range(block: Block, line_count: int) -> tuple[int, int]:
    """The block's 1-based, inclusive line range: a section's heading, or the whole block."""
    location: dict[str, Any] = block.source_location
    start = location.get("start_line")
    end = location.get("heading_end_line" if block.type is BlockType.SECTION else "end_line")
    if not (isinstance(start, int) and isinstance(end, int) and 1 <= start <= end <= line_count):
        raise ContentUnavailableError(
            f"block {block.id!r}: location {location!r} does not fit the stored source ({line_count} lines)"
        )
    return start, end
