import pytest
from pydantic import TypeAdapter, ValidationError

from yada.domain.provenance import DocxSpan, MarkdownSpan, SourceSpan


@pytest.mark.parametrize(
    ("start", "end"),
    [(1, 1), (3, 4)],
    ids=["single-line-atx-heading", "inclusive-multi-line-setext-heading"],
)
def test_valid_line_ranges(start: int, end: int) -> None:
    span = MarkdownSpan(start_line=start, end_line=end)

    assert (span.kind, span.start_line, span.end_line) == ("markdown", start, end)


@pytest.mark.parametrize(
    ("start", "end"),
    [(0, 1), (0, 0), (-1, 2), (5, 4)],
    ids=["zero-start", "zero-both", "negative", "reversed"],
)
def test_invalid_line_ranges_are_rejected(start: int, end: int) -> None:
    """Lines are 1-based and the range is inclusive, so end must be >= start."""
    with pytest.raises(ValidationError):
        MarkdownSpan(start_line=start, end_line=end)


def test_span_is_immutable() -> None:
    span = MarkdownSpan(start_line=1, end_line=2)

    with pytest.raises(ValidationError):
        span.end_line = 3  # type: ignore[misc]


def test_source_span_discriminates_on_kind() -> None:
    adapter = TypeAdapter(SourceSpan)

    span = adapter.validate_json('{"kind": "markdown", "start_line": 2, "end_line": 2}')

    assert span == MarkdownSpan(start_line=2, end_line=2)
    with pytest.raises(ValidationError):
        adapter.validate_json('{"kind": "pdf", "start_line": 2, "end_line": 2}')


# --- DocxSpan ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fields", "expected_id"),
    [
        ({"part": "word/document.xml", "paragraph_index": 0}, None),
        ({"part": "word/document.xml", "paragraph_index": 41, "paragraph_id": "1A2B3C4D"}, "1A2B3C4D"),
        ({"part": "word/header1.xml", "paragraph_index": 3}, None),
        ({"part": "customXml/item1.xml", "paragraph_index": 7}, None),
    ],
    ids=["first-paragraph", "with-advisory-para-id", "other-part", "nested-part-path"],
)
def test_valid_docx_spans(fields: dict, expected_id: str | None) -> None:
    span = DocxSpan(**fields)

    assert span.kind == "docx"
    assert (span.part, span.paragraph_index, span.paragraph_id) == (
        fields["part"],
        fields["paragraph_index"],
        expected_id,
    )


@pytest.mark.parametrize(
    "fields",
    [
        {"part": "", "paragraph_index": 0},
        {"part": "/word/document.xml", "paragraph_index": 0},
        {"part": "word/", "paragraph_index": 0},
        {"part": "word//document.xml", "paragraph_index": 0},
        {"part": "word\\document.xml", "paragraph_index": 0},
        {"part": "word/../document.xml", "paragraph_index": 0},
        {"part": "./word/document.xml", "paragraph_index": 0},
        {"part": "word/document.xml", "paragraph_index": -1},
        {"part": "word/document.xml", "paragraph_index": "3"},
        {"part": "word/document.xml", "paragraph_index": True},
        {"part": "word/document.xml", "paragraph_index": 0, "paragraph_id": ""},
        {"part": "word/document.xml", "paragraph_index": 0, "line": 3},
    ],
    ids=[
        "empty-part", "leading-slash", "trailing-slash", "empty-segment", "backslash", "dot-dot",
        "dot", "negative-index", "string-index", "bool-index", "empty-para-id", "unknown-field",
    ],
)
def test_invalid_docx_spans_are_rejected(fields: dict) -> None:
    with pytest.raises(ValidationError):
        DocxSpan(**fields)


def test_docx_span_is_immutable() -> None:
    span = DocxSpan(part="word/document.xml", paragraph_index=1)

    with pytest.raises(ValidationError):
        span.paragraph_index = 2  # type: ignore[misc]


@pytest.mark.parametrize(
    "span",
    [
        MarkdownSpan(start_line=3, end_line=4),
        DocxSpan(part="word/document.xml", paragraph_index=12, paragraph_id="00AB12CD"),
        DocxSpan(part="word/document.xml", paragraph_index=0),
    ],
    ids=["markdown", "docx-with-id", "docx-without-id"],
)
def test_source_span_round_trips_each_variant(span: MarkdownSpan | DocxSpan) -> None:
    adapter = TypeAdapter(SourceSpan)

    restored = adapter.validate_json(adapter.dump_json(span))

    assert type(restored) is type(span)
    assert restored == span


def test_source_span_rejects_fields_of_the_other_variant() -> None:
    adapter = TypeAdapter(SourceSpan)

    with pytest.raises(ValidationError):
        adapter.validate_json('{"kind": "docx", "start_line": 1, "end_line": 1}')
    with pytest.raises(ValidationError):
        adapter.validate_json('{"kind": "markdown", "part": "word/document.xml", "paragraph_index": 0}')
