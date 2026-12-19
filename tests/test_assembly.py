"""Deterministic context assembly (``yada.agent.assembly``): an experimental alternative to condensation.

What is ours to test: the view stays within its room; kept evidence is verbatim, with its citation keys and its call;
what is not kept is listed with what reaching it takes; the harness shows the view as it is and records it so that a
turn resumes exactly; condensation is unchanged when assembly is not chosen.
"""

import json
from dataclasses import replace

from test_agent import (
    MEDIUM,
    MODEL,
    SELECTING,
    SMALL,
    FakeCurator,
    ScriptedLlm,
    SizedToolbox,
    answers,
    call,
    measured,
    restarted,
    run,
    says,
    turn_events,
)

from yada.agent.assembly import DIRECTORY, HEADER, assemble
from yada.agent.curation import NOTICE, Curation, CurationFailure, curate
from yada.agent.eventlog import EventLog, log_events
from yada.agent.events import (
    Curated,
    CurationFailed,
    EventRead,
    MemoryTurnLog,
    ModelResponded,
    Outcome,
    ToolFinished,
    ToolStarted,
    from_json,
    to_json,
)
from yada.agent.harness import Agent
from yada.agent.history import curated_shown
from yada.agent.refs import RefChanges
from yada.ids import BlockId, DocumentId
from yada.investigation import Extent, Shown
from yada.llm import StopReason, ToolCall, Usage
from yada.settings import CurationMethod

ASSEMBLING = replace(SMALL, curation=CurationMethod.ASSEMBLY)


def results(*contents: str) -> EventLog:
    return EventLog(log_events([turn_events(*contents)]))


def test_relevant_events_that_fit_are_shown_whole_in_order_under_their_key_kind_and_call() -> None:
    log = results("PAY-00512 | £485.63 [S3]", "unrelated", "PAY-00513 | £5,120.00 [S4]")
    relevant = [log.by_key[k] for k in ("E9", "E1", "E3")]

    view = assemble(relevant, log, 10_000, measured)

    assert view is not None and view.kept == ("E1", "E3", "E9") and view.omitted == ()
    assert view.history == (
        f"{HEADER}\n\n"
        '[E1] model_responded\nReasoning: step 0\n→ lookup {"passage": "x"}\n\n'
        '[E3] tool_finished · lookup {"passage": "x"}\nPAY-00512 | £485.63 [S3]\n\n'
        '[E9] tool_finished · lookup {"passage": "x"}\nPAY-00513 | £5,120.00 [S4]'
    )
    assert view.tokens == measured(view.history)


def test_within_its_room_the_most_recent_are_kept_and_one_that_does_not_fit_is_skipped_whole_for_older_ones() -> None:
    log = results("first [S1] " * 30, "second [S2] " * 30, "large [S3] " * 400, "latest [S4] " * 30)
    relevant = [log.by_key[k] for k in ("E3", "E6", "E9", "E12")]
    everything = assemble(relevant, log, 100_000, measured)
    assert everything is not None
    room = everything.tokens - 1000  # not the large one; every smaller one

    view = assemble(relevant, log, room, measured)
    tighter = assemble(relevant, log, 440, measured)

    assert view is not None and view.tokens <= room
    assert view.kept == ("E3", "E6", "E12") and view.omitted == ("E9",)  # older ones kept past the skipped one
    assert "large [S3] " * 400 not in view.history  # nothing cut short: all of it, or none
    assert tighter is not None and tighter.tokens <= 440
    assert tighter.kept == ("E6", "E12") and tighter.omitted == ("E3", "E9")  # the oldest dropped first


def test_an_event_not_kept_is_listed_with_its_key_call_size_keys_and_first_line_and_read_whole_by_key() -> None:
    keys = " ".join(f"[S{n}]" for n in range(1, 15))
    log = results(f"Found 14 passages\n{keys} " + "row " * 2000, "latest")
    relevant = [log.by_key["E3"], log.by_key["E6"]]

    view = assemble(relevant, log, 600, measured)

    assert view is not None and view.omitted == ("E3",)
    content = log.by_key["E3"].text
    listing = view.history.split(DIRECTORY.format(count=1) + "\n", 1)[1]
    assert listing == (
        f'- E3 · tool_finished · lookup {{"passage": "x"}} · {len(content):,} characters · '
        "keys S1, S2, S3, S4, S5, S6, S7, S8, S9, S10, S11, S12 +2 more · Found 14 passages"
    )
    read = log.run("read_event", {"event": "E3", "chars": 24_000})
    assert read.split("\n", 1)[1] == content  # the reference reaches the original, whole


