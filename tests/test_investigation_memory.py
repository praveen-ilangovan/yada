"""The investigation memory: a session's notes and content shown, kept as changes that replay exactly."""

import json

import pytest

from yada.ids import BlockId, DocumentId, UnitId
from yada.investigation import (
    Extent,
    InvestigationMemoryError,
    MemoryEntry,
    Note,
    NoteUpdated,
    Shown,
    Source,
    create_investigation_memory,
    entry_from_json,
    entry_to_json,
)
from yada.providers.memory.journal import JournalMemory
from yada.settings import InvestigationMemoryProvider, Settings

DOC = DocumentId("doc1")
A = Source(DOC, (BlockId("a"),), pages=(3,))
B = Source(DOC, (BlockId("b1"), BlockId("b2")), UnitId("u1"), (4, 5))


def test_notes_are_created_read_updated_and_deleted() -> None:
    memory = JournalMemory()

    first = memory.create_note("  Andrew sees the sky.\n", "  Austerlitz  sky ", [A, B, A])
    second = memory.create_note("Check the second oak.")
    updated = memory.update_note("N1", title="The sky", sources=[B])
    deleted = memory.delete_note("N2")
    third = memory.create_note("Later.")

    assert first == Note("N1", "Andrew sees the sky.", "Austerlitz sky", (A, B))
    assert (second.id, second.title, second.sources) == ("N2", "", ())
    assert updated == Note("N1", "Andrew sees the sky.", "The sky", (B,))  # only what is given changes
    assert deleted == second and memory.note("N2") is None
    assert third.id == "N3"  # a deleted note's ID is not reused
    assert [n.id for n in memory.notes()] == ["N1", "N3"]


@pytest.mark.parametrize(
    ("change", "error"),
    [
        (lambda m: m.create_note("  "), "a note needs text"),
        (lambda m: m.update_note("N1", text=" "), "a note needs text"),
        (lambda m: m.update_note("N9", text="x"), "note N9 does not exist"),
        (lambda m: m.delete_note("N2"), "note N2 was deleted"),
        (lambda m: m.update_note("N2", text="x"), "note N2 was deleted"),
    ],
)
def test_changes_that_do_not_fit_are_refused(change, error: str) -> None:  # type: ignore[no-untyped-def]
    memory = JournalMemory()
    memory.create_note("One.")
    memory.create_note("Two.")
    memory.delete_note("N2")

    with pytest.raises(InvestigationMemoryError, match=error):
        change(memory)


def test_notes_are_searched_by_their_words_best_match_first() -> None:
    memory = JournalMemory()
    memory.create_note("The first oak is bare and old.", "Oak, first encounter")
    memory.create_note("Natasha at the window at night.")
    memory.create_note("The oak again, now in leaf: life is not over.", "Oak, second encounter")

    assert [n.id for n in memory.search_notes("second OAK")] == ["N3", "N1"]  # two words, then one
    assert [n.id for n in memory.search_notes("oak")] == ["N3", "N1"]  # as good: the most recent first
    assert memory.search_notes("Borodino") == [] and memory.search_notes("") == []


def test_a_blocks_extent_only_rises_and_only_rises_are_recorded() -> None:
    memory = JournalMemory()
    memory.record_shown(DOC, [BlockId("a"), BlockId("b")], Extent.PARTIAL)
    memory.record_shown(DOC, [BlockId("a")], Extent.COMPLETE)
    memory.record_shown(DOC, [BlockId("a"), BlockId("b")], Extent.PARTIAL)  # nothing new

    assert memory.shown(DOC) == {BlockId("a"): Extent.COMPLETE, BlockId("b"): Extent.PARTIAL}
    assert memory.take_changes() == (
        Shown(DOC, (BlockId("a"), BlockId("b")), Extent.PARTIAL),
        Shown(DOC, (BlockId("a"),), Extent.COMPLETE),
    )
    assert memory.shown(DocumentId("other")) == {}


