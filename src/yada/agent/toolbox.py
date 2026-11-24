"""The agent's tools: searching, reading and outlining one collection's documents.

``CollectionToolbox`` is the only part of the agent that uses YADA's services: semantic search
(``RetrievalService``), the block tree (``NavigationService``) and bounded reading
(``ReadingService``, readable text). Every result is text for the model, in which each document,
section and passage shown carries its reference key (see ``refs``); the model names what it wants by
those keys, and cites passages with them.

- ``search_passages(query, limit)``: the collection's passages (FEUs) most similar to the query, each with
  its document, section path and pages.
- ``read_section(ref, part)``: a section (``H``), or the section around a passage (``S``), with its
  subsections, in reading order, a bounded part at a time; each block it shows becomes a passage.
- ``outline_document(document)``: a document's (``D``) section tree.

Tools only read, so running one again gives the same result: a resumed investigation can repeat an
unfinished call safely. Mistakes the model can correct (a bad argument, an unknown key, a part not
reached yet, a document no longer in the collection) are ``ToolError`` s, which the harness reports
to the model; anything else (the embedding model unavailable, storage failing) is raised.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from yada.agent.refs import Ref, References, RefKind
from yada.exceptions import YadaException
from yada.ids import BlockId, CollectionId, DocumentId
from yada.llm import ToolCall, ToolSpec
from yada.models import Block, BlockType
from yada.repositories.collection_repository import CollectionRepository
from yada.services.navigation_service import NavigationService, OutlineSection
from yada.services.reading_service import BlockContent, ReadingService
from yada.services.retrieval_service import InvalidSearchError, RetrievalService

HEADING_CHARS = 80
"""How much of a heading a path or outline shows."""


class ToolError(YadaException):
    """A tool call the model got wrong: the message tells it what to do instead."""


@dataclass(frozen=True, slots=True)
class ToolResult:
    content: str
    failed: bool = False


class Toolbox(Protocol):
    """The tools an agent can call, and what it is told about its documents."""

    def specs(self) -> list[ToolSpec]: ...

    def documents(self, refs: References) -> str:
        """The documents the tools work on, one per line with its key (assigned in ``refs``)."""
        ...

    def run(self, call: ToolCall, refs: References) -> ToolResult:
        """Run ``call``, naming what it shows with keys from ``refs`` (adding new ones). A ``ToolError``
        is returned as a failed result; other errors are raised."""
        ...


@dataclass(frozen=True, slots=True)
class ToolLimits:
    search_results: int = 5
    """The most passages one search returns."""
    read_chars: int = 6000
    """The most content one page of a read holds (characters of text)."""
    outline_sections: int = 120
    """The most sections an outline lists."""


SEARCH = "search_passages"
READ = "read_section"
OUTLINE = "outline_document"


class CollectionToolbox:
    """Tools over one collection's documents."""

    def __init__(
        self,
        collection_id: CollectionId,
        collections: CollectionRepository,
        retrieval: RetrievalService,
        navigation: NavigationService,
        reading: ReadingService,
        limits: ToolLimits = ToolLimits(),
    ) -> None:
        self._collection_id = collection_id
        self._collections = collections
        self._retrieval = retrieval
        self._navigation = navigation
        self._reading = reading
        self._limits = limits
        self._outlines: dict[DocumentId, tuple[OutlineSection, ...]] = {}
        self._tools: dict[str, Callable[[dict[str, Any], References], str]] = {
            SEARCH: self._search,
            READ: self._read,
            OUTLINE: self._outline,
        }

    def specs(self) -> list[ToolSpec]:
        limit = self._limits.search_results
        return [
            ToolSpec(
                SEARCH,
                "Search the collection's documents for the passages most relevant to a query (semantic search). "
                "Returns passages [S#] with their document [D#], section path [H#] and pages.",
                {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "What to look for, in natural language."},
                        "limit": {"type": "integer", "minimum": 1, "maximum": limit, "description": f"1 to {limit}."},
                    },
                    "required": ["query"],
                },
            ),
            ToolSpec(
                READ,
                "Read a section [H#] with its subsections, or the section around a passage [S#], in document "
                "order. A long read comes in parts: part 1 first, then part 2 and so on, as the result says. "
                "Every block shown gets a passage key [S#] you can cite.",
                {
                    "type": "object",
                    "properties": {
                        "ref": {"type": "string", "description": "A section key (H#) or passage key (S#)."},
                        "part": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Which part of a long read (1 first, then 2...); not a document page.",
                        },
                    },
                    "required": ["ref"],
                },
            ),
            ToolSpec(
                OUTLINE,
                "List a document's sections [H#] as a tree, to find where to read.",
                {
                    "type": "object",
                    "properties": {"document": {"type": "string", "description": "A document key (D#)."}},
                    "required": ["document"],
                },
            ),
        ]

    def documents(self, refs: References) -> str:
        lines = []
        for document_id in self._collections.document_ids(self._collection_id):
            document = self._navigation.document(document_id)
            ref = refs.add(RefKind.DOCUMENT, document.id, Path(document.location).name)
            lines.append(f"[{ref.key}] {ref.label} ({document.file_type.value})")
        return "\n".join(lines)

    def run(self, call: ToolCall, refs: References) -> ToolResult:
        tool = self._tools.get(call.name)
        if tool is None:
            return ToolResult(f"error: there is no tool {call.name!r}; use {', '.join(self._tools)}", failed=True)
        try:
            return ToolResult(tool(call.arguments, refs))
        except ToolError as error:
            return ToolResult(f"error: {error}", failed=True)

    # --- search ----------------------------------------------------------------------------

    def _search(self, arguments: dict[str, Any], refs: References) -> str:
        query = _text(arguments, "query")
        limit = _integer(arguments, "limit", self._limits.search_results, 1, self._limits.search_results)
        try:
            found = self._retrieval.search(self._collection_id, query, limit)
        except InvalidSearchError as error:
            raise ToolError(str(error)) from error
        lines = [f'search_passages "{found.query}": {len(found.results)} passage(s)']
        if found.unsearched:
            lines[0] += f" ({len(found.unsearched)} document(s) could not be searched: not embedded)"
        for result in found.results:
            unit = result.unit
            document = refs.add(RefKind.DOCUMENT, result.document.id, Path(result.document.location).name)
            location = self._navigation.locate_unit(unit)
            path = [self._section_ref(section, refs) for section in location.sections]
            label = " > ".join([document.label, *(p.label for p in path)])
            passage = refs.add(
                RefKind.PASSAGE,
                result.document.id,
                label,
                unit.block_ids,
                unit.id,
                unit.pages,
                location.scope.id if location.scope is not None else None,
            )
            where = " > ".join([f"[{document.key}] {document.label}", *(f"[{p.key}] {p.label}" for p in path)])
            lines.append(f"\n[{passage.key}] {where}{_pages(unit.pages)} · score {result.score:.2f}")
            lines.append(unit.text)
        return "\n".join(lines)

    # --- read ------------------------------------------------------------------------------

    def _read(self, arguments: dict[str, Any], refs: References) -> str:
        ref = self._ref(_text(arguments, "ref"), refs, (RefKind.SECTION, RefKind.PASSAGE))
        page = _integer(arguments, "part", 1, 1, None)
        if ref.kind is RefKind.PASSAGE:
            if ref.section_id is None:
                raise ToolError(f"{ref.key} is not in any section: it was shown in full")
            section = self._navigation.get_block(ref.section_id)
            ref = self._section_ref(section, refs)
        self._check_member(ref.document_id)
        (section_id,) = ref.block_ids
        if page == 1:
            content = self._reading.read(section_id, size=self._limits.read_chars)
        else:
            cursor = refs.cursor(ref.key, page)
            if cursor is None:
                raise ToolError(f"read part {page - 1} of {ref.key} first (or it has no part {page})")
            content = self._reading.resume(cursor, size=self._limits.read_chars)
        document = refs.add(RefKind.DOCUMENT, content.document.id, Path(content.document.location).name)
        lines = [f"read_section [{ref.key}] {ref.label} ([{document.key}] {document.label}), part {page}"]
        sections: list[tuple[int, BlockId]] = []  # the sections enclosing the next item: (depth, block)
        for item in content.contents:
            while sections and sections[-1][0] >= item.depth:
                sections.pop()
            indent = "  " * item.depth
            if item.block.type is BlockType.SECTION and item.offset == 0:
                heading = self._section_ref(item.block, refs)
                lines.append(f"{indent}[{heading.key}] {heading.label}")
                sections.append((item.depth, item.block.id))
                continue
            enclosing = sections[-1][1] if sections else ref.block_ids[0]
            lines.append(self._passage(item, enclosing, document, refs, indent))
        if content.cursor is not None:
            refs.set_cursor(ref.key, page + 1, content.cursor)
            lines.append(f'(more: read_section ref "{ref.key}" part {page + 1})')
        else:
            lines.append(f"(end of {ref.key})")
        return "\n".join(lines)

    def _passage(self, item: BlockContent, section_id: BlockId, document: Ref, refs: References, indent: str) -> str:
        pages = _item_pages(item)
        section = refs.get(refs.key_of(RefKind.SECTION, section_id) or "")
        label = " > ".join(p for p in (document.label, section.label if section else "") if p)
        passage = refs.add(RefKind.PASSAGE, document.document_id, label, (item.block.id,), None, pages, section_id)
        part = ""
        if not item.complete:
            end = item.offset + len(item.data or "")
            part = f" (part: characters {item.offset}-{end} of {item.size}{', continues' if item.continues else ''})"
        if item.data is None:
            text = "(no text available)"
        elif isinstance(item.data, bytes):
            text = item.data.decode("utf-8", "replace")
            part += f" ({item.media_type} source)"
        else:
            text = item.data
            if item.form.value == "source" and item.media_type:
                part += f" ({item.media_type} source)"
        return f"{indent}[{passage.key}] {item.block.type.value}{_pages(pages)}{part}\n{text}"

    # --- outline ---------------------------------------------------------------------------

    def _outline(self, arguments: dict[str, Any], refs: References) -> str:
        document = self._ref(_text(arguments, "document"), refs, (RefKind.DOCUMENT,))
        self._check_member(document.document_id)
        lines: list[str] = []
        omitted = 0

        def visit(sections: Sequence[OutlineSection], depth: int) -> None:
            nonlocal omitted
            for section in sections:
                if len(lines) < self._limits.outline_sections:
                    ref = self._section_ref(section.block, refs, section.heading)
                    lines.append(f"{'  ' * depth}[{ref.key}] {ref.label}{_pages(ref.pages)}")
                else:
                    omitted += 1
                visit(section.subsections, depth + 1)

        visit(self._sections(document.document_id), 0)
        header = f"outline_document [{document.key}] {document.label}: {len(lines) + omitted} section(s)"
        footer = [f"({omitted} more not listed; search or read a section to go deeper)"] if omitted else []
        return "\n".join([header, *lines, *footer]) if lines else f"{header}: it has no headings"

    # --- helpers ---------------------------------------------------------------------------

    def _sections(self, document_id: DocumentId) -> tuple[OutlineSection, ...]:
        if document_id not in self._outlines:
            self._outlines[document_id] = self._navigation.outline(document_id)
        return self._outlines[document_id]

    def _heading(self, section: Block) -> str:
        def find(sections: Sequence[OutlineSection]) -> str | None:
            for candidate in sections:
                if candidate.block.id == section.id:
                    return candidate.heading
                found = find(candidate.subsections)
                if found is not None:
                    return found
            return None

        return find(self._sections(section.document_id)) or ""

    def _section_ref(self, section: Block, refs: References, heading: str | None = None) -> Ref:
        key = refs.key_of(RefKind.SECTION, section.id)
        if key is not None:
            existing = refs.get(key)
            assert existing is not None
            return existing
        text = " ".join((heading if heading is not None else self._heading(section)).split()) or "(untitled)"
        if len(text) > HEADING_CHARS:
            text = text[: HEADING_CHARS - 1] + "…"
        return refs.add(RefKind.SECTION, section.document_id, text, (section.id,), pages=_block_pages(section))

    def _ref(self, key: str, refs: References, kinds: tuple[RefKind, ...]) -> Ref:
        ref = refs.get(key.strip().strip("[]"))
        wanted = " or ".join(f"{kind.value}#" for kind in kinds)
        if ref is None or ref.kind not in kinds:
            raise ToolError(f"{key!r} is not a {wanted} key shown in this session")
        return ref

    def _check_member(self, document_id: DocumentId) -> None:
        if document_id not in self._collections.document_ids(self._collection_id):
            raise ToolError("that document is no longer in the collection")


