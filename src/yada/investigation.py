"""Investigation memory: a session's notebook, and what the session has examined.

The contract every investigation-memory provider fulfils, and provider selection. An
``InvestigationMemory`` keeps, for one session:

- **notes** (``N1``, ``N2``...): arbitrary text the investigator chooses to keep, with an optional title
  and optional ``Source`` s (the passages it refers to). Notes are created, searched, read, updated and
  deleted only on request: nothing is written to them automatically, and they are not shown to anyone
  unless read. They extend the investigator's memory beyond its context window;
- **what was shown**: for each block whose content reached the model, which characters of it (``Span`` s of
  its content as ``text`` reads show it), whichever tool showed them: a read, a search hit, a listed FEU, a
  preview. The spans only ever grow. It is kept for the whole session and, separately, for the current turn
  (``begin_turn``), and measured by ``CoverageService``.

Both belong to the session, across its questions. Sources are YADA's identities (document, blocks,
unit, pages), not the agent's reference keys, so the memory does not depend on how an agent names things.

The memory is persistent through its changes. Every change is a ``MemoryEntry`` (``take_changes``),
which its caller records durably: the agent records a tool call's entries with the call's result in the
session's event log, which stays the one authoritative record. ``apply`` replays recorded entries, in
order, rebuilding the memory exactly (after a restart, for a resumed turn, for a later turn), and
``discard_changes`` drops entries that were never recorded, so what the memory holds is always what the
log says. Entries have a JSON form (``entry_to_json``/``entry_from_json``) for storage.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from yada.exceptions import YadaException
from yada.ids import BlockId, DocumentId, UnitId
from yada.settings import InvestigationMemoryProvider, Settings


class InvestigationMemoryError(YadaException):
    """A change the memory cannot make: an unknown or deleted note, an empty note."""


Range = tuple[int, int | None]
"""Characters ``[start, end)`` of a block's content; ``end`` ``None``: to its end."""


@dataclass(frozen=True, slots=True)
class Span:
    """Characters ``[start, end)`` of one block's content that were shown (``end`` ``None``: to its end). An empty
    span (``start == end``) records that some of the block was shown, but not which characters."""

    block_id: BlockId
    start: int = 0
    end: int | None = None


def merged(ranges: Sequence[Range]) -> tuple[Range, ...]:
    """``ranges`` as the fewest ordered, disjoint ranges covering the same characters. Empty ranges are dropped,
    unless there are only empty ones: then ``((0, 0),)``, some of the block shown, not which characters."""
    spans = sorted(
        ((start, end) for start, end in ranges if end is None or end > start),
        key=lambda span: (span[0], span[1] is None, span[1] or 0),
    )
    if not spans:
        return ((0, 0),) if ranges else ()
    result: list[Range] = []
    for start, end in spans:
        if result:
            last_start, last_end = result[-1]
            if last_end is None:
                break
            if start <= last_end:
                result[-1] = (last_start, None if end is None else max(last_end, end))
                continue
        result.append((start, end))
    return tuple(result)


def covers(ranges: Sequence[Range], length: int) -> bool:
    """Whether ``ranges`` (merged) cover all ``length`` characters of a block's content."""
    reached = 0
    for start, end in ranges:
        if start > reached:
            return False
        reached = max(reached, length if end is None else end)
    return reached >= length


@dataclass(frozen=True, slots=True)
class Source:
    """A passage a note refers to: its document, blocks (and FEU, for a search hit) and 0-based pages."""

    document_id: DocumentId
    block_ids: tuple[BlockId, ...]
    unit_id: UnitId | None = None
    pages: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class Note:
    id: str
    """``N1``, ``N2``... in the order created; a deleted note's ID is not reused."""
    text: str
    title: str = ""
    sources: tuple[Source, ...] = ()


# --- changes ---------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class NoteCreated:
    note: Note


@dataclass(frozen=True, slots=True)
class NoteUpdated:
    """What changed in a note: ``None`` for what is kept."""

    note_id: str
    text: str | None = None
    title: str | None = None
    sources: tuple[Source, ...] | None = None


@dataclass(frozen=True, slots=True)
class NoteDeleted:
    note_id: str


@dataclass(frozen=True, slots=True)
class Shown:
    """Characters of blocks of one document that reached the model (only spans that showed something new to the
    session or the turn)."""

    document_id: DocumentId
    spans: tuple[Span, ...]


MemoryEntry = NoteCreated | NoteUpdated | NoteDeleted | Shown


