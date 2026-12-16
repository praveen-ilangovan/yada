"""FEU building: headings as content, scopes, packing, barriers, splitting and provenance.

Tokens are counted as words here, so budgets are easy to reason about.
"""

import itertools
from dataclasses import replace

import pytest

from yada.ids import DocumentId, UnitId
from yada.models import Block, BlockType
from yada.projection import PageRange
from yada.units import (
    BLOCK_SEPARATOR,
    DEFAULT_BUDGET,
    EmbeddingUnit,
    UnitKind,
    approximate_tokens,
    build_units,
)


def words(text: str) -> int:
    return len(text.split())


class Tree:
    """Blocks of one document in reading order, each with its projected text."""

    def __init__(self) -> None:
        self.blocks: list[tuple[Block, str | None]] = []
        self._positions: dict[str | None, int] = {}

    def add(self, block_type: BlockType, text: str | None, parent: Block | None = None) -> Block:
        parent_id = parent.id if parent is not None else None
        position = self._positions.get(parent_id, 0)
        self._positions[parent_id] = position + 1
        block = Block(document_id=DocumentId("d"), parent_id=parent_id, type=block_type, position=position)
        self.blocks.append((block, text))
        return block

    def section(self, heading: str, parent: Block | None = None) -> Block:
        return self.add(BlockType.SECTION, heading, parent)

    def body(self, text: str, parent: Block | None = None) -> Block:
        return self.add(BlockType.BODY, text, parent)

    def units(self, budget: int) -> list[EmbeddingUnit]:
        units = build_units(self.blocks, budget, words)
        texts = {block.id: text or "" for block, text in self.blocks}
        for unit in units:  # provenance and the budget hold for every unit built here
            assert BLOCK_SEPARATOR.join(texts[s.block_id][s.start : s.end] for s in unit.spans) == unit.text
            assert unit.tokens == words(unit.text) <= budget
        return units


def texts(units: list[EmbeddingUnit]) -> list[str]:
    return [unit.text for unit in units]


def test_a_heading_is_content_once_and_ancestors_are_never_repeated() -> None:
    tree = Tree()
    pricing = tree.section("Pricing")
    intro = tree.body("Intro to pricing.", pricing)
    discounts = tree.section("Discounts", pricing)
    tree.body("Volume discounts apply.", discounts)

    first, second = tree.units(budget=100)

    assert first.text == "Pricing\n\nIntro to pricing."
    assert [s.block_id for s in first.spans] == [pricing.id, intro.id]
    assert first.section_ids == (pricing.id,)
    assert second.text == "Discounts\n\nVolume discounts apply."  # no "Pricing" again
    assert second.section_ids == (pricing.id, discounts.id)  # ancestry, for navigation only


def test_a_heading_with_no_content_of_its_own_leads_into_its_first_subsections_content() -> None:
    tree = Tree()
    chapter = tree.section("3 BERT")
    pretraining = tree.section("3.1 Pre-training", chapter)
    tree.body("We pre-train.", pretraining)
    finetuning = tree.section("3.2 Fine-tuning", chapter)
    tree.body("Then we fine-tune.", finetuning)

    units = tree.units(budget=100)

    assert texts(units) == ["3 BERT\n\n3.1 Pre-training\n\nWe pre-train.", "3.2 Fine-tuning\n\nThen we fine-tune."]
    assert units[0].section_ids == (chapter.id, pretraining.id)


def test_units_never_cross_a_section_boundary() -> None:
    tree = Tree()
    empty = tree.section("A")  # no content, and the next section is its sibling, not inside it
    b = tree.section("B")
    tree.body("in B", b)
    b1 = tree.section("B.1", b)  # B has content of its own, so B.1 starts a unit
    tree.body("in B.1", b1)
    c = tree.section("C")
    tree.body("in C", c)

    units = tree.units(budget=100)

    assert texts(units) == ["A", "B\n\nin B", "B.1\n\nin B.1", "C\n\nin C"]
    assert units[0].section_ids == (empty.id,)


def test_an_empty_heading_is_not_content_but_still_a_scope() -> None:
    tree = Tree()
    chapter = tree.section("Chapter")
    spacer = tree.section("  ", chapter)  # e.g. an empty DOCX heading paragraph
    tree.body("Text.", spacer)

    (unit,) = tree.units(budget=100)

    assert unit.text == "Chapter\n\nText."
    assert unit.section_ids == (chapter.id, spacer.id)


def test_content_before_any_heading_has_no_sections() -> None:
    tree = Tree()
    tree.body("Report title")

    (unit,) = tree.units(budget=100)

    assert (unit.text, unit.section_ids) == ("Report title", ())


