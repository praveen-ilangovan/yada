"""The agent's tools: searching, browsing, navigating and reading one collection's documents, and keeping notes.

``CollectionToolbox`` is the only part of the agent that uses YADA's services: semantic search
(``RetrievalService``), the block tree (``NavigationService``), bounded reading (``ReadingService``,
readable text) and content coverage (``CoverageService``), and the investigation's memory
(``yada.investigation.InvestigationMemory``) through its interface. Every result is text for the model,
in which each document, section and passage shown carries its reference key (see ``refs``); the model
names what it wants by those keys, and cites passages with them. The model decides how much to explore
and read.

- ``list_documents(limit, part)``: the collection's documents in the order they were added, each with its key, name
  and file type, a part at a time. The model is told only the collection's name and how many documents it holds
  (``collection``): this is how it learns their keys.
- ``search_collection(query, method, scope, limit, part, match, stem, fuzzy, order)``: the FEUs of the collection, or
  of one document or section (``scope``), that match a query, by meaning (``method`` ``semantic``:
  ``RetrievalService``, the FEUs ranked by similarity) or by the words they contain (``lexical``:
  ``LexicalSearchService``, the matching FEUs, by relevance or in document order; ``match``, ``stem``, ``fuzzy`` and
  ``order`` are lexical only: a semantic search ignores them). Both are paged alike (``limit`` per ``part``), and every
  response states the same things: how many FEUs there are in all (the ranked candidates, or the matches), how many
  the part returns, how many of those no earlier search or listing in the turn returned, the part, and whether more
  follow. Each FEU is shown with its content type (``content_types``: Text, Table, Image or Code, from its blocks'
  types; section headings and body are Text).
- ``list_sections(scope, limit, part)``: a document's (``D``) whole section tree, or one section's (``H``) subtree,
  numbered by outline position, with complete headings, a part at a time (``limit`` per part).
- ``search_sections(query, scope, limit, part)``: the sections whose heading contains the text (case and whitespace
  ignored), in the collection, a document or a section's subtree, in outline order (documents in the collection's
  order), a part at a time (``limit`` per part).
- ``navigate_document(start, to, limit, part)``: from a section (``H``) or a block (``S``), its parent, its children,
  its previous or next sibling, or the block before or after it in reading order; from a document (``D``), its
  top-level blocks. Children come a part at a time (``limit`` per part). An FEU is a unit of discovery, not a block:
  given one, it moves nowhere and lists the FEU's first source block (saying when the FEU starts part-way into it),
  where navigation can start (``_not_navigable``; a failed call).
- ``read_section(section, part, chars, mode)``: a section (``H``), or the section containing an FEU or block
  (``S``), with its subsections, in reading order, a bounded part at a time (cursor-based, in order); each block it
  shows becomes a passage.
- ``read_document(start, page, before, part, chars, mode)``: reading order from a document's beginning, one of its
  source pages, a section or a block (from its beginning) or an FEU (where its text starts in its first block, its
  first span's start: ``_entry``), optionally from a few blocks before it, on across section boundaries
  to the end of the document, a bounded part at a time (cursor-based, in order): as far as the model chooses, a whole
  document if need be. ``chars`` and ``before`` above their configured maximums are taken as the maximums.
- ``read_page(document, page, part, chars, mode)``: exactly the blocks whose content is on one source page
  (1-based), in reading order, each whole (``ReadingService.read_page``), a bounded part at a time (cursor-based,
  in order).
- ``list_feus(scope, limit, part)``: a document's stored FEUs (or a section's, with its subsections) in document
  order, every one, a part at a time, shown as the searches show them, under the same keys.
- ``list_blocks(scope, types, limit, part)``: every block of a document or section in reading order, at every
  depth, with type, pages and a preview; optionally only some block types (tables, images, code...), each then with
  its section path.
- ``read_document_info(document)``: one document's file type, source and date added, pages, blocks by type, FEUs
  (their size, and how many hold each content type), whether each search method can search it (and why not), and the
  collections it is in.

How much one part of a read holds is the model's choice (``chars``, at least 1; more than
``ToolLimits.read_chars_max`` is taken as the maximum); ``read_chars`` when it does not say. Each part may differ.
``read_document``, ``read_section`` and ``read_page`` treat it alike. Reads show readable text (``mode`` ``text``, the
default) or each block's original source (``source``).

The session's notebook, and content coverage:

- ``list_notes(limit, part)``, ``search_notes(query, limit, part)``, ``read_note(note)``,
  ``create_note(text, title, sources)``, ``update_note(note, text, title, sources)``, ``delete_note(note)``:
  arbitrary notes (``N#``) the model keeps for itself for the session, optionally referring to FEUs or blocks
  (``S#``). Their size is bounded (``ToolLimits.note_chars_max``, ``note_title_chars_max``): a longer text or title
  is refused, never cut. The model sees a note only when it reads one: nothing puts notes into its context;
- ``read_coverage(scope, show, period, limit, part)``: how much of the collection, a document or a section has
  reached the model, in content blocks (covered, partially covered, uncovered, unavailable), in the turn or the
  session: per document, per section one level down, or as the stretches not covered, a part at a time.

The session's events (``list_events``, ``read_event``, ``search_events``) are the harness's: see ``eventlog``.

Whatever content a tool presents is recorded in the memory (``InvestigationMemory.record_shown``), block by block,
whichever tool presented it, as complete or partial, conservatively: a block a read shows whole, or to its end (a
read always starts at a block's beginning); the blocks of an FEU made of whole blocks (``search_collection``,
``list_feus``), but those of an FEU that splits a block as partial; a preview (``navigate_document``,
``list_blocks``) that shows all of the block's text, and any other as partial. Coverage measures it, from stored
block records only, never content: ``read_coverage`` on request, and ``content_coverage``, the turn's per document,
which the harness shows the model once, as the investigation state ending its context (see ``context``), never in a
tool result.

Both searches, and ``list_feus``, also record the FEUs they return in the turn (``retrieved.TurnRetrieval``), only
to say how many of those they return no search or listing returned before in the turn.

Tools read the documents and change nothing but the memory and the turn's returned FEUs, whose changes the
harness records with the call's result (or discards, if it was not recorded): so a resumed investigation can
repeat an unfinished call safely. Arguments a tool does not take are refused, and the tool is not run.
Mistakes the model can correct (a bad argument, an unknown key, a part not reached yet, a document no
longer in the collection, a page a document does not have) are ``ToolError`` s, which the harness reports to
the model; anything else (the embedding model unavailable, storage failing) is raised.
"""

import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from yada.agent.eventlog import unknown_tool
from yada.agent.refs import Entity, Ref, References, RefKind
from yada.agent.retrieved import TurnRetrieval
from yada.embeddings import EmbeddingModelUnavailableError
from yada.exceptions import YadaException
from yada.ids import BlockId, CollectionId, DocumentId, UnitId
from yada.investigation import Extent, InvestigationMemory, InvestigationMemoryError, Note, Source
from yada.lexical import LexicalMode, LexicalOrder, LexicalSearchError
from yada.llm import ToolCall, ToolSpec
from yada.models import Block, BlockType, Document
from yada.projection import PROJECTED
from yada.repositories.block_repository import BlockNotFoundError
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.document_repository import DocumentNotFoundError
from yada.repositories.unit_repository import UnitsNotFoundError
from yada.services.coverage_service import Coverage, CoverageService, SectionCoverage, State, Tally
from yada.services.document_service import DocumentService
from yada.services.embedding_service import EmbeddingService
from yada.services.lexical_service import LexicalSearchService
from yada.services.navigation_service import (
    UNKNOWN_HEADING,
    NavigationService,
    OutlineSection,
    PagesNotAvailableError,
    section_title,
)
from yada.services.reading_service import BlockContent, ContentPage, ReadingService, ReadMode
from yada.services.retrieval_service import InvalidSearchError, NothingToSearchError, RetrievalService
from yada.services.unit_service import UnitService
from yada.units import EmbeddingUnit, UnitKind


class ToolError(YadaException):
    """A tool call the model got wrong: the message states what was wrong (ADR 0003: facts, no suggestions)."""


@dataclass(frozen=True, slots=True)
class Described:
    """A key with what is known about the entity it names, resolved from the entity itself (never stored with the
    key): its document, label (a document's name, a section's heading, a passage's place: the words the model is
    shown), blocks, FEU, source pages (0-based, where the format has pages) and, for a passage, its section. The same,
    kept structured for those who show it: its document's name and recorded type, and where it is in the document
    (``section_path``: its sections, outermost first; a section's ends with itself; ``()`` before any heading;
    ``None`` for a document)."""

    key: str
    kind: RefKind
    document_id: DocumentId
    label: str
    block_ids: tuple[BlockId, ...] = ()
    unit_id: UnitId | None = None
    pages: tuple[int, ...] = ()
    section_id: BlockId | None = None
    document_name: str | None = None
    document_file_type: str | None = None
    section_path: "tuple[PathSection, ...] | None" = None


@dataclass(frozen=True, slots=True)
class PathSection:
    """A section on a path: its block, and its stored heading (``None`` when it is not known, ADR 0014)."""

    block_id: BlockId
    heading: str | None


@dataclass(frozen=True, slots=True)
class ToolResult:
    content: str
    failed: bool = False


class Toolbox(Protocol):
    """The tools an agent can call, and what it is told about its collection."""

    def specs(self) -> list[ToolSpec]: ...

    def collection(self) -> str:
        """The collection the tools work on, as the model is told of it: its name and how many documents it holds."""
        ...

    def content_coverage(self, refs: References, notes: InvestigationMemory) -> str:
        """The turn's content coverage of each document as the model is shown it (what ``notes`` holds as shown in
        the turn), or nothing to show. Assigns no keys."""
        ...

    def describe(self, ref: Ref) -> Described:
        """What ``ref`` names, resolved from the entity."""
        ...

    def run(self, call: ToolCall, refs: References, notes: InvestigationMemory, retrieved: TurnRetrieval) -> ToolResult:
        """Run ``call``, naming what it shows with keys from ``refs`` (adding new ones), recording in
        ``notes`` what content it shows and what it notes, and in ``retrieved`` the units (FEUs) it returns. A
        ``ToolError`` is returned as a failed result; other errors are raised."""
        ...


CONTENT_COVERAGE = (
    "[Content coverage for this turn, kept by YADA (not part of any tool result): how many of each document's "
    "content blocks have been presented to you completely (covered), in part (partially covered) or not at all "
    "(uncovered) this turn, whichever tool presented them; unavailable: their type has no content that can be "
    "presented]"
)


