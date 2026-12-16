"""The agent's tools over real services: search, read and outline a collection, every result keyed, every
key resolving to the documents, blocks and pages it names, and the collection's scope kept.

Embeddings come from the retrieval tests' keyword-counting fake, so which passage a search finds is known.
"""

import json
import re
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any, BinaryIO, ClassVar

import pytest
from docx_samples import docx, p
from sqlalchemy import Engine
from sqlalchemy import text as sql
from test_pdf_canonical import FixedModel
from test_pdf_content import study_pdf
from test_retrieval import Setup

from yada.agent.refs import Entity, Ref, References, RefKind
from yada.agent.retrieved import TurnRetrieval
from yada.agent.toolbox import CONTENT_COVERAGE, CollectionToolbox, Described, ToolError, ToolLimits, content_types
from yada.content import Content
from yada.embeddings import EmbeddingModelUnavailableError
from yada.ids import BlockId, CollectionId, DocumentId, UnitId
from yada.investigation import Extent, Note
from yada.llm import ToolCall
from yada.models import Block, BlockType, SourceType
from yada.parsers import ParsedBlock, ParsedDocument
from yada.progress import Progress, no_progress
from yada.projection import PageRange
from yada.providers.memory.journal import JournalMemory
from yada.providers.parsers.pdf import PdfParser
from yada.providers.parsers.pdf.layout import DetectedRegion
from yada.providers.search.fts5 import Fts5LexicalSearch
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.document_repository import DocumentRepository
from yada.services.coverage_service import CoverageService
from yada.services.document_service import DocumentService
from yada.services.lexical_service import LexicalSearchService
from yada.services.navigation_service import NavigationService
from yada.services.reading_service import ReadingService, ReadLimits
from yada.units import EmbeddingUnit, SourceSpan, UnitKind

BERT = (
    "# BERT\n\nBERT is pre-trained with masked tokens.\n\n## Results\n\nBERT results on GLUE are strong.\n\n"
    "### SQuAD\n\nOn SQuAD, BERT answers questions well.\n\n```python\nprint('bert')\n```\n\n## Limits\n\nNone known.\n"
)
PRIVACY = "# Privacy Act\n\nThe privacy principles. Privacy of personal information.\n"


class Paged:
    """A parser giving a fixed tree with page locations (0-based), as the PDF parser records them; no content."""

    retrievable: ClassVar[frozenset[BlockType]] = frozenset()

    def parse(self, stream: BinaryIO, progress: Progress = no_progress) -> ParsedDocument:
        def at(first: int, last: int, **extra: Any) -> dict[str, Any]:
            return {"start_page": first, "end_page": last, **extra}

        section = ParsedBlock(
            BlockType.SECTION,
            at(1, 3, fragments=[[1, 0, 0, 9]]),  # its heading is on page 1; its content runs to page 3
            [
                ParsedBlock(BlockType.BODY, at(1, 2)),  # runs over a page break
                ParsedBlock(BlockType.TABLE, at(2, 2)),
                ParsedBlock(BlockType.IMAGE, at(3, 3)),
            ],
        )
        return ParsedDocument({}, [ParsedBlock(BlockType.BODY, at(0, 0)), section], pages=4)


class Headings:
    """Stands in for a format's content reader and projector: every section's heading reads ``Results``."""

    def read(self, stream: BinaryIO, blocks: Sequence[Block]) -> Iterator[Content]:
        return iter([Content(block.id, "text/plain", "Results") for block in blocks])

    def project(self, block: Block, content: Content) -> str:
        return str(content.data)

    def pages(self, block: Block, content: Content) -> tuple[PageRange, ...]:
        return ()


STUDY_REGIONS = [  # where the fixed layout model finds a title and a text on every page (image pixels, at zoom 2)
    DetectedRegion(17, "paragraph_title", 0.9, (120, 100, 800, 160)),
    DetectedRegion(22, "text", 0.9, (120, 196, 800, 240)),
]


class Tools:
    def __init__(
        self,
        engine: Engine,
        tmp_path: Path,
        limits: ToolLimits | None = None,
        paged: bool = False,
        pdf: bool = False,
        budget: int = 512,
        extra: tuple[tuple[str, str], ...] = (),
    ) -> None:
        self.setup = Setup(engine, tmp_path, budget)
        self.bert = self.setup.document("bert.md", BERT)
        self.privacy = self.setup.document("privacy.md", PRIVACY)
        self.extra = [self.setup.document(name, text) for name, text in extra]
        self.collection = self.setup.collections.create("Research", [self.bert, self.privacy, *self.extra]).id
        documents = self.setup.documents
        if paged:  # a paged document without units or embeddings, put in the collection directly
            documents = DocumentService(
                DocumentRepository(engine),
                BlockRepository(engine),
                LocalDocumentStorage(tmp_path / "docs"),
                lambda _: Paged(),
            )
            source = tmp_path / "paper.pdf"
            source.write_bytes(b"%PDF")
            self.paper = documents.ingest(str(source), SourceType.FILE)
            # Its locations are not in a real source: parsed with stand-ins that read every section's heading.
            DocumentService(
                DocumentRepository(engine),
                BlockRepository(engine),
                LocalDocumentStorage(tmp_path / "docs"),
                lambda _: Paged(),
                lambda _: Headings(),
                lambda _: Headings(),
            ).parse(self.paper)
            CollectionRepository(engine).add_documents(self.collection, [self.paper])
        if pdf:  # study.pdf, parsed by the PDF parser with a fixed layout model, put in the collection directly
            documents = DocumentService(
                DocumentRepository(engine),
                BlockRepository(engine),
                LocalDocumentStorage(tmp_path / "docs"),
                lambda file_type: PdfParser(FixedModel(STUDY_REGIONS)),
            )
            source = tmp_path / "study.pdf"
            source.write_bytes(study_pdf())
            self.study = documents.ingest(str(source), SourceType.FILE)
            documents.parse(self.study)
            CollectionRepository(engine).add_documents(self.collection, [self.study])
        self.navigation = NavigationService(documents, BlockRepository(engine))
        self.reading = reading = ReadingService(documents, self.navigation, ReadLimits(16_000, 200))
        self.toolbox = CollectionToolbox(
            self.collection,
            CollectionRepository(engine),
            self.setup.retrieval,
            LexicalSearchService(
                CollectionRepository(engine),
                DocumentRepository(engine),
                self.setup.units,
                Fts5LexicalSearch(engine),
                engine,
            ),
            self.setup.units,
            documents,
            self.setup.embedding,
            self.navigation,
            reading,
            CoverageService(documents, BlockRepository(engine)),
            limits or ToolLimits(),
        )
        self.refs = References()
        self.notes = JournalMemory()
        self.retrieved = TurnRetrieval()
        self.documents = self.call("list_documents")  # gives the documents their keys, as the model would

    def state(self) -> tuple[References, JournalMemory, TurnRetrieval]:
        return self.refs, self.notes, self.retrieved

    def call(self, name: str, **arguments: Any) -> str:
        result = self.toolbox.run(ToolCall("c", name, arguments), self.refs, self.notes, self.retrieved)
        return result.content

    def semantic(self, **arguments: Any) -> str:
        return self.call("search_collection", method="semantic", **arguments)

    def lexical(self, **arguments: Any) -> str:
        return self.call("search_collection", method="lexical", **arguments)

    def described(self, key: str) -> Described:
        """What key ``key`` names, resolved from its entity."""
        ref = self.refs.get(key)
        assert ref is not None
        return self.toolbox.describe(ref)


@pytest.fixture
def tools(engine: Engine, tmp_path: Path) -> Tools:
    return Tools(engine, tmp_path)


def test_the_documents_are_listed_with_their_keys(tools: Tools) -> None:
    assert tools.documents.splitlines() == [
        "list_documents: 2 document(s) in all; part 1: 2 returned (1-2); no more",
        "[D1] bert.md (md)",
        "[D2] privacy.md (md)",
    ]
    assert tools.toolbox.collection() == "Research (2 document(s))"  # all the model is told before it lists them
    assert tools.refs.get("D1") == Ref("D1", RefKind.DOCUMENT, Entity.DOCUMENT, tools.bert)  # the entity's ID only
    assert tools.described("D1").document_id == tools.bert
    assert [spec.name for spec in tools.toolbox.specs()] == [
        "list_documents",
        "search_collection",
        "list_feus",
        "read_document_info",
        "list_sections",
        "search_sections",
        "navigate_document",
        "list_blocks",
        "read_section",
        "read_document",
        "read_page",
        "list_notes",
        "search_notes",
        "read_note",
        "create_note",
        "update_note",
        "delete_note",
        "read_coverage",
    ]


def test_every_tool_follows_the_definition_contract_in_the_agreed_vocabulary(tools: Tools) -> None:
    from yada.agent.curation import SUBMIT_SPEC
    from yada.agent.eventlog import EventLimits, specs
    from yada.agent.prompt import system_instructions, working_environment

    every = [*tools.toolbox.specs(), *specs(EventLimits()), SUBMIT_SPEC]

    for spec in every:
        parts = spec.description.split("\n\n")
        assert parts[1].startswith("Use it: ") and parts[2].startswith("Returns: "), spec.name
        assert all("description" in p for p in spec.parameters["properties"].values()), spec.name
        text = json.dumps([spec.description, spec.parameters]).lower()
        assert not any(word in text for word in ("passage", "glimps", "entries", "entry")), spec.name
    assert len({spec.name for spec in every}) == len(every) == 22
    model_facing = system_instructions() + working_environment("Research (2 document(s))")
    assert "passage" not in model_facing.lower()


def test_documents_are_listed_in_parts_in_the_order_they_were_added(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, paged=True)  # bert.md, privacy.md, then paper.pdf

    first = tools.call("list_documents", limit=2)
    second = tools.call("list_documents", limit=2, part=2)

    assert first.splitlines() == [
        "list_documents: 3 document(s) in all; part 1: 2 returned (1-2); more follow",
        "[D1] bert.md (md)",
        "[D2] privacy.md (md)",
        "(more: list_documents with the same arguments and part 2)",
    ]
    assert second.splitlines() == [
        "list_documents: 3 document(s) in all; part 2: 1 returned (3-3); no more",
        "[D3] paper.pdf (pdf)",
    ]
    assert tools.call("list_documents", part=9) == "list_documents: 3 document(s) in all; part 9: 0 returned; no more"


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ({"limit": 0}, "error: 'limit' must be a whole number from 1"),
        ({"limit": "many"}, "error: 'limit' must be a whole number from 1"),
        ({"part": 0}, "error: 'part' must be a whole number from 1"),
    ],
)
def test_list_documents_mistakes_say_what_was_wrong(tools: Tools, arguments: dict[str, Any], error: str) -> None:
    assert tools.call("list_documents", **arguments) == error


def test_a_limit_above_the_configured_maximum_is_taken_as_the_maximum(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(search_results_max=2, documents_listed_max=1), paged=True)

    listed = [tools.call("list_documents", limit=50, part=part) for part in (1, 2, 3)]
    semantic = tools.semantic(query="BERT results", limit=50)
    lexical = tools.lexical(query="bert", match="any", limit=50)

    assert [part.splitlines()[0] for part in listed] == [
        "list_documents: 3 document(s) in all; part 1: 1 returned (1-1); more follow",
        "list_documents: 3 document(s) in all; part 2: 1 returned (2-2); more follow",
        "list_documents: 3 document(s) in all; part 3: 1 returned (3-3); no more",
    ]
    assert "part 1: 2 returned (1-2)" in semantic.splitlines()[0] and len(passages(semantic)) == 2
    assert "part 1: 2 returned (1-2)" in lexical.splitlines()[0] and len(passages(lexical)) == 2


MANY = "".join(f"# Part {n}\n\nThe battle and the sky, part {n}.\n\n" for n in range(1, 131))
"""130 sections, each its own FEU, all with the same words: more FEUs than any former limit of 100."""


