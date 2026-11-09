"""Format-specific source locations for canonical elements.

Each format has its own span type, tagged with a literal ``kind``. ``SourceSpan``
is the domain-owned discriminated union of them. Adapters build these domain
types; the domain never imports adapter code.

Adding a format means adding a variant to ``SourceSpan``.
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
    field_validator,
    model_validator,
)


class MarkdownSpan(BaseModel):
    """A range of lines in a Markdown source.

    Convention: line numbers are **1-based** and the range is **inclusive** at
    both ends, matching how editors and citations refer to lines. A single-line
    ATX heading (``# Title``) has ``start_line == end_line``; a setext heading
    (text underlined with ``===``) spans at least two lines.

    Lines are counted after removing an optional UTF-8 BOM, with ``\\n``,
    ``\\r\\n`` and ``\\r`` each ending a line (as in CommonMark).
    """

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    kind: Literal["markdown"] = "markdown"
    start_line: PositiveInt
    end_line: PositiveInt

    @model_validator(mode="after")
    def _check_range(self) -> Self:
        if self.end_line < self.start_line:
            raise ValueError(
                f"end_line ({self.end_line}) must be >= start_line ({self.start_line})"
            )
        return self


class DocxSpan(BaseModel):
    """One paragraph in a part of a DOCX (OPC) package.

    ``paragraph_index`` is the 0-based ordinal of the paragraph's ``<w:p>`` start
    tag among **all** ``<w:p>`` start tags in the part, in document order. It
    counts every paragraph in the raw XML, including those in tables, text boxes,
    tracked changes and both ``mc:AlternateContent`` branches (``mc:Choice`` and
    ``mc:Fallback``), regardless of what a parser chooses to interpret. Counting
    start tags again finds the paragraph without re-applying parsing rules.

    ``paragraph_id`` is the optional ``w14:paraId`` attribute. It is advisory:
    absent in older documents and not guaranteed stable across edits, so never
    use it as an identifier.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    kind: Literal["docx"] = "docx"
    part: Annotated[str, StringConstraints(pattern=r"^[^/\\]+(?:/[^/\\]+)*$")]
    """Package-relative OPC part name, e.g. ``word/document.xml``: no leading or
    trailing slash, no empty, ``.`` or ``..`` segments, no backslashes."""
    paragraph_index: NonNegativeInt
    paragraph_id: Annotated[str, StringConstraints(min_length=1)] | None = None

    @field_validator("part")
    @classmethod
    def _check_part_segments(cls, part: str) -> str:
        if any(segment in (".", "..") for segment in part.split("/")):
            raise ValueError(f"part name {part!r} must not contain '.' or '..' segments")
        return part


SourceSpan = Annotated[MarkdownSpan | DocxSpan, Field(discriminator="kind")]
"""Where a canonical element came from in its source. Discriminated by ``kind``."""
