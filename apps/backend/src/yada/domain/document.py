"""Canonical document records.

Parsers emit a flat, ordered stream of records with parent references rather
than an in-memory tree. The logical hierarchy can be rebuilt downstream when
needed. The stream is a sequence of ``ParseRecord`` values: ``SectionRecord``
and ``Diagnostic``, discriminated by ``kind``.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
    StringConstraints,
    model_validator,
)

from yada.domain.diagnostics import Diagnostic
from yada.domain.provenance import SourceSpan
from yada.domain.source import DocumentId

SectionId = Annotated[str, StringConstraints(pattern=r"^s[1-9][0-9]*(\.[1-9][0-9]*)*$")]
"""A document-scoped position-path section identifier.

``s`` followed by dot-separated 1-based sibling positions: ``s2.1`` is the first
child of the second top-level section. IDs are deterministic for the same
source, parser version and configuration; they are not stable across source
edits or parser changes. A globally unique reference is ``(document_id, id)``.
"""


class SectionRecord(BaseModel):
    """One section discovered in a document, as emitted in reading order.

    Invariants enforced here (the record alone is enough to check them):

    - ``parent_id`` is the ID with its last position removed, or ``None`` for a
      top-level section.
    - ``depth`` equals the number of positions in the ID (top level = 1).

    Invariants that span the stream (parents precede children, ``order`` is
    0, 1, 2, ...) are the emitter's responsibility.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    kind: Literal["section"] = "section"
    document_id: DocumentId
    id: SectionId
    parent_id: SectionId | None
    order: NonNegativeInt
    """Zero-based position in the document's emitted section-record sequence."""
    level: PositiveInt
    """Heading level as declared by the source. No format-specific upper bound."""
    depth: PositiveInt
    """Actual depth in the reconstructed hierarchy (top level = 1); may be less than ``level``."""
    title: str
    """Visible heading text. May be empty."""
    span: SourceSpan
    """Where the heading appears in the source."""

    @model_validator(mode="after")
    def _check_position_path(self) -> Self:
        prefix, _, _ = self.id.rpartition(".")
        expected_parent = prefix or None
        if self.parent_id != expected_parent:
            raise ValueError(
                f"parent_id {self.parent_id!r} is inconsistent with id {self.id!r} "
                f"(expected {expected_parent!r})"
            )
        expected_depth = self.id.count(".") + 1
        if self.depth != expected_depth:
            raise ValueError(
                f"depth {self.depth} is inconsistent with id {self.id!r} "
                f"(expected {expected_depth})"
            )
        return self


ParseRecord = Annotated[SectionRecord | Diagnostic, Field(discriminator="kind")]
"""One record in a parser's output stream, discriminated by ``kind``."""
