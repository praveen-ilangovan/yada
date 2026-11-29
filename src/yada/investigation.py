"""Investigation memory: a session's notebook, and what the session has examined.

The contract every investigation-memory provider fulfils, and provider selection. An
``InvestigationMemory`` keeps, for one session:

- **notes** (``N1``, ``N2``...): arbitrary text the investigator chooses to keep, with an optional title
  and optional ``Source`` s (the passages it refers to). Notes are created, searched, read, updated and
  deleted only on request: nothing is written to them automatically, and they are not shown to anyone
  unless read. They extend the investigator's memory beyond its context window;
- **what was shown**: each block whose content was presented to the model, whichever tool presented it (a read,
  a search hit, a listed FEU, a preview), and whether all of its content was (``Extent.COMPLETE``) or only some of
  it (``PARTIAL``), conservatively: when a tool cannot tell that all of it was, some of it. A block's extent only
  ever rises. It is kept for the whole session and, separately, for the current turn (``begin_turn``), and
  measured by ``CoverageService``.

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
from enum import StrEnum
from typing import Any, Protocol

from yada.exceptions import YadaException
from yada.ids import BlockId, DocumentId, UnitId
from yada.settings import InvestigationMemoryProvider, Settings


class InvestigationMemoryError(YadaException):
    """A change the memory cannot make: an unknown or deleted note, an empty note."""


class Extent(StrEnum):
    """How much of a block's content was presented to the model."""

    PARTIAL = "partial"
    """Some of it, or as much as cannot be told to be all of it."""
    COMPLETE = "complete"
    """All of it."""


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
    """Blocks of one document presented to the model to ``extent`` (only those whose extent rose, in the session or
    the turn)."""

    document_id: DocumentId
    block_ids: tuple[BlockId, ...]
    extent: Extent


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

    def record_shown(self, document_id: DocumentId, block_ids: Sequence[BlockId], extent: Extent) -> None:
        """Blocks of ``document_id`` were presented to ``extent`` (a block presented completely stays so)."""
        ...

    def shown(self, document_id: DocumentId, turn: bool = False) -> Mapping[BlockId, Extent]:
        """The blocks of ``document_id`` presented so far in the session (``turn``: in the current turn), each with
        its highest extent."""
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
        case Shown(document_id, block_ids, extent):
            return {
                "type": "shown",
                "document_id": document_id,
                "block_ids": list(block_ids),
                "extent": extent.value,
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
        if kind in ("shown", "examined"):  # examined: logs before content coverage, a block read or glimpsed
            extent = Extent(data["extent"]) if kind == "shown" else _EXPOSURES[data["exposure"]]
            return Shown(DocumentId(data["document_id"]), tuple(BlockId(b) for b in data["block_ids"]), extent)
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


_EXPOSURES = {"read": Extent.COMPLETE, "glimpsed": Extent.PARTIAL}
"""What earlier logs' exposures were, as extents."""


def _read_source(data: dict[str, Any]) -> Source:
    return Source(
        DocumentId(data["document_id"]),
        tuple(BlockId(b) for b in data["block_ids"]),
        UnitId(data["unit_id"]) if data["unit_id"] is not None else None,
        tuple(data["pages"]),
    )
