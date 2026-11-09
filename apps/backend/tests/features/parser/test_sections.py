import gc
import tracemalloc
from collections.abc import Iterable
from typing import Any

import pytest
from pydantic import ValidationError

from yada.domain import DocxSpan, MarkdownSpan, SectionRecord
from yada.features.parser.sections import HeadingObservation, SectionBuilder

DOC_ID = "sha256:" + "cd" * 32

Row = tuple[str, str | None, int, int, int, str]  # id, parent_id, level, depth, order, title


def heading(level: int, title: str = "", line: int = 1) -> HeadingObservation:
    return HeadingObservation(level=level, title=title, span=MarkdownSpan(start_line=line, end_line=line))


def build(levels_and_titles: Iterable[tuple[int, str]]) -> list[SectionRecord]:
    builder = SectionBuilder(DOC_ID)
    return [builder.add_heading(heading(level, title)) for level, title in levels_and_titles]


def rows(records: list[SectionRecord]) -> list[Row]:
    return [(r.id, r.parent_id, r.level, r.depth, r.order, r.title) for r in records]


# --- hierarchy -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("headings", "expected"),
    [
        pytest.param(
            [(1, "Only")],
            [("s1", None, 1, 1, 0, "Only")],
            id="single-top-level",
        ),
        pytest.param(
            [(1, "A"), (1, "B"), (1, "C")],
            [("s1", None, 1, 1, 0, "A"), ("s2", None, 1, 1, 1, "B"), ("s3", None, 1, 1, 2, "C")],
            id="multiple-top-level",
        ),
        pytest.param(
            [(1, "A"), (2, "A.1"), (3, "A.1.1"), (2, "A.2"), (3, "A.2.1"), (3, "A.2.2")],
            [
                ("s1", None, 1, 1, 0, "A"),
                ("s1.1", "s1", 2, 2, 1, "A.1"),
                ("s1.1.1", "s1.1", 3, 3, 2, "A.1.1"),
                ("s1.2", "s1", 2, 2, 3, "A.2"),
                ("s1.2.1", "s1.2", 3, 3, 4, "A.2.1"),
                ("s1.2.2", "s1.2", 3, 3, 5, "A.2.2"),
            ],
            id="nested-with-repeated-siblings",
        ),
        pytest.param(
            [(1, "Part One"), (3, "Introduction"), (3, "Background"), (2, "Chapter Two"), (1, "Part Two")],
            [
                ("s1", None, 1, 1, 0, "Part One"),
                ("s1.1", "s1", 3, 2, 1, "Introduction"),
                ("s1.2", "s1", 3, 2, 2, "Background"),
                ("s1.3", "s1", 2, 2, 3, "Chapter Two"),
                ("s2", None, 1, 1, 4, "Part Two"),
            ],
            id="skipped-levels-spec-example",
        ),
        pytest.param(
            [(1, "A"), (2, "B"), (3, "C"), (4, "D"), (2, "E"), (4, "F")],
            [
                ("s1", None, 1, 1, 0, "A"),
                ("s1.1", "s1", 2, 2, 1, "B"),
                ("s1.1.1", "s1.1", 3, 3, 2, "C"),
                ("s1.1.1.1", "s1.1.1", 4, 4, 3, "D"),
                ("s1.2", "s1", 2, 2, 4, "E"),
                ("s1.2.1", "s1.2", 4, 3, 5, "F"),
            ],
            id="level-decreases-after-deep-nesting",
        ),
        pytest.param(
            [(3, "Starts deep"), (2, "Shallower"), (3, "Child")],
            [
                ("s1", None, 3, 1, 0, "Starts deep"),
                ("s2", None, 2, 1, 1, "Shallower"),
                ("s2.1", "s2", 3, 2, 2, "Child"),
            ],
            id="document-starting-below-level-1",
        ),
        pytest.param(
            [(1, "Notes"), (2, "Notes"), (1, "Notes"), (2, ""), (2, "")],
            [
                ("s1", None, 1, 1, 0, "Notes"),
                ("s1.1", "s1", 2, 2, 1, "Notes"),
                ("s2", None, 1, 1, 2, "Notes"),
                ("s2.1", "s2", 2, 2, 3, ""),
                ("s2.2", "s2", 2, 2, 4, ""),
            ],
            id="repeated-and-empty-titles",
        ),
    ],
)
def test_hierarchy(headings: list[tuple[int, str]], expected: list[Row]) -> None:
    assert rows(build(headings)) == expected