def test_headings_and_bodies_of_a_section_are_packed_while_they_fit() -> None:
    tree = Tree()
    section = tree.section("Heading")
    for text in ("one two", "three four", "five six seven"):
        tree.body(text, section)

    units = tree.units(budget=5)

    assert texts(units) == ["Heading\n\none two\n\nthree four", "five six seven"]
    assert [unit.kind for unit in units] == [UnitKind.PACKED, UnitKind.BLOCK]


def test_a_block_that_is_not_projected_ends_the_unit_and_a_heading_before_it_stands_alone() -> None:
    tree = Tree()
    section = tree.section("A")
    tree.add(BlockType.TABLE, None, section)
    tree.body("after the table", section)
    tree.add(BlockType.CODE, "projected code is still a barrier", section)
    tree.body("after the code", section)

    assert texts(tree.units(budget=100)) == ["A", "after the table", "after the code"]


def test_a_body_with_no_text_is_skipped_without_ending_the_unit() -> None:
    tree = Tree()
    section = tree.section("A")
    tree.body("one", section)
    tree.body("  ", section)
    tree.body("two", section)

    assert texts(tree.units(budget=100)) == ["A\n\none\n\ntwo"]


def test_an_oversized_block_is_split_at_sentences_rather_than_mid_sentence() -> None:
    tree = Tree()
    text = "First sentence has five words. Second one is short. Third sentence closes it here."
    block = tree.body(text)

    units = tree.units(budget=10)

    assert texts(units) == ["First sentence has five words. Second one is short.", "Third sentence closes it here."]
    assert [(s.block_id, s.start, s.end) for unit in units for s in unit.spans] == [
        (block.id, 0, 51),
        (block.id, 52, len(text)),
    ]
    assert {unit.kind for unit in units} == {UnitKind.SPLIT}


def test_split_pieces_pack_with_the_content_before_and_after_them() -> None:
    tree = Tree()
    section = tree.section("S")
    before = tree.body("Short lead.", section)
    big = tree.body("One two three. Four five six. Seven eight nine. Ten eleven twelve.", section)
    after = tree.body("Tail.", section)

    units = tree.units(budget=8)

    assert texts(units) == [
        "S\n\nShort lead.\n\nOne two three.",  # the first piece fills the unit before it
        "Four five six. Seven eight nine.",
        "Ten eleven twelve.\n\nTail.",  # the last piece is packed with what follows
    ]
    assert [s.block_id for s in units[0].spans] == [section.id, before.id, big.id]
    assert [s.block_id for s in units[2].spans] == [big.id, after.id]


def test_a_piece_joins_other_content_only_at_a_sentence_boundary() -> None:
    tree = Tree()
    section = tree.section("S")
    tree.body("Lead text here.", section)
    tree.body("an unpunctuated run of words that is longer than any unit allows at all", section)

    units = tree.units(budget=6)

    assert units[0].text == "S\n\nLead text here."  # not filled with a cut mid-sentence
    assert units[1].text == "an unpunctuated run of words that"


def test_a_heading_keeps_the_first_sentences_of_text_that_does_not_fit_beside_it() -> None:
    tree = Tree()
    section = tree.section("Long heading here")
    tree.body("Alpha beta. Gamma delta epsilon zeta.", section)  # 6 words: fits alone, not with the heading

    assert texts(tree.units(budget=6)) == ["Long heading here\n\nAlpha beta.", "Gamma delta epsilon zeta."]


def test_a_block_that_fits_a_unit_of_its_own_is_not_split_to_fill_a_unit() -> None:
    tree = Tree()
    section = tree.section("S")
    tree.body("one two three", section)
    tree.body("Four five. Six seven.", section)

    assert texts(tree.units(budget=6)) == ["S\n\none two three", "Four five. Six seven."]


def test_splitting_prefers_list_items_over_sentences_within_them() -> None:
    tree = Tree()
    tree.body("Intro line:\n- item one is here. More of it\n- item two\n\nA final paragraph of words.")

    assert texts(tree.units(budget=10)) == [
        "Intro line:\n- item one is here. More of it",
        "- item two\n\nA final paragraph of words.",  # the last piece packs with the next paragraph
    ]


