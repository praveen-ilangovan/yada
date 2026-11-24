"""PDF text projection: a block's retrieved text, unchanged but for surrounding whitespace.

PDF content is already plain text (see ``content``): a section's heading on one line, any
other block's fragments one per line. No de-hyphenation or other repair is done.

Pages: the content is the block's ``fragments`` (each ``[page, page_block, start, end]``)
joined as ``content`` joins them, so each fragment's place in the text, and so its page, is
known from the fragments' lengths alone; the projection only strips the ends.
"""

from yada.content import Content
from yada.models import Block
from yada.projection import PageRange, ProjectionNotAvailableError, require_projected
from yada.providers.parsers.pdf.content import joiner


class PdfTextProjector:
    """Projects PDF blocks' text, and says which pages it is from."""

    def project(self, block: Block, content: Content) -> str:
        return _text(block, content).strip()

    def pages(self, block: Block, content: Content) -> tuple[PageRange, ...]:
        text = _text(block, content)
        fragments = block.source_location.get("fragments") or []
        separator = joiner(block)
        if sum(end - start for _, _, start, end in fragments) + len(separator) * max(len(fragments) - 1, 0) != len(
            text
        ):
            raise ProjectionNotAvailableError(f"block {block.id!r}: its fragments do not match its text")
        lead, length = len(text) - len(text.lstrip()), len(text.strip())
        ranges: list[PageRange] = []
        offset = 0
        for page, _, start, end in fragments:
            begin, finish = max(offset - lead, 0), min(offset + end - start - lead, length)
            if begin < finish:
                if ranges and ranges[-1].page == page:  # one range per run of a page's fragments
                    ranges[-1] = PageRange(ranges[-1].start, finish, page)
                else:
                    ranges.append(PageRange(begin, finish, page))
            offset += end - start + len(separator)
        return tuple(ranges)


def _text(block: Block, content: Content) -> str:
    data = require_projected(block, content)
    return data if isinstance(data, str) else data.decode("utf-8")