@dataclass(frozen=True, slots=True)
class ToolLimits:
    search_results: int = 5
    """How many FEUs a search returns when the model does not say."""
    read_chars: int = 6000
    """How much content one part of a read holds when the model does not say (characters of text)."""
    search_results_max: int = 20
    """The most FEUs the model may ask one search for."""
    read_chars_max: int = 24_000
    """The most content the model may ask one part of a read to hold."""
    children_listed: int = 120
    """How many blocks one part of ``navigate_document``'s children holds when the model does not say
    (``Settings.agent_children_listed``)."""
    children_listed_max: int = 240
    """The most blocks the model may ask one part of ``navigate_document``'s children to hold
    (``Settings.agent_children_listed_max``)."""
    preview_chars: int = 120
    """How much of a block's or a note's text a preview shows (``Settings.agent_preview_chars``)."""
    sections_found: int = 20
    """How many sections one part of ``search_sections`` holds when the model does not say
    (``Settings.agent_sections_found``)."""
    sections_found_max: int = 100
    """The most sections the model may ask one part of ``search_sections`` to hold
    (``Settings.agent_sections_found_max``)."""
    sections_listed: int = 120
    """How many sections one part of ``list_sections`` holds when the model does not say
    (``Settings.agent_sections_listed``)."""
    sections_listed_max: int = 240
    """The most sections the model may ask one part of ``list_sections`` to hold
    (``Settings.agent_sections_listed_max``)."""
    documents_listed: int = 20
    """How many documents one part of ``list_documents`` holds when the model does not say
    (``Settings.agent_documents_listed``)."""
    read_before_max: int = 20
    """The most blocks of preceding context the model may ask ``read_document`` to start with
    (``Settings.agent_read_before_max``)."""
    documents_listed_max: int = 100
    """The most documents the model may ask one part of ``list_documents`` to hold
    (``Settings.agent_documents_listed_max``)."""
    blocks_listed: int = 120
    """How many blocks one part of ``list_blocks`` holds when the model does not say
    (``Settings.agent_blocks_listed``)."""
    blocks_listed_max: int = 240
    """The most blocks the model may ask one part of ``list_blocks`` to hold (``Settings.agent_blocks_listed_max``)."""
    feus_listed: int = 5
    """How many FEUs one part of ``list_feus`` holds when the model does not say (``Settings.agent_feus_listed``)."""
    feus_listed_max: int = 20
    """The most FEUs the model may ask one part of ``list_feus`` to hold (``Settings.agent_feus_listed_max``)."""
    coverage_listed: int = 120
    """How many rows (documents, sections or stretches) one part of ``read_coverage`` holds when the model does not
    say (``Settings.agent_coverage_listed``)."""
    coverage_listed_max: int = 240
    """The most rows the model may ask one part of ``read_coverage`` to hold
    (``Settings.agent_coverage_listed_max``)."""
    notes_listed: int = 20
    """How many notes one part of ``list_notes`` or ``search_notes`` holds when the model does not say
    (``Settings.agent_notes_listed``)."""
    notes_listed_max: int = 100
    """The most notes the model may ask one part of ``list_notes`` or ``search_notes`` to hold
    (``Settings.agent_notes_listed_max``)."""
    note_chars_max: int = 4000
    """The longest note text: a note is read back into the context, so it stays a bounded size; a longer one is
    refused (``Settings.agent_note_chars_max``)."""
    note_title_chars_max: int = 120
    """The longest note title; a longer one is refused (``Settings.agent_note_title_chars_max``)."""


LIST_DOCUMENTS = "list_documents"
SEARCH = "search_collection"
METHODS = ("semantic", "lexical")
MATCHES = {"all": LexicalMode.WORDS, "any": LexicalMode.ANY, "phrase": LexicalMode.PHRASE}
"""``match`` values, as the lexical search's modes."""
LEXICAL_ONLY = ("match", "stem", "fuzzy", "order")
LIST_SECTIONS = "list_sections"
SEARCH_SECTIONS = "search_sections"
NAVIGATE = "navigate_document"
READ = "read_section"
READ_DOCUMENT = "read_document"
CREATE_NOTE = "create_note"
LIST_NOTES = "list_notes"
SEARCH_NOTES = "search_notes"
READ_NOTE = "read_note"
UPDATE_NOTE = "update_note"
DELETE_NOTE = "delete_note"
COVERAGE = "read_coverage"
SHOW = ("sections", "uncovered")
PERIODS = {"turn": "this turn", "session": "this session"}
LIST_FEUS = "list_feus"
DOCUMENT_INFO = "read_document_info"
LIST_BLOCKS = "list_blocks"
READ_PAGE = "read_page"
DIRECTIONS = ("parent", "children", "previous_sibling", "next_sibling", "previous_block", "next_block")
"""Siblings are blocks at the same level in the same parent; ``previous_block`` and ``next_block`` are the adjacent
blocks in reading order, at any level."""
NOWHERE = {
    "parent": "it is at the top level",
    "children": "it has none",
    "previous_sibling": "it has no previous sibling",
    "next_sibling": "it has no next sibling",
    "previous_block": "it is at the start of the document",
    "next_block": "it is at the end of the document",
}
"""Why ``navigate_document`` reaches nothing in each direction."""
MODES = tuple(ReadMode)
_Tool = Callable[[dict[str, Any], References, InvestigationMemory], str]
_RetrievalTool = Callable[[dict[str, Any], References, InvestigationMemory, TurnRetrieval], str]


@dataclass(frozen=True, slots=True)
class _Entry:
    """A section in a document's outline: its position (1-based, in outline order), depth and section."""

    position: int
    depth: int
    section: OutlineSection


