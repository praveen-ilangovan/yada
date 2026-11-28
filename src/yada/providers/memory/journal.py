"""An investigation memory kept as a journal of its changes.

Every change is made by applying an entry to the state, and remembered as the journal: entries already
recorded by the caller (``take_changes``, or replayed with ``apply``) and pending ones. Undoing the
pending entries (``discard_changes``) rebuilds the state from the recorded journal, so the state is
always exactly what its recorded entries say. What was shown is kept twice: for the session, from every entry,
and for the current turn, from the entries since ``begin_turn``. Notes are numbered in the order created (deleted ones
included), so a replay assigns the same IDs.

Searching notes matches words: a note matches if its title or text contains any of the query's words
(case-insensitively); notes matching more of them come first, then the most recently created.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import replace

from yada.ids import BlockId, DocumentId
from yada.investigation import (
    InvestigationMemoryError,
    MemoryEntry,
    Note,
    NoteCreated,
    NoteDeleted,
    NoteUpdated,
    Range,
    Shown,
    Source,
    Span,
    merged,
)

_Shown = dict[DocumentId, dict[BlockId, tuple[Range, ...]]]
_WORD = re.compile(r"\w+")


class JournalMemory:
    """An ``InvestigationMemory`` built from a journal of entries."""

    def __init__(self) -> None:
        self._recorded: list[MemoryEntry] = []
        self._pending: list[MemoryEntry] = []
        self._turn_start = 0
        """Where in ``_recorded`` the current turn's entries begin."""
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

    # --- content shown -------------------------------------------------------------------------

    def record_shown(self, document_id: DocumentId, spans: Sequence[Span]) -> None:
        session, turn = self._shown.get(document_id, {}), self._turn_shown.get(document_id, {})
        new = tuple(
            span
            for span in dict.fromkeys(spans)
            if _adds(session.get(span.block_id), span) or _adds(turn.get(span.block_id), span)
        )
        if new:
            self._change(Shown(document_id, new))

    def shown(self, document_id: DocumentId, turn: bool = False) -> Mapping[BlockId, tuple[Range, ...]]:
        return dict((self._turn_shown if turn else self._shown).get(document_id, {}))

    def begin_turn(self) -> None:
        self._turn_start = len(self._recorded) + len(self._pending)
        self._turn_shown.clear()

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
            for at, entry in enumerate(self._recorded):
                self._apply(entry, turn=at >= self._turn_start)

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
        self._shown: _Shown = {}
        self._turn_shown: _Shown = {}

    def _apply(self, entry: MemoryEntry, turn: bool = True) -> None:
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
            case Shown(document_id, spans):
                _add(self._shown.setdefault(document_id, {}), spans)
                if turn:
                    _add(self._turn_shown.setdefault(document_id, {}), spans)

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


def _adds(ranges: tuple[Range, ...] | None, span: Span) -> bool:
    """Whether ``span`` shows something of its block that ``ranges`` do not (any span does, of a block not shown)."""
    return ranges is None or merged((*ranges, (span.start, span.end))) != ranges


def _add(shown: dict[BlockId, tuple[Range, ...]], spans: Sequence[Span]) -> None:
    for span in spans:
        shown[span.block_id] = merged((*shown.get(span.block_id, ()), (span.start, span.end)))