def test_new_builder_has_no_open_sections() -> None:
    assert SectionBuilder(DOC_ID).depth == 0


def test_ids_are_deterministic_across_builders() -> None:
    headings = [(1, "A"), (3, "B"), (2, "C"), (1, "D"), (4, "E")]

    assert build(headings) == build(headings)


def test_ids_do_not_depend_on_titles() -> None:
    levels = [1, 2, 2, 1, 3]

    with_titles = build((level, f"title {i}") for i, level in enumerate(levels))
    without_titles = build((level, "") for level in levels)

    assert [r.id for r in with_titles] == [r.id for r in without_titles]


def test_stream_invariants_hold_for_irregular_sequence() -> None:
    levels = [2, 5, 1, 1, 4, 2, 6, 3, 3, 1, 2, 7, 7, 1]
    records = build((level, "") for level in levels)

    assert [r.order for r in records] == list(range(len(levels)))
    assert len({r.id for r in records}) == len(records)
    seen: set[str] = set()
    for record in records:
        assert record.parent_id is None or record.parent_id in seen
        assert record.depth <= record.level
        seen.add(record.id)


def test_very_deep_nesting() -> None:
    builder = SectionBuilder(DOC_ID)

    last = [builder.add_heading(heading(level)) for level in range(1, 1001)][-1]

    assert last.depth == 1000
    assert last.id == "s1" + ".1" * 999
    assert builder.depth == 1000


# --- DOCX outline levels 1-9 ------------------------------------------------------


def docx_records(levels: list[int]) -> list[SectionRecord]:
    """Feed DOCX-style observations (outline levels 1-9, DocxSpan provenance)."""
    builder = SectionBuilder(DOC_ID)
    return [
        builder.add_heading(
            HeadingObservation(
                level=level,
                title=f"p{index}",
                span=DocxSpan(part="word/document.xml", paragraph_index=index),
            )
        )
        for index, level in enumerate(levels)
    ]


@pytest.mark.parametrize(
    ("levels", "expected"),
    [
        pytest.param([7], [("s1", None, 7, 1)], id="level-7-as-root"),
        pytest.param([2, 9], [("s1", None, 2, 1), ("s1.1", "s1", 9, 2)], id="level-9-under-level-2"),
        pytest.param(
            list(range(1, 10)),
            [(("s1" + ".1" * (d - 1)), ("s1" + ".1" * (d - 2)) if d > 1 else None, d, d) for d in range(1, 10)],
            id="every-level-1-to-9",
        ),
        pytest.param(
            [1, 9, 9, 3, 9, 2],
            [
                ("s1", None, 1, 1),
                ("s1.1", "s1", 9, 2),
                ("s1.2", "s1", 9, 2),  # repeated level-9 headings are siblings
                ("s1.3", "s1", 3, 2),  # shallower than 9, so it closes them
                ("s1.3.1", "s1.3", 9, 3),
                ("s1.4", "s1", 2, 2),
            ],
            id="skipped-and-repeated-levels",
        ),
    ],
)
def test_docx_outline_levels_one_to_nine(levels: list[int], expected: list[tuple[str, str | None, int, int]]) -> None:
    records = docx_records(levels)

    assert [(r.id, r.parent_id, r.level, r.depth) for r in records] == expected
    assert [r.span.paragraph_index for r in records] == list(range(len(levels)))  # provenance passed through


# --- provenance ------------------------------------------------------------------


