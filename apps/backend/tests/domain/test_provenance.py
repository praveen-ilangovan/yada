import pytest
from pydantic import TypeAdapter, ValidationError

from yada.domain.provenance import MarkdownSpan, SourceSpan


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
