"""DOCX text projection: the visible text of a block's WordprocessingML.

The block's content (see ``content``) is read through ``reading.PartReader``, so its text
follows the parser's rules: tracked changes read as accepted (``w:del``/``w:moveFrom``
removed), ``mc:Fallback`` read and ``mc:Choice`` skipped, a text box's text with the
paragraph anchoring it. Then:

- text is ``w:t`` (and ``m:t`` in equations); field instructions (``w:instrText``) are not
  text, a field's result is;
- a run's ``w:tab`` is a space, its ``w:br``/``w:cr`` a line break; ``w:noBreakHyphen`` is
  ``-`` and ``w:softHyphen`` nothing; ``w:sym`` (a font's symbol) is left out;
- every paragraph ends a line, and a text box's paragraph starts one too; blank lines are
  dropped and whitespace runs become single spaces;
- a section's heading is on one line.

Not resolved (left for later): list numbers and bullets (``numbering.xml``), so list items
are lines without their markers; hidden text (``w:vanish``), which is included; and
footnote and comment references, which are dropped.
"""

from yada.content import Content
from yada.models import Block, BlockType
from yada.parsers import ParseError
from yada.projection import PageRange, ProjectionNotAvailableError, require_projected
from yada.providers.parsers.docx.package import iter_fragment_xml
from yada.providers.parsers.docx.reading import P, PartReader
from yada.providers.parsers.docx.styles import W

_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_TEXT = {f"{W}t", f"{_M}t"}
_RUN = f"{W}r"
_IN_RUN = {f"{W}tab": " ", f"{W}br": "\n", f"{W}cr": "\n", f"{W}noBreakHyphen": "-"}


def _top_level(reader: PartReader) -> bool:
    return reader.paragraph is not None and reader.paragraph.top_level


class DocxTextProjector:
    """Projects DOCX blocks' WordprocessingML into text."""

    def pages(self, block: Block, content: Content) -> tuple[PageRange, ...]:
        return ()  # pages are made by rendering, which YADA does not do

    def project(self, block: Block, content: Content) -> str:
        data = require_projected(block, content)
        if isinstance(data, str):
            data = data.encode("utf-8")
        namespaces = content.metadata.get("namespaces", {})
        encoding = content.metadata.get("encoding")
        parts: list[str] = []
        try:
            reader = PartReader(iter_fragment_xml(data, namespaces, encoding))
            for event in reader:
                if reader.removed:
                    continue
                if event.kind == "text" and reader.element in _TEXT:
                    parts.append(event.text)
                elif event.kind == "start" and reader.parent == _RUN and reader.element in _IN_RUN:
                    parts.append(_IN_RUN[reader.element])
                elif reader.element == P and (event.kind == "end" or not _top_level(reader)):
                    parts.append("\n")  # a paragraph ends a line; a text box's starts one, after its anchor's text
        except ParseError as error:
            raise ProjectionNotAvailableError(
                f"block {block.id!r}: its WordprocessingML cannot be read: {error}"
            ) from error
        lines = [" ".join(line.split()) for line in "".join(parts).split("\n")]
        separator = " " if block.type is BlockType.SECTION else "\n"
        return separator.join(line for line in lines if line)
