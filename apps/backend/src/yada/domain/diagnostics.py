"""Recoverable extraction limitations, ambiguities and other non-fatal conditions.

Fatal failures are exceptions, not diagnostics. A diagnostic never affects
section IDs, ordering or hierarchy.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from yada.domain.provenance import SourceSpan
from yada.domain.source import DocumentId

DiagnosticCode = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")
]
"""Stable, machine-readable code: two or more lowercase dotted segments,
e.g. ``markdown.front_matter.shadowed_headings``. Deliberately an open set."""


class Diagnostic(BaseModel):
    """A non-fatal condition found while extracting a document."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    kind: Literal["diagnostic"] = "diagnostic"
    document_id: DocumentId
    code: DiagnosticCode
    """Rely on this, not ``message``, for programmatic handling."""
    message: Annotated[str, StringConstraints(min_length=1)]
    """Human-readable explanation. May change between versions."""
    span: SourceSpan | None = None
    """Primary location, or ``None`` when the condition has no specific location."""
    related: tuple[SourceSpan, ...] = ()
    """Other relevant locations, e.g. headings shadowed by front matter."""
