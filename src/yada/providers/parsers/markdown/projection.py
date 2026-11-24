"""Markdown text projection: a block's source lines, keeping inline syntax.

- **section:** the heading's text, without its ATX markers (``## Title ##``) or setext
  underline (``===`` / ``---``), on one line (whitespace runs become single spaces);
- **body:** its source lines as written (lists, blockquotes and raw HTML included), with
  ``\\n`` line endings.

Inline syntax (emphasis, links, code spans) is kept: embedding models read Markdown well,
and the source stays recognisable. Link reference definitions elsewhere are not resolved.
"""

import re

from yada.content import Content
from yada.models import Block, BlockType
from yada.projection import PageRange, require_projected

_LINE_ENDING = re.compile(r"\r\n|\r")
_ATX_OPEN = re.compile(r"^ {0,3}#{1,6}(?=[ \t]|$)")
_ATX_CLOSE = re.compile(r"(?:^|[ \t]+)#+[ \t]*$")
_SETEXT_UNDERLINE = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")


class MarkdownTextProjector:
    """Projects Markdown blocks' source lines into text."""

    def pages(self, block: Block, content: Content) -> tuple[PageRange, ...]:
        return ()  # Markdown has lines, not pages

    def project(self, block: Block, content: Content) -> str:
        data = require_projected(block, content)
        text = _LINE_ENDING.sub("\n", data if isinstance(data, str) else data.decode("utf-8"))
        if block.type is BlockType.SECTION:
            return _heading(text)
        return text.strip()


def _heading(text: str) -> str:
    lines = text.strip("\n").split("\n")
    if _ATX_OPEN.match(lines[0]):
        heading = _ATX_CLOSE.sub("", _ATX_OPEN.sub("", lines[0], count=1), count=1)
    else:  # setext: the text lines, then the underline
        heading = " ".join(lines[:-1] if len(lines) > 1 and _SETEXT_UNDERLINE.match(lines[-1]) else lines)
    return " ".join(heading.split())