def test_pagination_works_however_far_in_the_parts_go(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path)
    many = tools.setup.document("many.md", MANY)
    tools.setup.collections.add_documents(CollectionId(tools.collection), [many])
    tools.call("list_documents")
    units = len(tools.setup.units.get(many).units)
    assert units >= 130

    semantic = tools.semantic(query="battle sky", scope="D3", limit=20, part=7)  # FEUs 121 to 140 of the ranking
    lexical = tools.lexical(query="battle sky", scope="D3", limit=20, part=7, order="document")
    beyond = tools.lexical(query="battle sky", scope="D3", limit=20, part=50)

    assert f"{units} FEU(s) in all; part 7: {units - 120} returned (121-{units})" in semantic.splitlines()[0]
    assert f"{units} FEU(s) in all; part 7: {units - 120} returned (121-{units})" in lexical.splitlines()[0]
    assert len(passages(semantic)) == len(passages(lexical)) == units - 120
    assert "part 121." in lexical and "part 120." not in lexical  # in document order: from the 121st on
    assert f"{units} FEU(s) in all; part 50: 0 returned" in beyond.splitlines()[0]


def test_search_shows_passages_with_their_document_section_path_and_keys(tools: Tools) -> None:
    content = tools.semantic(query="privacy", limit=1)

    assert content.splitlines()[:2] == [
        'search_collection "privacy" (semantic): 5 FEU(s) in all; part 1: 1 returned (1-1), '
        "1 not returned before in this turn; more follow",
        "",
    ]
    assert content.splitlines()[2] == "[S1] [D2] privacy.md > [H1] Privacy Act · Text · score 1.00"
    unit = next(u for u in tools.setup.retrieval.search(tools.collection, "privacy", 1).results).unit
    assert tools.refs.get("S1") == Ref("S1", RefKind.PASSAGE, Entity.UNIT, unit.id)  # the FEU's ID only
    passage = tools.described("S1")  # the rest is resolved from the FEU
    assert (passage.unit_id, passage.block_ids, passage.document_id) == (unit.id, unit.block_ids, tools.privacy)
    assert passage.label == "privacy.md > Privacy Act" and passage.pages == unit.pages
    assert passage.section_id == tools.described("H1").block_ids[0]
    assert "Privacy of personal information." in content


def test_reading_a_section_shows_its_blocks_and_subsections_in_order_each_keyed(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    results = next(k for k in ("H1", "H2", "H3") if tools.described(k).label == "Results")

    content = tools.call("read_section", section=results)

    lines = content.splitlines()
    assert lines[0] == f"read_section [{results}] Results ([D1] bert.md), part 1; no more"
    assert lines[1] == f"[{results}] Results"
    assert lines[2:5] == ["  [S1] body", "BERT results on GLUE are strong.", "  [H3] SQuAD"]
    assert lines[5:8] == [
        "    [S2] body",
        "On SQuAD, BERT answers questions well.",
        "    [S3] code (text/markdown source)",
    ]
    assert lines[-1] == "```" and "Limits" not in content  # the next section is not read; no closing line
    code = tools.described("S3")
    assert tools.navigation.get_block(code.block_ids[0]).type is BlockType.CODE
    assert code.section_id == tools.described("H3").block_ids[0]


def test_a_long_read_comes_in_parts_that_continue_without_repeating(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(read_chars=60))
    tools.call("list_sections", scope="D1")

    first = tools.call("read_section", section="H1")
    second = tools.call("read_section", section="H1", part=2)
    skipped = tools.call("read_section", section="H1", part=4)

    assert first.splitlines()[-1] == "(more: read_section with the same arguments and part 2)"
    assert second.splitlines()[0] == "read_section [H1] BERT ([D1] bert.md), part 2; more follow"
    assert second.splitlines()[1].startswith("(in [H1] BERT")  # where the part begins
    first_keys = {line.split()[0] for line in first.splitlines() if line.strip().startswith("[S")}
    second_keys = {line.split()[0] for line in second.splitlines() if line.strip().startswith("[S")}
    assert first_keys and second_keys and not first_keys & second_keys
    assert skipped == "error: read part 3 first (or the read has no part 4)"


def test_reading_a_passage_reads_the_section_around_it(tools: Tools) -> None:
    tools.semantic(query="privacy", limit=1)

    content = tools.call("read_section", section="S1")

    assert (
        content.splitlines()[0]
        == "read_section [H1] Privacy Act ([D2] privacy.md), the section of [S1], part 1; no more"
    )


def test_list_sections_lists_every_section_numbered_in_parts(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path)

    first = tools.call("list_sections", scope="D1", limit=2)
    second = tools.call("list_sections", scope="D1", limit=2, part=2)

    assert first.splitlines() == [
        "list_sections [D1] bert.md: 4 section(s) in all; part 1: 2 returned (1-2); more follow",
        "1. [H1] BERT",
        "  2. [H2] Results",
        "(more: list_sections with the same arguments and part 2)",
    ]
    assert second.splitlines() == [
        "list_sections [D1] bert.md: 4 section(s) in all; part 2: 2 returned (3-4); no more",
        "    3. [H3] SQuAD",
        "  4. [H4] Limits",
    ]
    assert tools.call("list_sections", scope="D1", part=9) == (
        "list_sections [D1] bert.md: 4 section(s) in all; part 9: 0 returned; no more"
    )


def test_list_sections_of_a_section_is_its_subtree_numbered_by_its_outline_positions(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")

    content = tools.call("list_sections", scope="H2")

    assert content.splitlines() == [
        "list_sections [H2] Results: 2 section(s) in all; part 1: 2 returned (1-2); no more",
        "2. [H2] Results",
        "  3. [H3] SQuAD",
    ]


LONG = "A heading much longer than eighty characters, which a section path would cut but a list of sections shows whole"


def test_list_sections_shows_headings_whole_and_a_document_without_headings_has_none(
    engine: Engine, tmp_path: Path
) -> None:
    tools = Tools(engine, tmp_path)
    long = tools.setup.document("long.md", f"# {LONG}\n\nText.\n")
    plain = tools.setup.document("plain.md", "Just text, no headings.\n")
    tools.setup.collections.add_documents(CollectionId(tools.collection), [long, plain])
    tools.call("list_documents")

    assert tools.call("list_sections", scope="D3").splitlines()[1] == f"1. [H1] {LONG}"
    assert tools.call("list_sections", scope="H1").splitlines()[0].startswith(f"list_sections [H1] {LONG}: ")
    assert tools.call("list_sections", scope="D4") == (
        "list_sections [D4] plain.md: 0 section(s) in all; part 1: 0 returned; no more"
    )


def test_list_sections_takes_a_limit_above_the_maximum_as_the_maximum(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(sections_listed=1, sections_listed_max=3))

    assert tools.call("list_sections", scope="D1").splitlines()[0].endswith("part 1: 1 returned (1-1); more follow")
    assert (
        tools.call("list_sections", scope="D1", limit=50)
        .splitlines()[0]
        .endswith("part 1: 3 returned (1-3); more follow")
    )
    assert tools.call("list_sections", scope="D1", limit=0) == "error: 'limit' must be a whole number from 1"


def test_search_sections_finds_headings_containing_the_text_in_a_document_or_section(tools: Tools) -> None:
    found = tools.call("search_sections", query="  squad ", scope="D1")
    within = tools.call("search_sections", query="s", scope="H2")  # Results and its subsections: Results, SQuAD

    assert found.splitlines() == [
        'search_sections "squad" in [D1] bert.md: 1 section(s) in all; part 1: 1 returned (1-1); no more',
        "[D1] bert.md > [H1] BERT > [H2] Results > [H3] SQuAD · position 3",
    ]
    assert [line.split(" · ")[1] for line in within.splitlines()[1:]] == ["position 2", "position 3"]
    assert tools.call("search_sections", query="nothing", scope="D1") == (
        'search_sections "nothing" in [D1] bert.md: 0 section(s) in all; part 1: 0 returned; no more'
    )


def test_a_section_whose_heading_is_not_known_is_named_so_and_never_found_by_its_title(
    engine: Engine, tools: Tools
) -> None:
    with engine.begin() as connection:  # parsed before headings were stored, and its source not readable since
        connection.execute(
            sql("update blocks set heading = null where document_id = :d and heading = 'SQuAD'"), {"d": tools.bert}
        )

    listed = tools.call("list_sections", scope="D1").splitlines()

    assert listed[1:] == [
        "1. [H1] BERT",
        "  2. [H2] Results",
        "    3. [H3] (heading unavailable)",  # not "(untitled)": that is an empty heading
        "  4. [H4] Limits",
    ]
    assert tools.call("search_sections", query="squad", scope="D1").startswith(
        'search_sections "squad" in [D1] bert.md: 0 section(s) in all'
    )


def test_search_sections_searches_the_whole_collection_in_parts(tools: Tools) -> None:
    first = tools.call("search_sections", query="i", limit=2)  # BERT has none; Limits, then Privacy Act
    second = tools.call("search_sections", query="i", limit=2, part=2)
    clamped = tools.call("search_sections", query="i", limit=500)

    assert first.splitlines()[0] == 'search_sections "i": 2 section(s) in all; part 1: 2 returned (1-2); no more'
    assert [line.split(" > ")[0] for line in first.splitlines()[1:]] == ["[D1] bert.md", "[D2] privacy.md"]
    assert second.splitlines()[0] == 'search_sections "i": 2 section(s) in all; part 2: 0 returned; no more'
    assert clamped.splitlines()[0] == first.splitlines()[0]  # above the maximum: taken as the maximum


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ({"query": " "}, "error: 'query' must be a non-empty string"),
        ({"query": "x", "scope": "S1"}, "error: 'S1' is not a D# or H# key shown in this session"),
        ({"query": "x", "limit": 0}, "error: 'limit' must be a whole number from 1"),
        ({"query": "x", "position": 1}, "error: search_sections has no argument 'position'"),
    ],
)
def test_search_sections_mistakes_say_what_was_wrong(tools: Tools, arguments: dict[str, Any], error: str) -> None:
    assert tools.call("search_sections", **arguments).startswith(error)


def test_section_headings_are_never_shortened_in_any_tool(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path)
    long = tools.setup.document("long.md", f"# {LONG}\n\nThe text of it.\n")
    tools.setup.collections.add_documents(CollectionId(tools.collection), [long])
    tools.call("list_documents")

    found = tools.call("search_sections", query="much longer", scope="D3")
    search = tools.semantic(query="text", scope="D3")
    read = tools.call("read_section", section="H1")

    assert found.splitlines()[1] == f"[D3] long.md > [H1] {LONG} · position 1"
    assert f"[H1] {LONG}" in search and f"read_section [H1] {LONG} " in read
    assert "…" not in found + search + read


