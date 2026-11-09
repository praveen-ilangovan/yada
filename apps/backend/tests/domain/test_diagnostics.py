from typing import Any

import pytest
from pydantic import ValidationError

from yada.domain import Diagnostic, DocxSpan, MarkdownSpan

DOC_ID = "sha256:" + "ef" * 32
CODE = "markdown.front_matter.shadowed_headings"


def make(**overrides: Any) -> Diagnostic:
    fields: dict[str, Any] = {"document_id": DOC_ID, "code": CODE, "message": "Front matter may hide headings."}
    fields.update(overrides)
    return Diagnostic(**fields)


def test_document_wide_diagnostic_has_no_location() -> None:
    diagnostic = make()

    assert diagnostic.kind == "diagnostic"
    assert (diagnostic.span, diagnostic.related) == (None, ())


def test_primary_span_with_multiple_related_spans() -> None:
    front_matter = MarkdownSpan(start_line=1, end_line=6)
    shadowed = (MarkdownSpan(start_line=2, end_line=2), MarkdownSpan(start_line=4, end_line=4))

    diagnostic = make(span=front_matter, related=shadowed)

    assert diagnostic.span == front_matter
    assert diagnostic.related == shadowed


@pytest.mark.parametrize("code", [CODE, "document.empty", "pdf.page_2.no_text", "a.b"])
def test_valid_codes(code: str) -> None:
    assert make(code=code).code == code


@pytest.mark.parametrize(
    "code", ["", "markdown", "Markdown.x", "markdown..x", "markdown.", ".x", "markdown.front-matter", "1x.y", "a.b c"]
)
def test_invalid_codes_are_rejected(code: str) -> None:
    with pytest.raises(ValidationError):
        make(code=code)


@pytest.mark.parametrize(
    "overrides",
    [
        {"message": ""},
        {"document_id": "not-a-hash"},
        {"span": {"start_line": 1, "end_line": 1}},  # strict: spans must be built explicitly
        {"related": [MarkdownSpan(start_line=1, end_line=1)]},  # strict: tuple, not list
        {"related": ("line 3",)},
        {"kind": "section"},
        {"severity": "warning"},  # not part of the model
    ],
)
def test_invalid_field_values_are_rejected(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        make(**overrides)


def test_diagnostic_is_immutable_and_round_trips_through_json() -> None:
    diagnostic = make(
        span=MarkdownSpan(start_line=1, end_line=6),
        related=(MarkdownSpan(start_line=2, end_line=2),),
    )

    with pytest.raises(ValidationError):
        diagnostic.message = "changed"  # type: ignore[misc]
    assert Diagnostic.model_validate_json(diagnostic.model_dump_json()) == diagnostic


def test_diagnostic_accepts_docx_spans() -> None:
    diagnostic = make(
        code="docx.heading.in_table",
        span=DocxSpan(part="word/document.xml", paragraph_index=8),
        related=(DocxSpan(part="word/document.xml", paragraph_index=9, paragraph_id="0000ABCD"),),
    )

    assert Diagnostic.model_validate_json(diagnostic.model_dump_json()) == diagnostic
