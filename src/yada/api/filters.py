"""Query parameters that narrow a list endpoint, shared by the endpoints that take them."""

from typing import Annotated

from fastapi import Query

NameQuery = Annotated[
    str | None,
    Query(
        description="Only the items whose name contains this text, ignoring case (e.g. `financ` finds "
        "`Quarterly Financial Reports`); a document's name is its file's name. Every item when it is not given or "
        "blank. The order is the list's own.",
    ),
]
"""``?name=``: search a list by name (``yada.names``)."""

EligibleQuery = Annotated[
    bool,
    Query(
        description="Only the collections a session can investigate: those with at least one document. Applied "
        "before pagination: the total counts only those.",
    ),
]
"""``?eligible=true``: only non-empty collections (a session's collection must have documents)."""
