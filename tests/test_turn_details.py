"""One turn's analysis in detail: what its log substantiates (timing, pauses, models, activity, the content presented,
its sources), derived on request and never stored. Logs are built by hand, or recorded by a scripted LLM
and a fake toolbox (``test_sessions``); the evidence is a fake over the fake toolbox's descriptions.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine
from test_agent import DOC, MODEL, FakeToolbox, ScriptedLlm, answers, call, says
from test_sessions import Library

from yada.agent.conversation import PAUSED
from yada.agent.details import (
    ANALYSING,
    CURATING,
    ConfiguredModel,
    Curation,
    ModelUse,
    RecordedRun,
    Returned,
    TurnDetails,
    details,
)
from yada.agent.events import (
    Curated,
    CurationFailed,
    ModelFailed,
    ModelResponded,
    Outcome,
    ToolFinished,
    ToolStarted,
    TurnEvent,
    TurnFinished,
    TurnPaused,
    TurnStarted,
)
from yada.agent.final import Validation
from yada.agent.harness import Agent, AgentLimits
from yada.agent.history import Turn, TurnState, references
from yada.agent.refs import Entity, Ref, RefChanges, RefKind
from yada.agent.retrieved import Retrieved
from yada.agent.toolbox import Described, ToolError
from yada.api.sessions_view import details_out
from yada.ids import BlockId, DocumentId, UnitId, YadaId
from yada.investigation import Extent, Shown, create_investigation_memory
from yada.llm import LlmError, LlmModel, Message, Role, StopReason, ToolCall, Usage
from yada.model_profile import load_model_profile
from yada.models import Block, BlockType, Document, FileType, SourceType
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.session_repository import SessionRepository
from yada.run_configuration import (
    ModelSelection,
    ModelSubstitution,
    ResolvedModels,
    RunConfiguration,
    resolve_resume,
    resolve_selection,
    resolve_settings,
)
from yada.services.coverage_service import Coverage, SectionCoverage, Tally
from yada.services.session_service import SessionService, SessionUnreadableError, TurnNotFoundError
from yada.settings import PROJECT_ROOT, Settings

OTHER = replace(MODEL, name="stronger", revision="1" * 64)
DOC2 = DocumentId("doc2")
T0 = datetime(2026, 12, 4, 9, tzinfo=UTC)


class FakeEvidence:
    """Describes as ``FakeToolbox`` does. Document ``DOC`` has content blocks ``b1``..``b5`` (and ``unavailable``
    more that cannot be presented), all in one top-level section ``s1`` on pages 2 to 4 (from 0), whose stored heading
    is ``heading``; ``unmeasurable`` documents cannot be measured."""

    def __init__(
        self,
        unmeasurable: frozenset[DocumentId] = frozenset(),
        gone: frozenset[str] = frozenset(),
        unavailable: int = 0,
        blocks: Sequence[str] = ("b1", "b2", "b3", "b4", "b5"),
        heading: str | None = "Results",
    ) -> None:
        self.toolbox = FakeToolbox(gone=gone)
        self.heading = heading
        self.unmeasurable = unmeasurable
        self.unavailable = unavailable
        self.blocks = [BlockId(block) for block in blocks]

    def describe(self, ref: Ref) -> Described:
        return self.toolbox.describe(ref)

    def presented(self, document_id: DocumentId, shown: Mapping[BlockId, Extent]) -> Coverage:
        if document_id in self.unmeasurable:
            raise ToolError(f"document {document_id!r} is not stored as it was when shown")
        content = self.blocks
        complete = sum(shown.get(b) is Extent.COMPLETE for b in content)
        partial = sum(shown.get(b) is Extent.PARTIAL for b in content)
        tally = Tally(complete, partial, len(content) - complete - partial, self.unavailable)
        section = Block(
            id=BlockId("s1"), document_id=document_id, type=BlockType.SECTION, position=0, heading=self.heading
        )
        return Coverage(
            Document(
                id=document_id,
                storage_id=YadaId("s"),
                source_type=SourceType.FILE,
                location="paper.pdf",
                file_type=FileType.PDF,
            ),
            None,
            tally,
            (SectionCoverage(section, tally, (2, 4)),),
            (),
        )


def responded(model: LlmModel = MODEL, usage: Usage | None = None, *calls: ToolCall) -> ModelResponded:
    stop = StopReason.TOOL_CALLS if calls else StopReason.END
    return ModelResponded(Message(Role.ASSISTANT, "", calls), stop, usage or Usage(100, 10), model)


def finished(call_id: str, *shown: tuple[str, Extent], retrieved: Sequence[Retrieved] = ()) -> ToolFinished:
    notes = tuple(Shown(DOC, (BlockId(block),), extent) for block, extent in shown)
    return ToolFinished(call_id, "a result", False, RefChanges(), notes, tuple(retrieved))


def keys(*refs: tuple[str, RefKind, str]) -> RefChanges:
    return RefChanges(
        tuple(
            Ref(key, kind, Entity.DOCUMENT if kind is RefKind.DOCUMENT else Entity.BLOCK, id) for key, kind, id in refs
        )
    )


SEARCH = ToolCall("c1", "search_collection", {"query": "privacy"})
READ = ToolCall("c2", "read_section", {"section": "H1"})

EARLIER = Turn(
    1,
    (
        TurnStarted("Q1?", "Papers", keys(("S2", RefKind.PASSAGE, "b2"), ("S3", RefKind.PASSAGE, "b3"))),  # E1
        ToolStarted(ToolCall("c0", "search_collection", {"query": "rights"})),  # E2
        finished("c0", ("b2", Extent.COMPLETE)),  # E3
        ToolStarted(ToolCall("c9", "search_collection", {"query": "duties"})),  # E4
        finished("c9", ("b3", Extent.COMPLETE)),  # E5
        TurnFinished("Earlier [S2].", ("S2",), ("S2",), Validation.VALID, ()),  # E6
    ),
)

ANALYSED: tuple[TurnEvent, ...] = (
    TurnStarted("Q2?", "Papers", keys(("D1", RefKind.DOCUMENT, DOC), ("H1", RefKind.SECTION, "s1"))),
    responded(MODEL, Usage(100, 10), SEARCH),
    ToolStarted(SEARCH),
    finished(
        "c1",
        ("b1", Extent.PARTIAL),
        retrieved=(Retrieved(DOC, (UnitId("u1"), UnitId("u2"))), Retrieved(DOC2, (UnitId("u3"),))),
    ),
    TurnPaused(Outcome.STEP_LIMIT),  # resumed an hour later, with another model
    ModelFailed("unusable"),
    Curated(4, "history", ("E3",), 900, 1, 1200, 800, 5000, 9, (), "curator", 2, 1.5, 0.5, Usage(40, 4)),
    CurationFailed("too long", 5200, 10, "curator", 3, 2.0, 0.0, Usage(60, None)),
    responded(OTHER, Usage(200, None), READ),
    ToolStarted(READ),
    replace(finished("c2", ("b1", Extent.COMPLETE)), changes=keys(("S1", RefKind.PASSAGE, "b1"))),
    responded(OTHER, Usage(50, 5)),
    TurnFinished("Now [S1], as before [S2] [S3].", ("S1", "S2", "S3"), ("S1", "S2", "S3"), Validation.VALID, ()),
)
TIMES = [T0 + timedelta(minutes=i) for i in range(5)] + [T0 + timedelta(hours=1, minutes=i) for i in range(8)]


def analysed(evidence: FakeEvidence | None = None) -> TurnDetails:
    turns = [EARLIER, Turn(2, ANALYSED)]
    return details(
        turns, 1, TIMES, references(turns), create_investigation_memory(Settings()), evidence or FakeEvidence()
    )


def test_a_turn_is_timed_from_its_first_event_to_its_last_the_wait_between_runs_included() -> None:
    read = analysed()

    assert (read.number, read.question, read.state, read.outcome, read.reason) == (
        2,
        "Q2?",
        TurnState.FINISHED,
        Outcome.ANSWERED,
        None,
    )
    assert (read.started_at, read.last_activity_at) == (TIMES[0], TIMES[-1])
    assert read.elapsed == timedelta(hours=1, minutes=7)  # wall-clock: the hour it waited paused is in it
    (pause,) = read.pauses
    assert (pause.position, pause.at, pause.outcome, pause.reason) == (
        6 + 4,  # the earlier turn's 6 events come first in the log
        TIMES[4],
        Outcome.STEP_LIMIT,
        PAUSED[Outcome.STEP_LIMIT],
    )


def test_each_model_is_attributed_by_identity_and_role_with_its_calls_and_reported_tokens() -> None:
    read = analysed()

    assert read.models == (
        ModelUse(ANALYSING, MODEL.provider, MODEL.name, MODEL.revision, 1, Usage(100, 10)),
        ModelUse(CURATING, None, "curator", None, 2, Usage(100, 4)),  # a curation, and one that failed
        ModelUse(ANALYSING, OTHER.provider, "stronger", OTHER.revision, 2, Usage(250, 5)),  # as reported: one did not
    )
    assert read.unusable_responses == 1  # its model and tokens are not recorded: counted apart
    assert (read.tool_calls, read.failed_tool_calls) == (2, 0)


def test_the_activity_is_the_conversations_timed_with_what_can_be_counted_and_the_pauses_and_model_changes() -> None:
    read = analysed()

    assert [(step.position - 6, step.at, step.kind, step.text) for step in read.activity] == [
        (3, TIMES[3], "tool", "Searched the collection for “privacy”."),
        (4, TIMES[4], "paused", PAUSED[Outcome.STEP_LIMIT]),
        (5, TIMES[5], "retried", "A response could not be used: the model was asked again."),
        (6, TIMES[6], "condensed", "Condensed its earlier analysis to fit the context."),
        (
            7,
            TIMES[7],
            "condensing_failed",
            "Its earlier analysis could not be condensed: it was shortened to fit the context instead.",
        ),
        (8, TIMES[8], "model", "Continued with stronger."),
        (10, TIMES[10], "tool", "Read Results."),
    ]
    search, *_ = read.activity
    assert search.returned == Returned(passages=3, documents=2)  # returned for the first time in the turn
    condensed = read.activity[3]
    assert condensed.curation == Curation(1, 9, 1, 800, 5000, 900, 2.0)
    assert read.activity[5].model == "stronger"
    assert read.activity[-1].returned is None  # a read returns no FEUs


def test_another_revision_of_the_same_model_is_a_change_too() -> None:
    revised = replace(MODEL, revision="2" * 64)
    events = (TurnStarted("Q?", "Papers", RefChanges()), responded(MODEL), responded(revised))
    turn = Turn(1, events)

    read = details([turn], 0, TIMES[:3], references([turn]), create_investigation_memory(Settings()), FakeEvidence())

    assert [(step.kind, step.text) for step in read.activity] == [
        ("model", "Continued with another revision of scripted.")
    ]


def test_what_was_presented_is_the_turns_own_across_its_runs_measured_in_blocks() -> None:
    read = analysed(FakeEvidence(unavailable=2))

    (presented,) = read.presented  # a document only returned by a search (doc2) had nothing presented
    assert (presented.document_id, presented.name) == (DOC, "paper.pdf")
    # b1 presented in part, then in full (after the resume); b2 shown again, condensed, by a curated history: in part.
    # b3 was presented in full in the earlier turn only: not this turn's. Unavailable blocks are apart.
    assert presented.tally == Tally(covered=1, partial=1, uncovered=3, unavailable=2)
    (section,) = presented.sections
    assert (section.heading, section.pages, section.tally) == ("Results", (3, 5), presented.tally)


@pytest.mark.parametrize(
    ("stored", "heading"),
    [
        ("  Results\n and  methods ", "Results and methods"),  # on one line
        ("", "(untitled)"),  # known to be empty
        (None, None),  # not known: told apart from an empty heading
    ],
)
def test_a_presented_sections_heading_is_its_stored_heading(stored: str | None, heading: str | None) -> None:
    (presented,) = analysed(FakeEvidence(heading=stored)).presented

    assert [section.heading for section in presented.sections] == [heading]


def test_a_document_that_cannot_be_measured_now_is_listed_unmeasured() -> None:
    (presented,) = analysed(FakeEvidence(unmeasurable=frozenset({DOC}))).presented

    assert (presented.document_id, presented.name, presented.tally, presented.sections) == (DOC, "paper.pdf", None, ())


def test_each_source_says_whether_it_was_presented_in_this_turn_without_reading_its_text() -> None:
    read = analysed(FakeEvidence(gone=frozenset({"S3"})))

    assert [(s.source.key, s.source.available, s.presented_in_turn) for s in read.sources] == [
        ("S1", True, True),
        ("S2", True, True),  # presented again in this turn, by the curated history
        ("S3", False, None),  # no longer stored
    ]
    assert read.presented and read.activity


def test_a_source_presented_only_in_an_earlier_turn_says_so() -> None:
    read = analysed(FakeEvidence())

    assert [(s.source.key, s.presented_in_turn) for s in read.sources] == [("S1", True), ("S2", True), ("S3", False)]
    assert (read.validation, read.warnings) == (Validation.VALID, ())


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def test_a_turn_resumed_with_another_model_is_read_in_detail_from_the_sessions_log(library: Library) -> None:
    toolbox = FakeToolbox()
    first = library.service(ScriptedLlm(says("", call("c1", "a"))), toolbox, AgentLimits(max_steps=1))
    session = first.create(library.collection)
    first.ask(session.id, "What does the act protect?")  # pauses at the step limit
    started = library.clock.now
    library.clock.now += timedelta(hours=2)
    stronger = replace(answers("It protects privacy [S1]."), model=OTHER)
    second = library.service(ScriptedLlm(stronger), toolbox, evidence=FakeEvidence(blocks=("block-a", "block-b")))
    second.resume(session.id)

    read = second.details(session.id, 1)

    assert (read.state, read.started_at, read.last_activity_at) == (TurnState.FINISHED, started, library.clock.now)
    assert [(use.role, use.name, use.count) for use in read.models] == [
        (ANALYSING, MODEL.name, 1),
        (ANALYSING, "stronger", 1),
    ]
    assert [step.kind for step in read.activity] == ["tool", "paused", "model"]
    assert [p.outcome for p in read.pauses] == [Outcome.STEP_LIMIT]
    assert [(s.source.key, s.presented_in_turn) for s in read.sources] == [("S1", True)]
    (presented,) = read.presented
    assert presented.tally == Tally(covered=1, partial=0, uncovered=1, unavailable=0)  # block-a in full
    with pytest.raises(TurnNotFoundError):
        second.details(session.id, 2)


def test_details_of_a_log_this_version_cannot_read_are_refused(library: Library) -> None:
    service = library.service(ScriptedLlm(), FakeToolbox(), evidence=FakeEvidence())
    session = service.create(library.collection)
    with library.engine.begin() as connection:
        connection.exec_driver_sql(  # a key from before keys had entities
            "insert into session_events (session_id, position, turn, kind, payload, created_at) values "
            "(?, 0, 1, 'TurnStarted', ?, '2026-11-24')",
            (
                session.id,
                '{"type": "TurnStarted", "question": "Q?", "documents": "R", "changes": {"refs": [{"key": "S1"}]}}',
            ),
        )

    with pytest.raises(SessionUnreadableError):
        service.details(session.id, 1)


# --- runs: what each was configured with, and what took part --------------------------------------

GEMMA = load_model_profile("gemma4-31b", PROJECT_ROOT / "config" / "models")
QWEN = load_model_profile("qwen3.8-27b", PROJECT_ROOT / "config" / "models")
assert GEMMA.curator is not None
STARTED = RunConfiguration.of(ResolvedModels(GEMMA, "gemma4-31b", GEMMA.curator, "gemma4-31b"))
RESUMED = RunConfiguration.of(ResolvedModels(QWEN, "qwen3.8-27b", GEMMA.curator, "gemma4-31b"))
FIRST = 6  # the analysed turn's first event, after the earlier turn's 6
RESUME = FIRST + 5  # after its pause


def run(attempt: int, first_event: int, configuration: RunConfiguration) -> RecordedRun:
    return RecordedRun(attempt, TIMES[0], first_event, configuration.investigator, configuration.curator)


def with_runs(*runs: RecordedRun) -> TurnDetails:
    turns = [EARLIER, Turn(2, ANALYSED)]
    memory = create_investigation_memory(Settings())
    return details(turns, 1, TIMES, references(turns), memory, FakeEvidence(), runs)


def test_each_run_shows_its_configuration_apart_from_the_models_that_took_part() -> None:
    first, second = with_runs(run(1, FIRST, STARTED), run(2, RESUME, RESUMED)).runs

    assert (first.attempt, first.events, second.attempt, second.events) == (1, 5, 2, 8)
    assert first.investigator == ConfiguredModel(
        "gemma4-31b", "gemma4-31b", "ollama", "gemma4:31b", None, 262_144, 16_384
    )
    assert first.curator == ConfiguredModel("gemma4-31b", "gemma4-31b", "ollama", "gemma4:31b", None, 262_144, 24_000)
    # configured with a curator, but none was needed: it took no part
    assert [m.role for m in first.models] == [ANALYSING] and (first.curations, first.curation_failures) == (0, 0)
    assert second.investigator is not None and second.investigator.name == "qwen3.8:27b"
    # what took part is what the events record, whatever was configured (here the scripted model "stronger")
    assert [(m.role, m.name, m.count) for m in second.models] == [(CURATING, "curator", 2), (ANALYSING, "stronger", 2)]
    assert (second.curations, second.curation_failures) == (1, 1)


def test_an_attempt_that_recorded_nothing_keeps_its_place_with_no_events() -> None:
    runs = with_runs(run(1, FIRST, STARTED), run(2, RESUME, RESUMED), run(3, RESUME, RESUMED)).runs

    assert [(r.attempt, r.events) for r in runs] == [(1, 5), (2, 0), (3, 8)]  # 2 and 3 began at the same place
    assert runs[1].models == () and runs[1].investigator == runs[2].investigator


def test_a_legacy_turns_runs_are_one_entry_their_configuration_unrecorded() -> None:
    (legacy,) = with_runs().runs

    assert (legacy.attempt, legacy.started_at, legacy.investigator, legacy.curator) == (None, None, None, None)
    assert legacy.events == len(ANALYSED)
    assert legacy.models == analysed().models  # what took part is still known, from the events


def test_runs_from_before_configurations_were_recorded_are_told_apart_never_inferred() -> None:
    unrecorded, recorded = with_runs(run(1, RESUME, RESUMED)).runs

    assert (unrecorded.attempt, unrecorded.investigator, unrecorded.events) == (None, None, 5)
    assert (recorded.attempt, recorded.events) == (1, 8)


def test_a_settings_curator_is_shown_by_its_model_with_no_profile() -> None:
    configured = RunConfiguration.of(resolve_settings(Settings(_env_file=None, llm_profile="gemma4-31b")))

    (only,) = with_runs(run(1, FIRST, configured)).runs[:1]

    assert only.curator == ConfiguredModel(None, "gemma4:31b", "ollama", "gemma4:31b", None, 262_144, 24_000)


def test_the_details_api_shows_each_run(library: Library) -> None:
    read = with_runs(run(1, FIRST, STARTED), run(2, RESUME, RESUMED))

    shown = details_out(read).model_dump()["runs"]

    assert [(r["attempt"], r["investigator"]["profile"], r["curator"]["name"], r["events"]) for r in shown] == [
        (1, "gemma4-31b", "gemma4:31b", 5),
        (2, "qwen3.8-27b", "gemma4:31b", 8),
    ]
    assert shown[1]["curations"] == 1 and shown[1]["curation_failures"] == 1


def test_a_sessions_details_show_every_attempt_as_recorded(library: Library, tmp_path: Path) -> None:
    settings = Settings(_env_file=None, llm_profile="gemma4-31b")
    scripts = [ScriptedLlm(says("", call("c1", "a"))), ScriptedLlm(answers("It protects privacy [S1]."))]
    failing = [True]

    def agents(collection_id: Any, observer: Any, models: ResolvedModels | None) -> Agent:
        if models is not None and models.investigator_profile == "gpt-oss-20b" and failing.pop():
            raise LlmError("the model is not available")  # an attempt that records no event
        limits = AgentLimits(max_steps=1) if len(scripts) == 2 else AgentLimits()
        return Agent(scripts.pop(0), FakeToolbox(), limits, observer)

    engine = create_engine(library.engine.url)
    service = SessionService(
        SessionRepository(engine),
        CollectionRepository(engine),
        agents,
        clock=library.clock,
        evidence=lambda _collection: FakeEvidence(blocks=("block-a",)),
        resolve=lambda selection: resolve_selection(selection, settings) if selection else resolve_settings(settings),
        resolve_resume=lambda recorded, substitution: resolve_resume(recorded, substitution, settings),
    )
    session = service.create(library.collection)
    service.ask(session.id, "What does it protect?", selection=ModelSelection("gemma4-31b", "gemma4-31b"))
    with pytest.raises(LlmError):
        service.resume(session.id, recorded=True, substitution=ModelSubstitution(investigator="gpt-oss-20b"))
    service.resume(session.id, recorded=True, substitution=ModelSubstitution(investigator="qwen3.8-27b"))

    runs = service.details(session.id, 1).runs

    assert [(r.attempt, r.investigator and r.investigator.profile, r.events) for r in runs] == [
        (1, "gemma4-31b", 6),
        (2, "gpt-oss-20b", 0),  # failed before recording anything: kept, configured, nothing took part
        (3, "qwen3.8-27b", 3),
    ]
    assert all(r.curator is not None and r.curator.profile == "gemma4-31b" for r in runs)
    assert runs[1].models == ()
    assert sum(r.events for r in runs) == len(SessionRepository(library.engine).events(session.id))  # every event, once
