"""A document's processing events: what ingesting it did, as it happened (ADR 0006).

``IngestionService`` appends them to the document's log (``document_events``), as a session's run appends its
``TurnEvent``s to ``session_events``. Every event is kept. They describe execution, progress and outcomes; the
stored blocks, units and embeddings stay authoritative for which stages are complete.

- ``IngestionRestarted``: a failed document's ingestion was requested again: what its earlier runs stored was
  cleared and a new run queued, so it starts from the beginning (ADR 0011). The earlier runs' events are kept;
  those after this one belong to the new attempt;
- ``IngestionStarted``: a run began, with the steps it had to do (all of them, unless the run was started directly
  on a document whose steps are partly stored);
- ``IngestionProgressed``: a ``ProgressEvent`` of the run, exactly as the services reported it;
- ``TablesIndexed``: what generating the units did with each table block, when the document has any: indexed with
  how many FEUs and by which representation, or not indexed and why (the document still ingests);
- ``IngestionSucceeded`` or ``IngestionFailed``: how the run ended. A run whose process was killed has neither.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from yada.progress import ProgressEvent, Stage
from yada.tables import TableOutcome


class IngestionStep(StrEnum):
    """The steps of making a stored document ready, in order."""

    PARSE = "parse"
    UNITS = "units"
    EMBED = "embed"


@dataclass(frozen=True, slots=True)
class IngestionRestarted:
    pass


@dataclass(frozen=True, slots=True)
class IngestionStarted:
    steps: tuple[IngestionStep, ...]


@dataclass(frozen=True, slots=True)
class IngestionProgressed:
    progress: ProgressEvent


@dataclass(frozen=True, slots=True)
class TablesIndexed:
    tables: tuple[TableOutcome, ...]
    """One per table block, in reading order."""


@dataclass(frozen=True, slots=True)
class IngestionSucceeded:
    units: int
    """How many units were embedded."""


@dataclass(frozen=True, slots=True)
class IngestionFailed:
    step: IngestionStep | None
    """The step that failed (``None``: before any step)."""
    error: str
    """The error's type, e.g. ``ParseError``."""
    message: str


IngestionEvent = (
    IngestionRestarted | IngestionStarted | IngestionProgressed | TablesIndexed | IngestionSucceeded | IngestionFailed
)


def to_json(event: IngestionEvent) -> dict[str, Any]:
    """``event`` as JSON-ready data (``from_json`` reads it back)."""
    match event:
        case IngestionRestarted():
            return {"type": "ingestion_restarted"}
        case IngestionStarted(steps):
            return {"type": "ingestion_started", "steps": [step.value for step in steps]}
        case IngestionProgressed(ProgressEvent(stage, done, total, finished)):
            return {"type": "progress", "stage": stage.value, "done": done, "total": total, "finished": finished}
        case TablesIndexed(tables):
            return {
                "type": "tables_indexed",
                "tables": [
                    {"block": t.block_id, "strategy": t.strategy, "units": t.units, "reason": t.reason} for t in tables
                ],
            }
        case IngestionSucceeded(units):
            return {"type": "ingestion_succeeded", "units": units}
        case IngestionFailed(step, error, message):
            return {
                "type": "ingestion_failed",
                "step": None if step is None else step.value,
                "error": error,
                "message": message,
            }


def from_json(data: dict[str, Any]) -> IngestionEvent:
    """The event ``to_json`` gave ``data`` for. Raises ``ValueError`` if it is not one."""
    try:
        kind = data["type"]
        if kind == "ingestion_restarted":
            return IngestionRestarted()
        if kind == "ingestion_started":
            return IngestionStarted(tuple(IngestionStep(step) for step in data["steps"]))
        if kind == "progress":
            return IngestionProgressed(
                ProgressEvent(Stage(data["stage"]), data["done"], data["total"], data["finished"])
            )
        if kind == "tables_indexed":
            return TablesIndexed(
                tuple(TableOutcome(t["block"], t["strategy"], t["units"], t["reason"]) for t in data["tables"])
            )
        if kind == "ingestion_succeeded":
            return IngestionSucceeded(data["units"])
        if kind == "ingestion_failed":
            step = data["step"]
            return IngestionFailed(None if step is None else IngestionStep(step), data["error"], data["message"])
    except (KeyError, TypeError) as error:
        raise ValueError(f"not a document event: {data!r}") from error
    raise ValueError(f"unknown document event type {kind!r}")