class CollectionToolbox:
    """Tools over one collection's documents."""

    def __init__(
        self,
        collection_id: CollectionId,
        collections: CollectionRepository,
        retrieval: RetrievalService,
        lexical: LexicalSearchService,
        units: UnitService,
        documents: DocumentService,
        embeddings: EmbeddingService,
        navigation: NavigationService,
        reading: ReadingService,
        coverage: CoverageService,
        limits: ToolLimits = ToolLimits(),
    ) -> None:
        self._collection_id = collection_id
        self._collections = collections
        self._retrieval = retrieval
        self._lexical = lexical
        self._units = units
        self._documents = documents
        self._embeddings = embeddings
        self._navigation = navigation
        self._reading = reading
        self._coverage = coverage
        self._limits = limits
        self._outlines: dict[DocumentId, list[_Entry]] = {}
        self._retrieval_tools: dict[str, _RetrievalTool] = {
            SEARCH: self._search,
            LIST_FEUS: self._list_feus,
        }
        self._tools: dict[str, _Tool] = {
            LIST_DOCUMENTS: self._list_documents,
            DOCUMENT_INFO: self._document_info,
            LIST_SECTIONS: self._list_sections,
            SEARCH_SECTIONS: self._search_sections,
            NAVIGATE: self._navigate,
            READ: self._read,
            READ_DOCUMENT: self._read_document,
            READ_PAGE: self._read_page,
            LIST_BLOCKS: self._list_blocks,
            LIST_NOTES: self._list_notes,
            SEARCH_NOTES: self._search_notes,
            CREATE_NOTE: self._create_note,
            READ_NOTE: self._read_note,
            UPDATE_NOTE: self._update_note,
            DELETE_NOTE: self._delete_note,
            COVERAGE: self._read_coverage,
        }
        self._arguments = {spec.name: tuple(spec.parameters["properties"]) for spec in self.specs()}
        self._names = [spec.name for spec in self.specs()]

    def specs(self) -> list[ToolSpec]:
        limit, most = self._limits.search_results, self._limits.search_results_max
        chars = {
            "type": "integer",
            "minimum": 1,
            "maximum": self._limits.read_chars_max,
            "description": f"How many characters this part may hold ({self._limits.read_chars} if not given).",
        }
        mode = {
            "type": "string",
            "enum": list(MODES),
            "description": "Optional: text (readable text, the default) or source (each block's original content "
            "as stored, unchanged: e.g. Markdown, table markup).",
        }
        sources = {
            "type": "array",
            "items": {"type": "string"},
            "description": "Optional: the FEUs or blocks (S#) the note refers to.",
        }
        note = {"type": "string", "description": "The note (N#)."}
        notes_limit = {
            "type": "integer",
            "minimum": 1,
            "maximum": self._limits.notes_listed_max,
            "description": f"Notes per part ({self._limits.notes_listed} if not given).",
        }
        list_part = {"type": "integer", "minimum": 1, "description": "Which part of the list (1 first)."}
        listed = (
            "how many notes there are in all, how many this part returns and their positions, the part, and "
            "whether more follow; then each note with its key [N#], title, the beginning of its text and the keys "
            "[S#] of its sources."
        )
        return [
            ToolSpec(
                LIST_DOCUMENTS,
                "Lists the documents in the collection, with their keys.\n\n"
                "Use it: to see which documents the collection holds and get their keys [D#], to search or read one "
                "of them.\n\n"
                "Returns: how many documents there are in all, how many this part returns, the part, and whether more "
                "follow; then each document's key [D#], name and file type, in the order they were added.",
                {
                    "type": "object",
                    "properties": {
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": self._limits.documents_listed_max,
                            "description": f"Documents per part (1 to {self._limits.documents_listed_max}; "
                            f"{self._limits.documents_listed} if not given).",
                        },
                        "part": {"type": "integer", "minimum": 1, "description": "Which part of the list (1 first)."},
                    },
                },
            ),
            ToolSpec(
                SEARCH,
                "Searches the collection, or one document or section, for the FEUs that match a query, by meaning or "
                "by the words they contain. An FEU is a unit of discovery: to read what it was found in, give its key "
                "to read_document or read_section; to move through the document, navigate from the blocks they "
                "show.\n\n"
                "Use it: semantic when you know what you are looking for but not its wording (a scene, an idea, an "
                "argument); lexical for exact words (names, terms, quotations, references) and to find every FEU that "
                "contains them.\n\n"
                "Returns: how many FEUs there are in all (the ranked candidates for semantic, the matches for "
                "lexical), how many this part returns and how many of those no earlier search or listing in this turn "
                "returned, the part, and whether more follow; then each FEU with its key [S#], document [D#], section "
                "path [H#], pages, content type (Text, Table, Image or Code), score (and, for lexical, how often the "
                "words occur) and its text.",
                {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "What to find."},
                        "method": {
                            "type": "string",
                            "enum": list(METHODS),
                            "description": "Search by meaning (semantic), or by the words as written (lexical).",
                        },
                        "scope": {
                            "type": "string",
                            "description": "Optional: a document (D#), or a section (H#) with its subsections, to "
                            "search instead of the whole collection.",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": most,
                            "description": f"FEUs per part (1 to {most}; {limit} if not given).",
                        },
                        "part": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Which part of the results (1 if not given).",
                        },
                        "match": {
                            "type": "string",
                            "enum": list(MATCHES),
                            "description": "Lexical only (ignored by semantic): FEUs with all the words (all, the "
                            "default), any of them (any), or the exact phrase (phrase).",
                        },
                        "stem": {
                            "type": "boolean",
                            "description": "Lexical only (ignored by semantic): also match grammatical variants "
                            "(connect, connected, connection). Default false.",
                        },
                        "fuzzy": {
                            "type": "boolean",
                            "description": "Lexical only (ignored by semantic): also match spelling variants and "
                            "typos. Default false.",
                        },
                        "order": {
                            "type": "string",
                            "enum": [o.value for o in LexicalOrder],
                            "description": "Lexical only (ignored by semantic): best match first (relevance, the "
                            "default), or reading order (document).",
                        },
                    },
                    "required": ["query", "method"],
                },
            ),
            ToolSpec(
                LIST_FEUS,
                "Lists a document's FEUs, or a section's with its subsections, in document order, with their text, "
                "a part at a time.\n\n"
                "Use it: to go through a document or section FEU by FEU, with the same keys the searches return.\n\n"
                "Returns: the scope, how many FEUs there are in all, the part, how many it returns and their "
                "positions, how many of them no search or listing returned before in this turn, and whether more "
                "follow; then each FEU as search_collection shows one: its key [S#], document and section path, "
                "pages, content type and text.",
                {
                    "type": "object",
                    "properties": {
                        "scope": {
                            "type": "string",
                            "description": "A document (D#), or a section (H#) with its subsections.",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": self._limits.feus_listed_max,
                            "description": f"FEUs per part ({self._limits.feus_listed} if not given).",
                        },
                        "part": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Which part of the list (1 first).",
                        },
                    },
                    "required": ["scope"],
                },
            ),
            ToolSpec(
                DOCUMENT_INFO,
                "Describes a document: what it is, its size and structure, its FEUs and how it can be searched.\n\n"
                "Use it: to learn what a document is and how its content can be reached, before investigating it.\n\n"
                "Returns: the document's key [D#] and name, file type, source and date added; its pages; its blocks, "
                "in all and by type; its FEUs, their maximum size in tokens and how many hold each content type (Text, "
                "Table, Image, Code); "
                "whether each search method can search it, and why not; and the collections it belongs to.",
                {
                    "type": "object",
                    "properties": {"document": {"type": "string", "description": "The document to describe (D#)."}},
                    "required": ["document"],
                },
            ),
            ToolSpec(
                LIST_SECTIONS,
                "Lists a document's sections, or a section's subsections, as a numbered tree.\n\n"
                "Use it: to see how a document is organised and get its sections' keys, to read or search one of "
                "them.\n\n"
                "Returns: how many sections there are in all, how many this part returns and their positions, the "
                "part, and whether more follow; then each section, indented by depth, with its position in the "
                "document's outline, its key [H#], its heading and its pages.",
                {
                    "type": "object",
                    "properties": {
                        "scope": {
                            "type": "string",
                            "description": "A document (D#), or a section (H#) with its subsections.",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": self._limits.sections_listed_max,
                            "description": f"Sections per part ({self._limits.sections_listed} if not given).",
                        },
                        "part": {"type": "integer", "minimum": 1, "description": "Which part of the list (1 first)."},
                    },
                    "required": ["scope"],
                },
            ),
            ToolSpec(
                SEARCH_SECTIONS,
                "Searches section headings for the text given, in the collection, a document or a section's "
                "subsections.\n\n"
                "Use it: to find a section by its title (a chapter, part or named section) when you know some of its "
                "heading's words.\n\n"
                "Returns: how many sections match in all, how many this part returns and their positions, the part, "
                "and whether more follow; then each section with its document [D#], section path [H#], heading, "
                "position in its document's outline and pages, in outline order.",
                {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Text the heading contains (case and spacing ignored).",
                        },
                        "scope": {
                            "type": "string",
                            "description": "Optional: a document (D#), or a section (H#) with its subsections, to "
                            "search instead of the whole collection.",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": self._limits.sections_found_max,
                            "description": f"Sections per part ({self._limits.sections_found} if not given).",
                        },
                        "part": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Which part of the results (1 first).",
                        },
                    },
                    "required": ["query"],
                },
            ),
            ToolSpec(
                NAVIGATE,
                "Moves through a document's structure from a section, a block or a document: to its parent, its "
                "children, its sibling before or after it, or the block before or after it in reading order. An FEU "
                "is a unit of discovery, not a block of the document: it is not a start (given one, it moves nowhere "
                "and shows the FEU's first block instead); read from it with read_document or read_section, and move "
                "from the blocks they show.\n\n"
                "Use it: to see what surrounds a block or section, such as the section a block is in, a section's "
                "subsections and content, or what comes next, without reading it all.\n\n"
                "Returns: where it moved from and in which direction, how many blocks there are in all (and why "
                "none, if none), how many this part returns and their positions, the part, and whether more follow; "
                "then each block: a section as its key [H#] and heading, any other block as its key [S#], type, "
                "pages and a preview.",
                {
                    "type": "object",
                    "properties": {
                        "start": {
                            "type": "string",
                            "description": "Where to move from: a section (H#), a block (S#, as reads and listings "
                            "show blocks), or a document (D#, children only).",
                        },
                        "to": {
                            "type": "string",
                            "enum": list(DIRECTIONS),
                            "description": "Siblings are at the same level in the same parent; previous_block and "
                            "next_block are the adjacent blocks in reading order, at any level.",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": self._limits.children_listed_max,
                            "description": "Blocks per part, for children; ignored otherwise "
                            f"({self._limits.children_listed} if not given).",
                        },
                        "part": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Which part, for children (1 first); ignored otherwise.",
                        },
                    },
                    "required": ["start", "to"],
                },
            ),
            ToolSpec(
                LIST_BLOCKS,
                "Lists every block of a document, or of a section with its subsections, in document order and at "
                "every depth, a part at a time. You can keep only some block types, such as tables, images or code.\n\n"
                "Use it: to see everything a document or section holds, every block of every type, whether or not "
                "an FEU holds it, and get each block's key.\n\n"
                "Returns: the scope and any types, how many blocks there are in all, the part, how many it returns "
                "and their positions, and whether more follow; then each block, indented by depth: a section as "
                "[H#] with its heading, any other block as [S#] with its type, pages and a preview; with types, each "
                "block's section path.",
                {
                    "type": "object",
                    "properties": {
                        "scope": {
                            "type": "string",
                            "description": "A document (D#), or a section (H#) with its subsections.",
                        },
                        "types": {
                            "type": "array",
                            "items": {"type": "string", "enum": [t.value for t in BlockType]},
                            "description": "Optional: only blocks of these types.",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": self._limits.blocks_listed_max,
                            "description": f"Blocks per part ({self._limits.blocks_listed} if not given).",
                        },
                        "part": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Which part of the list (1 first).",
                        },
                    },
                    "required": ["scope"],
                },
            ),
            ToolSpec(
                READ,
                "Reads a section with its subsections, in order, a part at a time. Given an FEU or block, it reads the "
                "section that contains it.\n\n"
                "Use it: to read one section completely, such as a chapter or part found by a search or a list.\n\n"
                "Returns: the section, its document, the part and whether more follow; the section path where the "
                "part begins below the section's top level; then each block in reading order: a section as its "
                "heading [H#], any other block as [S#] with its type, pages and content.",
                {
                    "type": "object",
                    "properties": {
                        "section": {
                            "type": "string",
                            "description": "The section to read (H#), or an FEU or block (S#) whose section to read.",
                        },
                        "part": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Which part of the read (1 first); parts are read in order.",
                        },
                        "chars": chars,
                        "mode": mode,
                    },
                    "required": ["section"],
                },
            ),
            ToolSpec(
                READ_DOCUMENT,
                "Reads a document in order from where you choose: its beginning, a section, an FEU or block, or a "
                "page; on across sections to the document's end, a part at a time. From an FEU, it starts where the "
                "FEU's text starts in its block.\n\n"
                "Use it: to read a document continuously beyond one section: from the start, from a search result, or "
                "from a page.\n\n"
                "Returns: where the read starts, the document, the part and whether more follow; the section path "
                "where the part begins inside a section; then each block in reading order: a section as its heading "
                "[H#], any other block as [S#] with its type, pages and content.",
                {
                    "type": "object",
                    "properties": {
                        "start": {
                            "type": "string",
                            "description": "Where to start: a document (D#) from its beginning, a section (H#) from "
                            "its heading, a block (S#) from its beginning, or an FEU (S#) where its text starts.",
                        },
                        "page": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "With a document (D#) only: start at this source page instead (1 first).",
                        },
                        "before": {
                            "type": "integer",
                            "minimum": 0,
                            "maximum": self._limits.read_before_max,
                            "description": "Blocks of preceding context to start with (0 if not given).",
                        },
                        "part": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Which part of the read (1 first); parts are read in order.",
                        },
                        "chars": chars,
                        "mode": mode,
                    },
                    "required": ["start"],
                },
            ),
            ToolSpec(
                READ_PAGE,
                "Reads one source page of a document: every block with content on it, in reading order, a part at a "
                "time. A block that runs over several pages is shown whole. Only for documents with source pages, "
                "such as PDFs.\n\n"
                "Use it: to read what is on a page, such as a page a search result or a citation points to, without "
                "reading on past it.\n\n"
                "Returns: the document, the page, the part and whether more follow; the section path where the part "
                "begins inside a section; then each block in reading order: a section as its heading [H#], any other "
                "block as [S#] with its type, pages and content.",
                {
                    "type": "object",
                    "properties": {
                        "document": {"type": "string", "description": "The document (a D# key)."},
                        "page": {"type": "integer", "minimum": 1, "description": "The source page (1 first)."},
                        "part": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Which part of the read (1 first); parts are read in order.",
                        },
                        "chars": chars,
                        "mode": mode,
                    },
                    "required": ["document", "page"],
                },
            ),
            ToolSpec(
                LIST_NOTES,
                "Lists your notes for this session in the order you created them, a part at a time.\n\n"
                "Use it: to see what you have noted, and the notes' keys.\n\n"
                "Returns: " + listed,
                {"type": "object", "properties": {"limit": notes_limit, "part": list_part}},
            ),
            ToolSpec(
                SEARCH_NOTES,
                "Searches your notes for the words given, in their titles and text: notes with more of the words "
                "first, then the most recent.\n\n"
                "Use it: to find what you noted about something.\n\n"
                "Returns: the query, " + listed,
                {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Words to look for."},
                        "limit": notes_limit,
                        "part": list_part,
                    },
                    "required": ["query"],
                },
            ),
            ToolSpec(
                READ_NOTE,
                "Reads one note in full, with its sources.\n\n"
                "Use it: to recall a note's whole content and what it refers to.\n\n"
                "Returns: its key [N#] and title; its text; then each source with its key [S#], place, pages and how "
                "much of it has been presented to you this session (its coverage).",
                {"type": "object", "properties": {"note": note}, "required": ["note"]},
            ),
            ToolSpec(
                CREATE_NOTE,
                "Creates a note for this session: any text you want to keep, with an optional title and the FEUs or "
                "blocks it refers to. Notes last for the whole session, also when older tool results are left out of "
                "the conversation to save space; you see one only when you read it.\n\n"
                "Use it: to keep findings, open questions or plans you need later in the session.\n\n"
                "Returns: its key [N#] and title; then any source not covered this session, with its coverage.",
                {
                    "type": "object",
                    "properties": {
                        "text": {
                            "type": "string",
                            "description": f"The note (at most {self._limits.note_chars_max} characters).",
                        },
                        "title": {
                            "type": "string",
                            "description": f"Optional: a short title (at most {self._limits.note_title_chars_max} "
                            "characters).",
                        },
                        "sources": sources,
                    },
                    "required": ["text"],
                },
            ),
            ToolSpec(
                UPDATE_NOTE,
                "Changes a note: what you give is replaced, the rest kept.\n\n"
                "Use it: to correct or extend a note, or change what it refers to.\n\n"
                "Returns: its key [N#] and title; then any source not covered this session, with its coverage.",
                {
                    "type": "object",
                    "properties": {
                        "note": note,
                        "text": {
                            "type": "string",
                            "description": f"Optional: the new text (at most {self._limits.note_chars_max} "
                            "characters).",
                        },
                        "title": {
                            "type": "string",
                            "description": 'Optional: the new title ("" removes it).',
                        },
                        "sources": {**sources, "description": "Optional: the new sources (S#; [] removes them)."},
                    },
                    "required": ["note"],
                },
            ),
            ToolSpec(
                DELETE_NOTE,
                "Deletes a note.\n\n"
                "Use it: to remove a note that is wrong or no longer needed.\n\n"
                "Returns: the deleted note's key [N#] and title.",
                {"type": "object", "properties": {"note": note}, "required": ["note"]},
            ),
            ToolSpec(
                COVERAGE,
                "Reports how much of the collection, a document or a section has been presented to you, in content "
                "blocks (every block but section headings): covered (its complete content), partially covered, "
                "uncovered (none of it) or unavailable (its type has no content that can be presented), whichever "
                "tool presented it, in this turn or this session.\n\n"
                "Use it: to see what has not been presented to you yet, and where it is.\n\n"
                "Returns: the scope, what is listed and the period; how many there are in all, how many this part "
                "returns and their positions, the part, and whether more follow; the scope's totals; then each "
                "document with its totals; or each section one level down, with its position in the document's "
                "outline, key [H#], heading, pages and totals (consecutive sections with nothing covered or "
                "partially covered in one row); or each stretch of consecutive blocks not covered, with its first "
                "and last keys [S#], pages and totals.",
                {
                    "type": "object",
                    "properties": {
                        "scope": {
                            "type": "string",
                            "description": "Optional: a document (D#), or a section (H#) with its subsections; the "
                            "whole collection if not given.",
                        },
                        "show": {
                            "type": "string",
                            "enum": list(SHOW),
                            "description": "With a scope (ignored without one): its sections one level down (sections, "
                            "if not given), or its stretches of blocks not covered (uncovered).",
                        },
                        "period": {
                            "type": "string",
                            "enum": list(PERIODS),
                            "description": "What was presented this turn (turn, if not given) or this session.",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": self._limits.coverage_listed_max,
                            "description": f"Rows per part ({self._limits.coverage_listed} if not given).",
                        },
                        "part": {"type": "integer", "minimum": 1, "description": "Which part of the list (1 first)."},
                    },
                },
            ),
        ]

    def content_coverage(self, refs: References, notes: InvestigationMemory) -> str:
        """For each document of the collection, its content blocks by how much of them was presented this turn.
        Assigns no keys: a document without one (added to the collection since the turn began) is named."""
        lines = [CONTENT_COVERAGE]
        document_ids = self._collections.document_ids(self._collection_id)
        tallies = self._coverage.tallies({d: notes.shown(d, turn=True) for d in document_ids})
        for document_id in document_ids:
            name = Path(self._navigation.document(document_id).location).name
            key = refs.key_of(RefKind.DOCUMENT, document_id)
            label = f"[{key}] {name}" if key is not None else name
            lines.append(f"{label}: {_tally(tallies[document_id])}")
        return "\n".join(lines)

    def collection(self) -> str:
        name = self._collections.get(self._collection_id).name
        return f"{name} ({len(self._collections.document_ids(self._collection_id))} document(s))"

    def run(self, call: ToolCall, refs: References, notes: InvestigationMemory, retrieved: TurnRetrieval) -> ToolResult:
        if call.name not in self._arguments:
            return ToolResult(unknown_tool(call.name, self._names), failed=True)
        known = self._arguments[call.name]
        unknown = [name for name in call.arguments if name not in known]
        if unknown:
            listed = ", ".join(repr(name) for name in unknown)
            return ToolResult(
                f"error: {call.name} has no argument {listed} (it was not run); its arguments are: {', '.join(known)}",
                failed=True,
            )
        try:
            if call.name in self._retrieval_tools:
                return ToolResult(self._retrieval_tools[call.name](call.arguments, refs, notes, retrieved))
            return ToolResult(self._tools[call.name](call.arguments, refs, notes))
        except ToolError as error:
            return ToolResult(f"error: {error}", failed=True)
        except InvestigationMemoryError as error:
            return ToolResult(f"error: {error}", failed=True)

    # --- the collection ------------------------------------------------------------------------

    def _list_documents(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        limit = _limit(arguments, self._limits.documents_listed, self._limits.documents_listed_max)
        part = _integer(arguments, "part", 1, 1, None)
        document_ids = self._collections.document_ids(self._collection_id)
        offset = (part - 1) * limit
        shown = document_ids[offset : offset + limit]
        span = f" ({offset + 1}-{offset + len(shown)})" if shown else ""
        more = offset + len(shown) < len(document_ids)
        lines = [
            f"{LIST_DOCUMENTS}: {len(document_ids)} document(s) in all; part {part}: {len(shown)} returned{span}; "
            f"{'more follow' if more else 'no more'}"
        ]
        for document_id in shown:
            document = self._navigation.document(document_id)
            ref = self._document_ref(document, refs)
            lines.append(f"[{ref.key}] {ref.label} ({document.file_type.value})")
        if more:
            lines.append(f"(more: {LIST_DOCUMENTS} with the same arguments and part {part + 1})")
        return "\n".join(lines)

    # --- search ----------------------------------------------------------------------------

    def _search(
        self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory, retrieved: TurnRetrieval
    ) -> str:
        query = _text(arguments, "query")
        method = _choice(arguments, "method", METHODS)
        if method is None:
            raise ToolError(f"'method' must be one of {', '.join(METHODS)}")
        # The lexical-only options (LEXICAL_ONLY) are read in the lexical branch only: a semantic search ignores them.
        limit = _limit(arguments, self._limits.search_results, self._limits.search_results_max)
        part = _integer(arguments, "part", 1, 1, None)
        scope = (
            self._ref(_text(arguments, "scope"), refs, (RefKind.DOCUMENT, RefKind.SECTION))
            if arguments.get("scope")
            else None
        )
        if scope is not None:
            self._check_member(scope.document_id)
        documents = [scope.document_id] if scope is not None else None
        section = scope.block_ids[0] if scope is not None and scope.kind is RefKind.SECTION else None
        offset = (part - 1) * limit
        notes_lines: list[str] = []
        if method == "semantic":
            how, reason, absent = "semantic", "not embedded", ""
            try:
                semantic = self._retrieval.search(self._collection_id, query, limit, documents, section, offset)
            except InvalidSearchError as error:
                raise ToolError(str(error)) from error
            except NothingToSearchError:  # no document in scope is embedded: nothing to rank
                total, hits = 0, []
                unsearched = documents or list(self._collections.document_ids(self._collection_id))
            else:
                total = semantic.total
                hits = [(r.document, r.unit, f"score {r.score:.2f}") for r in semantic.results]
                unsearched = list(semantic.unsearched)
        else:
            match = _choice(arguments, "match", tuple(MATCHES)) or "all"
            order = LexicalOrder(_choice(arguments, "order", tuple(LexicalOrder)) or LexicalOrder.RELEVANCE)
            stemmed, fuzzy = _flag(arguments, "stem"), _flag(arguments, "fuzzy")
            try:
                found = self._lexical.search(
                    self._collection_id,
                    query,
                    MATCHES[match],
                    limit,
                    offset,
                    documents,
                    section,
                    order,
                    stemmed,
                    fuzzy,
                )
            except LexicalSearchError as error:
                raise ToolError(str(error)) from error
            how = ", ".join(
                [
                    "lexical",
                    f"match {match}",
                    *(["stem"] if stemmed else []),
                    *(["fuzzy"] if fuzzy else []),
                    order.value,
                ]
            )
            total = found.total
            hits = [(h.document, h.unit, f"score {h.score:.2f} · {h.occurrences} occurrence(s)") for h in found.results]
            unsearched = list(found.unindexed)
            reason = "no stored FEUs"
            what = {"all": "all of", "any": "any of", "phrase": "the phrase"}[match]
            absent = f" (no FEU contains {what}: {' '.join(found.words)})" if total == 0 else ""
            if (stemmed or fuzzy) and hits:
                matched = "; ".join(
                    f"{word}: {', '.join(terms)}" for word, terms in zip(found.words, found.terms, strict=True)
                )
                notes_lines.append(f"(matching terms: {matched})")
        within = f" in [{scope.key}] {scope.label}" if scope is not None else ""
        new = _new(retrieved, [(document.id, unit.id) for document, unit, _ in hits])
        span = f" ({offset + 1}-{offset + len(hits)})" if hits else ""
        more = offset + len(hits) < total
        lines = [
            f'{SEARCH} "{query}" ({how}){within}: {total} FEU(s) in all{absent}; '
            f"part {part}: {len(hits)} returned{span}, {new} not returned before in this turn; "
            f"{'more follow' if more else 'no more'}"
        ]
        if unsearched:
            names = ", ".join(Path(self._navigation.document(d).location).name for d in unsearched)
            lines[0] += f" ({len(unsearched)} document(s) not searched, {reason}: {names})"
        lines += notes_lines
        for document, unit, detail in hits:
            lines += self._passage_lines(document, unit, refs, notes, detail)
            retrieved.record(document.id, [unit.id])
        if more:
            lines.append(f"\n(more: {SEARCH} with the same arguments and part {part + 1})")
        return "\n".join(lines)

    def _list_feus(
        self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory, retrieved: TurnRetrieval
    ) -> str:
        scope = self._ref(_text(arguments, "scope"), refs, (RefKind.DOCUMENT, RefKind.SECTION))
        self._check_member(scope.document_id)
        limit = _limit(arguments, self._limits.feus_listed, self._limits.feus_listed_max)
        part = _integer(arguments, "part", 1, 1, None)
        try:
            units = list(self._units.get(scope.document_id).units)
            absent = ""
        except UnitsNotFoundError:
            units, absent = [], " (it has no stored FEUs)"
        if scope.kind is RefKind.SECTION:
            units = [u for u in units if scope.block_ids[0] in u.section_ids]
        offset = (part - 1) * limit
        shown = units[offset : offset + limit]
        new = _new(retrieved, [(scope.document_id, unit.id) for unit in shown])
        span = f" ({offset + 1}-{offset + len(shown)})" if shown else ""
        more = offset + len(shown) < len(units)
        lines = [
            f"{LIST_FEUS} [{scope.key}] {scope.label}: {len(units)} FEU(s) in all{absent}; part {part}: "
            f"{len(shown)} returned{span}, {new} not returned before in this turn; "
            f"{'more follow' if more else 'no more'}"
        ]
        found_in = self._navigation.document(scope.document_id)
        for unit in shown:
            lines += self._passage_lines(found_in, unit, refs, notes)
            retrieved.record(found_in.id, [unit.id])
        if more:
            lines.append(f"\n(more: {LIST_FEUS} with the same arguments and part {part + 1})")
        return "\n".join(lines)

    def _document_info(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        document = self._ref(_text(arguments, "document"), refs, (RefKind.DOCUMENT,))
        self._check_member(document.document_id)
        found = self._navigation.document(document.document_id)
        counts = self._navigation.type_counts(document.document_id)
        pages = f"{found.page_count} page(s)" if found.page_count is not None else "no source pages"
        by_type = ", ".join(f"{counts[t]} {t.value}" for t in BlockType if counts.get(t))
        try:
            stored = self._units.get(document.document_id)
        except UnitsNotFoundError:
            feus, lexical = "0 FEU(s)", "not available (no FEUs)"
        else:
            made_from = list({block_id for unit in stored.units for block_id in unit.block_ids})
            types = {block.id: block.type for block in self._navigation.get_blocks(made_from)}
            kinds = Counter(content_types(types[i] for i in unit.block_ids) for unit in stored.units)
            by_kind = ", ".join(f"{n} {kind}" for kind, n in sorted(kinds.items(), key=lambda k: _kind_order(k[0])))
            feus = f"{len(stored.units)} FEU(s) of up to {stored.config.token_budget} tokens: {by_kind}"
            lexical = "available"
        semantic = self._semantic_availability(document.document_id)
        names = [self._collections.get(c).name for c in self._collections.collection_ids(document.document_id)]
        added = found.created_at.strftime("%Y-%m-%d")
        return "\n".join(
            [
                f"{DOCUMENT_INFO} [{document.key}] {document.label}",
                f"file type {found.file_type.value}; source {found.source_type.value}; added {added}",
                f"{pages}; {sum(counts.values())} block(s): {by_type or 'none'}",
                feus,
                f"lexical search: {lexical}; semantic search: {semantic}",
                f"collections: {', '.join(names) or 'none'}",
            ]
        )

    def _semantic_availability(self, document_id: DocumentId) -> str:
        """Whether a semantic search can search the document: only embeddings under the current embedding settings
        (the spec a query is compared with) count."""
        stored = self._embeddings.stored_specs(document_id)
        if not stored:
            return "not available (not embedded)"
        try:
            current = self._embeddings.current_spec()
        except EmbeddingModelUnavailableError:
            return "not available (the embedding model is unavailable)"
        if any(spec.id == current.id for spec in stored):
            return "available"
        return "not available (not embedded with the current embedding settings)"

    def _scope(self, arguments: dict[str, Any], refs: References) -> tuple[Described | None, Described | None]:
        """A search's scope: the document or section given (the section's, if both), and the section."""
        document = (
            self._ref(_text(arguments, "document"), refs, (RefKind.DOCUMENT,)) if arguments.get("document") else None
        )
        section = self._ref(_text(arguments, "section"), refs, (RefKind.SECTION,)) if arguments.get("section") else None
        if document is not None and section is not None and section.document_id != document.document_id:
            raise ToolError(f"{section.key} is not in {document.key}")
        scope = section or document
        if scope is not None:
            self._check_member(scope.document_id)
        return scope, section

    def _passage_lines(
        self, found_in: Document, unit: EmbeddingUnit, refs: References, notes: InvestigationMemory, detail: str = ""
    ) -> list[str]:
        """A found unit as a passage: its key, document, section path, pages, any ``detail`` and text (shown)."""
        document = self._document_ref(found_in, refs)
        location = self._navigation.locate_unit(unit)
        path = [self._section_ref(section, refs) for section in location.sections]
        passage = refs.add(RefKind.PASSAGE, Entity.UNIT, unit.id)
        where = " > ".join([f"[{document.key}] {document.label}", *(f"[{p.key}] {p.label}" for p in path)])
        whole = Extent.PARTIAL if unit.kind is UnitKind.SPLIT else Extent.COMPLETE  # a split FEU: not told which
        notes.record_shown(found_in.id, unit.block_ids, whole)
        detail = f" · {detail}" if detail else ""
        kinds = content_types(block.type for block in location.blocks)
        return [f"\n[{passage.key}] {where}{_pages(unit.pages)} · {kinds}{detail}", unit.text]

    # --- structure -------------------------------------------------------------------------

    def _list_sections(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        scope = self._ref(_text(arguments, "scope"), refs, (RefKind.DOCUMENT, RefKind.SECTION))
        self._check_member(scope.document_id)
        limit = _limit(arguments, self._limits.sections_listed, self._limits.sections_listed_max)
        part = _integer(arguments, "part", 1, 1, None)
        entries = self._entries(scope.document_id)
        if scope.kind is RefKind.SECTION:
            entries = self._subtree(entries, scope.block_ids[0])
        label = scope.label
        offset = (part - 1) * limit
        shown = entries[offset : offset + limit]
        span = f" ({offset + 1}-{offset + len(shown)})" if shown else ""
        more = offset + len(shown) < len(entries)
        lines = [
            f"{LIST_SECTIONS} [{scope.key}] {label}: {len(entries)} section(s) in all; part {part}: "
            f"{len(shown)} returned{span}; {'more follow' if more else 'no more'}"
        ]
        base = min((entry.depth for entry in entries), default=0)
        for entry in shown:
            ref = self._section_ref(entry.section.block, refs)
            indent = "  " * (entry.depth - base)
            lines.append(f"{indent}{entry.position}. [{ref.key}] {ref.label}{_pages(ref.pages)}")
        if more:
            lines.append(f"(more: {LIST_SECTIONS} with the same arguments and part {part + 1})")
        return "\n".join(lines)

    def _search_sections(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        query = _text(arguments, "query")
        scope = (
            self._ref(_text(arguments, "scope"), refs, (RefKind.DOCUMENT, RefKind.SECTION))
            if arguments.get("scope")
            else None
        )
        if scope is not None:
            self._check_member(scope.document_id)
        limit = _limit(arguments, self._limits.sections_found, self._limits.sections_found_max)
        part = _integer(arguments, "part", 1, 1, None)
        if scope is None:
            entries = [e for d in self._collections.document_ids(self._collection_id) for e in self._entries(d)]
        elif scope.kind is RefKind.SECTION:
            entries = self._subtree(self._entries(scope.document_id), scope.block_ids[0])
        else:
            entries = self._entries(scope.document_id)
        wanted = _normal(query)
        matches = [  # a heading not known cannot match
            entry for entry in entries if entry.section.heading is not None and wanted in _normal(entry.section.heading)
        ]
        offset = (part - 1) * limit
        shown = matches[offset : offset + limit]
        span = f" ({offset + 1}-{offset + len(shown)})" if shown else ""
        more = offset + len(shown) < len(matches)
        within = f" in [{scope.key}] {scope.label}" if scope is not None else ""
        lines = [
            f'{SEARCH_SECTIONS} "{query}"{within}: {len(matches)} section(s) in all; part {part}: '
            f"{len(shown)} returned{span}; {'more follow' if more else 'no more'}"
        ]
        for entry in shown:
            block = entry.section.block
            document = self._document_ref(self._navigation.document(block.document_id), refs)
            path = [self._section_ref(a, refs) for a in self._navigation.ancestors(block.id)]
            ref = self._section_ref(block, refs)
            where = " > ".join([f"[{document.key}] {document.label}", *(f"[{p.key}] {p.label}" for p in path)])
            lines.append(f"{where} > [{ref.key}] {ref.label} · position {entry.position}{_pages(ref.pages)}")
        if more:
            lines.append(f"(more: {SEARCH_SECTIONS} with the same arguments and part {part + 1})")
        return "\n".join(lines)

    def _navigate(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        ref = self._ref(_text(arguments, "start"), refs, (RefKind.SECTION, RefKind.PASSAGE, RefKind.DOCUMENT))
        to = _text(arguments, "to")
        if to not in DIRECTIONS:
            raise ToolError(f"'to' must be one of {', '.join(DIRECTIONS)}")
        self._check_member(ref.document_id)
        if ref.unit_id is not None:
            raise ToolError(self._not_navigable(ref, refs, notes))
        children = to == "children"  # limit and part page the children: ignored for the other directions
        limit = _limit(arguments, self._limits.children_listed, self._limits.children_listed_max) if children else 1
        part = _integer(arguments, "part", 1, 1, None) if children else 1
        if ref.kind is RefKind.DOCUMENT:
            if to != "children":
                raise ToolError("from a document, only 'children' can be reached")
            blocks = self._navigation.top_level(ref.document_id)
        else:
            first, last = ref.block_ids[0], ref.block_ids[-1]
            if to == "children":
                if ref.kind is RefKind.PASSAGE and len(ref.block_ids) > 1:
                    raise ToolError(f"{ref.key} spans several blocks, so it has no children")
                blocks = self._navigation.children(first)
            else:
                found = {
                    "parent": self._navigation.parent,
                    "previous_sibling": self._navigation.previous_sibling,
                    "previous_block": self._navigation.previous,
                }.get(to)
                block = (
                    found(first)
                    if found is not None
                    else (self._navigation.next(last) if to == "next_block" else self._navigation.next_sibling(last))
                )
                blocks = [block] if block is not None else []
        none = f" ({NOWHERE[to]})" if not blocks else ""
        offset = (part - 1) * limit
        shown = blocks[offset : offset + limit]
        span = f" ({offset + 1}-{offset + len(shown)})" if shown else ""
        more = offset + len(shown) < len(blocks)
        lines = [
            f"{NAVIGATE} [{ref.key}] {ref.label} to {to}: {len(blocks)} block(s) in all{none}; part {part}: "
            f"{len(shown)} returned{span}; {'more follow' if more else 'no more'}"
        ]
        lines += self._listing(shown, refs, notes)
        if more:
            lines.append(f"(more: {NAVIGATE} with the same arguments and part {part + 1})")
        return "\n".join(lines)

    def _not_navigable(self, ref: Described, refs: References, notes: InvestigationMemory) -> str:
        """Why an FEU is not a start for ``navigate_document``, and its first source block, listed as a navigation
        lists a block (key, type, pages, preview): where to navigate from instead. Said apart when the FEU enters
        that block part-way, a position in it, not the block."""
        assert ref.unit_id is not None
        first = self._navigation.get_block(ref.block_ids[0])
        unit = self._units.get_many([ref.unit_id]).get(ref.unit_id)
        where = " (the FEU starts part-way into it)" if unit is not None and self._part_way(unit) else ""
        return "\n".join(
            [
                f"{ref.key} is an FEU, a unit of discovery, not a block of the document: {NAVIGATE} moves from a "
                f"document, a section or a block, and did not move. The FEU's first source block{where}:",
                *self._listing([first], refs, notes),
            ]
        )

    def _listing(
        self,
        blocks: Sequence[Block],
        refs: References,
        notes: InvestigationMemory,
        paths: dict[BlockId, str] | None = None,
    ) -> list[str]:
        """One line per block: a section's key and heading; any other block's key, type, pages and preview; and,
        in ``paths``, where each block is (its section path)."""
        paths = paths or {}
        content = [b for b in blocks if b.type is not BlockType.SECTION]
        previews = dict(zip((b.id for b in content), self._reading.texts(content), strict=True)) if content else {}
        shown: dict[Extent, list[BlockId]] = {Extent.COMPLETE: [], Extent.PARTIAL: []}
        lines = []
        for block in blocks:
            if block.type is BlockType.SECTION:
                section = self._section_ref(block, refs)
                where = paths.get(block.id, "")
                lines.append(f"[{section.key}] section{where}: {section.label}{_pages(section.pages)}")
                continue
            passage = self._block_ref(block, refs)
            text = previews.get(block.id)
            preview = " ".join(text.split()) if isinstance(text, str) else ""
            if preview:  # all of its text, its spacing aside, or some of it
                whole = len(preview) <= self._limits.preview_chars
                shown[Extent.COMPLETE if whole else Extent.PARTIAL].append(block.id)
            preview = _clip(preview, self._limits.preview_chars) if preview else "(no text available)"
            where = paths.get(block.id, "")
            lines.append(f"[{passage.key}] {block.type.value}{_pages(passage.pages)}{where}: {preview}")
        for extent, block_ids in shown.items():
            if block_ids:
                notes.record_shown(content[0].document_id, block_ids, extent)
        return lines

    # --- reading ---------------------------------------------------------------------------

    def _read(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        given = self._ref(_text(arguments, "section"), refs, (RefKind.SECTION, RefKind.PASSAGE))
        part = _integer(arguments, "part", 1, 1, None)
        size = self._read_size(arguments)
        ref = given
        if given.kind is RefKind.PASSAGE:
            if given.section_id is None:
                raise ToolError(f"{given.key} is not in any section")
            ref = self._section_ref(self._navigation.get_block(given.section_id), refs)
        self._check_member(ref.document_id)
        (section_id,) = ref.block_ids
        mode = _mode(arguments)
        cursor_key = ref.key if mode is ReadMode.TEXT else f"{ref.key}:{mode.value}"
        if part == 1:
            content = self._reading.read(section_id, size=size, mode=mode)
        else:
            cursor = refs.cursor(cursor_key, part)
            if cursor is None:
                raise ToolError(f"read part {part - 1} first (or the read has no part {part})")
            content = self._reading.resume(cursor, size=size)
        document = self._document_ref(content.document, refs)
        reached = f", the section of [{given.key}]" if given is not ref else ""
        more = content.cursor is not None
        lines = [
            f"{READ} [{ref.key}] {ref.label} ([{document.key}] {document.label}){reached}, part {part}"
            f"{_mode_note(mode)}; {'more follow' if more else 'no more'}"
        ]
        first = content.contents[0].block if content.contents else None
        if first is not None and first.id != section_id:
            sections = [a for a in self._navigation.ancestors(first.id) if a.type is BlockType.SECTION]
            top = next(i for i, a in enumerate(sections) if a.id == section_id)  # the path from the section read
            path = [self._section_ref(a, refs) for a in sections[top:]]
            lines.append("(in " + " > ".join(f"[{p.key}] {p.label}" for p in path) + ")")
        lines += self._items(content, refs)
        _examine(content, notes)
        if more:
            assert content.cursor is not None
            refs.set_cursor(cursor_key, part + 1, content.cursor)
            lines.append(f"(more: {READ} with the same arguments and part {part + 1})")
        elif part == 1 and len(content.contents) <= 1:
            lines.append("(nothing beyond its heading)")
        return "\n".join(lines)

    def _read_document(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        ref = self._ref(_text(arguments, "start"), refs, (RefKind.DOCUMENT, RefKind.SECTION, RefKind.PASSAGE))
        self._check_member(ref.document_id)
        number = None if arguments.get("page") is None else _integer(arguments, "page", 1, 1, None)
        if number is not None and ref.kind is not RefKind.DOCUMENT:
            raise ToolError("'page' applies to a D# start only")
        before = min(_integer(arguments, "before", 0, 0, None), self._limits.read_before_max)
        part = _integer(arguments, "part", 1, 1, None)
        size = self._read_size(arguments)
        mode = _mode(arguments)
        cursor_key = f"{READ_DOCUMENT}:{ref.key}:{number or ''}:{before}:{mode.value}"
        entry = ""
        if part == 1:
            start = self._read_start(ref, number, before)
            offset, entry = self._entry(ref, start, before, mode)
            content = self._reading.read_on(start.id, size=size, mode=mode, offset=offset)
        else:
            cursor = refs.cursor(cursor_key, part)
            if cursor is None:
                raise ToolError(f"read part {part - 1} first (or the read has no part {part})")
            content = self._reading.resume(cursor, size=size)
        document = self._document_ref(content.document, refs)
        if ref.kind is RefKind.DOCUMENT:
            origin = "the beginning" if number is None else f"page {number}"
        else:
            origin = f"[{ref.key}] {ref.label}" if ref.kind is RefKind.SECTION else f"[{ref.key}]{entry}"
        context = f", starting {before} block(s) before it" if before else ""
        more = content.cursor is not None
        lines = [
            f"{READ_DOCUMENT} [{document.key}] {document.label} from {origin}{context}, part {part}{_mode_note(mode)}; "
            f"{'more follow' if more else 'no more'}"
        ]
        lines += self._in_path(content, refs)
        lines += self._items(content, refs)
        _examine(content, notes)
        if content.cursor is not None:
            refs.set_cursor(cursor_key, part + 1, content.cursor)
            lines.append(f"(more: {READ_DOCUMENT} with the same arguments and part {part + 1})")
        return "\n".join(lines)

    def _entry(self, ref: Described, start: Block, before: int, mode: ReadMode) -> tuple[int, str]:
        """Where ``read_document`` enters ``start``, the first block of FEU ``ref``: at the FEU's position in it (its
        first span's start, in the block's readable text, or its stored content for a block without readable text,
        such as a table) when the FEU starts part-way into it (``_part_way``); with a note for the header when a
        source read cannot enter there. At the block's beginning for any other start, or with blocks ``before``."""
        if ref.unit_id is None or before:
            return 0, ""
        unit = self._units.get_many([ref.unit_id]).get(ref.unit_id)
        if unit is None or unit.spans[0].block_id != start.id or not self._part_way(unit):
            return 0, ""
        if mode is ReadMode.SOURCE and start.type in PROJECTED:
            return 0, " (from the beginning of its block: the FEU's position is in the block's readable text)"
        offset = unit.spans[0].start
        if start.type not in PROJECTED:  # its stored content is read: as bytes, if stored so
            (stored,) = self._documents.get_contents([start])
            if isinstance(stored.data, bytes):  # a span counts the decoded text's characters (as the unit builder
                encoding = stored.metadata.get("encoding") or "utf-8"  # decoded it); a read, the stored bytes
                offset = len(stored.data.decode(encoding, "replace")[:offset].encode(encoding))
        return offset, ""

    def _part_way(self, unit: EmbeddingUnit) -> bool:
        """Whether FEU ``unit`` starts part-way into its first block: an earlier FEU holds the block's text before
        it. (A block's first FEU starts at the block, even where its span skips content no FEU holds, such as a Word
        table's properties before its first row.)"""
        first = unit.spans[0]
        if first.start == 0:
            return False
        earlier = self._units.get(unit.document_id).units[: unit.position]
        return any(span.block_id == first.block_id for other in earlier for span in other.spans)

    def _read_page(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        document = self._ref(_text(arguments, "document"), refs, (RefKind.DOCUMENT,))
        self._check_member(document.document_id)
        number = _integer(arguments, "page", 1, 1, None)
        part = _integer(arguments, "part", 1, 1, None)
        size = self._read_size(arguments)
        mode = _mode(arguments)
        header = f"{READ_PAGE} [{document.key}] {document.label} page {number}, part {part}{_mode_note(mode)}"
        cursor_key = f"{READ_PAGE}:{document.key}:{number}:{mode.value}"
        if part == 1:
            if not self._blocks_on_page(document, number):
                return f"{header}; no more\n(nothing on this page)"
            content = self._reading.read_page(document.document_id, number - 1, size=size, mode=mode)
        else:
            cursor = refs.cursor(cursor_key, part)
            if cursor is None:
                raise ToolError(f"read part {part - 1} first (or the read has no part {part})")
            content = self._reading.resume(cursor, size=size)
        more = content.cursor is not None
        lines = [f"{header}; {'more follow' if more else 'no more'}"]
        lines += self._in_path(content, refs)
        lines += self._items(content, refs)
        _examine(content, notes)
        if content.cursor is not None:
            refs.set_cursor(cursor_key, part + 1, content.cursor)
            lines.append(f"(more: {READ_PAGE} with the same arguments and part {part + 1})")
        return "\n".join(lines)

    def _in_path(self, content: ContentPage, refs: References) -> list[str]:
        """The "(in ...)" line of a part of ``read_document`` or ``read_page``: the sections its first block is in."""
        first = content.contents[0].block if content.contents else None
        if first is None:
            return []
        ancestors = [a for a in self._navigation.ancestors(first.id) if a.type is BlockType.SECTION]
        if not ancestors:
            return []
        path = [self._section_ref(a, refs) for a in ancestors]
        return ["(in " + " > ".join(f"[{p.key}] {p.label}" for p in path) + ")"]

    def _list_blocks(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        scope = self._ref(_text(arguments, "scope"), refs, (RefKind.DOCUMENT, RefKind.SECTION))
        self._check_member(scope.document_id)
        names = _strings(arguments, "types")
        known = [t.value for t in BlockType]
        unknown = [n for n in names if n.lower() not in known]
        if unknown:
            raise ToolError(f"'types' must be among {', '.join(known)}, not {', '.join(unknown)}")
        wanted = {BlockType(n.lower()) for n in names}
        limit = _limit(arguments, self._limits.blocks_listed, self._limits.blocks_listed_max)
        part = _integer(arguments, "part", 1, 1, None)
        walked = list(
            self._documents.walk(scope.document_id)
            if scope.kind is RefKind.DOCUMENT
            else self._documents.walk_subtree(scope.block_ids[0])
        )
        depths: dict[BlockId, int] = {}
        for block in walked:
            depths[block.id] = depths[block.parent_id] + 1 if block.parent_id in depths else 0
        listed = [b for b in walked if not wanted or b.type in wanted]
        offset = (part - 1) * limit
        shown = listed[offset : offset + limit]
        kinds = f" ({', '.join(sorted(t.value for t in wanted))})" if wanted else ""
        span = f" ({offset + 1}-{offset + len(shown)})" if shown else ""
        more = offset + len(shown) < len(listed)
        lines = [
            f"{LIST_BLOCKS} [{scope.key}] {scope.label}{kinds}: {len(listed)} block(s) in all; part {part}: "
            f"{len(shown)} returned{span}; {'more follow' if more else 'no more'}"
        ]
        paths = {block.id: self._in_sections(block, refs) for block in shown} if wanted else None
        base = min((depths[block.id] for block in shown), default=0)
        lines += [
            "  " * (depths[block.id] - base) + line
            for block, line in zip(shown, self._listing(shown, refs, notes, paths), strict=True)
        ]
        if more:
            lines.append(f"(more: {LIST_BLOCKS} with the same arguments and part {part + 1})")
        return "\n".join(lines)

    def _in_sections(self, block: Block, refs: References) -> str:
        """ " (in [H#] heading > ...)": the sections ``block`` is in, from the top; nothing for a top-level block."""
        sections = [a for a in self._navigation.ancestors(block.id) if a.type is BlockType.SECTION]
        if not sections:
            return ""
        path = [self._section_ref(section, refs) for section in sections]
        return " (in " + " > ".join(f"[{p.key}] {p.label}" for p in path) + ")"

    def _read_size(self, arguments: dict[str, Any]) -> int:
        """How much one part of this read holds: the model's choice, within the limits, or the default."""
        return min(_integer(arguments, "chars", self._limits.read_chars, 1, None), self._limits.read_chars_max)

    def _read_start(self, ref: Described, page: int | None, before: int) -> Block:
        """Where ``read_document`` starts: a document's first block, or its first block with content on source ``page``
        (1-based); a section's heading; an FEU's or block's first block. Then ``before`` blocks earlier in reading
        order (as far as the document's start)."""
        if ref.kind is RefKind.DOCUMENT and page is None:
            top = self._navigation.top_level(ref.document_id)
            if not top:
                raise ToolError(f"{ref.key} has no content")
            block = top[0]
        elif ref.kind is RefKind.DOCUMENT:
            assert page is not None
            on_page = self._blocks_on_page(ref, page)
            if not on_page:
                raise ToolError(f"{ref.key} has nothing on page {page}")
            block = on_page[0]
        else:
            block = self._navigation.get_block(ref.block_ids[0])
        for _ in range(before):
            previous = self._navigation.previous(block.id)
            if previous is None:
                break
            block = previous
        return block

    def _blocks_on_page(self, document: Described, page: int) -> list[Block]:
        """The document's blocks with content on source ``page`` (1-based), in reading order."""
        try:
            return self._navigation.blocks_on_page(document.document_id, page - 1)
        except PagesNotAvailableError as error:
            pages = self._navigation.document(document.document_id).page_count
            if pages is None:
                raise ToolError(f"{document.key} has no source pages") from error
            raise ToolError(f"{document.key} has pages 1 to {pages}, not {page}") from error

    def _items(self, content: ContentPage, refs: References) -> list[str]:
        """The page's blocks: each section as its heading line, any other block as a citable passage."""
        lines: list[str] = []
        base = min((item.depth for item in content.contents), default=0)
        for item in content.contents:
            indent = "  " * max(0, item.depth - base)
            if item.block.type is BlockType.SECTION and item.offset == 0:
                heading = self._section_ref(item.block, refs)
                lines.append(f"{indent}[{heading.key}] {heading.label}")
                continue
            lines.append(self._passage(item, refs, indent))
        return lines

    def _passage(self, item: BlockContent, refs: References, indent: str) -> str:
        pages = _item_pages(item)
        passage = refs.add(RefKind.PASSAGE, Entity.BLOCK, item.block.id)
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

    # --- notes -----------------------------------------------------------------------------

    def _create_note(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        text = _within(_text(arguments, "text"), "text", self._limits.note_chars_max)
        title = _within(_optional_text(arguments, "title") or "", "title", self._limits.note_title_chars_max)
        sources = self._sources(arguments, refs)
        note = notes.create_note(text, title, sources or ())
        return f"{CREATE_NOTE}: created [{note.id}]{_titled(note)}" + self._coverage_note(note, refs, notes)

    def _list_notes(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        return self._notes_list(LIST_NOTES, notes.notes(), arguments, refs)

    def _search_notes(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        query = _text(arguments, "query")
        return self._notes_list(f'{SEARCH_NOTES} "{query}"', notes.search_notes(query), arguments, refs)

    def _notes_list(self, title: str, found: Sequence[Note], arguments: dict[str, Any], refs: References) -> str:
        """A part of ``found``: the list header, then each note's key, title, preview and sources' keys."""
        limit = _limit(arguments, self._limits.notes_listed, self._limits.notes_listed_max)
        part = _integer(arguments, "part", 1, 1, None)
        offset = (part - 1) * limit
        shown = found[offset : offset + limit]
        lines = [_listed(title, len(found), "note(s)", part, offset, len(shown))]
        for note in shown:
            keys = self._source_keys(note, refs)
            cited = f" [{', '.join(keys)}]" if keys else ""
            preview = _clip(" ".join(note.text.split()), self._limits.preview_chars)
            lines.append(f"[{note.id}]{_titled(note)}: {preview}{cited}")
        return _more(lines, offset + len(shown) < len(found), part, title.split()[0])

    def _read_note(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        note = self._note(arguments, notes)
        lines = [f"{READ_NOTE} [{note.id}]{_titled(note)}", note.text]
        if note.sources:
            lines.append("Sources:")
            lines += [f"  {line}" for line in self._source_lines(note, refs, notes)]
        return "\n".join(lines)

    def _update_note(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        note = self._note(arguments, notes)
        text = _text(arguments, "text") if "text" in arguments else None
        title = arguments.get("title")
        if title is not None and not isinstance(title, str):
            raise ToolError("'title' must be a string")
        sources = self._sources(arguments, refs)
        if text is None and title is None and sources is None:
            raise ToolError("give what to change: 'text', 'title' or 'sources'")
        updated = notes.update_note(
            note.id,
            _within(text, "text", self._limits.note_chars_max) if text is not None else None,
            _within(title.strip(), "title", self._limits.note_title_chars_max) if title is not None else None,
            sources,
        )
        return f"{UPDATE_NOTE}: updated [{updated.id}]{_titled(updated)}" + self._coverage_note(updated, refs, notes)

    def _delete_note(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        deleted = notes.delete_note(self._note(arguments, notes).id)
        return f"{DELETE_NOTE}: deleted [{deleted.id}]{_titled(deleted)}"

    def _note(self, arguments: dict[str, Any], notes: InvestigationMemory) -> Note:
        note_id = _note_key(_text(arguments, "note"))
        note = notes.note(note_id)
        if note is None:
            notes.update_note(note_id)  # raises: says whether it was deleted or never existed
            raise ToolError(f"there is no note {note_id}")  # pragma: no cover (update_note raises)
        return note

    def _sources(self, arguments: dict[str, Any], refs: References) -> list[Source] | None:
        """The FEUs or blocks given as ``sources`` (``None`` if not given)."""
        if arguments.get("sources") is None:
            return None
        given = [self._ref(key, refs, (RefKind.PASSAGE,)) for key in _strings(arguments, "sources")]
        return [Source(p.document_id, p.block_ids, p.unit_id, p.pages) for p in given]

    def _coverage_note(self, note: Note, refs: References, notes: InvestigationMemory) -> str:
        """The note's sources not covered in this session, each with its coverage, or nothing."""
        statuses = [
            f"{key} is {status}"
            for source, key in zip(note.sources, self._source_keys(note, refs), strict=True)
            if (status := self._source_coverage(source, notes)) != State.COVERED
        ]
        return f"\n(note: {'; '.join(statuses)})" if statuses else ""

    def _read_coverage(self, arguments: dict[str, Any], refs: References, notes: InvestigationMemory) -> str:
        scope = (
            self._ref(_text(arguments, "scope"), refs, (RefKind.DOCUMENT, RefKind.SECTION))
            if arguments.get("scope") is not None
            else None
        )
        show = _choice(arguments, "show", SHOW) if scope is not None else None  # without a scope, ignored
        period = _choice(arguments, "period", tuple(PERIODS)) or "turn"
        limit = _limit(arguments, self._limits.coverage_listed, self._limits.coverage_listed_max)
        part = _integer(arguments, "part", 1, 1, None)
        turn = period == "turn"
        if scope is None:
            document_ids = self._collections.document_ids(self._collection_id)
            offset = (part - 1) * limit
            listed = document_ids[offset : offset + limit]
            lines = [
                _listed(f"{COVERAGE}, {PERIODS[period]}", len(document_ids), "document(s)", part, offset, len(listed))
            ]
            tallies = self._coverage.tallies({d: notes.shown(d, turn) for d in listed})
            for document_id in listed:
                document = self._document_ref(self._navigation.document(document_id), refs)
                lines.append(f"[{document.key}] {document.label}: {_tally(tallies[document_id])}")
            return _more(lines, offset + len(listed) < len(document_ids), part)
        self._check_member(scope.document_id)
        show = show or "sections"
        coverage = self._coverage.coverage(
            scope.document_id,
            notes.shown(scope.document_id, turn),
            scope.block_ids[0] if scope.kind is RefKind.SECTION else None,
        )
        title = f"{COVERAGE} [{scope.key}] {scope.label}, {show}, {PERIODS[period]}"
        offset = (part - 1) * limit
        if show == "sections":
            sections = coverage.sections[offset : offset + limit]
            lines = [_listed(title, len(coverage.sections), "section(s)", part, offset, len(sections))]
            lines.append(f"(in all: {_tally(coverage.tally)})")
            lines += self._coverage_rows(scope.document_id, sections, refs)
            return _more(lines, offset + len(sections) < len(coverage.sections), part)
        stretches = coverage.stretches[offset : offset + limit]
        lines = [_listed(title, len(coverage.stretches), "stretch(es)", part, offset, len(stretches))]
        lines.append(f"(in all: {_tally(coverage.tally)})")
        for stretch in stretches:
            first = self._block_ref(stretch.first, refs)
            last = f" to [{self._block_ref(stretch.last, refs).key}]" if stretch.last.id != stretch.first.id else ""
            lines.append(f"[{first.key}]{last}{_span_pages(stretch.pages)}: {_tally(stretch.tally)}")
        return _more(lines, offset + len(stretches) < len(coverage.stretches), part)

    def _coverage_rows(
        self, document_id: DocumentId, sections: Sequence[SectionCoverage], refs: References
    ) -> list[str]:
        """One row per section, consecutive sections with nothing covered or partially covered collapsed into one."""
        positions = {e.section.block.id: e.position for e in self._entries(document_id)}
        rows: list[str] = []
        run: list[SectionCoverage] = []

        def flush() -> None:
            if len(run) == 1:
                rows.append(self._section_row(run[0], positions, refs))
            elif run:
                first, last = self._section_ref(run[0].section, refs), self._section_ref(run[-1].section, refs)
                firsts = [s.pages[0] for s in run if s.pages]
                lasts = [s.pages[1] for s in run if s.pages]
                pages = _span_pages((min(firsts), max(lasts)) if firsts else None)
                tally = sum((s.tally for s in run), Tally())
                rows.append(
                    f"{positions.get(run[0].section.id, '?')}-{positions.get(run[-1].section.id, '?')}. "
                    f"{len(run)} sections, from [{first.key}] {first.label} to [{last.key}] {last.label}{pages}: "
                    f"{_tally(tally)}"
                )
            run.clear()

        for section in sections:
            if section.tally.untouched:
                run.append(section)
                continue
            flush()
            rows.append(self._section_row(section, positions, refs))
        flush()
        return rows

    def _section_row(self, section: SectionCoverage, positions: dict[BlockId, int], refs: References) -> str:
        ref = self._section_ref(section.section, refs)
        pages = _span_pages(section.pages)
        return f"{positions.get(section.section.id, '?')}. [{ref.key}] {ref.label}{pages}: {_tally(section.tally)}"

    def _source_keys(self, note: Note, refs: References) -> list[str]:
        return [refs.key_of(RefKind.PASSAGE, _identity(s)) or "?" for s in note.sources]

    def _source_lines(self, note: Note, refs: References, notes: InvestigationMemory) -> list[str]:
        lines = []
        for source in note.sources:
            key = refs.key_of(RefKind.PASSAGE, _identity(source))
            ref = refs.get(key) if key is not None else None
            label = f"[{ref.key}] {self.describe(ref).label}" if ref is not None else "(an FEU or block)"
            lines.append(f"{label}{_pages(source.pages)} ({self._source_coverage(source, notes).value})")
        return lines

    def _source_coverage(self, source: Source, notes: InvestigationMemory) -> State:
        """How much of the passage's blocks reached the model in this session: covered when every one that has
        content was, uncovered when none of them was shown, partially covered otherwise; unavailable when none has
        content that can be shown."""
        shown = notes.shown(source.document_id)
        states = [self._coverage.state(source.document_id, b, shown) for b in source.block_ids]
        available = [state for state in states if state is not State.UNAVAILABLE]
        if not available:
            return State.UNAVAILABLE
        if all(state is State.COVERED for state in available):
            return State.COVERED
        if all(state is State.UNCOVERED for state in available):
            return State.UNCOVERED
        return State.PARTIAL

    # --- helpers ---------------------------------------------------------------------------

    def _entries(self, document_id: DocumentId) -> list[_Entry]:
        """The document's sections in outline order, numbered by position."""
        if document_id not in self._outlines:
            entries: list[_Entry] = []

            def visit(sections: Sequence[OutlineSection], depth: int) -> None:
                for section in sections:
                    entries.append(_Entry(len(entries) + 1, depth, section))
                    visit(section.subsections, depth + 1)

            visit(self._navigation.outline(document_id), 0)
            self._outlines[document_id] = entries
        return self._outlines[document_id]

    @staticmethod
    def _subtree(entries: list[_Entry], section_id: BlockId) -> list[_Entry]:
        """The section and its descendants: the entries from it to the next one no deeper than it."""
        start = next((i for i, e in enumerate(entries) if e.section.block.id == section_id), None)
        if start is None:
            return []
        depth = entries[start].depth
        end = next((i for i in range(start + 1, len(entries)) if entries[i].depth <= depth), len(entries))
        return entries[start:end]

    @staticmethod
    def _heading(section: Block) -> str:
        """The section's stored heading as its label (ADR 0014): never read from the source."""
        return section_title(section) or UNKNOWN_HEADING

    def describe(self, ref: Ref) -> Described:
        """What ``ref`` names. Raises ``ToolError`` if it is no longer stored (its document was deleted)."""
        try:
            if ref.entity is Entity.DOCUMENT:
                return self._describe_document(ref.key, self._navigation.document(DocumentId(ref.id)))
            if ref.entity is Entity.UNIT:
                unit = self._units.get_many([UnitId(ref.id)]).get(UnitId(ref.id))
                if unit is None:
                    raise ToolError(f"{ref.key} names an FEU that is no longer stored")
                return self._describe_unit(ref.key, unit)
            block = self._navigation.get_block(BlockId(ref.id))
            if ref.kind is RefKind.SECTION:
                return self._describe_section(ref.key, block)
            return self._describe_block(ref.key, block)
        except (DocumentNotFoundError, BlockNotFoundError) as error:
            raise ToolError(f"{ref.key} names content that is no longer stored (its document was deleted)") from error

    def presented(self, document_id: DocumentId, shown: Mapping[BlockId, Extent]) -> Coverage:
        """How much of document ``document_id`` the blocks ``shown`` cover (``CoverageService``). Raises ``ToolError``
        when the document is no longer stored, or the blocks are not its blocks now (it was processed again since
        they were shown)."""
        try:
            blocks = self._navigation.get_blocks(list(shown))
            if any(block.document_id != document_id for block in blocks):
                raise ToolError(f"blocks shown of document {document_id!r} are not its blocks")
            return self._coverage.coverage(document_id, shown)
        except (DocumentNotFoundError, BlockNotFoundError) as error:
            raise ToolError(f"document {document_id!r} is not stored as it was when shown") from error

    def _describe_document(self, key: str, document: Document) -> Described:
        name = Path(document.location).name
        return Described(
            key, RefKind.DOCUMENT, document.id, name, document_name=name, document_file_type=document.file_type.value
        )

    def _path(self, block_id: BlockId) -> tuple[PathSection, ...]:
        """The sections containing block ``block_id``, outermost first."""
        return tuple(
            PathSection(a.id, section_title(a))
            for a in self._navigation.ancestors(block_id)
            if a.type is BlockType.SECTION
        )

    def _document_identity(self, document_id: DocumentId) -> tuple[str, str]:
        """Document ``document_id``'s name and recorded file type."""
        document = self._navigation.document(document_id)
        return Path(document.location).name, document.file_type.value

    def _describe_section(self, key: str, section: Block) -> Described:
        label = self._heading(section)
        name, file_type = self._document_identity(section.document_id)
        return Described(
            key,
            RefKind.SECTION,
            section.document_id,
            label,
            (section.id,),
            pages=_block_pages(section),
            section_path=(*self._path(section.id), PathSection(section.id, section_title(section))),
            document_name=name,
            document_file_type=file_type,
        )

    def _describe_block(self, key: str, block: Block) -> Described:
        """A block as a passage, labelled with its document and enclosing section."""
        enclosing = next(
            (a for a in reversed(self._navigation.ancestors(block.id)) if a.type is BlockType.SECTION), None
        )
        document, file_type = self._document_identity(block.document_id)
        label = " > ".join(p for p in (document, self._heading(enclosing) if enclosing else "") if p)
        return Described(
            key,
            RefKind.PASSAGE,
            block.document_id,
            label,
            (block.id,),
            pages=_block_pages(block),
            section_id=enclosing.id if enclosing is not None else None,
            section_path=self._path(block.id),
            document_name=document,
            document_file_type=file_type,
        )

    def _describe_unit(self, key: str, unit: EmbeddingUnit) -> Described:
        """An FEU as a passage, labelled with its document and section path."""
        location = self._navigation.locate_unit(unit)
        document, file_type = self._document_identity(unit.document_id)
        label = " > ".join([document, *(self._heading(section) for section in location.sections)])
        return Described(
            key,
            RefKind.PASSAGE,
            unit.document_id,
            label,
            unit.block_ids,
            unit.id,
            unit.pages,
            location.scope.id if location.scope is not None else None,
            section_path=tuple(PathSection(section.id, section_title(section)) for section in location.sections),
            document_name=document,
            document_file_type=file_type,
        )

    def _document_ref(self, document: Document, refs: References) -> Described:
        return self._describe_document(refs.add(RefKind.DOCUMENT, Entity.DOCUMENT, document.id).key, document)

    def _section_ref(self, section: Block, refs: References) -> Described:
        return self._describe_section(refs.add(RefKind.SECTION, Entity.BLOCK, section.id).key, section)

    def _block_ref(self, block: Block, refs: References) -> Described:
        """The passage key of a single (non-section) block (its document and enclosing section keyed first)."""
        self._document_ref(self._navigation.document(block.document_id), refs)
        enclosing = next(
            (a for a in reversed(self._navigation.ancestors(block.id)) if a.type is BlockType.SECTION), None
        )
        if enclosing is not None:
            self._section_ref(enclosing, refs)
        return self._describe_block(refs.add(RefKind.PASSAGE, Entity.BLOCK, block.id).key, block)

    def _ref(self, key: str, refs: References, kinds: tuple[RefKind, ...]) -> Described:
        ref = refs.get(key.strip().strip("[]"))
        wanted = " or ".join(f"{kind.value}#" for kind in kinds)
        if ref is None or ref.kind not in kinds:
            raise ToolError(f"{key!r} is not a {wanted} key shown in this session")
        return self.describe(ref)

    def _check_member(self, document_id: DocumentId) -> None:
        if document_id not in self._collections.document_ids(self._collection_id):
            raise ToolError("that document is no longer in the collection")


CONTENT_TYPES = {
    BlockType.SECTION: "Text",
    BlockType.BODY: "Text",
    BlockType.TABLE: "Table",
    BlockType.IMAGE: "Image",
    BlockType.CHART: "Image",
    BlockType.CODE: "Code",
}
"""An FEU's content type, by the type of a block it is made from: what kind of knowledge it holds (section headings
and body are both text)."""
_KINDS = ("Text", "Table", "Image", "Code")


def content_types(types: Iterable[BlockType]) -> str:
    """The content type of an FEU made from blocks of ``types``: each kind once, in a fixed order (``Text, Table``
    for an FEU of both)."""
    found = {CONTENT_TYPES[t] for t in types if t in CONTENT_TYPES}
    return ", ".join(kind for kind in _KINDS if kind in found) or "Text"


def _kind_order(kinds: str) -> tuple[int, ...]:
    return tuple(_KINDS.index(kind) for kind in kinds.split(", "))


def _new(retrieved: TurnRetrieval, returned: Sequence[tuple[DocumentId, UnitId]]) -> int:
    """How many of the FEUs a search or listing returns no search or listing has returned before in this turn."""
    return len({(d, u) for d, u in returned if u not in retrieved.returned(d)})


def _examine(content: ContentPage, notes: InvestigationMemory) -> None:
    """Record what a read presented of each content block: complete when shown whole or to its end (a read starts at a
    block's beginning and goes on in order, so its earlier parts were shown), partial while parts remain."""
    shown = [item for item in content.contents if item.block.type is not BlockType.SECTION and item.data]
    complete = [item.block.id for item in shown if not item.continues]
    partial = [item.block.id for item in shown if item.continues]
    if complete:
        notes.record_shown(content.document.id, complete, Extent.COMPLETE)
    if partial:
        notes.record_shown(content.document.id, partial, Extent.PARTIAL)


def _identity(source: Source) -> str:
    """The identity a passage key has for this source (see ``Ref.identity``)."""
    return source.unit_id if source.unit_id is not None else ",".join(source.block_ids)


def _listed(title: str, total: int, what: str, part: int, offset: int, returned: int) -> str:
    """A list's header: how many there are in all, the part, how many it returns and their positions, and whether
    more follow."""
    span = f" ({offset + 1}-{offset + returned})" if returned else ""
    more = offset + returned < total
    follow = "more follow" if more else "no more"
    return f"{title}: {total} {what} in all; part {part}: {returned} returned{span}; {follow}"


def _more(lines: list[str], more: bool, part: int, tool: str = COVERAGE) -> str:
    """``lines``, with the call for the next part of ``tool`` when more follow."""
    if more:
        lines.append(f"(more: {tool} with the same arguments and part {part + 1})")
    return "\n".join(lines)


def _span_pages(pages: tuple[int, int] | None) -> str:
    """First and last 0-based pages as `` · p.a-b`` (1-based)."""
    if pages is None:
        return ""
    first, last = pages[0] + 1, pages[1] + 1
    return f" · p.{first}" if first == last else f" · p.{first}-{last}"


def _tally(tally: Tally) -> str:
    """Content blocks by state: every state but unavailable always, unavailable when there are any."""
    if not tally.total:
        return "0 content block(s)"
    unavailable = f", {tally.unavailable} unavailable" if tally.unavailable else ""
    return (
        f"{tally.total} content block(s): {tally.covered} covered, {tally.partial} partially covered, "
        f"{tally.uncovered} uncovered{unavailable}"
    )


def _mode(arguments: dict[str, Any]) -> ReadMode:
    return ReadMode(_choice(arguments, "mode", MODES) or ReadMode.TEXT)


def _mode_note(mode: ReadMode) -> str:
    return "" if mode is ReadMode.TEXT else ", original source"


def _titled(note: Note) -> str:
    return f" {note.title}" if note.title else ""


def _clip(text: str, size: int) -> str:
    return text if len(text) <= size else text[: size - 1] + "…"


def _within(text: str, name: str, maximum: int) -> str:
    """``text``, refused when longer than ``maximum`` characters (never cut)."""
    if len(text) > maximum:
        raise ToolError(f"{name!r} is {len(text)} characters; at most {maximum}")
    return text


def _note_key(key: str) -> str:
    return key.strip().strip("[]").upper()


def _optional_text(arguments: dict[str, Any], name: str) -> str | None:
    value = arguments.get(name)
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if not isinstance(value, str):
        raise ToolError(f"{name!r} must be a string")
    return value.strip()


def _strings(arguments: dict[str, Any], name: str, required: bool = False) -> list[str]:
    value = arguments.get(name)
    if value is None:
        value = []
    if isinstance(value, str):  # one given on its own
        value = [value]
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        raise ToolError(f"{name!r} must be a list of non-empty strings")
    if required and not value:
        raise ToolError(f"{name!r} needs at least one item")
    return [v.strip() for v in value]


def _choice(arguments: dict[str, Any], name: str, options: Sequence[str]) -> str | None:
    """The argument, one of ``options`` (``None`` if not given)."""
    value = arguments.get(name)
    if value is None:
        return None
    if not isinstance(value, str) or value.strip().lower() not in options:
        raise ToolError(f"{name!r} must be one of {', '.join(options)}")
    return value.strip().lower()


def _flag(arguments: dict[str, Any], name: str) -> bool:
    value = arguments.get(name, False)
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    if not isinstance(value, bool):
        raise ToolError(f"{name!r} must be true or false")
    return value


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


def _limit(arguments: dict[str, Any], default: int, maximum: int) -> int:
    """The ``limit`` asked for (``default`` if none), at least 1; more than the configured ``maximum`` is taken as the
    maximum, not refused."""
    return min(_integer(arguments, "limit", default, 1, None), maximum)


def _normal(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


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
