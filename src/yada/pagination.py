"""Pagination: one page of a list, by offset and limit, with the total number of matching items (ADR 0008).

The one mechanism for every paginated list. Each repository keeps its own query: it applies its filters and ordering,
counts the matching items and reads the page from them, in one read transaction (``database.read_transaction``).
"""

from collections.abc import Callable
from dataclasses import dataclass

from yada.exceptions import YadaException

DEFAULT_LIMIT = 50
"""How many items a page holds when the request does not say."""

MAX_LIMIT = 200
"""The most items one page may hold."""


class InvalidPageError(YadaException):
    """A page request out of range: a negative offset, or a limit outside 1 to ``MAX_LIMIT``."""


@dataclass(frozen=True, slots=True)
class PageRequest:
    """Which page: skip ``offset`` matching items, then take at most ``limit``. Invalid values are refused, never
    adjusted."""

    offset: int = 0
    limit: int = DEFAULT_LIMIT

    def __post_init__(self) -> None:
        if self.offset < 0:
            raise InvalidPageError(f"the offset must be 0 or more, not {self.offset}")
        if not 1 <= self.limit <= MAX_LIMIT:
            raise InvalidPageError(f"the limit must be from 1 to {MAX_LIMIT}, not {self.limit}")


@dataclass(frozen=True, slots=True)
class Page[T]:
    """The items of one page, and ``total``: how many items match, before pagination. An offset at or beyond the
    total gives no items, with the total still correct."""

    items: list[T]
    total: int
    offset: int
    limit: int

    @classmethod
    def of(cls, items: list[T], total: int, request: PageRequest) -> "Page[T]":
        return cls(items, total, request.offset, request.limit)

    def map[U](self, convert: Callable[[list[T]], list[U]]) -> "Page[U]":
        """The same page with its items converted (all at once, so a conversion can batch its queries)."""
        return Page(convert(self.items), self.total, self.offset, self.limit)
