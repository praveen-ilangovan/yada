"""Pagination for every list endpoint (ADR 0008): the query parameters and the response's shape.

A list endpoint takes ``page: PageQuery`` and returns a subclass of ``Paginated[ItemOut]`` (subclassed so the
OpenAPI schema, and the TypeScript types generated from it, get a plain name such as ``DocumentPage``). Defaults and
limits are ``yada.pagination``'s; values out of range are refused with 422, never adjusted.
"""

from typing import Annotated, Self

from fastapi import Depends, Query
from pydantic import BaseModel

from yada.pagination import DEFAULT_LIMIT, MAX_LIMIT, Page, PageRequest


def page_request(
    offset: Annotated[int, Query(ge=0, description="How many matching items to skip.")] = 0,
    limit: Annotated[
        int, Query(ge=1, le=MAX_LIMIT, description=f"How many items to return, at most {MAX_LIMIT}.")
    ] = DEFAULT_LIMIT,
) -> PageRequest:
    return PageRequest(offset, limit)


PageQuery = Annotated[PageRequest, Depends(page_request)]
"""The page a list endpoint is asked for: ``?offset=0&limit=50``."""


class Paginated[T](BaseModel):
    """One page of a list: its items, how many items match in all (before pagination), and the page asked for."""

    items: list[T]
    total: int
    offset: int
    limit: int

    @classmethod
    def of(cls, page: Page[T]) -> Self:
        return cls(items=page.items, total=page.total, offset=page.offset, limit=page.limit)
