"""Effective paragraph outline levels from DOCX styles.

Precedence, highest first:

1. The paragraph's own ``w:pPr/w:outlineLvl``.
2. The nearest explicit ``w:outlineLvl`` in its paragraph style's ``basedOn``
   chain. With no ``w:pStyle``, the default paragraph style
   (``w:default="1"``) and its chain apply.
3. ``w:docDefaults/w:pPrDefault/w:pPr/w:outlineLvl``, the base beneath every
   style.
4. Otherwise, body text.

OOXML outline levels are 0-8; level 9 means body text and **stops**
inheritance, so a style based on a heading can explicitly be body text (Word's
own ``TOC Heading`` is based on ``Heading1`` with level 9). The resolver returns
OOXML levels (0-8) or ``None`` for body text; converting to YADA's 1-based
heading levels is the caller's job. It never identifies headings by style name
or formatting.

Recoverable problems are reported, not fatal, so the adapter can turn them into
diagnostics:

- a paragraph that references an unknown style resolves through the default
  paragraph style (as Word does), with ``unknown_style`` set on the result;
- a style ``basedOn`` a missing paragraph style is treated as having no parent
  and listed in ``missing_parents``.

Structural defects are fatal ``SourceStructureError``\\ s: duplicate paragraph
style IDs, more than one default paragraph style, ``basedOn`` cycles, and
missing or invalid outline-level values. Only the properties needed for outline
levels are validated.

Memory is one small entry per paragraph style; effective levels are computed
once per style, not per paragraph.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple, Self

from yada.features.parser.errors import SourceStructureError
from yada.features.parser.formats.docx.package import XmlEvent

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_STYLE, _BASED_ON, _P_PR, _OUTLINE = f"{_W}style", f"{_W}basedOn", f"{_W}pPr", f"{_W}outlineLvl"
_DOC_DEFAULTS, _P_PR_DEFAULT = f"{_W}docDefaults", f"{_W}pPrDefault"
_BODY_TEXT = 9
_TRUE = {"1", "true", "on"}


class OutlineResolution(NamedTuple):
    level: int | None
    """OOXML outline level 0-8, or ``None`` for body text."""
    unknown_style: str | None = None
    """The paragraph's style ID when no such paragraph style exists (resolved via the default)."""


class MissingParent(NamedTuple):
    style_id: str
    parent_id: str


@dataclass(frozen=True, slots=True)
class _Style:
    based_on: str | None
    outline_level: int | None  # raw 0-9 as declared, or None when not declared


