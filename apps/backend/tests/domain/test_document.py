import json
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from yada.domain.diagnostics import Diagnostic
from yada.domain.document import ParseRecord, SectionRecord
from yada.domain.provenance import DocxSpan, MarkdownSpan

DOC_ID = "sha256:" + "ab" * 32


def make(**overrides: Any) -> SectionRecord:
    fields: dict[str, Any] = {
        "document_id": DOC_ID,
        "id": "s1",
        "parent_id": None,
        "order": 0,
        "level": 1,
        "depth": 1,
        "title": "Part One",
        "span": MarkdownSpan(start_line=1, end_line=1),
    }
    fields.update(overrides)
    return SectionRecord(**fields)


@pytest.mark.parametrize(
    "overrides",
    [
        {},
        {"id": "s2.3.1", "parent_id": "s2.3", "order": 7, "level": 3, "depth": 3},
        {"id": "s2.10.3", "parent_id": "s2.10", "depth": 3, "level": 3},
        # `# Part One` then `### Introduction`: declared level 3, actual depth 2.
        {"id": "s1.1", "parent_id": "s1", "order": 1, "level": 3, "depth": 2},
        {"level": 9},
        {"title": ""},
    ],
    ids=["top-level", "nested", "multi-digit-positions", "skipped-level", "no-level-cap", "empty-title"],
)
def test_valid_records(overrides: dict[str, Any]) -> None:
    record = make(**overrides)

    for field, value in overrides.items():
        assert getattr(record, field) == value


@pytest.mark.parametrize(
    "section_id", ["", "1", "s", "s0", "s01", "s1.", "s1..2", "s1.0", "S1", "s-1", "intro", "s1 "]
)
def test_malformed_ids_are_rejected(section_id: str) -> None:
    with pytest.raises(ValidationError):
        make(id=section_id)


@pytest.mark.parametrize(
    ("section_id", "parent_id", "depth", "error"),
    [
        ("s1", "s1", 1, "parent_id"),
        ("s1.1", None, 2, "parent_id"),
        ("s1.1", "s2", 2, "parent_id"),
        ("s1.2.1", "s1", 3, "parent_id"),
        ("s2", "s1", 1, "parent_id"),
        ("s1", None, 2, "depth"),
        ("s1.1", "s1", 1, "depth"),
    ],
)
def test_parent_and_depth_must_match_position_path(
    section_id: str, parent_id: str | None, depth: int, error: str
) -> None:
    with pytest.raises(ValidationError, match=error):
        make(id=section_id, parent_id=parent_id, depth=depth)


@pytest.mark.parametrize(
    "overrides",
    [
        {"order": -1},
        {"level": 0},
        {"depth": 0},
        {"document_id": "not-a-hash"},
        {"title": None},
        {"order": "0"},  # strict: no silent coercion
        {"span": {"start_line": 1, "end_line": 1}},  # strict: spans must be built explicitly
        {"chapter": True},  # unknown fields are rejected
    ],
)
def test_invalid_field_values_are_rejected(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        make(**overrides)


def test_record_is_immutable_and_round_trips_through_json() -> None:
    record = make(id="s1.1", parent_id="s1", order=1, level=3, depth=2)

    with pytest.raises(ValidationError):
        record.title = "Changed"  # type: ignore[misc]
    assert SectionRecord.model_validate_json(record.model_dump_json()) == record


# --- kind discriminator and ParseRecord union ------------------------------------

PARSE_RECORD = TypeAdapter(ParseRecord)


def test_section_kind_defaults_and_cannot_be_overridden() -> None:
    assert make().kind == "section"
    with pytest.raises(ValidationError):
        make(kind="diagnostic")


@pytest.mark.parametrize(
    "record",
    [
        make(id="s1.1", parent_id="s1", order=1, level=3, depth=2),
        Diagnostic(
            document_id=DOC_ID,
            code="markdown.front_matter.shadowed_headings",
            message="Front matter may hide headings.",
            span=MarkdownSpan(start_line=1, end_line=4),
            related=(MarkdownSpan(start_line=2, end_line=2),),
        ),
    ],
    ids=["section", "diagnostic"],
)
def test_parse_record_round_trips_by_kind(record: SectionRecord | Diagnostic) -> None:
    restored = PARSE_RECORD.validate_json(PARSE_RECORD.dump_json(record))

    assert type(restored) is type(record)
    assert restored == record


@pytest.mark.parametrize("kind", ["paragraph", "Section", None])
def test_parse_record_rejects_unknown_kind(kind: str | None) -> None:
    payload = make().model_dump(mode="json")
    assert PARSE_RECORD.validate_json(json.dumps(payload)) == make()  # control: valid as-is

    with pytest.raises(ValidationError):
        PARSE_RECORD.validate_json(json.dumps(payload | {"kind": kind}))


# --- DOCX provenance in canonical records ---------------------------------------------


def test_section_record_and_parse_record_accept_docx_spans() -> None:
    span = DocxSpan(part="word/document.xml", paragraph_index=17, paragraph_id="1A2B3C4D")
    record = make(id="s1.1", parent_id="s1", order=1, level=9, depth=2, title="Deep heading", span=span)

    restored = PARSE_RECORD.validate_json(PARSE_RECORD.dump_json(record))

    assert restored == record
    assert isinstance(restored.span, DocxSpan)
