"""Content coverage: how much of each content block reached the model, section by section, and the stretches not
covered."""

from pathlib import Path

import pytest
from sqlalchemy import Engine
from test_agent_toolbox import BERT
from test_retrieval import Setup

from yada.exceptions import YadaException
from yada.ids import BlockId
from yada.models import Block, BlockType
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.services.coverage_service import CoverageService, State, Tally
from yada.services.navigation_service import NavigationService
from yada.services.reading_service import ReadingService, ReadLimits, ReadMode


class Reading(ReadingService):
    """The real reading, but with no content for the blocks in ``empty``; a batch holding a block of ``failing``
    fails as a whole, and that block alone fails too."""

    def __init__(self, reading: ReadingService, empty: set[BlockId], failing: set[BlockId]) -> None:
        self.__dict__.update(reading.__dict__)
        self.empty, self.failing = empty, failing

    def texts(self, blocks: list[Block], mode: ReadMode = ReadMode.TEXT) -> list[str | bytes | None]:
        if any(b.id in self.failing for b in blocks):
            raise YadaException("its content cannot be made readable")
        return ["" if b.id in self.empty else t for b, t in zip(blocks, super().texts(blocks, mode), strict=True)]


class Bert:
    def __init__(self, engine: Engine, tmp_path: Path) -> None:
        setup = Setup(engine, tmp_path)
        self.document_id = setup.document("bert.md", BERT)
        self.documents = setup.documents
        self.reading = ReadingService(
            setup.documents, NavigationService(setup.documents, BlockRepository(engine)), ReadLimits(16_000, 200)
        )
        self.blocks = list(setup.documents.walk(self.document_id))

    def service(
        self, empty: frozenset[BlockId] = frozenset(), failing: frozenset[BlockId] = frozenset()
    ) -> CoverageService:
        return CoverageService(self.documents, Reading(self.reading, set(empty), set(failing)))

    def length(self, block: Block) -> int:
        text = self.reading.texts([block])[0]
        assert isinstance(text, str)
        return len(text)


@pytest.fixture
def bert(engine: Engine, tmp_path: Path) -> Bert:
    return Bert(engine, tmp_path)


def content(blocks: list[Block]) -> list[Block]:
    return [b for b in blocks if b.type is not BlockType.SECTION]


def test_a_block_is_covered_when_all_its_characters_were_shown_whichever_parts(bert: Bert) -> None:
    service = bert.service()
    intro, results, squad, code, limits = content(bert.blocks)
    size = bert.length(results)
    shown = {
        intro.id: ((0, None),),  # whole
        results.id: ((0, 4), (4, size)),  # in two parts, end to end
        squad.id: ((0, 5),),  # its beginning only
        code.id: ((0, 0),),  # some of it, not which characters
    }

    nothing = service.tally(bert.document_id, {})
    some = service.coverage(bert.document_id, shown)

    assert nothing == Tally(uncovered=5) and nothing.untouched and nothing.total == 5
    assert some.scope is None and some.tally == Tally(covered=2, partial=2, uncovered=1)
    assert [s.section.id for s in some.sections] == [bert.blocks[0].id]  # the top-level section, BERT
    assert [(s.first.id, s.last.id, s.tally) for s in some.stretches] == [
        (squad.id, limits.id, Tally(partial=2, uncovered=1)),  # partially covered blocks are not covered
    ]
    assert service.state(bert.document_id, squad.id, shown) is State.PARTIAL
    assert service.state(bert.document_id, limits.id, shown) is State.UNCOVERED


def test_a_block_with_no_content_to_show_is_unavailable_never_covered(bert: Bert) -> None:
    intro, results, squad, code, limits = content(bert.blocks)
    service = bert.service(empty=frozenset({results.id}), failing=frozenset({code.id}))
    shown = {results.id: ((0, None),), intro.id: ((0, None),)}

    coverage = service.coverage(bert.document_id, shown)

    assert coverage.tally == Tally(covered=1, uncovered=2, unavailable=2)
    assert service.state(bert.document_id, results.id, shown) is State.UNAVAILABLE  # shown, yet nothing to show
    assert service.state(bert.document_id, code.id, {}) is State.UNAVAILABLE  # its content could not be read
    assert [(s.first.id, s.last.id, s.tally) for s in coverage.stretches] == [
        (squad.id, limits.id, Tally(uncovered=2)),  # an unavailable block neither belongs to a stretch nor ends one
    ]


def test_a_sections_coverage_lists_its_subsections_one_level_down(bert: Bert) -> None:
    service = bert.service()
    top = bert.blocks[0]
    sections = [b for b in bert.blocks if b.type is BlockType.SECTION]
    _, results, squad, code, _ = content(bert.blocks)

    coverage = service.coverage(bert.document_id, {results.id: ((0, None),)}, top.id)

    assert coverage.scope == top
    assert [(s.section.id, s.tally) for s in coverage.sections] == [
        (sections[1].id, Tally(covered=1, uncovered=2)),  # Results, its SQuAD subsection included
        (sections[3].id, Tally(uncovered=1)),  # Limits
    ]
    squad_only = service.coverage(bert.document_id, {squad.id: ((0, None),)}, sections[2].id)
    assert squad_only.tally == Tally(covered=1, uncovered=1)
    assert [s.first.id for s in squad_only.stretches] == [code.id]


def test_only_a_section_of_the_document_can_be_a_scope(bert: Bert) -> None:
    service = bert.service()

    with pytest.raises(BlockNotFoundError, match="is not a section"):
        service.coverage(bert.document_id, {}, content(bert.blocks)[0].id)
    with pytest.raises(BlockNotFoundError, match="is not a section"):
        service.coverage(bert.document_id, {}, BlockId("nowhere"))
