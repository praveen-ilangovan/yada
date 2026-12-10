"""A DOCX package's document properties: its core, extended and custom properties (ADR 0015).

Each set is a part the package relates to (``_rels/.rels``) and is read, if it is there, as the document has it:

- ``core`` (``docProps/core.xml`` usually): the Dublin Core and OPC core properties, e.g.
  ``{"dc:title": "Report", "dcterms:created": "2024-01-05T10:00:00Z", "cp:revision": "3"}``;
- ``extended`` (``docProps/app.xml``): the application's properties, e.g.
  ``{"Application": "Microsoft Office Word", "TitlesOfParts": {"vt:vector": [{"vt:lpstr": "Report"}]}}``;
- ``custom`` (``docProps/custom.xml``): the author's own, by name, each with its variant type, e.g.
  ``{"Client": {"vt:lpwstr": "Acme"}, "Reviewed": {"vt:bool": "true"}}``.

Names are qualified with the specification's own prefixes (``dc``, ``dcterms``, ``cp``, ``vt``; extended properties,
whose namespace is the part's default, unprefixed), whatever prefixes the part declares; an element in any other
namespace keeps Clark notation (``{namespace}name``). Values are the text as written, never converted (``"3"``, not
``3``). An element holding elements is a mapping of them, but a ``vt:vector`` or ``vt:array`` is a list, one
``{type: value}`` per item, in order. Attributes are not kept: ``xsi:type`` on dates is always W3CDTF, a vector's
``size`` and ``baseType`` follow from its items, and a custom property's ``fmtid`` and ``pid`` identify it only
within the part.

Best-effort: a set that is not there, is related more than once, or cannot be read (unsafe or malformed XML, beyond
the package's limits) is left out, as is an element named as a sibling is (which one is meant is ambiguous) and a
custom property without a name. Reading them never makes parsing fail.
"""

from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from yada.parsers import ParseError
from yada.providers.parsers.docx.package import DocxPackage, XmlEvent

CORE_PROPERTIES = "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties"
EXTENDED_PROPERTIES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties"
CUSTOM_PROPERTIES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties"

_PREFIXES = {
    "http://purl.org/dc/elements/1.1/": "dc:",
    "http://purl.org/dc/terms/": "dcterms:",
    "http://schemas.openxmlformats.org/package/2006/metadata/core-properties": "cp:",
    "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes": "vt:",
    "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties": "",
    "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties": "",
}
_LISTS = {"vt:vector", "vt:array"}
_MAX_DEPTH = 32


@dataclass(slots=True)
class _Element:
    name: str
    attributes: dict[str, str]
    children: list["_Element"] = field(default_factory=list)
    text: list[str] = field(default_factory=list)


def document_properties(package: DocxPackage) -> dict[str, Any]:
    """The package's document properties that can be read (see the module docstring); ``{}`` if none can."""
    properties: dict[str, Any] = {}
    for key, relationship_type, read in (
        ("core", CORE_PROPERTIES, _content),
        ("extended", EXTENDED_PROPERTIES, _content),
        ("custom", CUSTOM_PROPERTIES, _custom),
    ):
        try:
            parts = package.package_parts(relationship_type)
            if len(parts) == 1:
                value = read(_tree(package.iter_small_xml(parts[0])))
                properties[key] = value if isinstance(value, dict) else {}  # a root holding no element: none
        except Exception:  # best-effort (ADR 0015): this set is left out, whatever stops it being read
            continue
    return properties


def _tree(events: Iterator[XmlEvent]) -> _Element:
    """The part's root element. Raises ``ParseError`` past ``_MAX_DEPTH`` (the package's XML errors are its own)."""
    stack: list[_Element] = []
    root: _Element | None = None
    for event in events:
        if event.kind == "start":
            if len(stack) >= _MAX_DEPTH:
                raise ParseError(f"document properties nest more than {_MAX_DEPTH} deep")
            element = _Element(_name(event.name), dict(event.attributes))
            if stack:
                stack[-1].children.append(element)
            else:
                root = element
            stack.append(element)
        elif event.kind == "end":
            stack.pop()
        elif stack:
            stack[-1].text.append(event.text)
    if root is None:
        raise ParseError("document properties part has no root element")
    return root


def _content(element: _Element) -> Any:
    """An element's content: its text as written if it holds no element; otherwise its elements, by name (those
    named as a sibling is left out), or for a vector or array a list of them."""
    if not element.children:
        return "".join(element.text)
    if element.name in _LISTS:
        return [{child.name: _content(child)} for child in element.children]
    return {child.name: _content(child) for child in _unique(element.children, lambda child: child.name)}


def _custom(root: _Element) -> dict[str, Any]:
    """Custom properties by name, each its value with its variant type; one without a name, or named as another is,
    is left out."""
    named = [child for child in root.children if child.attributes.get("name")]
    return {child.attributes["name"]: _content(child) for child in _unique(named, lambda c: c.attributes["name"])}


def _unique(elements: list[_Element], key: Callable[[_Element], str]) -> list[_Element]:
    """``elements`` without those whose ``key`` another has: which is meant is ambiguous."""
    counts = Counter(key(element) for element in elements)
    return [element for element in elements if counts[key(element)] == 1]


def _name(clark: str) -> str:
    """A Clark-notation name, qualified with the specification's prefix for its namespace."""
    if not clark.startswith("{"):
        return clark
    namespace, local = clark[1:].split("}", 1)
    prefix = _PREFIXES.get(namespace)
    return clark if prefix is None else prefix + local
