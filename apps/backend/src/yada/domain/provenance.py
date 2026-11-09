"""Format-specific source locations for canonical elements.

Each format has its own span type, tagged with a literal ``kind``. ``SourceSpan``
is the domain-owned discriminated union of them. Adapters build these domain
types; the domain never imports adapter code.

Adding a format later means adding a variant, e.g.
``Annotated[MarkdownSpan | PdfSpan, Field(discriminator="kind")]``.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator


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


SourceSpan = Annotated[MarkdownSpan, Field(discriminator="kind")]
"""Where a canonical element came from in its source. Discriminated by ``kind``."""