class InvestigationMemory(Protocol):
    """One session's notes and the content shown, for the session and for its current turn."""

    def create_note(self, text: str, title: str = "", sources: Sequence[Source] = ()) -> Note:
        """A new note. Raises ``InvestigationMemoryError`` if ``text`` is blank."""
        ...

    def update_note(
        self,
        note_id: str,
        text: str | None = None,
        title: str | None = None,
        sources: Sequence[Source] | None = None,
    ) -> Note:
        """Note ``note_id`` with what is given replaced (``None`` keeps it). Raises ``InvestigationMemoryError``
        for an unknown or deleted note, or a blank text."""
        ...

    def delete_note(self, note_id: str) -> Note:
        """Delete note ``note_id``; returns it as it was. Raises ``InvestigationMemoryError``."""
        ...

    def note(self, note_id: str) -> Note | None:
        """Note ``note_id``, or ``None`` if there is none (or it was deleted)."""
        ...

    def notes(self) -> list[Note]:
        """Every note not deleted, in the order created."""
        ...

    def search_notes(self, query: str) -> list[Note]:
        """The notes that match ``query``, best first."""
        ...

    def record_shown(self, document_id: DocumentId, spans: Sequence[Span]) -> None:
        """These characters of blocks of ``document_id`` reached the model."""
        ...

    def shown(self, document_id: DocumentId, turn: bool = False) -> Mapping[BlockId, tuple[Range, ...]]:
        """The blocks of ``document_id`` shown so far in the session (``turn``: in the current turn), each with the
        merged ranges of its characters shown."""
        ...

    def begin_turn(self) -> None:
        """A new turn starts: what it shows is counted from here (entries replayed after this are the turn's)."""
        ...

    def take_changes(self) -> tuple[MemoryEntry, ...]:
        """The changes made since the last call, for the caller to record (then they are the memory's)."""
        ...

    def discard_changes(self) -> None:
        """Undo the changes made since the last ``take_changes``: they were not recorded."""
        ...

    def apply(self, entries: Sequence[MemoryEntry]) -> None:
        """Replay recorded ``entries`` in order (they are not new changes). Raises ``ValueError`` if they do
        not fit the memory (e.g. an update of a note never created)."""
        ...


def create_investigation_memory(settings: Settings | None = None) -> InvestigationMemory:
    """A new, empty memory of the provider selected by ``settings.investigation_memory_provider`` (the
    default provider without settings)."""
    provider = settings.investigation_memory_provider if settings is not None else InvestigationMemoryProvider.JOURNAL
    if provider is InvestigationMemoryProvider.JOURNAL:
        # Imported here: providers depend on this module for the contract above.
        from yada.providers.memory.journal import JournalMemory

        return JournalMemory()
    raise InvestigationMemoryError(f"investigation memory provider {provider.value!r} is not implemented yet")


# --- JSON ------------------------------------------------------------------------------------


def entry_to_json(entry: MemoryEntry) -> dict[str, Any]:
    """``entry`` as JSON-ready data (``entry_from_json`` reads it back)."""
    match entry:
        case NoteCreated(note):
            return {
                "type": "note_created",
                "id": note.id,
                "text": note.text,
                "title": note.title,
                "sources": [_source(s) for s in note.sources],
            }
        case NoteUpdated(note_id, text, title, sources):
            return {
                "type": "note_updated",
                "id": note_id,
                "text": text,
                "title": title,
                "sources": [_source(s) for s in sources] if sources is not None else None,
            }
        case NoteDeleted(note_id):
            return {"type": "note_deleted", "id": note_id}
        case Shown(document_id, spans):
            return {
                "type": "shown",
                "document_id": document_id,
                "spans": [[span.block_id, span.start, span.end] for span in spans],
            }


def entry_from_json(data: dict[str, Any]) -> MemoryEntry:
    """The entry ``entry_to_json`` gave ``data`` for. Raises ``ValueError`` if it is not one."""
    try:
        kind = data["type"]
        if kind == "note_created":
            return NoteCreated(
                Note(data["id"], data["text"], data["title"], tuple(_read_source(s) for s in data["sources"]))
            )
        if kind == "note_updated":
            sources = data["sources"]
            return NoteUpdated(
                data["id"],
                data["text"],
                data["title"],
                tuple(_read_source(s) for s in sources) if sources is not None else None,
            )
        if kind == "note_deleted":
            return NoteDeleted(data["id"])
        if kind == "shown":
            return Shown(
                DocumentId(data["document_id"]),
                tuple(_read_span(span) for span in data["spans"]),
            )
        if kind == "examined":  # logs before content coverage: a block read (whole), or glimpsed (some of it)
            exposure = data["exposure"]
            if exposure not in ("read", "glimpsed"):
                raise ValueError(f"unknown exposure {exposure!r}")
            end = None if exposure == "read" else 0
            return Shown(DocumentId(data["document_id"]), tuple(Span(BlockId(b), 0, end) for b in data["block_ids"]))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"not a memory entry: {error!r}") from error
    raise ValueError(f"not a memory entry: unknown type {data.get('type')!r}")


def _source(source: Source) -> dict[str, Any]:
    return {
        "document_id": source.document_id,
        "block_ids": list(source.block_ids),
        "unit_id": source.unit_id,
        "pages": list(source.pages),
    }


def _read_span(data: list[Any]) -> Span:
    block_id, start, end = data
    if not isinstance(start, int) or not (end is None or isinstance(end, int)):
        raise ValueError(f"not a span: {data!r}")
    return Span(BlockId(block_id), start, end)


def _read_source(data: dict[str, Any]) -> Source:
    return Source(
        DocumentId(data["document_id"]),
        tuple(BlockId(b) for b in data["block_ids"]),
        UnitId(data["unit_id"]) if data["unit_id"] is not None else None,
        tuple(data["pages"]),
    )