def test_navigation_reaches_parents_children_and_siblings(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")  # H1 BERT, H2 Results, H3 SQuAD, H4 Limits

    children = tools.call("navigate_document", start="H1", to="children")
    parent = tools.call("navigate_document", start="H3", to="parent")
    following = tools.call("navigate_document", start="H2", to="next_sibling")
    previous = tools.call("navigate_document", start="H2", to="previous_sibling")
    top = tools.call("navigate_document", start="D1", to="children")

    assert children.splitlines() == [
        "navigate_document [H1] BERT to children: 3 block(s) in all; part 1: 3 returned (1-3); no more",
        "[S1] body: BERT is pre-trained with masked tokens.",
        "[H2] section: Results",
        "[H4] section: Limits",
    ]
    assert parent.splitlines()[1] == "[H2] section: Results"
    assert following.splitlines()[1] == "[H4] section: Limits"
    assert previous.splitlines()[1] == "[S1] body: BERT is pre-trained with masked tokens."  # a block, not a section
    assert (
        tools.call("navigate_document", start="H1", to="previous_sibling")
        == "navigate_document [H1] BERT to previous_sibling: 0 block(s) in all (it has no previous sibling); part 1: "
        "0 returned; no more"
    )
    assert top.splitlines()[1] == "[H1] section: BERT"
    assert tools.described("S1").section_id == tools.described("H1").block_ids[0]
    assert tools.call("navigate_document", start="S1", to="next_sibling").splitlines()[1] == "[H2] section: Results"


def test_read_document_reads_on_across_sections_from_any_passage_with_preceding_context(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    tools.call("navigate_document", start="H3", to="children")  # S1: the SQuAD body; S2: the code block

    content = tools.call("read_document", start="S1", before=1)

    lines = content.splitlines()
    assert lines[0] == "read_document [D1] bert.md from [S1], starting 1 block(s) before it, part 1; no more"
    assert lines[1] == "(in [H1] BERT > [H2] Results)"
    assert lines[2] == "  [H3] SQuAD"  # one block before the passage: its section's heading
    assert "On SQuAD, BERT answers questions well." in content
    assert "[H4] Limits" in content and "None known." in content  # on across the section boundary
    assert lines[-1] == "None known."  # the document's end: no call for more


def test_read_document_reads_all_of_a_document_in_parts_without_repeating(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(read_chars=60))

    parts = [tools.call("read_document", start="D1")]
    while parts[-1].splitlines()[-1] == f"(more: read_document with the same arguments and part {len(parts) + 1})":
        parts.append(tools.call("read_document", start="D1", part=len(parts) + 1))
        assert len(parts) < 20

    text = "\n".join(parts)
    for sentence in (
        "BERT is pre-trained",
        "GLUE are strong",
        "answers questions well",
        "print('bert')",
        "None known.",
    ):
        assert text.count(sentence) == 1  # every block once, none repeated
    assert parts[0].splitlines()[0] == "read_document [D1] bert.md from the beginning, part 1; more follow"
    assert parts[-1].splitlines()[0].endswith(f"part {len(parts)}; no more")
    assert tools.call("read_document", start="D1", part=9) == "error: read part 8 first (or the read has no part 9)"


def test_read_document_starts_at_a_source_page(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    tools = Tools(engine, tmp_path, paged=True)  # paper.pdf: body p.1, then a section (heading p.2) with body p.2-3,

    # a table p.3 and an image p.4 (0-based pages 0 to 3 in the parser)
    def contents(blocks: list[Block]) -> list[Content]:  # the paged fake has no content: each block's type instead
        return [Content(b.id, None if b.type is BlockType.IMAGE else "text/plain", b.type.value) for b in blocks]

    monkeypatch.setattr(tools.reading._documents, "get_contents", contents)

    from_page_3 = tools.call("read_document", start="D3", page=3, mode="source").splitlines()
    from_page_4 = tools.call("read_document", start="D3", page=4, before=1, mode="source").splitlines()

    def shown(lines: list[str]) -> list[str]:
        return [line.strip().split("] ")[1] for line in lines if line.strip().startswith("[S")]

    assert from_page_3[0] == "read_document [D3] paper.pdf from page 3, part 1, original source; no more"
    assert from_page_3[1].startswith("(in [H")  # it starts inside the section
    assert shown(from_page_3) == ["body · p.2-3 (text/plain source)", "table · p.3 (text/plain source)", "image · p.4"]
    assert from_page_4[0].startswith("read_document [D3] paper.pdf from page 4, starting 1 block(s) before it, part 1")
    assert shown(from_page_4) == ["table · p.3 (text/plain source)", "image · p.4"]


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ({"start": "D3", "page": 5}, "error: D3 has pages 1 to 4, not 5"),
        ({"start": "D1", "page": 1}, "error: D1 has no source pages"),
        ({"start": "H1", "page": 1}, "error: 'page' applies to a D# start only"),
        ({"start": "D3", "page": 0}, "error: 'page' must be a whole number from 1"),
        ({"start": "D1", "part": 2}, "error: read part 1 first (or the read has no part 2)"),
        ({"start": "N1"}, "error: 'N1' is not a D# or H# or S# key shown in this session"),
    ],
)
def test_read_document_mistakes_say_what_was_wrong(
    engine: Engine, tmp_path: Path, arguments: dict[str, Any], error: str
) -> None:
    tools = Tools(engine, tmp_path, paged=True)
    tools.call("list_sections", scope="D1")  # shows H1

    assert tools.call("read_document", **arguments) == error


def test_read_document_takes_chars_and_before_above_their_maximums_as_the_maximums(
    engine: Engine, tmp_path: Path
) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(read_chars=60, read_chars_max=100, read_before_max=1))
    tools.call("list_sections", scope="D1")
    tools.call("navigate_document", start="H4", to="children")  # S1: the Limits body, the document's last block

    tiny = tools.call("read_document", start="D1", chars=1)  # no floor: one character a part
    clamped = tools.call("read_document", start="D1", chars=5000)
    at_most = tools.call("read_document", start="D1", chars=100)
    context = tools.call("read_document", start="S1", before=50)

    assert tiny.splitlines()[0].endswith("part 1; more follow")
    assert clamped == at_most  # 5000 is taken as the maximum, 100
    assert (
        context.splitlines()[0]
        == "read_document [D1] bert.md from [S1], starting 1 block(s) before it, part 1; no more"
    )
    assert "[H4] Limits" in context and "None known." in context and "GLUE" not in context  # one block before only


def test_read_section_states_that_a_block_outside_every_section_has_none(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path)
    intro = tools.setup.document("intro.md", "Before any heading.\n\n# Body\n\nIn the section.\n")
    tools.setup.collections.add_documents(CollectionId(tools.collection), [intro])
    tools.call("list_documents")
    whole = tools.call("read_document", start="D3")
    before = next(line.split()[0].strip("[]") for line in whole.splitlines() if line.startswith("[S"))

    assert tools.call("read_section", section=before) == f"error: {before} is not in any section"


def test_a_later_part_of_a_section_says_where_it_begins_from_the_section_read(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(read_chars=60))
    tools.call("list_sections", scope="D1")  # H1 BERT, H2 Results, H3 SQuAD, H4 Limits

    tools.call("read_section", section="H2")
    second = tools.call("read_section", section="H2", part=2).splitlines()

    assert second[0] == "read_section [H2] Results ([D1] bert.md), part 2; more follow"
    assert second[1] == "(in [H2] Results > [H3] SQuAD)"
    assert second[2] == "[S2] body"  # indented from the part's shallowest block


def test_a_section_with_nothing_beyond_its_heading_says_so(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path)
    source = tmp_path / "essays.md"
    source.write_text("# ESSAY 1\n\n# The Union\n\nOn the union.\n")
    document = tools.setup.document("essays.md", source.read_text())
    tools.setup.collections.add_documents(CollectionId(tools.collection), [document])
    tools.call("list_documents")
    tools.call("list_sections", scope="D3")

    content = tools.call("read_section", section="H1")

    assert content.splitlines()[-1] == "(nothing beyond its heading)"  # the fact, no suggestion
    assert "On the union." in tools.call("read_document", start="H1")


@pytest.mark.parametrize(
    ("name", "arguments", "error"),
    [
        ("search_collection", {"query": " ", "method": "semantic"}, "'query' must be a non-empty string"),
        ("search_collection", {"query": "x"}, "'method' must be one of semantic, lexical"),
        ("search_collection", {"query": "x", "method": "semantic", "limit": 0}, "'limit' must be a whole number"),
        ("search_collection", {"query": "x", "method": "lexical", "order": "sideways"}, "'order' must be one of"),
        ("read_section", {"section": "H99"}, "'H99' is not a H# or S# key shown in this session"),
        ("read_section", {"section": "D1"}, "'D1' is not a H# or S# key"),
        ("list_sections", {"scope": "S1"}, "'S1' is not a D# or H# key"),
        ("read_section", {"section": "H1", "part": 0}, "'part' must be a whole number from 1"),
        ("create_note", {"text": "x", "sources": ["H1"]}, "'H1' is not a S# key"),
        ("create_note", {"text": " "}, "'text' must be a non-empty string"),
        ("create_note", {"text": "x" * 4001}, "'text' is 4001 characters; at most 4000"),
        ("create_note", {"text": "x", "title": "t" * 121}, "'title' is 121 characters; at most 120"),
        ("search_notes", {}, "'query' must be a non-empty string"),
        ("search_notes", {"query": " "}, "'query' must be a non-empty string"),
        ("list_notes", {"limit": 0}, "'limit' must be a whole number from 1"),
        ("read_note", {"note": "N9"}, "note N9 does not exist"),
        ("update_note", {"note": "N9", "text": "x"}, "note N9 does not exist"),
        ("delete_note", {"note": "N9"}, "note N9 does not exist"),
        ("read_coverage", {"scope": "D1", "show": "everything"}, "'show' must be one of sections, uncovered"),
        (
            "search_collection",
            {"query": "x", "method": "semantic", "author": "Mill"},
            "search_collection has no argument",
        ),
        ("read_coverage", {"scope": "D1", "show": "all"}, "'show' must be one of sections, uncovered"),
        ("read_coverage", {"period": "week"}, "'period' must be one of turn, session"),
        ("read_coverage", {"scope": "S1"}, "'S1' is not a D# or H# key shown in this session"),
    ],
)
def test_the_models_mistakes_are_failed_results_that_say_what_to_do(
    tools: Tools, name: str, arguments: dict[str, Any], error: str
) -> None:
    tools.call("list_sections", scope="D2")  # shows H1
    result = tools.toolbox.run(ToolCall("c", name, arguments), tools.refs, tools.notes, tools.retrieved)

    assert result.failed and result.content.startswith(f"error: {error}")


