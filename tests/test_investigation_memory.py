"""The investigation memory: a session's notes and examined content, kept as changes that replay exactly."""

import json

import pytest

from yada.ids import BlockId, DocumentId, UnitId
from yada.investigation import (
    Examined,
    Exposure,
    InvestigationMemoryError,
    MemoryEntry,
    Note,
    NoteUpdated,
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


def test_exposure_only_rises_and_only_rises_are_recorded() -> None:
    memory = JournalMemory()
    memory.record_examined(DOC, [BlockId("a"), BlockId("b")], Exposure.GLIMPSED)
    memory.record_examined(DOC, [BlockId("a")], Exposure.READ)
    memory.record_examined(DOC, [BlockId("a"), BlockId("b")], Exposure.GLIMPSED)  # changes nothing

    assert memory.examined(DOC) == {BlockId("a"): Exposure.READ, BlockId("b"): Exposure.GLIMPSED}
    assert memory.take_changes() == (
        Examined(DOC, (BlockId("a"), BlockId("b")), Exposure.GLIMPSED),
        Examined(DOC, (BlockId("a"),), Exposure.READ),
    )
    assert memory.examined(DocumentId("other")) == {}


def test_recorded_changes_replay_exactly_and_unrecorded_ones_are_discarded() -> None:
    memory = JournalMemory()
    memory.create_note("Kept.", sources=[A])
    memory.record_examined(DOC, [BlockId("a")], Exposure.READ)
    recorded = memory.take_changes()
    memory.create_note("Unrecorded.")
    memory.update_note("N1", text="Changed, unrecorded.")
    memory.record_examined(DOC, [BlockId("z")], Exposure.READ)

    memory.discard_changes()
    replayed = JournalMemory()
    replayed.apply(recorded)

    for state in (memory, replayed):
        assert state.notes() == [Note("N1", "Kept.", "", (A,))]
        assert state.examined(DOC) == {BlockId("a"): Exposure.READ}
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
    memory.record_examined(DOC, [BlockId("a")], Exposure.GLIMPSED)
    entries: tuple[MemoryEntry, ...] = memory.take_changes()

    assert [entry_from_json(json.loads(json.dumps(entry_to_json(e)))) for e in entries] == list(entries)
    with pytest.raises(ValueError, match="not a memory entry"):
        entry_from_json({"type": "mystery"})


def test_the_configured_provider_makes_the_memory() -> None:
    assert isinstance(create_investigation_memory(), JournalMemory)
    settings = Settings(investigation_memory_provider=InvestigationMemoryProvider.JOURNAL)
    assert isinstance(create_investigation_memory(settings), JournalMemory)
