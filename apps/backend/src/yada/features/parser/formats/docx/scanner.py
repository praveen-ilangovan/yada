"""Streaming DOCX heading scanner: secure XML events in, heading candidates out.

``DocxHeadingScanner.scan`` consumes ``DocxPackageReader.iter_xml(document_part)``
and yields, in document order, ``DocxHeading`` candidates (YADA levels 1-9)
and ``ScanIssue``\\ s for recoverable ambiguities. It never builds canonical
records or diagnostics; the DOCX adapter does that.

Rules
-----
- **Raw indexing.** Every ``<w:p>`` start tag increments ``paragraph_index``,
  including paragraphs in tables, text boxes, tracked changes and *both*
  ``mc:AlternateContent`` branches, even when the paragraph is ignored.
- **Headings** are paragraphs whose effective outline level (direct
  ``w:pPr/w:outlineLvl``, else styles via ``DocxStyleResolver``) is 0-8; YADA
  level = OOXML level + 1. Only the paragraph's own ``w:pPr`` counts; the old
  properties inside ``w:pPrChange`` are ignored.
- **Tracked changes** are read as if accepted: text in ``w:ins``/``w:moveTo``
  is kept, text in ``w:del``/``w:moveFrom`` is dropped.
- **Markup Compatibility:** in each ``mc:AlternateContent`` the first
  ``mc:Choice`` whose ``Requires`` prefixes all resolve (through the in-scope
  namespace declarations) to *supported* namespaces is used; otherwise
  ``mc:Fallback``. No extension namespace is supported by default
  (``SUPPORTED_EXTENSION_NAMESPACES`` is empty), so Fallback is used whenever
  present. Content from at most one branch is used; skipped branches' paragraphs
  still count.
- **Visible text:** ``w:t`` (including in hyperlinks and nested runs),
  ``w:tab``/``w:ptab`` (tab), ``w:br``/``w:cr`` (newline), ``w:noBreakHyphen``
  (U+2011), ``w:softHyphen`` (U+00AD), and ``w:sym`` unless its code point is
  in the Private Use Area. Field instructions are dropped; displayed field
  results (complex fields and ``w:fldSimple``) are kept.
- **Context:** headings in tables are kept (with an issue); headings in text
  boxes are excluded (with an issue). Empty titles are kept (with an issue).

Memory is bounded by XML nesting depth and the current heading's title, which
may not exceed ``max_title_chars``; nothing is retained per paragraph scanned.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from yada.domain import DocxSpan
from yada.features.parser.errors import BufferLimitError, SourceStructureError
from yada.features.parser.formats.docx.package import XmlEvent
from yada.features.parser.formats.docx.styles import DocxStyleResolver

DEFAULT_MAX_TITLE_CHARS = 4_096

SUPPORTED_EXTENSION_NAMESPACES: frozenset[str] = frozenset()
"""Namespaces an ``mc:Choice`` may require for the scanner to use it. Deliberately
empty: the scanner reads core WordprocessingML only and claims no extension
(recognising a namespace is not the same as interpreting it)."""

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_PARA_ID = "{http://schemas.microsoft.com/office/word/2010/wordml}paraId"
P, R, T, P_PR, R_PR = (f"{_W}{n}" for n in ("p", "r", "t", "pPr", "rPr"))
P_STYLE, OUTLINE, NUM_PR, NUM_ID = (f"{_W}{n}" for n in ("pStyle", "outlineLvl", "numPr", "numId"))
TBL, TXBX = f"{_W}tbl", f"{_W}txbxContent"
DEL, MOVE_FROM, INS, MOVE_TO = (f"{_W}{n}" for n in ("del", "moveFrom", "ins", "moveTo"))
FLD_CHAR, FLD_SIMPLE, SYM = f"{_W}fldChar", f"{_W}fldSimple", f"{_W}sym"
ALTERNATE, CHOICE, FALLBACK = f"{_MC}AlternateContent", f"{_MC}Choice", f"{_MC}Fallback"
_RUN_CHARACTERS = {
    f"{_W}tab": "\t",
    f"{_W}ptab": "\t",
    f"{_W}br": "\n",
    f"{_W}cr": "\n",
    f"{_W}noBreakHyphen": "‑",
    f"{_W}softHyphen": "­",
}


@dataclass(frozen=True, slots=True)
class DocxHeading:
    """A heading candidate, ready to become a ``HeadingObservation``."""

    level: int  # YADA level, 1-9
    title: str
    span: DocxSpan
    in_table: bool = False
    in_tracked_change: bool = False  # inside an insertion container, or its paragraph mark is inserted
    in_alternate_content: bool = False


@dataclass(frozen=True, slots=True)
class ScanIssue:
    """A recoverable ambiguity for the adapter to report. ``code`` is a diagnostic-ready dotted name."""

    code: str
    span: DocxSpan | None
    detail: str = ""


@dataclass(slots=True)
class _Paragraph:
    index: int
    para_id: str | None
    depth: int  # element-stack depth of the w:p itself
    in_table: bool
    in_text_box: bool
    in_tracked_change: bool
    in_alternate_content: bool
    style: str | None = None
    direct_level: int | None = None
    numbered: bool = False
    mark_deleted: bool = False
    decided: bool = False
    level: int | None = None  # YADA level when this paragraph is a collected heading
    parts: list[str] = field(default_factory=list)
    chars: int = 0
    issues: list[ScanIssue] = field(default_factory=list)


@dataclass(slots=True)
class _Alternate:
    selected: bool = False
    saw_fallback: bool = False


@dataclass(slots=True)
class _Field:
    has_result: bool = False
    showing_result: bool = False


class DocxHeadingScanner:
    def __init__(
        self,
        resolver: DocxStyleResolver,
        part: str,
        *,
        path: Path | None = None,
        max_title_chars: int = DEFAULT_MAX_TITLE_CHARS,
        supported_namespaces: frozenset[str] = SUPPORTED_EXTENSION_NAMESPACES,
    ) -> None:
        if type(max_title_chars) is not int or max_title_chars < 1:
            raise ValueError(f"max_title_chars must be a positive int, got {max_title_chars!r}")
        self._resolver = resolver
        self._part = part
        self._path = path
        self._max_title_chars = max_title_chars
        self._supported = frozenset(supported_namespaces)

    def scan(self, events: Iterable[XmlEvent]) -> Iterator[DocxHeading | ScanIssue]:
        for missing in self._resolver.missing_parents:
            yield ScanIssue("docx.style.missing_parent", None, f"{missing.style_id} is based on missing style {missing.parent_id}")

        stack: list[str] = []
        paragraphs: list[_Paragraph] = []
        alternates: list[_Alternate] = []  # one per open mc:AlternateContent
        namespaces: dict[str, list[str]] = {}  # in-scope prefix -> URI stack
        fields: list[_Field] = []
        index = -1
        skip_depth: int | None = None  # stack depth of an mc branch being skipped
        tables = text_boxes = removed = tracked = 0
        in_text = False
        reported_styles: set[str] = set()

        for event in events:
            # Namespace scope is tracked everywhere, including skipped branches.
            if event.kind == "start_namespace":
                namespaces.setdefault(event.name, []).append(event.text)
                continue
            if event.kind == "end_namespace":
                namespaces[event.name].pop()
                continue
            if event.kind == "start":
                name = event.name
                parent = stack[-1] if stack else None
                stack.append(name)
                if name == P:
                    index += 1  # every w:p counts, even in skipped branches
                if skip_depth is not None:
                    continue
                current = paragraphs[-1] if paragraphs else None

                # Paragraph properties come first; anything else inside the paragraph
                # (at any depth) means they are complete, so decide heading status then.
                if current is not None and not current.decided and len(stack) > current.depth:
                    if stack[current.depth] != P_PR:
                        yield from self._decide(current, reported_styles)
                    elif len(stack) == current.depth + 2:
                        self._paragraph_property(current, name, event.attributes)
                    elif len(stack) == current.depth + 3 and parent == NUM_PR and name == NUM_ID:
                        current.numbered = event.attributes.get(f"{_W}val", "0") != "0"
                    elif len(stack) == current.depth + 3 and parent == R_PR and name in (DEL, MOVE_FROM):
                        current.mark_deleted = True  # w:pPr/w:rPr/w:del: the paragraph mark is deleted
                    elif len(stack) == current.depth + 3 and parent == R_PR and name in (INS, MOVE_TO):
                        current.in_tracked_change = True  # the paragraph mark is inserted

                if name == P:
                    paragraphs.append(
                        _Paragraph(
                            index, event.attributes.get(_PARA_ID), len(stack),
                            in_table=tables > 0, in_text_box=text_boxes > 0,
                            in_tracked_change=tracked > 0, in_alternate_content=bool(alternates),
                        )
                    )
                elif name == ALTERNATE:
                    alternates.append(_Alternate())
                elif name in (CHOICE, FALLBACK) and parent == ALTERNATE:
                    alternate = alternates[-1]
                    span = self._span(current) if current else None
                    if name == FALLBACK:
                        use = not alternate.selected
                        alternate.saw_fallback = True
                    elif alternate.saw_fallback:
                        use = False
                        yield ScanIssue("docx.compat.unexpected_branch_order", span, "mc:Choice after mc:Fallback was ignored")
                    elif alternate.selected:
                        use = False  # never a second representation
                    else:
                        use, unresolved = self._choice_supported(event.attributes.get("Requires", ""), namespaces)
                        for prefix in unresolved:
                            yield ScanIssue("docx.compat.unresolved_prefix", span, f"mc:Choice requires undeclared prefix {prefix!r}")
                    if use:
                        alternate.selected = True
                    else:
                        skip_depth = len(stack)
                elif name == TBL:
                    tables += 1
                elif name == TXBX:
                    text_boxes += 1
                elif name in (DEL, MOVE_FROM) and parent != R_PR:
                    removed += 1
                    tracked += 1
                elif name in (INS, MOVE_TO) and parent != R_PR:
                    tracked += 1
                elif name == FLD_SIMPLE:
                    fields.append(_Field(showing_result=True))  # its child runs are the result
                elif _in_run(stack):
                    if name == FLD_CHAR:
                        kind = event.attributes.get(f"{_W}fldCharType")
                        if kind == "begin":
                            fields.append(_Field())
                        elif kind == "separate" and fields:
                            fields[-1].showing_result = True
                        elif kind == "end" and fields:
                            finished = fields.pop()
                            if not finished.has_result and current is not None and current.level is not None:
                                current.issues.append(
                                    ScanIssue("docx.field.no_result", self._span(current), "a field in this heading has no displayed result")
                                )
                    elif current is not None and current.level is not None and self._visible(removed, fields):
                        if name == T:
                            in_text = True
                        elif name in _RUN_CHARACTERS:
                            self._append(current, _RUN_CHARACTERS[name], fields)
                        elif name == SYM:
                            self._symbol(current, event.attributes, fields)

            elif event.kind == "end":
                depth = len(stack)
                name = stack.pop()
                if skip_depth is not None:
                    if depth == skip_depth:
                        skip_depth = None
                    continue
                if name == T:
                    in_text = False
                elif name == P and paragraphs:
                    paragraph = paragraphs.pop()
                    if not paragraph.decided:
                        yield from self._decide(paragraph, reported_styles)
                    yield from self._finish(paragraph)
                elif name == P_PR and paragraphs and depth == paragraphs[-1].depth + 1 and not paragraphs[-1].decided:
                    yield from self._decide(paragraphs[-1], reported_styles)
                elif name == ALTERNATE:
                    if not alternates.pop().selected:
                        yield ScanIssue(
                            "docx.compat.no_usable_branch",
                            self._span(paragraphs[-1]) if paragraphs else None,
                            "no mc:Choice is supported and there is no mc:Fallback; the content was skipped",
                        )
                elif name == TBL:
                    tables -= 1
                elif name == TXBX:
                    text_boxes -= 1
                elif name in (DEL, MOVE_FROM) and (not stack or stack[-1] != R_PR):
                    removed -= 1
                    tracked -= 1
                elif name in (INS, MOVE_TO) and (not stack or stack[-1] != R_PR):
                    tracked -= 1
                elif name == FLD_SIMPLE and fields:
                    finished = fields.pop()
                    if not finished.has_result and paragraphs and paragraphs[-1].level is not None:
                        paragraphs[-1].issues.append(ScanIssue("docx.field.no_result", self._span(paragraphs[-1]), "a simple field in this heading has no displayed result"))

            elif event.kind == "text" and in_text and skip_depth is None and paragraphs:
                current = paragraphs[-1]
                if current.level is not None and self._visible(removed, fields):
                    self._append(current, event.text, fields)

    # --- paragraph handling -----------------------------------------------------------

    def _paragraph_property(self, paragraph: _Paragraph, name: str, attributes) -> None:  # noqa: ANN001
        value = attributes.get(f"{_W}val")
        if name == P_STYLE:
            paragraph.style = value or None
        elif name == OUTLINE:
            if value is None or not value.isdigit() or int(value) > 9:
                raise SourceStructureError(
                    f"invalid outline level {value!r} in paragraph {paragraph.index}; expected 0-9", self._path, self._part
                )
            paragraph.direct_level = int(value)

    def _decide(self, paragraph: _Paragraph, reported_styles: set[str]) -> Iterator[ScanIssue]:
        paragraph.decided = True
        resolution = self._resolver.resolve(paragraph.style, paragraph.direct_level)
        if resolution.unknown_style is not None and resolution.unknown_style not in reported_styles:
            reported_styles.add(resolution.unknown_style)
            yield ScanIssue("docx.style.unknown", self._span(paragraph), resolution.unknown_style)
        if resolution.level is None:
            return
        if paragraph.in_text_box:
            paragraph.issues.append(ScanIssue("docx.heading.in_text_box", self._span(paragraph), "heading inside a text box was excluded"))
            return
        paragraph.level = resolution.level + 1

    def _finish(self, paragraph: _Paragraph) -> Iterator[DocxHeading | ScanIssue]:
        title = "".join(paragraph.parts)
        span = self._span(paragraph)
        if paragraph.level is not None:
            if paragraph.in_table:
                paragraph.issues.append(ScanIssue("docx.heading.in_table", span))
            if not title:
                paragraph.issues.append(ScanIssue("docx.heading.empty_title", span))
            if paragraph.numbered:
                paragraph.issues.append(ScanIssue("docx.heading.numbering_not_resolved", span, "generated numbering is not included in the title"))
            if paragraph.mark_deleted:
                paragraph.issues.append(
                    ScanIssue(
                        "docx.tracked.paragraph_mark_deleted",
                        span,
                        "the paragraph mark is a tracked deletion; accepting it may merge this paragraph with adjacent content",
                    )
                )
        yield from paragraph.issues
        if paragraph.level is not None:
            yield DocxHeading(
                paragraph.level, title, span,
                in_table=paragraph.in_table,
                in_tracked_change=paragraph.in_tracked_change,
                in_alternate_content=paragraph.in_alternate_content,
            )

    def _choice_supported(self, requires: str, namespaces: dict[str, list[str]]) -> tuple[bool, list[str]]:
        """Whether every prefix in ``Requires`` resolves to a supported namespace, and any unresolved prefixes."""
        prefixes = requires.split()
        unresolved = [prefix for prefix in prefixes if not namespaces.get(prefix)]
        if not prefixes or unresolved:
            return False, unresolved
        return all(namespaces[prefix][-1] in self._supported for prefix in prefixes), []

    # --- text -----------------------------------------------------------------------------

    @staticmethod
    def _visible(removed: int, fields: list[_Field]) -> bool:
        """Not deleted, and not inside any field's instructions (a field nested in another
        field's instructions shows its result to that field, not to the reader)."""
        return removed == 0 and all(f.showing_result for f in fields)

    def _append(self, paragraph: _Paragraph, text: str, fields: list[_Field]) -> None:
        if fields:
            fields[-1].has_result = True
        paragraph.chars += len(text)
        if paragraph.chars > self._max_title_chars:
            raise BufferLimitError(self._max_title_chars, paragraph.chars, None, self._path, "character", self._part)
        paragraph.parts.append(text)

    def _symbol(self, paragraph: _Paragraph, attributes, fields: list[_Field]) -> None:  # noqa: ANN001
        raw = attributes.get(f"{_W}char", "")
        try:
            code = int(raw, 16)
        except ValueError:
            code = -1
        if 0 <= code <= 0x10FFFF and not 0xE000 <= code <= 0xF8FF and not 0xD800 <= code <= 0xDFFF:
            self._append(paragraph, chr(code), fields)
        else:
            font = attributes.get(f"{_W}font", "?")
            paragraph.issues.append(ScanIssue("docx.text.symbol_not_represented", self._span(paragraph), f"symbol {raw!r} in font {font!r}"))

    def _span(self, paragraph: _Paragraph) -> DocxSpan:
        return DocxSpan(part=self._part, paragraph_index=paragraph.index, paragraph_id=paragraph.para_id)


def _in_run(stack: list[str]) -> bool:
    """Whether the element on top of the stack is run content, looking through mc wrappers.

    Inside a run, ``mc:AlternateContent`` branches contain run content directly.
    """
    for ancestor in reversed(stack[:-1]):
        if ancestor not in (ALTERNATE, CHOICE, FALLBACK):
            return ancestor == R
    return False