def test_optional_parameters_irrelevant_to_the_operation_are_ignored_not_refused(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    results = key_of(tools, "Results")
    lexical = {"match": "phrase", "stem": "maybe", "fuzzy": True, "order": "sideways"}  # even values lexical refuses

    plain = tools.semantic(query="bert")
    with_lexical = tools.semantic(query="bert", **lexical)
    parent = tools.call("navigate_document", start=results, to="parent")
    parent_paged = tools.call("navigate_document", start=results, to="parent", limit=0, part=5)
    overview = tools.call("read_coverage")
    overview_shown = tools.call("read_coverage", show="nonsense")

    assert with_lexical.splitlines()[1:] == plain.splitlines()[1:]  # a semantic search ignores the lexical options
    assert with_lexical.splitlines()[0].replace("5 not", "0 not") == plain.splitlines()[0].replace("5 not", "0 not")
    assert parent_paged == parent  # limit and part page children only
    assert overview_shown == overview  # show applies with a scope only
    assert (
        tools.call("read_document", start=results, page=2) == "error: 'page' applies to a D# start only"
    )  # two starts


def test_documents_that_left_the_collection_are_out_of_scope(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    tools.setup.collections.remove_documents(CollectionId(tools.collection), [tools.bert])

    assert tools.call("read_section", section="H1") == "error: that document is no longer in the collection"
    assert tools.call("list_sections", scope="D1") == "error: that document is no longer in the collection"
    assert "bert" not in tools.semantic(query="bert").lower().split("search_collection")[1].split("\n", 1)[1]


def test_keys_of_a_deleted_document_no_longer_resolve(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    tools.semantic(query="bert")
    passage = next(key for key in tools.refs.keys(RefKind.PASSAGE) if tools.described(key).document_id == tools.bert)
    tools.setup.documents.delete(tools.bert)

    for key in ("D1", "H1", passage):  # a citation of any of them is unresolvable, not a crash
        with pytest.raises(ToolError, match="no longer stored"):
            tools.described(key)
    assert tools.call("read_section", section="H1").startswith("error: ")
    assert tools.call("read_document", start="D1").startswith("error: ")
    assert tools.toolbox.collection() == "Research (1 document(s))"


def test_the_same_tool_call_gives_the_same_passages_and_keys_and_says_none_is_new(tools: Tools) -> None:
    first = tools.semantic(query="bert")
    again = tools.semantic(query="bert")

    head = 'search_collection "bert" (semantic): 5 FEU(s) in all; part 1: 5 returned (1-5), '
    assert first.splitlines()[0] == head + "5 not returned before in this turn; no more"
    assert again.splitlines()[0] == head + "0 not returned before in this turn; no more"
    assert first.splitlines()[1:] == again.splitlines()[1:] and tools.refs.take_changes().refs  # keys added once


# --- notes and coverage ----------------------------------------------------------------------


def key_of(tools: Tools, label: str, prefix: str = "H") -> str:
    return next(
        k for k in (f"{prefix}{n}" for n in range(1, 30)) if tools.refs.get(k) and tools.described(k).label == label
    )


def covered(tools: Tools, scope: str) -> str:
    """The scope's totals, as ``read_coverage`` gives them for this turn."""
    return tools.call("read_coverage", scope=scope).splitlines()[1]


def test_a_search_hit_or_a_listed_feu_covers_the_blocks_its_feu_holds_whole(tools: Tools) -> None:
    tools.semantic(query="privacy", limit=1)
    unit = tools.setup.units.get(tools.privacy).units[0]

    assert unit.kind is UnitKind.PACKED  # the heading and the body, whole
    assert tools.notes.shown(tools.privacy) == dict.fromkeys(unit.block_ids, Extent.COMPLETE)
    assert covered(tools, "D2") == "(in all: 1 content block(s): 1 covered, 0 partially covered, 0 uncovered)"
    tools.call("list_feus", scope="D1", limit=20)
    assert covered(tools, "D1") == (
        "(in all: 5 content block(s): 4 covered, 0 partially covered, 1 uncovered)"  # the code is in no FEU
    )


def test_a_preview_covers_a_block_only_when_it_shows_all_its_text(engine: Engine, tmp_path: Path) -> None:
    (tmp_path / "short").mkdir()
    (tmp_path / "whole").mkdir()
    short = Tools(engine, tmp_path / "short", ToolLimits(preview_chars=12))
    whole = Tools(engine, tmp_path / "whole")

    for tools in (short, whole):
        tools.call("list_blocks", scope="D1")

    shown = short.notes.shown(short.bert)
    assert sorted(shown.values()) == [Extent.COMPLETE] + [Extent.PARTIAL] * 4  # "None known." whole; the rest cut
    assert covered(short, "D1") == "(in all: 5 content block(s): 1 covered, 4 partially covered, 0 uncovered)"
    assert covered(whole, "D1") == "(in all: 5 content block(s): 5 covered, 0 partially covered, 0 uncovered)"


def test_a_read_in_text_mode_records_the_characters_of_each_part(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    first = tools.call("read_section", section=key_of(tools, "BERT"), chars=10)
    intro = tools.described(first.splitlines()[2].split()[0].strip("[]")).block_ids[0]

    assert "(part: characters 0-6 of 39, continues)" in first  # after the heading's 4
    assert tools.notes.shown(tools.bert) == {intro: Extent.PARTIAL}  # more of it follows
    assert covered(tools, "D1").startswith("(in all: 5 content block(s): 0 covered, 1 partially covered")
    part = 1
    while (
        tools.call("read_section", section=key_of(tools, "BERT"), chars=10, part=part)
        .splitlines()[0]
        .endswith("more follow")
    ):
        part += 1
    assert covered(tools, "D1") == "(in all: 5 content block(s): 5 covered, 0 partially covered, 0 uncovered)"


def test_read_coverage_lists_each_documents_coverage_then_sections_and_stretches(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    tools.call("read_section", section=key_of(tools, "SQuAD"))
    bert, results, limits = key_of(tools, "BERT"), key_of(tools, "Results"), key_of(tools, "Limits")

    overview = tools.call("read_coverage")
    sections = tools.call("read_coverage", scope=bert)
    stretches = tools.call("read_coverage", scope="D1", show="uncovered")

    assert overview.splitlines() == [
        "read_coverage, this turn: 2 document(s) in all; part 1: 2 returned (1-2); no more",
        "[D1] bert.md: 5 content block(s): 2 covered, 0 partially covered, 3 uncovered",
        "[D2] privacy.md: 1 content block(s): 0 covered, 0 partially covered, 1 uncovered",
    ]
    assert sections.splitlines() == [
        f"read_coverage [{bert}] BERT, sections, this turn: 2 section(s) in all; part 1: 2 returned (1-2); no more",
        "(in all: 5 content block(s): 2 covered, 0 partially covered, 3 uncovered)",
        f"2. [{results}] Results: 3 content block(s): 2 covered, 0 partially covered, 1 uncovered",
        f"4. [{limits}] Limits: 1 content block(s): 0 covered, 0 partially covered, 1 uncovered",
    ]
    lines = stretches.splitlines()
    assert (
        lines[0]
        == "read_coverage [D1] bert.md, uncovered, this turn: 2 stretch(es) in all; part 1: 2 returned (1-2); no more"
    )
    assert lines[2].endswith(": 2 content block(s): 0 covered, 0 partially covered, 2 uncovered")  # the intro, Results'
    assert " to [S" in lines[2] and " to " not in lines[3]  # Limits' body, alone
    start = lines[2].split("]")[0][1:]
    assert "BERT is pre-trained" in tools.call("read_document", start=start)  # where it was not covered


def test_read_coverage_counts_this_turn_or_the_whole_session(tools: Tools) -> None:
    tools.call("read_document", start="D2")
    tools.notes.take_changes()
    tools.notes.begin_turn()
    tools.call("list_sections", scope="D1")
    tools.call("read_section", section=key_of(tools, "Limits"))

    turn = tools.call("read_coverage").splitlines()
    session = tools.call("read_coverage", period="session").splitlines()

    assert turn[0].startswith("read_coverage, this turn:") and session[0].startswith("read_coverage, this session:")
    assert turn[1:] == [
        "[D1] bert.md: 5 content block(s): 1 covered, 0 partially covered, 4 uncovered",
        "[D2] privacy.md: 1 content block(s): 0 covered, 0 partially covered, 1 uncovered",  # an earlier turn read it
    ]
    assert session[2] == "[D2] privacy.md: 1 content block(s): 1 covered, 0 partially covered, 0 uncovered"


def test_sections_with_nothing_covered_are_listed_as_one_row(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")

    coverage = tools.call("read_coverage", scope=key_of(tools, "BERT"))

    assert coverage.splitlines()[2:] == [
        f"2-4. 2 sections, from [{key_of(tools, 'Results')}] Results to [{key_of(tools, 'Limits')}] Limits: "
        "4 content block(s): 0 covered, 0 partially covered, 4 uncovered"
    ]


def test_uncovered_stretches_come_in_parts_and_can_be_kept_to_a_section(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(coverage_listed=1))
    tools.call("list_sections", scope="D1")
    tools.call("read_section", section=key_of(tools, "SQuAD"))
    results = key_of(tools, "Results")

    first = tools.call("read_coverage", scope="D1", show="uncovered").splitlines()
    second = tools.call("read_coverage", scope="D1", show="uncovered", part=2).splitlines()
    in_section = tools.call("read_coverage", scope=results, show="uncovered").splitlines()

    assert first[0].endswith("2 stretch(es) in all; part 1: 1 returned (1-1); more follow")
    assert first[-1] == "(more: read_coverage with the same arguments and part 2)"
    assert second[0].endswith("part 2: 1 returned (2-2); no more") and second[2].endswith(
        ": 1 content block(s): 0 covered, 0 partially covered, 1 uncovered"
    )
    assert in_section[0] == (
        f"read_coverage [{results}] Results, uncovered, this turn: 1 stretch(es) in all; part 1: 1 returned (1-1); "
        "no more"
    )
    assert in_section[1] == "(in all: 3 content block(s): 2 covered, 0 partially covered, 1 uncovered)"


def test_read_coverage_comes_in_parts_of_its_limit(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(coverage_listed=1, coverage_listed_max=1))

    first = tools.call("read_coverage", limit=50)  # above the maximum: the maximum
    second = tools.call("read_coverage", part=2)
    past = tools.call("read_coverage", part=3)
    spec = next(s for s in tools.toolbox.specs() if s.name == "read_coverage")

    assert first.splitlines() == [
        "read_coverage, this turn: 2 document(s) in all; part 1: 1 returned (1-1); more follow",
        "[D1] bert.md: 5 content block(s): 0 covered, 0 partially covered, 5 uncovered",
        "(more: read_coverage with the same arguments and part 2)",
    ]
    assert second.splitlines()[0].endswith("part 2: 1 returned (2-2); no more")
    assert past == "read_coverage, this turn: 2 document(s) in all; part 3: 0 returned; no more"
    assert spec.parameters["properties"]["limit"]["maximum"] == 1


def test_blocks_whose_type_has_no_content_to_present_are_unavailable(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, paged=True)  # paper.pdf: two bodies, a table and an image

    overview = tools.call("read_coverage").splitlines()

    assert overview[3] == (
        "[D3] paper.pdf: 4 content block(s): 0 covered, 0 partially covered, 3 uncovered, 1 unavailable"  # the image
    )


def test_unknown_arguments_are_refused_and_the_tool_not_run(tools: Tools) -> None:
    tools.refs.take_changes()  # the documents' keys, listed already
    result = tools.toolbox.run(
        ToolCall("c", "search_collection", {"query": "privacy", "method": "semantic", "author": "Mill"}),
        tools.refs,
        tools.notes,
        tools.retrieved,
    )

    assert result.failed and result.content == (
        "error: search_collection has no argument 'author' (it was not run); its arguments are: query, method, "
        "scope, limit, part, match, stem, fuzzy, order"
    )
    assert not tools.refs.take_changes() and not tools.notes.take_changes()  # nothing shown, nothing noted
    assert not tools.retrieved.take_changes()


def test_notes_are_created_searched_read_updated_and_deleted(tools: Tools) -> None:
    tools.call("read_document", start="D2")
    tools.call("read_document", start="D1", chars=10)  # S2, the beginning of its first block

    created = tools.call("create_note", text="The Act protects personal information.", title="Scope", sources=["S1"])
    glimpsed = tools.call("create_note", text="BERT is pre-trained with masked tokens.", sources=["S2"])
    found = tools.call("search_notes", query="personal")
    listed = tools.call("list_notes")
    read = tools.call("read_note", note="[N1]")
    updated = tools.call("update_note", note="N1", text="The Act protects personal information, and more.")
    deleted = tools.call("delete_note", note="N2")

    assert created == "create_note: created [N1] Scope"
    assert glimpsed.splitlines()[1] == "(note: S2 is partially covered)"
    assert found.splitlines() == [
        'search_notes "personal": 1 note(s) in all; part 1: 1 returned (1-1); no more',
        "[N1] Scope: The Act protects personal information. [S1]",
    ]
    assert listed.splitlines() == [
        "list_notes: 2 note(s) in all; part 1: 2 returned (1-2); no more",
        "[N1] Scope: The Act protects personal information. [S1]",
        "[N2]: BERT is pre-trained with masked tokens. [S2]",
    ]
    assert read.splitlines() == [
        "read_note [N1] Scope",
        "The Act protects personal information.",
        "Sources:",
        "  [S1] privacy.md > Privacy Act (covered)",
    ]
    assert updated == "update_note: updated [N1] Scope"
    assert tools.notes.note("N1").text.endswith("and more.")  # type: ignore[union-attr]
    assert deleted == "delete_note: deleted [N2]"
    assert tools.call("read_note", note="N2") == "error: note N2 was deleted"
    assert tools.call("update_note", note="N1") == "error: give what to change: 'text', 'title' or 'sources'"


def test_update_note_replaces_what_is_given_and_refuses_empty_or_oversized_text(tools: Tools) -> None:
    tools.call("read_document", start="D2")
    tools.call("create_note", text="Kept.", title="Title", sources=["S1"])

    cleared = tools.call("update_note", note="N1", title="", sources=[])
    empty = tools.call("update_note", note="N1", text="  ")
    long = tools.call("update_note", note="N1", text="x" * 4001)

    assert cleared == "update_note: updated [N1]"
    assert tools.notes.note("N1") == Note("N1", "Kept.")  # the text kept; the title and sources removed
    assert empty == "error: 'text' must be a non-empty string"
    assert long == "error: 'text' is 4001 characters; at most 4000"  # refused, not cut
    assert tools.notes.note("N1") == Note("N1", "Kept.")


def test_notes_are_listed_and_found_in_parts_of_their_limit(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(notes_listed=1, notes_listed_max=2, note_chars_max=10))
    for text in ("First oak.", "Second.", "Third oak."):
        tools.call("create_note", text=text)

    first = tools.call("list_notes")
    most = tools.call("list_notes", limit=50)  # above the maximum: the maximum
    found = tools.call("search_notes", query="oak", part=2)
    past = tools.call("list_notes", part=9)
    specs = {spec.name: spec for spec in tools.toolbox.specs()}

    assert first.splitlines() == [
        "list_notes: 3 note(s) in all; part 1: 1 returned (1-1); more follow",
        "[N1]: First oak.",
        "(more: list_notes with the same arguments and part 2)",
    ]
    assert most.splitlines()[0] == "list_notes: 3 note(s) in all; part 1: 2 returned (1-2); more follow"
    assert found.splitlines() == [
        'search_notes "oak": 2 note(s) in all; part 2: 1 returned (2-2); no more',
        "[N1]: First oak.",
    ]
    assert past == "list_notes: 3 note(s) in all; part 9: 0 returned; no more"
    assert specs["list_notes"].parameters["properties"]["limit"]["maximum"] == 2
    assert "at most 10 characters" in specs["create_note"].parameters["properties"]["text"]["description"]
    assert tools.call("create_note", text="Eleven char") == "error: 'text' is 11 characters; at most 10"


def test_notes_are_never_shown_unless_asked_for(tools: Tools) -> None:
    tools.call("create_note", text="Remember: check chapter 5.")

    assert "chapter 5" not in tools.semantic(query="privacy")
    assert "chapter 5" not in tools.call("read_coverage")
    assert not hasattr(tools.toolbox, "notebook")  # nothing renders notes into the model's context


# --- scoped search, larger results, the read size the model chooses -------------------------


def test_search_can_be_kept_to_a_document_or_a_section_and_return_more_feus(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    results = key_of(tools, "Results")

    in_document = tools.semantic(query="privacy", scope="D1", limit=10)
    in_section = tools.semantic(query="bert", scope=results, limit=10)
    of_a_passage = tools.semantic(query="bert", scope="S1")

    assert in_document.startswith('search_collection "privacy" (semantic) in [D1] bert.md: 4 FEU(s) in all;')
    assert "privacy.md" not in in_document.split("\n", 1)[1]
    assert in_section.startswith(f'search_collection "bert" (semantic) in [{results}] Results: ')
    paths = [line for line in in_section.splitlines() if line.startswith("[S")]
    assert paths and all(f"[{results}] Results" in line for line in paths)  # Results and its SQuAD subsection
    assert of_a_passage == "error: 'S1' is not a D# or H# key shown in this session"  # a document or section only
    first, second = tools.semantic(query="bert", limit=2), tools.semantic(query="bert", limit=2, part=2)
    assert "5 FEU(s) in all; part 1: 2 returned (1-2), " in first and first.splitlines()[0].endswith("more follow")
    assert "5 FEU(s) in all; part 2: 2 returned (3-4), " in second and second.splitlines()[0].endswith("more follow")
    assert not set(passages(first)) & set(passages(second))  # the next of the same ranking
    more = tools.semantic(query="bert", limit=7)  # beyond the default of 5: all there are
    assert more.splitlines()[0].startswith('search_collection "bert" (semantic): 5 FEU(s) in all; part 1: 5 returned')


def test_the_model_chooses_how_much_each_part_of_a_read_holds(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(read_chars=60, read_chars_max=2000))
    tools.call("list_sections", scope="D1")

    small = tools.call("read_section", section="H1")
    whole = tools.call("read_document", start="D1", chars=2000)
    too_much = tools.call("read_section", section="H1", chars=5000)

    assert small.splitlines()[-1] == "(more: read_section with the same arguments and part 2)"  # more to read
    assert whole.splitlines()[0].endswith("; no more") and "None known." in whole  # all of it, at once
    assert too_much == tools.call("read_section", section="H1", chars=2000)  # above the maximum: taken as the maximum
    assert tools.call("read_section", section="H1", chars=0) == "error: 'chars' must be a whole number from 1"
    larger_then_more = tools.call("read_document", start="D2", chars=1000)
    assert larger_then_more.splitlines()[0].endswith("; no more")


def test_every_read_takes_chars_alike_from_1_with_more_than_the_maximum_taken_as_the_maximum(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(read_chars=60, read_chars_max=100), paged=True)
    paper_texts(tools, monkeypatch, {BlockType.BODY: "Body text.", BlockType.TABLE: "| a | b |"})
    tools.call("list_sections", scope="D1")

    reads: dict[str, dict[str, Any]] = {
        "read_document": {"start": "D1"},
        "read_section": {"section": "H1"},
        "read_page": {"document": "D3", "page": 3, "mode": "source"},  # the fake PDF has no text to project
    }
    for name, arguments in reads.items():
        assert tools.call(name, **arguments, chars=5000) == tools.call(name, **arguments, chars=100), name
        assert not tools.call(name, **arguments, chars=1).startswith("error:"), name  # no floor of 1000
        assert tools.call(name, **arguments, chars=0) == "error: 'chars' must be a whole number from 1", name
    assert {spec.name: spec.parameters["properties"]["chars"] for spec in tools.toolbox.specs() if spec.name in reads}[
        "read_page"
    ] == next(s for s in tools.toolbox.specs() if s.name == "read_section").parameters["properties"]["chars"]


def test_a_chosen_read_size_carries_into_the_next_parts_hint(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(read_chars=60, read_chars_max=2000))

    first = tools.call("read_document", start="D1", chars=100)

    assert first.splitlines()[-1] == "(more: read_document with the same arguments and part 2)"
    assert tools.call("read_document", start="D1", part=2, chars=100).startswith(
        "read_document [D1] bert.md from the beginning, part 2; "
    )


# --- lexical search: search_text --------------------------------------------------------------------------------


def passages(content: str) -> list[str]:
    return [line for line in content.splitlines() if line.startswith("[S")]


def test_lexical_search_finds_every_feu_with_the_words_under_the_semantic_searchs_keys(tools: Tools) -> None:
    by_meaning = tools.semantic(query="privacy", limit=1)

    found = tools.lexical(query="personal information")

    assert found.splitlines()[0] == (
        'search_collection "personal information" (lexical, match all, relevance): 1 FEU(s) in all; '
        "part 1: 1 returned (1-1), 0 not returned before in this turn; no more"  # the semantic search returned it
    )
    assert passages(found) == [
        "[S1] [D2] privacy.md > [H1] Privacy Act · Text · score 1.94 · 2 occurrence(s)"
    ]  # each word
    assert passages(by_meaning)[0].startswith("[S1] [D2] privacy.md > [H1] Privacy Act")  # the same FEU, key
    assert "Privacy of personal information." in found  # its text, as the semantic search shows it
    assert covered(tools, "D2") == "(in all: 1 content block(s): 1 covered, 0 partially covered, 0 uncovered)"


def test_lexical_search_matches_variants_and_occurrences(tools: Tools) -> None:
    phrase = tools.lexical(query="results on GLUE", match="phrase")
    either = tools.lexical(query="GLUE SQuAD", match="any", order="document")
    stemmed = tools.lexical(query="answer", stem=True)
    fuzzy = tools.lexical(query="privasy", fuzzy=True)

    assert phrase.splitlines()[0].startswith(
        'search_collection "results on GLUE" (lexical, match phrase, relevance): 1 FEU(s) in all;'
    )
    assert either.splitlines()[0].startswith('search_collection "GLUE SQuAD" (lexical, match any, document): 2 FEU(s)')
    assert stemmed.splitlines()[1] == "(matching terms: answer: answer)" and "1 occurrence(s)" in stemmed
    assert "(matching terms: privasy: privasy, privacy)" in fuzzy and fuzzy.splitlines()[0].endswith(
        "part 1: 1 returned (1-1), 1 not returned before in this turn; no more"
    )
    none = tools.lexical(query="answer")  # exactly as written: no FEU says "answer"
    assert none == (  # the facts only
        'search_collection "answer" (lexical, match all, relevance): 0 FEU(s) in all (no FEU contains all of: answer); '
        "part 1: 0 returned, 0 not returned before in this turn; no more"
    )


def test_lexical_search_scopes_and_parts(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    results = key_of(tools, "Results")

    in_privacy = tools.lexical(query="the", scope="D2")
    in_results = tools.lexical(query="bert", scope=results)
    first = tools.lexical(query="bert", limit=1, order="document")
    second = tools.lexical(query="bert", limit=1, order="document", part=2)
    past = tools.lexical(query="bert", limit=1, part=9)

    assert in_privacy.splitlines()[0] == (
        'search_collection "the" (lexical, match all, relevance) in [D2] privacy.md: 1 FEU(s) in all; '
        "part 1: 1 returned (1-1), 1 not returned before in this turn; no more"
    )
    assert all(f"[{results}] Results" in line for line in passages(in_results)) and passages(in_results)
    assert first.splitlines()[0].endswith(
        ": 3 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; more follow"
    )
    assert first.splitlines()[-1] == "(more: search_collection with the same arguments and part 2)"
    assert second.splitlines()[0].endswith("part 2: 1 returned (2-2), 0 not returned before in this turn; more follow")
    assert passages(first) != passages(second)  # (the second was returned already, searching Results)
    assert past.splitlines()[0].endswith(
        ": 3 FEU(s) in all; part 9: 0 returned, 0 not returned before in this turn; no more"
    )


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ({"query": " -- "}, "the query has no words to look for"),
        ({"query": "x", "match": "regex"}, "'match' must be one of all, any, phrase"),
        ({"query": "x", "stem": "yes"}, "'stem' must be true or false"),
        ({"query": "x", "order": "random"}, "'order' must be one of relevance, document"),
        ({"query": "x", "limit": 0}, "'limit' must be a whole number from 1"),
        ({"query": "x", "scope": "S1"}, "'S1' is not a D# or H# key shown in this session"),
        ({"query": "x", "regex": True}, "search_collection has no argument 'regex'"),
    ],
)
def test_lexical_search_mistakes_say_what_to_do(tools: Tools, arguments: dict[str, Any], error: str) -> None:
    tools.call("list_sections", scope="D1")  # shows H1, of D1

    assert tools.lexical(**arguments).startswith(f"error: {error}")


def test_a_semantic_search_where_nothing_is_embedded_says_so_and_the_investigation_goes_on(
    engine: Engine, tmp_path: Path
) -> None:
    tools = Tools(engine, tmp_path, paged=True)  # paper.pdf: in the collection, with no FEUs or embeddings
    paper = next(line.split()[0].strip("[]") for line in tools.documents.splitlines() if "paper.pdf" in line)

    result = tools.toolbox.run(
        ToolCall("c", "search_collection", {"query": "x", "method": "semantic", "scope": paper}),
        tools.refs,
        tools.notes,
        tools.retrieved,
    )

    assert not result.failed and result.content == (  # a response, not an error ending the investigation
        f'search_collection "x" (semantic) in [{paper}] paper.pdf: 0 FEU(s) in all; part 1: 0 returned, '
        "0 not returned before in this turn; no more (1 document(s) not searched, not embedded: paper.pdf)"
    )


# --- the turn's content coverage, kept for the investigation state ------------------------------


def coverage(tools: Tools) -> list[str]:
    shown = tools.toolbox.content_coverage(tools.refs, tools.notes).splitlines()
    assert shown[0] == CONTENT_COVERAGE
    return shown[1:]


def test_content_coverage_counts_what_reached_the_model_this_turn_whichever_tool(tools: Tools) -> None:
    before = coverage(tools)

    by_meaning = tools.semantic(query="privacy", limit=1)
    tools.call("read_document", start="D1", chars=10)
    after = coverage(tools)
    tools.notes.take_changes()
    tools.notes.begin_turn()

    assert before == [
        "[D1] bert.md: 5 content block(s): 0 covered, 0 partially covered, 5 uncovered",
        "[D2] privacy.md: 1 content block(s): 0 covered, 0 partially covered, 1 uncovered",
    ]
    assert after == [
        "[D1] bert.md: 5 content block(s): 0 covered, 1 partially covered, 4 uncovered",
        "[D2] privacy.md: 1 content block(s): 1 covered, 0 partially covered, 0 uncovered",
    ]
    assert coverage(tools) == before  # a new turn starts with nothing shown
    assert "coverage" not in by_meaning.lower()  # never in a tool result
    assert CONTENT_COVERAGE.startswith("[Content coverage for this turn,") and "unavailable" in CONTENT_COVERAGE


def test_content_coverage_names_unavailable_blocks(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, paged=True)  # paper.pdf's blocks have no content

    assert coverage(tools)[-1] == (
        "[D3] paper.pdf: 4 content block(s): 0 covered, 0 partially covered, 3 uncovered, 1 unavailable"
    )


def test_content_coverage_assigns_no_keys(tools: Tools) -> None:
    unlisted = Tools.__new__(Tools)
    unlisted.toolbox, unlisted.refs, unlisted.notes = tools.toolbox, References(), tools.notes

    assert coverage(unlisted)[0].startswith("bert.md: 5 content block(s)") and not unlisted.refs.take_changes()


def test_searches_and_listings_record_the_feus_they_return_this_turn(tools: Tools) -> None:
    tools.semantic(query="privacy", limit=1)
    tools.lexical(query="bert", limit=2)
    tools.lexical(query="bert", limit=2)  # the same FEUs: nothing new returned
    tools.call("list_sections", scope="D1")
    tools.call("read_section", section="H1")  # reading returns no FEUs

    returned = {u for change in tools.retrieved.take_changes() for u in change.unit_ids}
    assert len(returned) == 3 and all(tools.refs.key_of(RefKind.PASSAGE, u) for u in returned)


# --- listing passages and blocks, pages, sources, document metadata ------------------------------


def test_list_feus_lists_every_feu_in_document_order_under_the_searches_keys(tools: Tools) -> None:
    units = tools.setup.units.get(tools.bert).units
    found = tools.lexical(query="squad")

    first = tools.call("list_feus", scope="D1", limit=2)
    rest = tools.call("list_feus", scope="D1", limit=2, part=2)
    past = tools.call("list_feus", scope="D1", limit=2, part=9)

    assert first.splitlines()[0] == (
        f"list_feus [D1] bert.md: {len(units)} FEU(s) in all; part 1: 2 returned (1-2), "
        "2 not returned before in this turn; more follow"
    )
    assert first.splitlines()[-1] == "(more: list_feus with the same arguments and part 2)"
    assert rest.splitlines()[0].endswith("part 2: 2 returned (3-4), 1 not returned before in this turn; no more")
    listed = passages(first) + passages(rest)
    assert (
        len(listed) == len(units) == 4 and listed[0] == "[S2] [D1] bert.md > [H1] BERT · Text"
    )  # no position repeated
    assert [tools.described(line.split("]")[0][1:]).unit_id for line in listed] == [u.id for u in units]
    squad = passages(found)[0].split()[0]
    assert any(line.startswith(squad) for line in listed)  # the same FEU, the same key
    assert past == (
        "list_feus [D1] bert.md: 4 FEU(s) in all; part 9: 0 returned, 0 not returned before in this turn; no more"
    )
    returned = {u for change in tools.retrieved.take_changes() for u in change.unit_ids}
    assert returned == {u.id for u in units}  # listed FEUs are recorded as returned this turn


def test_list_feus_can_be_kept_to_a_section(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    results = key_of(tools, "Results")

    listed = tools.call("list_feus", scope=results, limit=20)

    assert listed.splitlines()[0].startswith(f"list_feus [{results}] Results: ")
    assert passages(listed) and all(f"[{results}] Results" in line for line in passages(listed))


def test_list_feus_takes_more_than_its_maximum_as_the_maximum(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(feus_listed=1, feus_listed_max=3))

    assert "part 1: 1 returned (1-1)" in tools.call("list_feus", scope="D1")
    assert "part 1: 3 returned (1-3)" in tools.call("list_feus", scope="D1", limit=50)
    spec = next(s for s in tools.toolbox.specs() if s.name == "list_feus")
    assert spec.parameters["properties"]["limit"]["maximum"] == 3


def test_a_document_without_stored_feus_lists_none(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, paged=True)  # paper.pdf has no FEUs

    assert tools.call("list_feus", scope="D3") == (
        "list_feus [D3] paper.pdf: 0 FEU(s) in all (it has no stored FEUs); part 1: 0 returned, "
        "0 not returned before in this turn; no more"
    )
    assert tools.call("list_feus", scope="N1") == "error: 'N1' is not a D# or H# key shown in this session"
    assert tools.call("list_feus", scope="D1", limit=0) == "error: 'limit' must be a whole number from 1"


def test_list_blocks_lists_every_block_at_every_depth(tools: Tools) -> None:
    lines = tools.call("list_blocks", scope="D1").splitlines()

    assert lines[0] == "list_blocks [D1] bert.md: 9 block(s) in all; part 1: 9 returned (1-9); no more"
    assert lines[1].startswith("[H") and lines[1].endswith("section: BERT")
    assert lines[2].startswith("  [S") and lines[2].endswith("body: BERT is pre-trained with masked tokens.")
    assert any(line.startswith("    [") and "section: SQuAD" in line for line in lines)  # nested deeper
    assert not any("(in " in line for line in lines)  # the tree shows where each block is


def test_list_blocks_of_some_types_shows_each_ones_section_path(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    bert, results, squad = (key_of(tools, label) for label in ("BERT", "Results", "SQuAD"))

    code = tools.call("list_blocks", scope="D1", types=["code"]).splitlines()
    sections = tools.call("list_blocks", scope=results, types=["section"]).splitlines()

    assert code[0] == "list_blocks [D1] bert.md (code): 1 block(s) in all; part 1: 1 returned (1-1); no more"
    assert code[1].startswith("[S")  # indented from the shallowest block shown: here, itself
    assert code[1].endswith(
        f" code (in [{bert}] BERT > [{results}] Results > [{squad}] SQuAD): ```python print('bert') ```"
    )
    assert sections[1:] == [
        f"[{results}] section (in [{bert}] BERT): Results",
        f"  [{squad}] section (in [{bert}] BERT > [{results}] Results): SQuAD",
    ]
    assert tools.call("list_blocks", scope="D1", types=["table"]) == (
        "list_blocks [D1] bert.md (table): 0 block(s) in all; part 1: 0 returned; no more"
    )


def test_list_blocks_comes_in_parts_with_limit_clamped(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(blocks_listed=2, blocks_listed_max=4))

    first = tools.call("list_blocks", scope="D1").splitlines()
    clamped = tools.call("list_blocks", scope="D1", limit=50, part=2).splitlines()
    past = tools.call("list_blocks", scope="D1", part=9)

    assert first[0] == "list_blocks [D1] bert.md: 9 block(s) in all; part 1: 2 returned (1-2); more follow"
    assert first[-1] == "(more: list_blocks with the same arguments and part 2)"
    assert clamped[0] == "list_blocks [D1] bert.md: 9 block(s) in all; part 2: 4 returned (5-8); more follow"
    blocks = clamped[1:-1]
    assert min(len(line) - len(line.lstrip()) for line in blocks) == 0  # indented from the part's shallowest block
    assert blocks[0].startswith("  [") and "section: SQuAD" in blocks[0]  # one level below Limits, in this part
    assert past == "list_blocks [D1] bert.md: 9 block(s) in all; part 9: 0 returned; no more"
    spec = next(s for s in tools.toolbox.specs() if s.name == "list_blocks")
    assert spec.parameters["properties"]["limit"]["maximum"] == 4


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        (
            {"scope": "D1", "types": ["poem"]},
            "error: 'types' must be among section, body, table, image, chart, code, furniture, contents, not poem",
        ),
        ({"scope": "N1"}, "error: 'N1' is not a D# or H# key shown in this session"),
        ({"scope": "D1", "limit": 0}, "error: 'limit' must be a whole number from 1"),
    ],
)
def test_list_blocks_mistakes_say_what_was_wrong(tools: Tools, arguments: dict[str, Any], error: str) -> None:
    assert tools.call("list_blocks", **arguments) == error


def test_navigate_document_lists_children_in_parts_with_limit_clamped(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(children_listed=1, children_listed_max=2))
    tools.call("list_sections", scope="D1")  # H1 BERT: S1 body, H2 Results, H4 Limits

    first = tools.call("navigate_document", start="H1", to="children")
    clamped = tools.call("navigate_document", start="H1", to="children", limit=50, part=2)
    beyond = tools.call("navigate_document", start="H1", to="children", part=9)

    assert first.splitlines()[0].endswith("3 block(s) in all; part 1: 1 returned (1-1); more follow")
    assert first.splitlines()[-1] == "(more: navigate_document with the same arguments and part 2)"
    assert clamped.splitlines()[0].endswith("part 2: 1 returned (3-3); no more")  # 50 taken as 2
    assert beyond.splitlines()[0].endswith("part 9: 0 returned; no more")


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ({"start": "D1", "to": "parent"}, "error: from a document, only 'children' can be reached"),
        (
            {"start": "H1", "to": "next"},
            "error: 'to' must be one of parent, children, previous_sibling, next_sibling, previous_block, next_block",
        ),
        ({"start": "H1", "to": "children", "limit": 0}, "error: 'limit' must be a whole number from 1"),
        ({"start": "N1", "to": "parent"}, "error: 'N1' is not a H# or S# or D# key shown in this session"),
    ],
)
def test_navigate_document_mistakes_say_what_was_wrong(tools: Tools, arguments: dict[str, Any], error: str) -> None:
    tools.call("list_sections", scope="D1")

    assert tools.call("navigate_document", **arguments) == error


PARAGRAPH = " ".join(f"Sentence {n} of the long paragraph says something about wellbeing." for n in range(1, 13))
ROWS = "\n".join(f"| item {n} | value {n} |" for n in range(1, 31))
NOTES = f"# Notes\n\n{PARAGRAPH}\n\n| Item | Value |\n| --- | --- |\n{ROWS}\n\nAfter the table.\n"
"""A document whose long paragraph and table each need several FEUs at a small unit budget."""


def split(tools: Tools) -> tuple[EmbeddingUnit, EmbeddingUnit]:
    """The notes document's first FEU that enters a body block part-way, and its first that enters the table so."""
    (notes,) = tools.extra
    units = tools.setup.units.get(notes).units
    types = {b.id: b.type for b in tools.navigation.get_blocks([s.block_id for u in units for s in u.spans])}
    entering = [u for u in units if u.spans[0].start > 0]
    text = next(u for u in entering if types[u.spans[0].block_id] is BlockType.BODY)
    table = next(u for u in entering if types[u.spans[0].block_id] is BlockType.TABLE)
    return text, table


def key_of_unit(tools: Tools, unit: EmbeddingUnit) -> str:
    """The FEU's key, shown by listing its document's FEUs."""
    tools.call("list_feus", scope="D3", limit=20)
    key = tools.refs.key_of(RefKind.PASSAGE, unit.id)
    assert key is not None
    return key


@pytest.fixture
def notes(engine: Engine, tmp_path: Path) -> Tools:
    return Tools(engine, tmp_path, budget=40, extra=(("notes.md", NOTES),))


def test_every_feu_shows_its_content_type(notes: Tools) -> None:
    table = notes.lexical(query="item 7", match="phrase")
    text = notes.lexical(query="Sentence 3", match="phrase")

    (table_feu,) = [line for line in table.splitlines() if line.startswith("[S")]
    text_feus = [line for line in text.splitlines() if line.startswith("[S")]

    assert re.fullmatch(
        r"\[S\d+\] \[D3\] notes\.md > \[H1\] Notes · Table · score [\d.]+ · 1 occurrence\(s\)", table_feu
    )
    assert text_feus and all(" > [H1] Notes · Text · score " in line for line in text_feus)
    following = table.splitlines()[table.splitlines().index(table_feu) + 1]
    assert following.startswith("| item ")  # the FEU's text follows: no block keys, offsets or counts added


def test_a_content_type_names_each_kind_once_in_a_fixed_order() -> None:
    assert content_types([BlockType.SECTION, BlockType.BODY]) == "Text"
    assert content_types([BlockType.TABLE]) == "Table"
    assert content_types([BlockType.TABLE, BlockType.SECTION, BlockType.BODY]) == "Text, Table"
    assert content_types([BlockType.CHART, BlockType.IMAGE]) == "Image"
    assert content_types([BlockType.CODE]) == "Code"


def test_reading_from_a_split_feu_enters_its_block_at_the_feus_position(notes: Tools) -> None:
    for unit in split(notes):
        key, span = key_of_unit(notes, unit), unit.spans[0]

        read = notes.call("read_document", start=key, chars=200).splitlines()

        assert read[0].startswith(f"read_document [D3] notes.md from [{key}], part 1")
        block_line = next(line for line in read if line.startswith("[S") or line.startswith("  [S"))
        assert f"(part: characters {span.start}-{span.start + 200} of " in block_line
        assert read[read.index(block_line) + 1].startswith(unit.text[:15])


def test_the_block_a_split_feu_enters_is_read_whole_from_its_own_key(notes: Tools) -> None:
    text, _ = split(notes)
    key = key_of_unit(notes, text)
    read = notes.call("read_document", start=key, chars=100)
    block = read.splitlines()[2].split()[0].strip("[]")  # the block's own key, not the FEU's

    whole = notes.call("read_document", start=block, chars=100).splitlines()

    named = notes.refs.get(block)
    assert block != key and named is not None and named.entity is Entity.BLOCK
    assert "(part: characters 0-100 of " in whole[2] and whole[3].startswith("Sentence 1 ")


def test_a_source_read_of_a_split_text_feu_starts_at_its_block_and_says_so(notes: Tools) -> None:
    text, table = split(notes)
    text_key, table_key = key_of_unit(notes, text), key_of_unit(notes, table)

    source = notes.call("read_document", start=text_key, chars=100, mode="source").splitlines()
    table_source = notes.call("read_document", start=table_key, chars=100, mode="source").splitlines()

    assert "(from the beginning of its block: the FEU's position is in the block's readable text)" in source[0]
    assert "(part: characters 0-100 of " in source[2]
    # a table has no readable text apart from its source: its FEU's position is in the source, and is entered
    assert f"(part: characters {table.spans[0].start}-" in table_source[2]
    assert "from the beginning" not in table_source[0]


def test_reading_from_a_split_feu_with_blocks_before_starts_at_whole_blocks(notes: Tools) -> None:
    _, table = split(notes)
    key = key_of_unit(notes, table)

    read = notes.call("read_document", start=key, before=1, chars=4000).splitlines()

    assert read[0].startswith(f"read_document [D3] notes.md from [{key}], starting 1 block(s) before it")
    assert "body" in read[2] and "part:" not in read[2] and read[3].startswith("Sentence 1 ")
    assert any(line.startswith("| Item | Value |") for line in read)  # the table from its beginning


def test_navigate_document_does_not_move_from_an_feu_and_shows_its_first_block(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path)
    found = tools.semantic(query="bert", limit=5)
    several = next(
        key
        for key in (line.split()[0].strip("[]") for line in found.splitlines() if line.startswith("[S"))
        if len(tools.described(key).block_ids) > 1
    )
    first = tools.described(several).block_ids[0]

    results = [
        tools.toolbox.run(ToolCall("c", "navigate_document", {"start": several, "to": to}), *tools.state())
        for to in ("parent", "children", "previous_sibling", "next_sibling", "previous_block", "next_block")
    ]

    assert all(r.failed for r in results) and len({r.content for r in results}) == 1
    lines = results[0].content.splitlines()
    assert lines[0] == (
        f"error: {several} is an FEU, a unit of discovery, not a block of the document: navigate_document moves from "
        "a document, a section or a block, and did not move. The FEU's first source block:"
    )
    shown = lines[1].split()[0].strip("[]")
    named = tools.refs.get(shown)
    assert named is not None and named.id == first  # the block's own key, where navigation can start
    assert not tools.call("navigate_document", start=shown, to="next_block").startswith("error")


def test_navigate_document_says_when_an_feu_starts_part_way_into_its_first_block(notes: Tools) -> None:
    _, table = split(notes)
    key = key_of_unit(notes, table)

    lines = notes.call("navigate_document", start=key, to="next_block").splitlines()

    assert lines[0].endswith("The FEU's first source block (the FEU starts part-way into it):")
    assert lines[1].split()[1].startswith("table") and lines[1].split()[0].strip("[]") != key


def test_read_document_info_counts_feus_by_content_type(notes: Tools) -> None:
    (notes_id,) = notes.extra
    units = notes.setup.units.get(notes_id).units
    blocks = {b.id: b.type for b in notes.navigation.get_blocks([s.block_id for u in units for s in u.spans])}
    tables = sum(1 for u in units if blocks[u.spans[0].block_id] is BlockType.TABLE)

    info = notes.call("read_document_info", document="D3").splitlines()

    assert info[3] == f"{len(units)} FEU(s) of up to 40 tokens: {len(units) - tables} Text, {tables} Table"


def test_previews_are_as_long_as_the_setting_in_every_tool(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(preview_chars=10))
    tools.call("list_sections", scope="D1")
    tools.call("create_note", text="A note much longer than ten characters.")

    navigated = tools.call("navigate_document", start="H1", to="children").splitlines()[1]
    listed = next(line for line in tools.call("list_blocks", scope="H1").splitlines() if "body" in line)
    noted = tools.call("list_notes").splitlines()[1]

    assert navigated == "[S1] body: BERT is p…"  # 9 characters and an ellipsis
    assert listed.endswith(": BERT is p…")
    assert noted.endswith(": A note mu…")


def test_navigate_reaches_the_blocks_before_and_after_in_reading_order(tools: Tools) -> None:
    tools.call("list_sections", scope="D1")
    results = key_of(tools, "Results")

    following = tools.call("navigate_document", start=results, to="next_block")  # into the section: its first block
    preceding = tools.call("navigate_document", start=results, to="previous_block")  # out of it: the block before
    last = tools.call("navigate_document", start=key_of(tools, "Limits"), to="next_block")
    last_key = last.splitlines()[1].split()[0].strip("[]")
    end = tools.call("navigate_document", start=last_key, to="next_block")

    assert "body: BERT results on GLUE are strong." in following
    assert "body: BERT is pre-trained with masked tokens." in preceding
    assert "body: None known." in last
    assert end == (
        f"navigate_document [{last_key}] bert.md > Limits to next_block: 0 block(s) in all "
        "(it is at the end of the document); part 1: 0 returned; no more"
    )


def test_reads_can_show_the_original_source(tools: Tools) -> None:
    source_file = tools.setup.tmp_path / "report.docx"
    source_file.write_bytes(docx(p("Intro", "Heading1") + p("Some text.")).getvalue())
    report = tools.setup.documents.ingest(str(source_file), SourceType.FILE)
    tools.setup.documents.parse(report)
    CollectionRepository(tools.setup.engine).add_documents(tools.collection, [report])
    tools.call("list_documents")  # gives the new document its key
    tools.call("list_sections", scope="D3")

    text = tools.call("read_section", section="H1")
    source = tools.call("read_section", section="H1", mode="source")
    onward = tools.call("read_document", start="D3", mode="source")

    assert "Some text." in text and "<w:p" not in text
    assert source.splitlines()[0].endswith("part 1, original source; no more")
    assert "<w:t>Some text.</w:t>" in source and "<w:t>Some text.</w:t>" in onward
    assert tools.call("read_section", section="H1", mode="raw").startswith("error: 'mode' must be one of text, source")


def paper_texts(tools: Tools, monkeypatch: pytest.MonkeyPatch, texts: dict[BlockType, str]) -> None:
    """Give paper.pdf's blocks (the paged fake has no content) the text of their type; its heading none."""

    def contents(blocks: list[Block]) -> list[Content]:
        found = [texts.get(b.type) for b in blocks]
        return [Content(b.id, None if t is None else "text/plain", t) for b, t in zip(blocks, found, strict=True)]

    monkeypatch.setattr(tools.reading._documents, "get_contents", contents)


def test_a_page_is_read_by_its_number_exactly_its_blocks_with_paths_and_indentation(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tools = Tools(engine, tmp_path, paged=True)  # paper.pdf: body p.1, then a section (heading p.2) with body p.2-3,
    # a table p.3 and an image p.4
    paper_texts(tools, monkeypatch, {BlockType.BODY: "Body text.", BlockType.TABLE: "| a | b |"})

    second = tools.call("read_page", document="D3", page=2, mode="source").splitlines()  # no text to project
    third = tools.call("read_page", document="D3", page=3, mode="source")

    assert second[0] == "read_page [D3] paper.pdf page 2, part 1, original source; no more"
    assert second[1].startswith("[H")  # the section's heading is on the page, so no path line
    assert second[2].startswith("  [S") and "body · p.2-3" in second[2]  # inside it; over a page break, whole
    assert third.splitlines()[1].startswith("(in [H")  # page 3 begins inside the section
    shown = [line.split("] ")[1] for line in passages(third)]
    assert shown == ["body · p.2-3 (text/plain source)", "table · p.3 (text/plain source)"]  # not the image
    assert "Body text." in "\n".join(second) and "| a | b |" in third
    assert second[2].split()[0] == passages(third)[0].split()[0]  # the same block, the same key
    assert set(tools.notes.shown(tools.paper).values()) == {Extent.COMPLETE}  # each whole


@pytest.mark.parametrize(
    ("mode", "note", "source"),
    [("text", "", ""), ("source", ", original source", " (text/plain source)")],
)
def test_read_page_reads_a_pdf_page_in_text_and_source_modes(
    engine: Engine, tmp_path: Path, mode: str, note: str, source: str
) -> None:
    tools = Tools(engine, tmp_path, pdf=True)  # study.pdf: [H1] Method (p.1) > p.1 and p.2 paragraphs; Limits (p.3)

    first = tools.call("read_page", document="D3", page=1, mode=mode)
    second = tools.call("read_page", document="D3", page=2, mode=mode)

    assert first.splitlines() == [
        f"read_page [D3] study.pdf page 1, part 1{note}; no more",
        "[H1] Method",
        f"  [S1] body · p.1{source}",
        "The model is trained in two stages, the first of which",
    ]
    assert second.splitlines() == [
        f"read_page [D3] study.pdf page 2, part 1{note}; no more",
        "(in [H1] Method)",
        f"[S2] body · p.2{source}",
        "lasts a week. Accuracy improves.",
    ]


@pytest.mark.parametrize(
    ("mode", "note", "source"),
    [("text", "", ""), ("source", ", original source", " (text/plain source)")],
)
def test_read_document_reads_a_pdf_from_a_page_in_text_and_source_modes(
    engine: Engine, tmp_path: Path, mode: str, note: str, source: str
) -> None:
    tools = Tools(engine, tmp_path, pdf=True)

    read = tools.call("read_document", start="D3", page=2, mode=mode)

    assert read.splitlines() == [
        f"read_document [D3] study.pdf from page 2, part 1{note}; no more",
        "(in [H1] Method)",
        f"  [S1] body · p.2{source}",
        "lasts a week. Accuracy improves.",
        "[H2] Limits",
        f"  [S2] body · p.3{source}",
        "Limits are discussed last.",
    ]


@pytest.mark.parametrize("mode", ["text", "source"])
def test_a_pdf_paragraph_larger_than_a_part_is_read_whole_across_parts(
    engine: Engine, tmp_path: Path, mode: str
) -> None:
    tools = Tools(engine, tmp_path, pdf=True)
    parts = [tools.call("read_page", document="D3", page=1, chars=20, mode=mode)]
    while parts[-1].splitlines()[0].endswith("more follow"):
        parts.append(tools.call("read_page", document="D3", page=1, chars=20, mode=mode, part=len(parts) + 1))

    texts = ["".join(line for line in part.splitlines()[1:] if not line.startswith(("(", "[", " "))) for part in parts]

    assert len(parts) > 2
    assert parts[1].splitlines()[1] == "(in [H1] Method)"  # later parts begin inside the section
    assert "".join(texts) == "The model is trained in two stages, the first of which"  # nothing repeated or lost


def test_an_empty_page_is_reported_as_such(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    tools = Tools(engine, tmp_path, paged=True)
    monkeypatch.setattr(tools.navigation, "blocks_on_page", lambda document_id, page: [])

    assert tools.call("read_page", document="D3", page=2) == (
        "read_page [D3] paper.pdf page 2, part 1; no more\n(nothing on this page)"
    )
    assert tools.call("read_page", document="D3", page=2, part=2) == (
        "error: read part 1 first (or the read has no part 2)"
    )


def test_pages_are_the_stored_page_count_a_trailing_blank_page_too(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, paged=True)  # paper.pdf: blocks on pages 1 to 4
    with engine.begin() as connection:  # its PDF has a fifth page, blank: no block is on it
        connection.execute(sql("update documents set page_count = 5 where id = :d"), {"d": tools.paper})

    assert tools.call("read_document_info", document="D3").splitlines()[2].startswith("5 page(s);")
    assert tools.call("read_page", document="D3", page=5) == (
        "read_page [D3] paper.pdf page 5, part 1; no more\n(nothing on this page)"
    )
    assert tools.call("read_page", document="D3", page=6) == "error: D3 has pages 1 to 5, not 6"


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ({"document": "D3", "page": 5}, "error: D3 has pages 1 to 4, not 5"),
        ({"document": "D1", "page": 1}, "error: D1 has no source pages"),
        ({"document": "D3", "page": 0}, "error: 'page' must be a whole number from 1"),
        ({"document": "D3", "page": 3, "part": 2}, "error: read part 1 first (or the read has no part 2)"),
        ({"document": "H1", "page": 1}, "error: 'H1' is not a D# key shown in this session"),
    ],
)
def test_read_page_mistakes_say_what_was_wrong(
    engine: Engine, tmp_path: Path, arguments: dict[str, Any], error: str
) -> None:
    tools = Tools(engine, tmp_path, paged=True)
    tools.call("list_sections", scope="D1")

    assert tools.call("read_page", **arguments) == error


def test_read_document_info_describes_one_document_and_which_search_methods_can_search_it(
    engine: Engine, tmp_path: Path
) -> None:
    tools = Tools(engine, tmp_path, paged=True)  # paper.pdf: no FEUs, not embedded

    bert = tools.call("read_document_info", document="D1").splitlines()
    paper = tools.call("read_document_info", document="D3").splitlines()

    assert bert[0] == "read_document_info [D1] bert.md"
    assert bert[1].startswith("file type md; source file; added ")
    assert bert[2:] == [
        "no source pages; 9 block(s): 4 section, 4 body, 1 code",
        "4 FEU(s) of up to 512 tokens: 4 Text",
        "lexical search: available; semantic search: available",
        "collections: Research",
    ]
    assert paper[2:] == [
        "4 page(s); 5 block(s): 1 section, 2 body, 1 table, 1 image",
        "0 FEU(s)",
        "lexical search: not available (no FEUs); semantic search: not available (not embedded)",
        "collections: Research",
    ]
    text = "\n".join(bert + paper)
    assert "passage" not in text and "keywords" not in text  # FEUs, and no embedding model's name
    assert not any(tool in text for tool in ("search_collection", "list_passages", "list_feus"))  # facts only


def test_semantic_search_availability_is_under_the_current_embedding_settings(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tools = Tools(engine, tmp_path)
    elsewhere = tools.setup.embedding_service(document_instruction="Represent: ")  # another spec than searches use
    other = tools.setup.document("other.md", "# Other\n\nBERT elsewhere.\n", embed_with=elsewhere)
    tools.setup.collections.add_documents(CollectionId(tools.collection), [other])
    tools.call("list_documents")

    def availability(document: str) -> str:
        return tools.call("read_document_info", document=document).splitlines()[4]

    assert availability("D1") == "lexical search: available; semantic search: available"
    assert availability("D3") == (
        "lexical search: available; semantic search: not available (not embedded with the current embedding settings)"
    )
    assert "BERT elsewhere" not in tools.semantic(query="BERT", limit=20)  # as the search finds it: not searched

    def unavailable() -> None:
        raise EmbeddingModelUnavailableError("the embedding model is not running")

    monkeypatch.setattr(tools.setup.embedder, "model", unavailable)
    assert availability("D1") == (
        "lexical search: available; semantic search: not available (the embedding model is unavailable)"
    )


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ({}, "error: 'document' must be a non-empty string"),
        ({"document": "S1"}, "error: 'S1' is not a D# key shown in this session"),
    ],
)
def test_read_document_info_needs_one_document(tools: Tools, arguments: dict[str, Any], error: str) -> None:
    assert tools.call("read_document_info", **arguments).startswith(error)


def test_a_block_larger_than_a_part_of_a_page_continues_in_the_next_parts(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tools = Tools(engine, tmp_path, paged=True)
    body = "".join(f"w{i:03} " for i in range(600))  # 3000 characters
    paper_texts(tools, monkeypatch, {BlockType.BODY: body, BlockType.TABLE: "| a | b |"})

    page = {"document": "D3", "page": 3, "chars": 1000, "mode": "source"}  # the fake PDF has no text to project
    first = tools.call("read_page", **page)
    shown_first = dict(tools.notes.shown(tools.paper))
    parts = [first]
    while parts[-1].splitlines()[0].endswith("more follow"):
        parts.append(tools.call("read_page", **page, part=len(parts) + 1))

    assert first.splitlines()[0] == "read_page [D3] paper.pdf page 3, part 1, original source; more follow"
    assert "(part: characters 0-1000 of 3000, continues)" in passages(first)[0]
    assert first.splitlines()[-1] == "(more: read_page with the same arguments and part 2)"
    assert list(shown_first.values()) == [Extent.PARTIAL]  # the body, some of it so far
    shown = "".join(
        "".join(line for line in part.splitlines()[1:] if not line.startswith(("(", "[", " "))) for part in parts
    )
    assert body in shown  # the whole block, across parts, nothing repeated
    assert shown.count("w000") == 1 and "| a | b |" in parts[-1]
    assert parts[-1].splitlines()[0].endswith(f"part {len(parts)}, original source; no more")
    assert list(tools.notes.shown(tools.paper).values()) == [Extent.COMPLETE] * 2  # the body at its end, the table
    late = tools.call("read_page", **page, part=len(parts) + 1)
    assert late == f"error: read part {len(parts)} first (or the read has no part {len(parts) + 1})"


def test_the_notebook_says_notes_outlast_results_left_out_of_the_conversation(tools: Tools) -> None:
    create = next(spec for spec in tools.toolbox.specs() if spec.name == "create_note")

    assert "also when older tool results are left out of the conversation" in create.description


def test_what_a_key_names_keeps_its_place_structured_beside_the_words_the_model_is_shown(
    engine: Engine, tools: Tools
) -> None:
    tools.call("list_sections", scope="D1")  # H1 BERT, H2 Results, H3 SQuAD, H4 Limits
    tools.call("navigate_document", start="H3", to="children")  # S1: SQuAD's paragraph

    def headings(described: Described) -> list[str | None]:
        return [section.heading for section in described.section_path or ()]

    document, squad, passage = tools.described("D1"), tools.described("H3"), tools.described("S1")

    assert (document.document_name, document.document_file_type, document.section_path) == ("bert.md", "md", None)
    assert headings(squad) == ["BERT", "Results", "SQuAD"]  # a section's path ends with itself
    assert squad.section_path is not None and squad.section_path[-1].block_id == squad.block_ids[0]
    assert (squad.document_name, squad.document_file_type) == ("bert.md", "md")
    # A block passage's path is every section around it, not only the innermost; its words for the model are as before.
    assert headings(passage) == ["BERT", "Results", "SQuAD"]
    assert passage.label == "bert.md > SQuAD"
    assert [section.block_id for section in passage.section_path or ()] == [s.block_id for s in squad.section_path]

    with engine.begin() as connection:  # a heading that is not stored is unknown, never a placeholder heading
        connection.execute(sql("update blocks set heading = null where heading = 'SQuAD'"))
    assert headings(tools.described("S1")) == ["BERT", "Results", None]


def test_a_heading_that_contains_the_path_separator_stays_one_heading(tools: Tools) -> None:
    gt = tools.setup.document("gt.md", "Before any heading.\n\n# Input > Output\n\n## Costs\n\nThe text of it.\n")
    tools.setup.collections.add_documents(CollectionId(tools.collection), [gt])
    tools.call("list_documents")  # D3
    tools.call("list_sections", scope="D3")
    keyed = tools.call("navigate_document", start="D3", to="children").splitlines()
    first = next(line for line in keyed if "body" in line).split("]")[0].strip("[")
    tools.call("navigate_document", start="H2", to="children")

    costs = next(key for key in ("H1", "H2", "H3", "H4", "H5", "H6") if tools.described(key).label == "Costs")
    assert [section.heading for section in tools.described(costs).section_path or ()] == ["Input > Output", "Costs"]
    assert tools.described(first).section_path == ()  # before any heading


def test_an_feu_starts_part_way_into_its_block_only_after_an_earlier_feu_of_that_block(tools: Tools) -> None:
    """A Word table's first FEU starts at its first row, after properties no FEU holds: it is not part-way in."""
    block, other = BlockId("table"), BlockId("other")

    def unit(position: int, *spans: tuple[BlockId, int, int]) -> EmbeddingUnit:
        return EmbeddingUnit(
            UnitId(f"u{position}"),
            DocumentId("d"),
            position,
            "text",
            tuple(SourceSpan(b, start, end) for b, start, end in spans),
            (),
            UnitKind.SPLIT,
            1,
        )

    units = [unit(0, (other, 0, 10)), unit(1, (block, 564, 15251)), unit(2, (block, 15251, 19710))]

    class Stored:
        def get(self, document_id: DocumentId) -> Any:
            return type("DocumentUnits", (), {"units": tuple(units)})()

    tools.toolbox._units = Stored()  # type: ignore[assignment]

    assert [tools.toolbox._part_way(u) for u in units] == [False, False, True]
