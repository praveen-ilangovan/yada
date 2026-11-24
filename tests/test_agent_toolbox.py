"""The agent's tools over real services: search, read and outline a collection, every result keyed, every
key resolving to the documents, blocks and pages it names, and the collection's scope kept.

Embeddings come from the retrieval tests' keyword-counting fake, so which passage a search finds is known.
"""

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine
from test_retrieval import Setup

from yada.agent.refs import References, RefKind
from yada.agent.toolbox import CollectionToolbox, ToolLimits
from yada.ids import CollectionId
from yada.llm import ToolCall
from yada.models import BlockType
from yada.repositories.block_repository import BlockRepository
from yada.repositories.collection_repository import CollectionRepository
from yada.services.navigation_service import NavigationService
from yada.services.reading_service import ReadingService, ReadLimits

BERT = (
    "# BERT\n\nBERT is pre-trained with masked tokens.\n\n## Results\n\nBERT results on GLUE are strong.\n\n"
    "### SQuAD\n\nOn SQuAD, BERT answers questions well.\n\n```python\nprint('bert')\n```\n\n## Limits\n\nNone known.\n"
)
PRIVACY = "# Privacy Act\n\nThe privacy principles. Privacy of personal information.\n"


class Tools:
    def __init__(self, engine: Engine, tmp_path: Path, limits: ToolLimits | None = None) -> None:
        self.setup = Setup(engine, tmp_path)
        self.bert = self.setup.document("bert.md", BERT)
        self.privacy = self.setup.document("privacy.md", PRIVACY)
        self.collection = self.setup.collections.create("Research", [self.bert, self.privacy]).id
        self.navigation = NavigationService(self.setup.documents, BlockRepository(engine))
        reading = ReadingService(self.setup.documents, self.navigation, ReadLimits(16_000, 200))
        self.toolbox = CollectionToolbox(
            self.collection,
            CollectionRepository(engine),
            self.setup.retrieval,
            self.navigation,
            reading,
            limits or ToolLimits(),
        )
        self.refs = References()
        self.documents = self.toolbox.documents(self.refs)

    def call(self, name: str, **arguments: Any) -> str:
        result = self.toolbox.run(ToolCall("c", name, arguments), self.refs)
        return result.content


@pytest.fixture
def tools(engine: Engine, tmp_path: Path) -> Tools:
    return Tools(engine, tmp_path)


def test_the_documents_are_listed_with_their_keys(tools: Tools) -> None:
    assert tools.documents == "[D1] bert.md (md)\n[D2] privacy.md (md)"
    assert tools.refs.get("D1").document_id == tools.bert  # type: ignore[union-attr]
    assert [spec.name for spec in tools.toolbox.specs()] == ["search_passages", "read_section", "outline_document"]


def test_search_shows_passages_with_their_document_section_path_and_keys(tools: Tools) -> None:
    content = tools.call("search_passages", query="privacy", limit=1)

    assert content.splitlines()[:2] == ['search_passages "privacy": 1 passage(s)', ""]
    assert content.splitlines()[2] == "[S1] [D2] privacy.md > [H1] Privacy Act · score 1.00"
    passage = tools.refs.get("S1")
    assert passage is not None and passage.kind is RefKind.PASSAGE and passage.unit_id is not None
    unit = next(u for u in tools.setup.retrieval.search(tools.collection, "privacy", 1).results).unit
    assert (passage.unit_id, passage.block_ids, passage.document_id) == (unit.id, unit.block_ids, tools.privacy)
    assert passage.section_id == tools.refs.get("H1").block_ids[0]  # type: ignore[union-attr]
    assert "Privacy of personal information." in content


