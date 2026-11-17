"""Effective paragraph outline levels from DOCX styles (adapted from ``yada_research``).

Precedence, highest first:

1. The paragraph's own ``w:pPr/w:outlineLvl``.
2. The nearest explicit ``w:outlineLvl`` in its paragraph style's ``basedOn``
   chain. With no (or an unknown) ``w:pStyle``, the default paragraph style applies.
3. ``w:docDefaults/w:pPrDefault/w:pPr/w:outlineLvl``.
4. Otherwise, body text.

OOXML outline levels are 0-8; level 9 means body text and *stops* inheritance
(Word's ``TOC Heading`` is based on ``Heading 1`` with level 9). Headings are
never identified by style name or formatting, so custom styles such as
``ActHead 5`` are recognised by their outline level.

``basedOn`` cycles, duplicate style IDs, several default styles and invalid
outline levels are ``ParseError``\\ s; a ``basedOn`` naming a missing style is
treated as having no parent.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Self

from yada.parsers import ParseError
from yada.providers.parsers.docx.package import XmlEvent

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_STYLE, _BASED_ON, _NAME, _P_PR, _OUTLINE = (f"{W}{n}" for n in ("style", "basedOn", "name", "pPr", "outlineLvl"))
_P_PR_DEFAULT = f"{W}pPrDefault"
_BODY_TEXT = 9
_TRUE = {"1", "true", "on"}


@dataclass(frozen=True, slots=True)
class _Style:
    based_on: str | None
    outline_level: int | None  # 0-9 as declared, or None when not declared


class DocxStyles:
    """Paragraph styles of one document: effective outline levels and display names."""

    def __init__(
        self,
        styles: dict[str, _Style],
        names: dict[str, str],
        default_style: str | None,
        doc_default_level: int | None,
    ) -> None:
        _check_cycles(styles)
        self.names = names
        """Paragraph style ID -> display name (``w:name``), where declared."""
        self._default_style = default_style
        self._doc_default = _effective(doc_default_level)
        self._levels = _resolve_all(styles, doc_default_level)

    @classmethod
    def from_events(cls, events: Iterable[XmlEvent]) -> Self:
        """Read the paragraph styles from a styles part's XML events."""
        styles: dict[str, _Style] = {}
        names: dict[str, str] = {}
        defaults: list[str] = []
        doc_default_level: int | None = None
        stack: list[str] = []
        current: dict[str, str | int | None] | None = None

        for event in events:
            if event.kind == "start":
                parent = stack[-1] if stack else None
                grandparent = stack[-2] if len(stack) > 1 else None
                stack.append(event.name)
                if event.name == _STYLE and parent == f"{W}styles":
                    current = None
                    if event.attributes.get(f"{W}type", "paragraph") != "paragraph":
                        continue
                    style_id = event.attributes.get(f"{W}styleId")
                    if not style_id:
                        raise ParseError("DOCX paragraph style without w:styleId")
                    if style_id in styles:
                        raise ParseError(f"DOCX styles define paragraph style {style_id!r} twice")
                    current = {"id": style_id, "based_on": None, "outline": None}
                    styles[style_id] = _Style(None, None)
                    if event.attributes.get(f"{W}default", "").lower() in _TRUE:
                        defaults.append(style_id)
                elif current is not None and parent == _STYLE and event.name == _BASED_ON:
                    current["based_on"] = event.attributes.get(f"{W}val") or None
                elif current is not None and parent == _STYLE and event.name == _NAME:
                    names[str(current["id"])] = event.attributes.get(f"{W}val", "")
                elif event.name == _OUTLINE and parent == _P_PR:
                    if current is not None and grandparent == _STYLE:
                        current["outline"] = outline_value(event.attributes.get(f"{W}val"), str(current["id"]))
                    elif grandparent == _P_PR_DEFAULT:
                        doc_default_level = outline_value(event.attributes.get(f"{W}val"), "docDefaults")
            elif event.kind == "end":
                if event.name == _STYLE and current is not None and len(stack) == 2:
                    based_on, outline = current["based_on"], current["outline"]
                    styles[str(current["id"])] = _Style(
                        based_on if isinstance(based_on, str) else None, outline if isinstance(outline, int) else None
                    )
                    current = None
                stack.pop()

        if len(defaults) > 1:
            raise ParseError(f"DOCX styles declare several default paragraph styles: {', '.join(defaults)}")
        return cls(styles, names, defaults[0] if defaults else None, doc_default_level)

    @classmethod
    def none(cls) -> Self:
        """For packages without a styles part: only direct outline levels apply."""
        return cls({}, {}, None, None)

    def outline_level(self, style_id: str | None, direct_level: int | None = None) -> int | None:
        """Effective OOXML outline level (0-8) of a paragraph, or ``None`` for body text."""
        if direct_level is not None:
            return _effective(direct_level)
        if style_id is not None and style_id in self._levels:
            return self._levels[style_id]
        return self._levels[self._default_style] if self._default_style is not None else self._doc_default


def outline_value(raw: str | None, owner: str) -> int:
    """A ``w:outlineLvl`` value, which must be 0-9."""
    if raw is None or not raw.isdigit() or not 0 <= int(raw) <= _BODY_TEXT:
        raise ParseError(f"invalid DOCX outline level {raw!r} in {owner}; expected 0-9")
    return int(raw)


def _effective(level: int | None) -> int | None:
    """Levels 0-8 are headings; 9 (explicit body text) and absence are ``None``."""
    return None if level is None or level == _BODY_TEXT else level


def _check_cycles(styles: dict[str, _Style]) -> None:
    acyclic: set[str] = set()
    for start in styles:
        chain: list[str] = []
        on_chain: set[str] = set()
        current: str | None = start
        while current is not None and current in styles and current not in acyclic:
            if current in on_chain:
                cycle = " -> ".join([*chain[chain.index(current) :], current])
                raise ParseError(f"DOCX styles have a basedOn cycle: {cycle}")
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
        while current is not None and current in styles and current not in resolved:
            chain.append(current)
            if styles[current].outline_level is not None:
                break
            current = styles[current].based_on
        if chain and styles[chain[-1]].outline_level is not None:
            inherited = _effective(styles[chain[-1]].outline_level)
            resolved[chain[-1]] = inherited
            chain.pop()
        else:
            inherited = resolved[current] if current is not None and current in resolved else base
        for style_id in reversed(chain):
            resolved[style_id] = inherited
    return resolved