def test_span_is_passed_through_unchanged() -> None:
    span = MarkdownSpan(start_line=7, end_line=8)

    record = SectionBuilder(DOC_ID).add_heading(HeadingObservation(level=2, title="T", span=span))

    assert record.span is span


# --- validation and state integrity ----------------------------------------------


@pytest.mark.parametrize("document_id", ["", "abc", "sha256:" + "A" * 64, None, b"sha256:" + b"a" * 64])
def test_invalid_document_id_is_rejected(document_id: Any) -> None:
    with pytest.raises(ValidationError):
        SectionBuilder(document_id)


@pytest.mark.parametrize(
    "fields",
    [
        {"level": 0, "title": "", "span": MarkdownSpan(start_line=1, end_line=1)},
        {"level": True, "title": "", "span": MarkdownSpan(start_line=1, end_line=1)},
        {"level": "1", "title": "", "span": MarkdownSpan(start_line=1, end_line=1)},
        {"level": 1, "title": None, "span": MarkdownSpan(start_line=1, end_line=1)},
        {"level": 1, "title": "", "span": {"start_line": 1, "end_line": 1}},
        {"level": 1, "title": "", "span": None},
    ],
    ids=["zero-level", "bool-level", "str-level", "none-title", "dict-span", "missing-span"],
)
def test_invalid_heading_observation_is_rejected(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        HeadingObservation(**fields)


def prepared_builder() -> SectionBuilder:
    builder = SectionBuilder(DOC_ID)
    for level in (1, 2, 3):
        builder.add_heading(heading(level))
    return builder


@pytest.mark.parametrize(
    ("bad_input", "error"),
    [
        pytest.param({"level": 2, "title": "", "span": None}, TypeError, id="dict-instead-of-observation"),
        pytest.param(None, TypeError, id="none"),
        # model_construct bypasses validation; the builder must still fail cleanly.
        pytest.param(
            HeadingObservation.model_construct(level=0, title="", span=MarkdownSpan(start_line=1, end_line=1)),
            ValidationError,
            id="unvalidated-zero-level",
        ),
        pytest.param(
            HeadingObservation.model_construct(level=2, title="", span="line 4"),
            ValidationError,
            id="unvalidated-bad-span",
        ),
        pytest.param(
            HeadingObservation.model_construct(level="2", title="", span=MarkdownSpan(start_line=1, end_line=1)),
            TypeError,
            id="unvalidated-str-level",
        ),
    ],
)
def test_rejected_input_does_not_change_state(bad_input: Any, error: type[Exception]) -> None:
    builder = prepared_builder()

    with pytest.raises(error):
        builder.add_heading(bad_input)

    assert builder.depth == 3
    after = builder.add_heading(heading(2, "Next"))
    expected = prepared_builder().add_heading(heading(2, "Next"))
    assert after == expected
    assert (after.id, after.order) == ("s1.2", 3)


# --- bounded memory --------------------------------------------------------------


def test_open_sections_track_nesting_depth_not_history() -> None:
    builder = SectionBuilder(DOC_ID)

    for _ in range(10_000):
        for level in (1, 2, 3):
            builder.add_heading(heading(level))
        assert builder.depth == 3

    builder.add_heading(heading(1))
    assert builder.depth == 1


def test_builder_does_not_retain_emitted_records() -> None:
    """Memory held by the builder must not grow with the number of sections processed."""

    def feed(builder: SectionBuilder, count: int) -> None:
        for i in range(count):
            builder.add_heading(heading(1 + i % 3, "x" * 50))

    builder = SectionBuilder(DOC_ID)
    feed(builder, 1_000)  # warm up caches before measuring
    gc.collect()
    tracemalloc.start()
    try:
        before, _ = tracemalloc.get_traced_memory()
        feed(builder, 50_000)
        gc.collect()
        after, _ = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    # Retaining 50,000 records would cost tens of megabytes; allow only small noise.
    assert after - before < 64 * 1024
