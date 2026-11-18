"""How YADA reads a WordprocessingML part: the rules every reading of a part shares.

Parsing (deciding blocks) and content retrieval (rebuilding their text) must interpret a
part identically, or a block's location would point at different content from what the
parser saw. Both read a part through ``PartReader``, which applies these rules (taken from
the ``yada_research`` scanner):

- **Raw paragraph index.** Every ``<w:p>`` start tag counts, from 0, including paragraphs in
  tables, text boxes, tracked changes and skipped ``mc:Choice`` branches. Source locations
  are ranges of these indexes.
- **Markup compatibility.** In ``mc:AlternateContent``, ``mc:Choice`` is skipped with all it
  contains (its paragraphs still count) and ``mc:Fallback`` is read.
- **Tracked changes** are read as accepted: everything inside ``w:del`` or ``w:moveFrom`` is
  removed. A ``w:del`` or ``w:moveFrom`` in run properties (``w:rPr``) only marks a deleted
  paragraph mark or run and removes nothing.
- **Ownership.** A paragraph is top level when it is in neither a table nor another
  paragraph. Content anywhere inside a top-level paragraph, including its text boxes'
  paragraphs, belongs to that paragraph: its *owner*.

Events from skipped branches are not passed on; every other event is, and the
``PartReader`` describes the reading state at each.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from yada.providers.parsers.docx.package import XmlEvent
from yada.providers.parsers.docx.styles import W

_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"

P, TBL, R_PR = f"{W}p", f"{W}tbl", f"{W}rPr"
DEL, MOVE_FROM = f"{W}del", f"{W}moveFrom"
ALTERNATE, CHOICE = f"{_MC}AlternateContent", f"{_MC}Choice"


@dataclass(frozen=True, slots=True)
class OpenParagraph:
    index: int  # raw paragraph index
    depth: int  # element depth of its w:p
    top_level: bool  # in neither a table nor another paragraph


class PartReader:
    """Reads a part's XML events under YADA's reading rules (see the module docstring).

    Iterating yields the events that are read (none from skipped branches); while an event
    is being handled, the reader's attributes describe the reading state at that event. At
    a start event the element has been entered; at an end event it has not been left yet
    (so a closing ``w:p`` is still the innermost open paragraph, a closing ``w:tbl`` still
    counts as open). The state is shared, not copied per event, so read it before moving on.
    """

    def __init__(self, events: Iterable[XmlEvent]) -> None:
        self._events = events
        self._stack: list[str] = []
        self._paragraphs: list[OpenParagraph] = []
        self.index = -1
        """The last raw paragraph index reached (-1 before the first)."""
        self.tables = 0
        """Open tables."""
        self._removed = 0

    @property
    def element(self) -> str:
        """The element of the event: the one starting or ending, or the one holding the text."""
        return self._stack[-1] if self._stack else ""

    @property
    def depth(self) -> int:
        """The element's depth (1 for the part's root)."""
        return len(self._stack)

    @property
    def parent(self) -> str | None:
        """The name of the element enclosing the event's element."""
        return self._stack[-2] if len(self._stack) > 1 else None

    @property
    def removed(self) -> bool:
        """Inside a tracked deletion or move away."""
        return self._removed > 0

    @property
    def paragraphs(self) -> tuple[OpenParagraph, ...]:
        """The open paragraphs, outermost first."""
        return tuple(self._paragraphs)

    @property
    def paragraph(self) -> OpenParagraph | None:
        """The innermost open paragraph."""
        return self._paragraphs[-1] if self._paragraphs else None

    @property
    def owner(self) -> OpenParagraph | None:
        """The top-level paragraph that content here belongs to, if any."""
        first = self._paragraphs[0] if self._paragraphs else None
        return first if first is not None and first.top_level else None

    def __iter__(self) -> Iterator[XmlEvent]:
        stack, paragraphs = self._stack, self._paragraphs
        skip_depth: int | None = None  # depth of the mc:Choice being skipped
        for event in self._events:
            if event.kind == "start":
                parent = stack[-1] if stack else None
                stack.append(event.name)
                if event.name == P:
                    self.index += 1  # every paragraph counts, skipped or not
                if skip_depth is not None:
                    continue
                if event.name == CHOICE and parent == ALTERNATE:
                    skip_depth = len(stack)
                    continue
                if event.name == P:
                    paragraphs.append(OpenParagraph(self.index, len(stack), not paragraphs and self.tables == 0))
                elif event.name == TBL:
                    self.tables += 1
                elif event.name in (DEL, MOVE_FROM) and parent != R_PR:
                    self._removed += 1
                yield event
            elif event.kind == "end":
                if skip_depth is not None:
                    if len(stack) == skip_depth:
                        skip_depth = None
                    stack.pop()
                    continue
                yield event
                name = stack.pop()
                if name == P and paragraphs:
                    paragraphs.pop()
                elif name == TBL:
                    self.tables -= 1
                elif name in (DEL, MOVE_FROM) and (stack[-1] if stack else None) != R_PR:
                    self._removed -= 1
            elif event.kind == "text" and skip_depth is None:
                yield event