def test_every_projected_heading_and_body_is_in_exactly_one_place() -> None:
    tree = Tree()
    a = tree.section("A heading")
    for text in ("a b c. d e f.", "g h", "I j k l m n o p q r s t u v w x y z.", "end"):
        tree.body(text, a)
    b = tree.section("B", a)
    tree.body("B text. More B text here.", b)

    units = tree.units(budget=6)

    covered: dict[str, list[tuple[int, int]]] = {}
    for unit in units:
        for span in unit.spans:
            covered.setdefault(span.block_id, []).append((span.start, span.end))
    for block, projected in tree.blocks:
        assert projected is not None
        spans = sorted(covered[block.id])
        between = [projected[: spans[0][0]], *(projected[e:s] for (_, e), (s, _) in itertools.pairwise(spans))]
        assert not "".join(between).strip() and spans[-1][1] == len(projected)  # tiled: only whitespace left out


def test_a_word_longer_than_the_budget_is_cut_into_characters() -> None:
    tree = Tree()
    tree.body("x" * 10)

    units = build_units(tree.blocks, budget=1, count_tokens=approximate_tokens)  # 4 characters per token

    assert texts(units) == ["xxxx", "xxxx", "xx"]


def test_building_is_deterministic() -> None:
    tree = Tree()
    section = tree.section("S")
    for text in ("One. Two three.", "Four five six seven eight.", "nine"):
        tree.body(text, section)

    first, second = tree.units(budget=4), tree.units(budget=4)

    assert [replace(u, id=UnitId("")) for u in first] == [replace(u, id=UnitId("")) for u in second]  # but the IDs


def test_the_budget_must_be_positive() -> None:
    with pytest.raises(ValueError, match="positive"):
        build_units([], budget=0)


def test_units_carry_their_document_position_and_an_opaque_random_id() -> None:
    tree = Tree()
    section = tree.section("S")
    first = tree.body("One two three.", section)
    second = tree.body("Four five six.", section)

    units = tree.units(budget=4)
    again = tree.units(budget=4)

    assert [unit.position for unit in units] == list(range(len(units)))
    assert {unit.document_id for unit in units} == {DocumentId("d")}
    assert len({unit.id for unit in units}) == len(units)
    assert not {unit.id for unit in again} & {unit.id for unit in units}  # random, not derived from the spans
    assert all(len(unit.id) == 21 for unit in units)
    assert [unit.block_ids for unit in units] == [(section.id, first.id), (second.id,)]
    assert [unit.spans for unit in again] == [unit.spans for unit in units]  # the same provenance


def test_identity_is_independent_of_provenance() -> None:
    tree = Tree()
    tree.body("Same text.")

    first, second = tree.units(budget=10)[0], tree.units(budget=20)[0]

    assert first.spans == second.spans and first.id != second.id


def test_block_ids_list_each_contributing_block_once_in_order() -> None:
    tree = Tree()
    section = tree.section("S")
    big = tree.body("One two. Three four. Five six.", section)

    units = tree.units(budget=4)

    assert units[0].block_ids == (section.id, big.id)
    assert units[-1].block_ids == (big.id,)


def test_spans_record_the_pages_of_exactly_their_text() -> None:
    tree = Tree()
    section = tree.section("Title")
    text = "Alpha beta. Gamma delta. Epsilon zeta."
    body = tree.body(text, section)
    pages = {
        section.id: [PageRange(0, 5, 2)],
        body.id: [PageRange(0, 11, 2), PageRange(12, len(text), 3)],  # "Alpha beta." on page 2, the rest on 3
    }

    units = build_units(tree.blocks, 4, words, pages)

    assert [(unit.text, [s.pages for s in unit.spans]) for unit in units] == [
        ("Title\n\nAlpha beta.", [(2,), (2,)]),
        ("Gamma delta. Epsilon zeta.", [(3,)]),
    ]
    assert [unit.pages for unit in units] == [(2,), (3,)]
    assert build_units(tree.blocks, 100, words, pages)[0].pages == (2, 3)


def test_spans_have_no_pages_where_the_format_has_none() -> None:
    tree = Tree()
    tree.body("Text.")

    assert tree.units(budget=10)[0].spans[0].pages == ()


def test_the_default_budget_is_512_tokens() -> None:
    tree = Tree()
    tree.body("word " * 2000)  # 2,500 approximate tokens

    units = build_units(tree.blocks)

    assert DEFAULT_BUDGET == 512
    assert max(unit.tokens for unit in units) <= 512 < sum(unit.tokens for unit in units)


def test_blocks_must_be_from_one_document() -> None:
    other = Block(document_id=DocumentId("other"), type=BlockType.BODY, position=0)
    tree = Tree()
    tree.body("Text.")

    with pytest.raises(ValueError, match="not in document"):
        build_units([*tree.blocks, (other, "More.")], 10)
