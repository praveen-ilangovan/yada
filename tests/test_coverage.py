"""Reading coverage: what was read of a document, section by section, and the unread stretches that remain."""

from pathlib import Path

import pytest
from sqlalchemy import Engine
from test_agent_toolbox import BERT
from test_retrieval import Setup

from yada.ids import BlockId
from yada.investigation import Exposure
from yada.models import Block, BlockType
from yada.repositories.block_repository import BlockNotFoundError
from yada.services.coverage_service import CoverageService, Tally


@pytest.fixture
def bert(engine: Engine, tmp_path: Path) -> tuple[CoverageService, list[Block]]:
    setup = Setup(engine, tmp_path)
    document = setup.document("bert.md", BERT)
    return CoverageService(setup.documents), list(setup.documents.walk(document))


def content(blocks: list[Block]) -> list[Block]:
    return [b for b in blocks if b.type is not BlockType.SECTION]


def test_coverage_counts_content_blocks_read_glimpsed_and_unread(bert: tuple[CoverageService, list[Block]]) -> None:
    service, blocks = bert
    intro, results, squad, code, limits = content(blocks)
    examined = {results.id: Exposure.READ, squad.id: Exposure.READ, code.id: Exposure.GLIMPSED}

    nothing = service.tally(blocks[0].document_id, {})
    some = service.coverage(blocks[0].document_id, examined)

    assert nothing == Tally(5, 0, 0) and nothing.untouched
    assert some.scope is None and some.tally == Tally(5, 2, 1) and some.tally.unread == 3
    assert [s.section.id for s in some.sections] == [blocks[0].id]  # the top-level section, BERT
    assert [(s.first.id, s.last.id, s.blocks) for s in some.unread] == [
        (intro.id, intro.id, 1),
        (code.id, limits.id, 2),  # a glimpsed block is not read: the stretch runs on through it
    ]


def test_a_sections_coverage_lists_its_subsections_one_level_down(bert: tuple[CoverageService, list[Block]]) -> None:
    service, blocks = bert
    top = blocks[0]
    sections = [b for b in blocks if b.type is BlockType.SECTION]
    _, results, squad, code, _ = content(blocks)

    coverage = service.coverage(top.document_id, {results.id: Exposure.READ}, top.id)

    assert coverage.scope == top
    assert [(s.section.id, s.tally) for s in coverage.sections] == [
        (sections[1].id, Tally(3, 1, 0)),  # Results, its SQuAD subsection included
        (sections[3].id, Tally(1, 0, 0)),  # Limits
    ]
    squad_only = service.coverage(top.document_id, {squad.id: Exposure.READ}, sections[2].id)
    assert squad_only.tally == Tally(2, 1, 0) and [s.first.id for s in squad_only.unread] == [code.id]


def test_only_a_section_of_the_document_can_be_a_scope(bert: tuple[CoverageService, list[Block]]) -> None:
    service, blocks = bert

    with pytest.raises(BlockNotFoundError, match="is not a section"):
        service.coverage(blocks[0].document_id, {}, content(blocks)[0].id)
    with pytest.raises(BlockNotFoundError, match="is not a section"):
        service.coverage(blocks[0].document_id, {}, BlockId("nowhere"))
