"""Names, and finding things by them: one matching rule for every list searched by name (documents, collections, a
collection's documents; ADR 0009).

A name matches when it contains the search text as one contiguous piece, ignoring case: "financ" and "FINANCIAL
REPORTS" find "Quarterly Financial Reports", "quaterly" does not. Case is ignored as Unicode defines it
(``str.casefold``: "STRASSE" finds "Straße"), after both are brought to the same Unicode form (NFC), so an accented
letter typed as one character matches the same letter stored as a letter and an accent. No ranking, no typo
tolerance: matches keep their list's order.

Matching is done in Python, before pagination: a list's candidates are read as (ID, name) in the list's order, the
matches kept, and the page taken from them. Every name a list holds is read for each search; that suits YADA's
libraries (thousands of names, not millions), and needs no schema change, index or dependency.
"""

import unicodedata
from collections.abc import Callable, Sequence
from pathlib import PurePath
from typing import Any

from sqlmodel import Session
from sqlmodel.sql.expression import Select

from yada.pagination import PageRequest


def document_name(location: str) -> str:
    """A document's name: its file's name, without the directories of the path it was added from."""
    return PurePath(location).name


def needle(text: str | None) -> str | None:
    """What a search for ``text`` looks for in names, or ``None`` when there is nothing to search for (no text, or
    only whitespace): then a list is not filtered. Surrounding whitespace is ignored; spaces inside are kept."""
    if text is None or not text.strip():
        return None
    return _fold(text.strip())


def matches(name: str, wanted: str) -> bool:
    """Whether ``name`` contains ``wanted`` (a ``needle``)."""
    return wanted in _fold(name)


def matching_page(
    session: Session,
    candidates: Select[Any, str],
    wanted: str,
    request: PageRequest,
    name_of: Callable[[str], str] = lambda name: name,
) -> tuple[list[Any], int]:
    """The IDs of the requested page of ``candidates`` whose names contain ``wanted``, in the candidates' order, and
    how many match in all. ``candidates`` gives (ID, stored name) rows in the list's order; ``name_of`` makes the
    name from what is stored (e.g. ``document_name``)."""
    ids: Sequence[Any] = [id_ for id_, stored in session.exec(candidates) if matches(name_of(stored), wanted)]
    return list(ids[request.offset : request.offset + request.limit]), len(ids)


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()
