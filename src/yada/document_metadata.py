"""Document-authored metadata as YADA keeps it (ADR 0015): best-effort, JSON values only, within ``METADATA_LIMIT``.

A parser gives a document's own metadata as its format has it (``ParsedDocument.metadata``: PDF document
information as PyMuPDF reads it, DOCX document properties, Markdown front matter), with native names, values and
structure and no common schema. ``retained`` keeps what of it can be represented safely as JSON and drops the rest,
property by property; it never fails, so metadata alone never fails a document's ingestion.

Values JSON has no type for are written in their YAML text form: a date or datetime as ISO 8601 (with its offset if it
has one; a naive one stays naive), bytes as base64, an infinite or NaN float as ``.inf``, ``-.inf`` or ``.nan``, and a
set as a list (in a fixed order). Mapping keys that are not text are written in the same way (``1`` as ``"1"``,
``true`` as ``"true"``, ``null`` as ``"null"``). Dropped:

- an entry of a mapping whose key or value cannot be represented, or whose key is written the same as another key's
  (``1`` and ``"1"``: which is meant is ambiguous, so both are dropped);
- a list or set with any item that cannot be represented (dropping one item would shift the others);
- a value nested more than ``_MAX_DEPTH`` deep, or that contains itself (recursive YAML aliases);
- an entry that would take the whole past ``METADATA_LIMIT`` bytes of JSON (as ``json.dumps`` writes it); later,
  smaller entries are still kept.

Converting is bounded too: aliases let a small YAML document name a very large value, so each value visited counts
against a work budget that is never given back. Once it is spent, the entries already converted are kept and the rest
dropped.
"""

import base64
import json
import math
from collections import Counter
from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

METADATA_LIMIT = 64 * 1024
"""The most bytes of JSON one document's metadata takes, as ``json.dumps`` writes it."""

_MAX_DEPTH = 64
_WORK_LIMIT = 16 * METADATA_LIMIT
"""Units of work converting one document's metadata may take: one per value visited, plus each text's length."""


class _Unrepresentable(Exception):
    """A value (or the entry holding it) that cannot be kept."""


class _Exhausted(Exception):
    """The work budget is spent: nothing more is converted."""


class _Budget:
    def __init__(self) -> None:
        self.size = 0  # JSON bytes of what is kept so far
        self.work = 0

    def take(self, size: int) -> None:
        self.work += 1 + size
        if self.work > _WORK_LIMIT:
            raise _Exhausted
        self.size += size
        if self.size > METADATA_LIMIT:
            raise _Unrepresentable("too large")


def retained(metadata: object) -> dict[str, Any]:
    """What of ``metadata`` (a parser's ``ParsedDocument.metadata``) YADA keeps: JSON values only, at most
    ``METADATA_LIMIT`` bytes of JSON; ``{}`` when nothing can be kept. Never raises."""
    if not isinstance(metadata, Mapping):
        return {}
    try:
        budget = _Budget()
        budget.take(2)  # {}
        return _mapping(metadata, budget, set(), 0, top=True)
    except Exception:  # best-effort (ADR 0015): whatever goes wrong, the document is kept without metadata
        return {}


def _value(value: object, budget: _Budget, path: set[int], depth: int) -> Any:
    if depth > _MAX_DEPTH:
        raise _Unrepresentable("too deep")
    if isinstance(value, Mapping | list | tuple | set | frozenset):
        if id(value) in path:
            raise _Unrepresentable("contains itself")
        path.add(id(value))
        try:
            if isinstance(value, Mapping):
                budget.take(2)  # {}
                return _mapping(value, budget, path, depth, top=False)
            return _sequence(value, budget, path, depth)
        finally:
            path.discard(id(value))
    converted = _scalar(value)
    budget.take(len(json.dumps(converted)))
    return converted


def _mapping(value: Mapping[Any, Any], budget: _Budget, path: set[int], depth: int, *, top: bool) -> dict[str, Any]:
    entries = [(_key(key), item) for key, item in value.items()]
    written = Counter(key for key, _ in entries if key is not None)
    kept: dict[str, Any] = {}
    for key, item in entries:
        if key is None or written[key] > 1:  # cannot be written, or written as another key is: ambiguous
            continue
        size = budget.size
        try:
            budget.take(len(json.dumps(key)) + 2 + (2 if kept else 0))  # "key": , and ", " before all but the first
            kept[key] = _value(item, budget, path, depth + 1)
        except _Unrepresentable:
            budget.size = size  # dropped: what it took of the size is given back (not the work)
        except _Exhausted:
            if not top:
                raise
            budget.size = size
            break
    return kept


def _sequence(
    value: list[Any] | tuple[Any, ...] | set[Any] | frozenset[Any], budget: _Budget, path: set[int], depth: int
) -> list[Any]:
    budget.take(2)  # []
    items = list(value)
    if isinstance(value, set | frozenset):  # no order of its own: a fixed one, by how each item is written
        items = sorted(items, key=lambda item: (type(item).__name__, json.dumps(_scalar(item))))
    converted: list[Any] = []
    for item in items:
        if converted:
            budget.take(2)  # ", "
        converted.append(_value(item, budget, path, depth + 1))
    return converted


def _scalar(value: object) -> str | int | float | bool | None:
    """A value that is not a container, as JSON holds it. Raises ``_Unrepresentable``."""
    if value is None or isinstance(value, str | bool | int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else (".nan" if math.isnan(value) else ".inf" if value > 0 else "-.inf")
    if isinstance(value, datetime | date):  # datetime first: it is a date
        return value.isoformat()
    if isinstance(value, bytes):
        return base64.b64encode(value).decode("ascii")
    raise _Unrepresentable(type(value).__name__)


def _key(key: object) -> str | None:
    """A mapping key as text, or ``None`` if it cannot be written."""
    if isinstance(key, str):
        return key
    try:
        written = _scalar(key)
    except _Unrepresentable:
        return None
    return written if isinstance(written, str) else json.dumps(written)
