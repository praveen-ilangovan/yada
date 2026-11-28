"""Content coverage: which content blocks were presented completely or partially, section by section, and the
stretches not covered; from stored block records only, never content."""

from pathlib import Path

import pytest
from sqlalchemy import Engine
from test_retrieval import Setup

from yada.ids import BlockId, DocumentId
from yada.investigation import Extent
from yada.models import Block, BlockType
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.repositories.document_repository import DocumentNotFoundError
from yada.services.coverage_service import CoverageService, State, Tally

FIGURES = (
    "# BERT\n\nBERT is pre-trained with masked tokens.\n\n![A figure](figure.png)\n\n## Results\n\n"
    "BERT results on GLUE are strong.\n\n### SQuAD\n\nOn SQuAD, BERT answers questions well.\n\n"
    "```python\nprint('bert')\n```\n\n## Limits\n\nNone known.\n"
)


class Bert:
    def __init__(self, engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        setup = Setup(engine, tmp_path)
        self.document_id: DocumentId = setup.document("bert.md", FIGURES)
        self.blocks = list(setup.documents.walk(self.document_id))
        self.service = CoverageService(setup.documents, BlockRepository(engine))

        def no_content(*args: object) -> None:
            raise AssertionError("coverage read a block's content")

        monkeypatch.setattr(setup.documents, "get_contents", no_content)  # coverage never reads content
        monkeypatch.setattr(setup.documents, "get_content", no_content)


@pytest.fixture
def bert(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bert:
    return Bert(engine, tmp_path, monkeypatch)


def content(blocks: list[Block]) -> list[Block]:
    return [b for b in blocks if b.type is not BlockType.SECTION]


def test_blocks_presented_completely_are_covered_partially_partially_covered(bert: Bert) -> None:
    intro, image, results, squad, _, limits = content(bert.blocks)
    shown = {intro.id: Extent.COMPLETE, results.id: Extent.COMPLETE, squad.id: Extent.PARTIAL}

    nothing = bert.service.coverage(bert.document_id, {})
    some = bert.service.coverage(bert.document_id, shown)

    assert image.type is BlockType.IMAGE  # Markdown holds only its reference: no content to present
    assert nothing.tally == Tally(uncovered=5, unavailable=1) and nothing.tally.untouched
    assert some.scope is None and some.tally == Tally(covered=2, partial=1, uncovered=2, unavailable=1)
    assert [s.section.id for s in some.sections] == [bert.blocks[0].id]  # the top-level section, BERT
    assert [(s.first.id, s.last.id, s.tally) for s in some.stretches] == [
        (squad.id, limits.id, Tally(partial=1, uncovered=2)),  # a partially covered block is not covered
    ]
    assert bert.service.state(bert.document_id, squad.id, shown) is State.PARTIAL
    assert bert.service.state(bert.document_id, image.id, shown) is State.UNAVAILABLE


def test_an_unavailable_block_neither_belongs_to_a_stretch_nor_ends_one(bert: Bert) -> None:
    intro, *_ = content(bert.blocks)

    coverage = bert.service.coverage(bert.document_id, {})

    assert [(s.first.id, s.tally) for s in coverage.stretches] == [(intro.id, Tally(uncovered=5))]


def test_document_totals_come_from_block_counts_and_agree_with_the_breakdown(bert: Bert) -> None:
    intro, _, _, squad, *_ = content(bert.blocks)
    shown = {intro.id: Extent.COMPLETE, squad.id: Extent.PARTIAL}
    other = DocumentId("not-parsed")

    totals = bert.service.tallies({bert.document_id: shown})

    assert totals == {bert.document_id: bert.service.coverage(bert.document_id, shown).tally}
    assert totals[bert.document_id] == Tally(covered=1, partial=1, uncovered=3, unavailable=1)
    assert bert.service.tallies({}) == {}
    with pytest.raises(DocumentNotFoundError, match="not-parsed"):
        bert.service.tallies({other: {}})


def test_a_sections_coverage_lists_its_subsections_one_level_down(bert: Bert) -> None:
    top = bert.blocks[0]
    sections = [b for b in bert.blocks if b.type is BlockType.SECTION]
    _, _, results, squad, code, _ = content(bert.blocks)

    coverage = bert.service.coverage(bert.document_id, {results.id: Extent.COMPLETE}, top.id)

    assert coverage.scope == top
    assert [(s.section.id, s.tally) for s in coverage.sections] == [
        (sections[1].id, Tally(covered=1, uncovered=2)),  # Results, its SQuAD subsection included
        (sections[3].id, Tally(uncovered=1)),  # Limits
    ]
    squad_only = bert.service.coverage(bert.document_id, {squad.id: Extent.COMPLETE}, sections[2].id)
    assert squad_only.tally == Tally(covered=1, uncovered=1)
    assert [s.first.id for s in squad_only.stretches] == [code.id]


def test_only_a_section_of_the_document_can_be_a_scope(bert: Bert) -> None:
    with pytest.raises(BlockNotFoundError, match="is not a section"):
        bert.service.coverage(bert.document_id, {}, content(bert.blocks)[0].id)
    with pytest.raises(BlockNotFoundError, match="is not a section"):
        bert.service.coverage(bert.document_id, {}, BlockId("nowhere"))
