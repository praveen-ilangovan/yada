"""An investigation memory kept as a journal of its changes.

Every change is made by applying an entry to the state, and remembered as the journal: entries already
recorded by the caller (``take_changes``, or replayed with ``apply``) and pending ones. Undoing the
pending entries (``discard_changes``) rebuilds the state from the recorded journal, so the state is
always exactly what its recorded entries say. Notes are numbered in the order created (deleted ones
included), so a replay assigns the same IDs.

Searching notes matches words: a note matches if its title or text contains any of the query's words
(case-insensitively); notes matching more of them come first, then the most recently created.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import replace

from yada.ids import BlockId, DocumentId
from yada.investigation import (
    Examined,
    Exposure,
    InvestigationMemoryError,
    MemoryEntry,
    Note,
    NoteCreated,
    NoteDeleted,
    NoteUpdated,
    Source,
)

_RANK = {Exposure.GLIMPSED: 1, Exposure.READ: 2}
_WORD = re.compile(r"\w+")


class JournalMemory:
    """An ``InvestigationMemory`` built from a journal of entries."""

    def __init__(self) -> None:
        self._recorded: list[MemoryEntry] = []
        self._pending: list[MemoryEntry] = []
        self._reset()

    # --- notes ---------------------------------------------------------------------------------

    def create_note(self, text: str, title: str = "", sources: Sequence[Source] = ()) -> Note:
        note = Note(f"N{self._created + 1}", _text(text), " ".join(title.split()), tuple(dict.fromkeys(sources)))
        self._change(NoteCreated(note))
        return note

    def update_note(
        self,
        note_id: str,
        text: str | None = None,
        title: str | None = None,
        sources: Sequence[Source] | None = None,
    ) -> Note:
        self._existing(note_id)
        self._change(
            NoteUpdated(
                note_id,
                _text(text) if text is not None else None,
                " ".join(title.split()) if title is not None else None,
                tuple(dict.fromkeys(sources)) if sources is not None else None,
            )
        )
        return self._notes[note_id]

    def delete_note(self, note_id: str) -> Note:
        note = self._existing(note_id)
        self._change(NoteDeleted(note_id))
        return note

    def note(self, note_id: str) -> Note | None:
        return self._notes.get(note_id)

    def notes(self) -> list[Note]:
        return list(self._notes.values())

    def search_notes(self, query: str) -> list[Note]:
        words = {w.casefold() for w in _WORD.findall(query)}
        scored = []
        for order, note in enumerate(self._notes.values()):
            matched = len(words & {w.casefold() for w in _WORD.findall(f"{note.title} {note.text}")})
            if matched:
                scored.append((-matched, -order, note))
        return [note for *_, note in sorted(scored, key=lambda item: (item[0], item[1]))]

    # --- examined content ----------------------------------------------------------------------

    def record_examined(self, document_id: DocumentId, block_ids: Sequence[BlockId], exposure: Exposure) -> None:
        exposure = Exposure(exposure)
        seen = self._examined.get(document_id, {})
        rising = tuple(b for b in dict.fromkeys(block_ids) if _RANK[exposure] > _rank(seen.get(b)))
        if rising:
            self._change(Examined(document_id, rising, exposure))

    def examined(self, document_id: DocumentId) -> Mapping[BlockId, Exposure]:
        return dict(self._examined.get(document_id, {}))

    # --- the journal ---------------------------------------------------------------------------

    def take_changes(self) -> tuple[MemoryEntry, ...]:
        changes = tuple(self._pending)
        self._recorded.extend(self._pending)
        self._pending.clear()
        return changes

    def discard_changes(self) -> None:
        if self._pending:
            self._pending.clear()
            self._reset()
            for entry in self._recorded:
                self._apply(entry)

    def apply(self, entries: Sequence[MemoryEntry]) -> None:
        for entry in entries:
            self._apply(entry)
            self._recorded.append(entry)

    def _change(self, entry: MemoryEntry) -> None:
        self._apply(entry)
        self._pending.append(entry)

    def _reset(self) -> None:
        self._notes: dict[str, Note] = {}
        self._created = 0
        self._examined: dict[DocumentId, dict[BlockId, Exposure]] = {}

    def _apply(self, entry: MemoryEntry) -> None:
        match entry:
            case NoteCreated(note):
                if note.id != f"N{self._created + 1}":
                    raise ValueError(f"note {note.id} does not follow note N{self._created}")
                self._notes[note.id] = note
                self._created += 1
            case NoteUpdated(note_id, text, title, sources):
                old = self._notes.get(note_id)
                if old is None:
                    raise ValueError(f"note {note_id} does not exist to update")
                self._notes[note_id] = replace(
                    old,
                    text=text if text is not None else old.text,
                    title=title if title is not None else old.title,
                    sources=sources if sources is not None else old.sources,
                )
            case NoteDeleted(note_id):
                if self._notes.pop(note_id, None) is None:
                    raise ValueError(f"note {note_id} does not exist to delete")
            case Examined(document_id, block_ids, exposure):
                seen = self._examined.setdefault(document_id, {})
                for block_id in block_ids:
                    if _RANK[exposure] > _rank(seen.get(block_id)):
                        seen[block_id] = exposure

    def _existing(self, note_id: str) -> Note:
        note = self._notes.get(note_id)
        if note is None:
            number = int(note_id[1:]) if note_id[:1] == "N" and note_id[1:].isdigit() else 0
            deleted = 0 < number <= self._created
            raise InvestigationMemoryError(f"note {note_id} {'was deleted' if deleted else 'does not exist'}")
        return note


def _text(text: str) -> str:
    text = text.strip()
    if not text:
        raise InvestigationMemoryError("a note needs text")
    return text


def _rank(exposure: Exposure | None) -> int:
    return _RANK[exposure] if exposure is not None else 0
