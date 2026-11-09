"""Format-independent section hierarchy construction.

Format adapters extract heading observations in reading order and feed them,
one at a time, to a :class:`SectionBuilder`, which assigns parents, depths,
document order and deterministic position-path IDs.

The builder keeps one small frame per *open* section, so its memory grows with
nesting depth, not with the number of sections processed.
"""

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, PositiveInt, TypeAdapter

from yada.domain import DocumentId, SectionRecord, SourceSpan

_DOCUMENT_ID = TypeAdapter(DocumentId)


class HeadingObservation(BaseModel):
    """A heading as extracted by a format adapter, before hierarchy is known."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    level: PositiveInt
    """Heading level as declared by the source."""
    title: str
    """Visible heading text. May be empty."""
    span: SourceSpan
    """Where the heading appears in the source. Passed through unchanged."""


@dataclass(slots=True)
class _OpenSection:
    level: int
    id: str
    child_count: int = 0


class SectionBuilder:
    """Turns heading observations into ``SectionRecord``\\ s, one per call.

    Hierarchy rule: a new heading closes every open section whose declared level
    is greater than or equal to its own; the innermost remaining open section
    becomes its parent. Skipped levels never create intermediate sections.

    Stream invariants guaranteed across the records one builder returns:

    - ``order`` is 0, 1, 2, ... in call order;
    - a parent is always returned before its children;
    - no ID is ever returned twice.

    If ``add_heading`` raises, the builder's state is unchanged.
    """

    def __init__(self, document_id: str) -> None:
        self._document_id: str = _DOCUMENT_ID.validate_python(document_id, strict=True)
        self._open: list[_OpenSection] = []
        self._top_level_count = 0
        self._next_order = 0

    @property
    def depth(self) -> int:
        """Number of currently open sections (the active nesting depth)."""
        return len(self._open)

    def add_heading(self, heading: HeadingObservation) -> SectionRecord:
        """Place ``heading`` in the hierarchy and return its section record."""
        if not isinstance(heading, HeadingObservation):
            raise TypeError(
                f"expected HeadingObservation, got {type(heading).__name__}"
            )

        # Work out the placement without touching state, so that a failure while
        # building the record leaves the builder exactly as it was.
        remaining = len(self._open)
        while remaining and self._open[remaining - 1].level >= heading.level:
            remaining -= 1
        parent = self._open[remaining - 1] if remaining else None
        position = (parent.child_count if parent else self._top_level_count) + 1
        section_id = f"{parent.id}.{position}" if parent else f"s{position}"

        record = SectionRecord(
            document_id=self._document_id,
            id=section_id,
            parent_id=parent.id if parent else None,
            order=self._next_order,
            level=heading.level,
            depth=remaining + 1,
            title=heading.title,
            span=heading.span,
        )

        # Commit.
        del self._open[remaining:]
        if parent:
            parent.child_count = position
        else:
            self._top_level_count = position
        self._open.append(_OpenSection(level=heading.level, id=section_id))
        self._next_order += 1
        return record