def test_reading_a_section_shows_its_blocks_and_subsections_in_order_each_keyed(tools: Tools) -> None:
    tools.call("outline_document", document="D1")
    results = next(k for k in ("H1", "H2", "H3") if tools.refs.get(k).label == "Results")  # type: ignore[union-attr]

    content = tools.call("read_section", ref=results)

    lines = content.splitlines()
    assert lines[0] == f"read_section [{results}] Results ([D1] bert.md), part 1"
    assert lines[1] == f"[{results}] Results"
    assert lines[2:5] == ["  [S1] body", "BERT results on GLUE are strong.", "  [H3] SQuAD"]
    assert lines[5:8] == [
        "    [S2] body",
        "On SQuAD, BERT answers questions well.",
        "    [S3] code (text/markdown source)",
    ]
    assert lines[-1] == f"(end of {results})" and "Limits" not in content  # the next section is not read
    code = tools.refs.get("S3")
    assert code is not None and tools.navigation.get_block(code.block_ids[0]).type is BlockType.CODE
    assert code.section_id == tools.refs.get("H3").block_ids[0]  # type: ignore[union-attr]


def test_a_long_read_comes_in_parts_that_continue_without_repeating(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(read_chars=60))
    tools.call("outline_document", document="D1")

    first = tools.call("read_section", ref="H1")
    second = tools.call("read_section", ref="H1", part=2)
    skipped = tools.call("read_section", ref="H1", part=4)

    assert first.splitlines()[-1] == '(more: read_section ref "H1" part 2)'
    assert second.splitlines()[0] == "read_section [H1] BERT ([D1] bert.md), part 2"
    first_keys = {line.split()[0] for line in first.splitlines() if line.strip().startswith("[S")}
    second_keys = {line.split()[0] for line in second.splitlines() if line.strip().startswith("[S")}
    assert first_keys and second_keys and not first_keys & second_keys
    assert skipped == "error: read part 3 of H1 first (or it has no part 4)"


def test_reading_a_passage_reads_the_section_around_it(tools: Tools) -> None:
    tools.call("search_passages", query="privacy", limit=1)

    content = tools.call("read_section", ref="S1")

    assert content.splitlines()[0] == "read_section [H1] Privacy Act ([D2] privacy.md), part 1"


def test_the_outline_lists_sections_with_keys_up_to_its_limit(engine: Engine, tmp_path: Path) -> None:
    tools = Tools(engine, tmp_path, ToolLimits(outline_sections=2))

    content = tools.call("outline_document", document="D1")

    assert content.splitlines() == [
        "outline_document [D1] bert.md: 4 section(s)",
        "[H1] BERT",
        "  [H2] Results",
        "(2 more not listed; search or read a section to go deeper)",
    ]


@pytest.mark.parametrize(
    ("name", "arguments", "error"),
    [
        ("search_passages", {"query": " "}, "'query' must be a non-empty string"),
        ("search_passages", {"query": "x", "limit": 9}, "'limit' must be a whole number from 1 to 5"),
        ("read_section", {"ref": "H99"}, "'H99' is not a H# or S# key shown in this session"),
        ("read_section", {"ref": "D1"}, "'D1' is not a H# or S# key"),
        ("outline_document", {"document": "S1"}, "'S1' is not a D# key"),
        ("read_section", {"ref": "H1", "part": 0}, "'part' must be a whole number from 1"),
    ],
)
def test_the_models_mistakes_are_failed_results_that_say_what_to_do(
    tools: Tools, name: str, arguments: dict[str, Any], error: str
) -> None:
    tools.call("outline_document", document="D2")  # shows H1
    result = tools.toolbox.run(ToolCall("c", name, arguments), tools.refs)

    assert result.failed and result.content.startswith(f"error: {error}")


def test_documents_that_left_the_collection_are_out_of_scope(tools: Tools) -> None:
    tools.call("outline_document", document="D1")
    tools.setup.collections.remove_documents(CollectionId(tools.collection), [tools.bert])

    assert tools.call("read_section", ref="H1") == "error: that document is no longer in the collection"
    assert tools.call("outline_document", document="D1") == "error: that document is no longer in the collection"
    assert (
        "bert" not in tools.call("search_passages", query="bert").lower().split("search_passages")[1].split("\n", 1)[1]
    )


def test_the_same_tool_call_gives_the_same_result_and_keys(tools: Tools) -> None:
    first = tools.call("search_passages", query="bert")
    again = tools.call("search_passages", query="bert")

    assert first == again and tools.refs.take_changes().refs  # keys were added once, then reused
