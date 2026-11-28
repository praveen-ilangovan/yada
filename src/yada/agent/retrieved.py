"""Which FEUs the searches and listings have returned to the model during one turn.

It is deterministic bookkeeping, nothing more: a unit counts once it has been returned (``search_collection``,
semantic or lexical, or ``list_feus``), whether or not it was relevant, read further or understood. It only lets them
say how many of the FEUs they return no search or listing returned before in the turn; what content reached the model
is the investigation memory's (content coverage). It belongs to one turn: every turn starts with nothing returned,
and nothing carries over from earlier turns.

Like the reference keys, it survives restarts through its changes: each tool call's newly returned units
(``Retrieved``) are taken (``take_changes``) and recorded with the call's result in the turn's log, and replayed
(``apply``) when the turn resumes; changes of a call that was not recorded are dropped (``discard_changes``).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from yada.ids import DocumentId, UnitId


@dataclass(frozen=True, slots=True)
class Retrieved:
    """Units of one document returned for the first time this turn, in the order returned."""

    document_id: DocumentId
    unit_ids: tuple[UnitId, ...]


class TurnRetrieval:
    """The units returned to the model so far in one turn, by document."""

    def __init__(self) -> None:
        self._recorded: dict[DocumentId, set[UnitId]] = {}
        self._pending: list[Retrieved] = []

    def record(self, document_id: DocumentId, unit_ids: Sequence[UnitId]) -> None:
        """Units of ``document_id`` were returned (those returned before are not counted again)."""
        seen = self.returned(document_id)
        new = tuple(u for u in dict.fromkeys(unit_ids) if u not in seen)
        if new:
            self._pending.append(Retrieved(document_id, new))

    @property
    def empty(self) -> bool:
        """Whether nothing has been returned this turn."""
        return not self._pending and not any(self._recorded.values())

    def returned(self, document_id: DocumentId) -> frozenset[UnitId]:
        """The units of ``document_id`` returned so far this turn."""
        pending = (u for r in self._pending if r.document_id == document_id for u in r.unit_ids)
        return frozenset(self._recorded.get(document_id, set())) | frozenset(pending)

    def take_changes(self) -> tuple[Retrieved, ...]:
        """The units newly returned since the last call, for the caller to record."""
        changes = tuple(self._pending)
        self.apply(changes)
        self._pending.clear()
        return changes

    def discard_changes(self) -> None:
        """Forget the units returned since the last ``take_changes``: they were not recorded."""
        self._pending.clear()

    def apply(self, changes: Sequence[Retrieved]) -> None:
        """Replay recorded ``changes``."""
        for change in changes:
            self._recorded.setdefault(change.document_id, set()).update(change.unit_ids)