def test_the_turn_counts_what_is_shown_from_its_beginning_and_the_session_everything() -> None:
    memory = JournalMemory()
    memory.record_shown(DOC, [BlockId("a")], Extent.COMPLETE)
    memory.record_shown(DOC, [BlockId("b")], Extent.PARTIAL)
    memory.take_changes()
    memory.begin_turn()
    assert memory.shown(DOC, turn=True) == {}

    memory.record_shown(DOC, [BlockId("a")], Extent.PARTIAL)  # nothing new to the session, new to the turn
    memory.record_shown(DOC, [BlockId("c")], Extent.PARTIAL)
    recorded = memory.take_changes()
    memory.record_shown(DOC, [BlockId("d")], Extent.COMPLETE)
    memory.discard_changes()  # the turn keeps what it recorded

    assert recorded == (Shown(DOC, (BlockId("a"),), Extent.PARTIAL), Shown(DOC, (BlockId("c"),), Extent.PARTIAL))
    assert memory.shown(DOC, turn=True) == {BlockId("a"): Extent.PARTIAL, BlockId("c"): Extent.PARTIAL}
    assert memory.shown(DOC) == {
        BlockId("a"): Extent.COMPLETE,
        BlockId("b"): Extent.PARTIAL,
        BlockId("c"): Extent.PARTIAL,
    }


def test_a_replayed_turn_counts_only_its_own_entries() -> None:
    earlier = (Shown(DOC, (BlockId("a"),), Extent.COMPLETE),)
    this_turn = (Shown(DOC, (BlockId("b"),), Extent.PARTIAL),)
    memory = JournalMemory()
    memory.apply(earlier)  # the session's earlier turns
    memory.begin_turn()
    memory.apply(this_turn)  # this turn's recorded calls

    assert set(memory.shown(DOC)) == {BlockId("a"), BlockId("b")}
    assert set(memory.shown(DOC, turn=True)) == {BlockId("b")}


def test_recorded_changes_replay_exactly_and_unrecorded_ones_are_discarded() -> None:
    memory = JournalMemory()
    memory.create_note("Kept.", sources=[A])
    memory.record_shown(DOC, [BlockId("a")], Extent.COMPLETE)
    recorded = memory.take_changes()
    memory.create_note("Unrecorded.")
    memory.update_note("N1", text="Changed, unrecorded.")
    memory.record_shown(DOC, [BlockId("z")], Extent.COMPLETE)

    memory.discard_changes()
    replayed = JournalMemory()
    replayed.apply(recorded)

    for state in (memory, replayed):
        assert state.notes() == [Note("N1", "Kept.", "", (A,))]
        assert state.shown(DOC) == {BlockId("a"): Extent.COMPLETE}
    assert replayed.take_changes() == ()  # replayed entries are not new changes
    assert replayed.create_note("Next.").id == "N2"  # numbering goes on from the replay
    with pytest.raises(ValueError, match="does not exist to update"):
        JournalMemory().apply([NoteUpdated("N1", text="x")])


def test_every_entry_reads_back_from_its_json_form() -> None:
    memory = JournalMemory()
    memory.create_note("A note.", "Title", [A, B])
    memory.update_note("N1", text="New text.")
    memory.update_note("N1", sources=[])
    memory.delete_note("N1")
    memory.record_shown(DOC, [BlockId("a")], Extent.PARTIAL)
    entries: tuple[MemoryEntry, ...] = memory.take_changes()

    assert [entry_from_json(json.loads(json.dumps(entry_to_json(e)))) for e in entries] == list(entries)
    with pytest.raises(ValueError, match="not a memory entry"):
        entry_from_json({"type": "mystery"})
    with pytest.raises(ValueError, match="not a memory entry"):
        entry_from_json({"type": "shown", "document_id": DOC, "block_ids": ["a"], "extent": "most"})


def test_examined_entries_of_earlier_logs_read_as_content_shown() -> None:
    read = {"type": "examined", "document_id": DOC, "block_ids": ["a"], "exposure": "read"}
    glimpsed = {"type": "examined", "document_id": DOC, "block_ids": ["b", "c"], "exposure": "glimpsed"}

    assert entry_from_json(read) == Shown(DOC, (BlockId("a"),), Extent.COMPLETE)
    assert entry_from_json(glimpsed) == Shown(DOC, (BlockId("b"), BlockId("c")), Extent.PARTIAL)
    with pytest.raises(ValueError, match="not a memory entry"):
        entry_from_json({**read, "exposure": "skimmed"})


def test_the_configured_provider_makes_the_memory() -> None:
    assert isinstance(create_investigation_memory(), JournalMemory)
    settings = Settings(investigation_memory_provider=InvestigationMemoryProvider.JOURNAL)
    assert isinstance(create_investigation_memory(settings), JournalMemory)