def _text(arguments: dict[str, Any], name: str) -> str:
    value = arguments.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ToolError(f"{name!r} must be a non-empty string")
    return value.strip()


def _integer(arguments: dict[str, Any], name: str, default: int, low: int, high: int | None) -> int:
    value = arguments.get(name, default)
    if value is None:
        return default
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value)
    if not isinstance(value, int) or isinstance(value, bool) or value < low or (high is not None and value > high):
        bounds = f"from {low}" + (f" to {high}" if high is not None else "")
        raise ToolError(f"{name!r} must be a whole number {bounds}")
    return value


def _block_pages(block: Block) -> tuple[int, ...]:
    location: dict[str, Any] = block.source_location
    first, last = location.get("start_page"), location.get("end_page")
    if isinstance(first, int) and isinstance(last, int):
        return tuple(range(first, last + 1))
    return ()


def _item_pages(item: BlockContent) -> tuple[int, ...]:
    ranges = item.metadata.get("pages")
    if ranges:
        return tuple(sorted({page for _, _, page in ranges}))
    return _block_pages(item.block)


def _pages(pages: Sequence[int]) -> str:
    if not pages:
        return ""
    first, last = min(pages) + 1, max(pages) + 1
    return f" · p.{first}" if first == last else f" · p.{first}-{last}"