def test_a_read_event_result_is_shown_as_the_part_it_read_not_as_the_pointer_the_log_stores() -> None:
    reading = ToolCall("r1", "read_event", {"event": "E3"})
    events = [
        *turn_events("PAY-00601 is absent between [S16] and [S17]"),
        ModelResponded(says("", reading).message, StopReason.TOOL_CALLS, Usage(1, 1), MODEL),
        ToolStarted(reading),
        ToolFinished("r1", "", False, RefChanges(), read=EventRead("E3", 0, 43)),
    ]
    log = EventLog(log_events([events]))

    view = assemble([log.by_key["E6"]], log, 10_000, measured)

    assert view is not None
    assert view.history.endswith(
        '[E6] tool_finished · read_event {"event": "E3"}\n'
        'read_event [E3] turn 1 · tool_finished · lookup {"passage": "x"}, characters 0-43 of 43; no more\n'
        "PAY-00601 is absent between [S16] and [S17]"
    )
    assert "not repeated" not in view.history


def test_nothing_is_assembled_when_not_even_the_header_and_directory_fit_and_curating_then_fails() -> None:
    log = results("a " * 200, "b " * 200)
    curator = FakeCurator(lambda es: ["E3", "E6"])

    view = assemble([log.by_key["E3"], log.by_key["E6"]], log, 20, measured)
    outcome = curate(curator, "Q?", log, lambda refs: 20, measured, 8, CurationMethod.ASSEMBLY)

    assert view is None
    assert isinstance(outcome, CurationFailure) and outcome.reason == (
        "the directory of the 2 selected event(s) alone exceeds the budget of 20"
    )


def test_assembling_follows_the_same_selection_and_never_asks_the_model_to_condense() -> None:
    log = results("small", "big " * 400)
    curator = FakeCurator(lambda es: ["E6", "E3", "E99"])

    outcome = curate(curator, "Q?", log, lambda refs: 200, measured, 8, CurationMethod.ASSEMBLY)

    assert isinstance(outcome, Curation) and outcome.assembled and curator.condensing == []
    assert outcome.references == ("E3", "E6") and outcome.unknown == ("E99",) and outcome.omitted == ("E6",)
    assert (outcome.condensed, outcome.condense_seconds, outcome.usage) == (0, 0.0, SELECTING)
    assert outcome.history_tokens == measured(outcome.history) <= outcome.budget == 200


def test_the_harness_shows_an_assembled_history_as_it_is_records_it_and_resumes_from_it_exactly() -> None:
    passages = ["a", "b", "c", "d", "e"]
    llm = ScriptedLlm(*(says("", call(f"c{n}", p)) for n, p in enumerate(passages, 1)), answers(), context_tokens=8192)
    curator = FakeCurator(lambda es: [e.key for e in es if e.kind == "tool_finished"])
    log = MemoryTurnLog()

    result = run(Agent(llm, SizedToolbox(**dict.fromkeys(passages, MEDIUM)), ASSEMBLING, curator=curator), log)

    assert result.outcome is Outcome.ANSWERED
    events = list(log.events())
    curations = [e for e in events if isinstance(e, Curated)]
    assert curations and not any(isinstance(e, CurationFailed) for e in events) and curator.condensing == []
    first = curations[0]
    assert first.assembled and first.condensed == 0 and first.history_tokens <= first.budget
    assert first.omitted and set(first.omitted) < set(first.references)  # two results do not fit: one listed
    assert first.references[-1] not in first.omitted  # the latest kept
    sent = llm.sent[sum(isinstance(e, ModelResponded) for e in events[: events.index(first)])]
    assert sent[2].content == first.history and sent[2].content.startswith(HEADER)  # as it is: no NOTICE
    assert NOTICE not in sent[2].content and MEDIUM in sent[2].content  # a result, verbatim
    assert f"- {first.omitted[0]} · tool_finished · lookup" in sent[2].content
    assert from_json(json.loads(json.dumps(to_json(first)))) == first
    replayed = ScriptedLlm(context_tokens=8192)
    again = run(Agent(replayed, SizedToolbox(), ASSEMBLING, curator=FakeCurator()), restarted(log), None)
    assert again.outcome is Outcome.ANSWERED and not replayed.sent


def test_a_condensed_curation_is_recorded_as_before_and_an_assembled_one_shows_again_only_what_it_kept() -> None:
    doc = DocumentId("d1")
    shown = {
        key: ToolFinished(key, "text", False, RefChanges(), (Shown(doc, (BlockId(f"b{key}"),), Extent.COMPLETE),))
        for key in ("E1", "E2")
    }
    condensed = Curated(1, "h", ("E1", "E2"), 50, 1, 80, 40, 900, 9, (), "m", 2, 1.5, 2.5)
    assembled = replace(condensed, condensed=0, assembled=True, omitted=("E2",))

    assert "assembled" not in to_json(condensed) and "omitted" not in to_json(condensed)
    assert to_json(assembled)["assembled"] is True and to_json(assembled)["omitted"] == ["E2"]
    assert from_json(json.loads(json.dumps(to_json(assembled)))) == assembled
    assert curated_shown(assembled, shown) == (Shown(doc, (BlockId("bE1"),), Extent.COMPLETE),)