class DocxStyleResolver:
    """Resolves effective outline levels for paragraphs of one document."""

    def __init__(
        self,
        styles: dict[str, _Style],
        default_style: str | None,
        doc_default_level: int | None,
        *,
        styles_part_present: bool,
        part: str | None = None,
        path: Path | None = None,
    ) -> None:
        self.styles_part_present = styles_part_present
        """``False`` when the package has no styles part at all."""
        self.default_style = default_style
        known = set(styles)
        self.missing_parents: tuple[MissingParent, ...] = tuple(
            MissingParent(sid, style.based_on)
            for sid, style in sorted(styles.items())
            if style.based_on is not None and style.based_on not in known
        )
        _check_cycles(styles, part, path)
        self._levels = _resolve_all(styles, doc_default_level)
        self._doc_default = _effective(doc_default_level)

    @classmethod
    def from_events(cls, events: Iterable[XmlEvent], *, part: str | None = None, path: Path | None = None) -> Self:
        """Build from the secure XML events of a styles part (``DocxPackageReader.iter_xml``)."""
        styles: dict[str, _Style] = {}
        defaults: list[str] = []
        doc_default_level: int | None = None
        stack: list[str] = []
        current: dict[str, object] | None = None

        def fail(reason: str) -> SourceStructureError:
            return SourceStructureError(reason, path, part)

        for event in events:
            if event.kind == "start":
                parent = stack[-1] if stack else None
                grandparent = stack[-2] if len(stack) > 1 else None
                stack.append(event.name)
                if event.name == _STYLE and parent == f"{_W}styles":
                    current = None
                    if event.attributes.get(f"{_W}type", "paragraph") != "paragraph":
                        continue
                    style_id = event.attributes.get(f"{_W}styleId")
                    if not style_id:
                        raise fail("paragraph style without w:styleId")
                    if style_id in styles:
                        raise fail(f"duplicate paragraph style ID {style_id!r}")
                    current = {"id": style_id, "based_on": None, "outline": None}
                    styles[style_id] = _Style(None, None)  # placeholder; detects duplicates early
                    if event.attributes.get(f"{_W}default", "").lower() in _TRUE:
                        defaults.append(style_id)
                elif current is not None and event.name == _BASED_ON and parent == _STYLE:
                    current["based_on"] = event.attributes.get(f"{_W}val") or None
                elif event.name == _OUTLINE and parent == _P_PR:
                    if current is not None and grandparent == _STYLE:
                        current["outline"] = _outline_value(event.attributes.get(f"{_W}val"), current["id"], fail)
                    elif grandparent == _P_PR_DEFAULT:
                        doc_default_level = _outline_value(event.attributes.get(f"{_W}val"), "docDefaults", fail)
            elif event.kind == "end":
                if event.name == _STYLE and current is not None and len(stack) == 2:
                    styles[current["id"]] = _Style(current["based_on"], current["outline"])  # type: ignore[arg-type]
                    current = None
                stack.pop()

        if len(defaults) > 1:
            raise fail(f"conflicting default paragraph styles: {', '.join(defaults)}")
        return cls(
            styles,
            defaults[0] if defaults else None,
            doc_default_level,
            styles_part_present=True,
            part=part,
            path=path,
        )

    @classmethod
    def without_styles(cls) -> Self:
        """For packages with no styles part: only direct outline levels apply."""
        return cls({}, None, None, styles_part_present=False)

    def resolve(self, style_id: str | None, direct_outline_level: int | None = None) -> OutlineResolution:
        """Effective outline level of a paragraph with this ``w:pStyle`` and direct ``w:outlineLvl``."""
        if direct_outline_level is not None:
            if type(direct_outline_level) is not int or not 0 <= direct_outline_level <= _BODY_TEXT:
                raise ValueError(f"direct outline level must be an int 0-9, got {direct_outline_level!r}")
            return OutlineResolution(_effective(direct_outline_level))
        if style_id is not None and style_id in self._levels:
            return OutlineResolution(self._levels[style_id])
        fallback = self._levels[self.default_style] if self.default_style is not None else self._doc_default
        return OutlineResolution(fallback, unknown_style=style_id)


def _outline_value(raw: str | None, owner: str, fail) -> int:  # noqa: ANN001 - local error factory
    if raw is None or not raw.isdigit() or not 0 <= int(raw) <= _BODY_TEXT:
        raise fail(f"invalid outline level {raw!r} in {owner!r}; expected 0-9")
    return int(raw)


def _effective(level: int | None) -> int | None:
    """OOXML level 0-8 is a heading level; 9 (explicit body text) and absence mean ``None``."""
    return None if level is None or level == _BODY_TEXT else level


def _check_cycles(styles: dict[str, _Style], part: str | None, path: Path | None) -> None:
    """Any basedOn cycle is a structural defect, whatever outline levels it carries."""
    acyclic: set[str] = set()
    for start in styles:
        chain: list[str] = []  # the walk in order, for the error message
        on_chain: set[str] = set()  # the same styles, for O(1) membership: a list scan here is quadratic
        current: str | None = start
        while current is not None and current in styles and current not in acyclic:
            if current in on_chain:
                cycle = " -> ".join([*chain[chain.index(current):], current])
                raise SourceStructureError(f"basedOn cycle: {cycle}", path, part)
            chain.append(current)
            on_chain.add(current)
            current = styles[current].based_on
        acyclic.update(chain)


def _resolve_all(styles: dict[str, _Style], doc_default_level: int | None) -> dict[str, int | None]:
    """Effective level for every paragraph style, each computed once (styles are acyclic)."""
    base = _effective(doc_default_level)
    resolved: dict[str, int | None] = {}
    for start in styles:
        chain: list[str] = []
        current: str | None = start
        # Climb until a style with an explicit level, an already resolved style,
        # a missing parent or the root.
        while current is not None and current in styles and current not in resolved:
            chain.append(current)
            if styles[current].outline_level is not None:
                break
            current = styles[current].based_on
        if chain and styles[chain[-1]].outline_level is not None:
            inherited = _effective(styles[chain[-1]].outline_level)  # the climb stopped here, so 9 ends inheritance
            resolved[chain[-1]] = inherited
            chain.pop()
        else:
            inherited = resolved[current] if current in resolved else base
        for style_id in reversed(chain):
            resolved[style_id] = inherited  # no explicit level: inherit unchanged
    return resolved
