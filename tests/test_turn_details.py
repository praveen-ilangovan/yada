"""One turn's analysis in detail: what its log substantiates (timing, pauses, models, activity, the content presented,
its sources with excerpts), derived on request and never stored. Logs are built by hand, or recorded by a scripted LLM
and a fake toolbox (``test_sessions``); the evidence is a fake over the fake toolbox's descriptions.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine
from test_agent import DOC, MODEL, FakeToolbox, ScriptedLlm, answers, call, says
from test_sessions import Library

from yada.agent.conversation import PAUSED
from yada.agent.details import (
    ANALYSING,
    CURATING,
    EXCERPT_CHARS,
    Curation,
    ModelUse,
    Returned,
    TurnDetails,
    details,
    excerpt,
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
from yada.agent.harness import AgentLimits
from yada.agent.history import Turn, TurnState, references
from yada.agent.refs import Entity, Ref, RefChanges, RefKind
from yada.agent.retrieved import Retrieved
from yada.agent.toolbox import Described, ToolError
from yada.ids import BlockId, DocumentId, UnitId, YadaId
from yada.investigation import Extent, Shown, create_investigation_memory
from yada.llm import LlmModel, Message, Role, StopReason, ToolCall, Usage
from yada.models import Block, BlockType, Document, FileType, SourceType
from yada.services.coverage_service import Coverage, SectionCoverage, Tally
from yada.services.session_service import SessionUnreadableError, TurnNotFoundError
from yada.settings import Settings

OTHER = replace(MODEL, name="stronger", revision="1" * 64)
DOC2 = DocumentId("doc2")
T0 = datetime(2026, 12, 4, 9, tzinfo=UTC)


class FakeEvidence:
    """Describes as ``FakeToolbox`` does. Each block's text is ``texts``' (``Some text.`` otherwise); ``unreadable``
    blocks' content cannot be read. Document ``DOC`` has content blocks ``b1``..``b5`` (and ``unavailable`` more that
    cannot be presented), all in one top-level section ``s1`` on pages 2 to 4 (from 0), whose stored heading is
    ``heading``; ``unmeasurable`` documents cannot be measured."""

    def __init__(
        self,
        texts: Mapping[str, str | None] | None = None,
        unreadable: frozenset[str] = frozenset(),
        unmeasurable: frozenset[DocumentId] = frozenset(),
        gone: frozenset[str] = frozenset(),
        unavailable: int = 0,
        blocks: Sequence[str] = ("b1", "b2", "b3", "b4", "b5"),
        heading: str | None = "Results",
    ) -> None:
        self.toolbox = FakeToolbox(gone=gone)
        self.heading = heading
        self.texts = texts or {}
        self.unreadable = unreadable
        self.unmeasurable = unmeasurable
        self.unavailable = unavailable
        self.blocks = [BlockId(block) for block in blocks]

    def describe(self, ref: Ref) -> Described:
        return self.toolbox.describe(ref)

    def text(self, ref: Ref) -> str | None:
        if ref.id in self.unreadable:
            raise ToolError(f"{ref.key}'s content cannot be read")
        return self.texts.get(ref.id, "Some text.")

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


def test_each_source_has_an_excerpt_and_says_whether_it_was_presented_in_this_turn() -> None:
    long = "word " * 100
    read = analysed(FakeEvidence(texts={"b1": "  It   protects\nprivacy. ", "b2": long, "b3": None}))

    assert [(s.source.key, s.excerpt, s.content_available, s.presented_in_turn) for s in read.sources] == [
        ("S1", "It protects privacy.", True, True),
        ("S2", excerpt(long), True, True),  # presented again in this turn, by the curated history
        ("S3", None, True, False),  # no text (an image, say); presented in the earlier turn only
    ]
    assert (read.validation, read.warnings) == (Validation.VALID, ())


def test_a_source_whose_content_cannot_be_read_has_no_excerpt_and_the_rest_is_kept() -> None:
    read = analysed(FakeEvidence(unreadable=frozenset({"b1"}), gone=frozenset({"S3"})))

    assert [
        (s.source.key, s.source.available, s.excerpt, s.content_available, s.presented_in_turn) for s in read.sources
    ] == [
        ("S1", True, None, False, True),  # its source file is missing, say
        ("S2", True, "Some text.", True, True),
        ("S3", False, None, False, None),  # no longer stored
    ]
    assert read.presented and read.activity


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", None),
        ("  \n ", None),
        ("short  text\n here", "short text here"),
        ("a" * EXCERPT_CHARS, "a" * EXCERPT_CHARS),
        ("a" * (EXCERPT_CHARS + 1), "a" * (EXCERPT_CHARS - 1) + "…"),  # no word boundary: cut mid-word
        ("ab " * 200, ("ab " * 100).rstrip() + "…"),  # 299 characters to the last boundary, then the ellipsis
    ],
)
def test_an_excerpt_is_the_text_flattened_and_cut_at_a_word(text: str, expected: str | None) -> None:
    assert excerpt(text) == expected
    assert expected is None or len(expected) <= EXCERPT_CHARS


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
    assert [(s.source.key, s.excerpt, s.presented_in_turn) for s in read.sources] == [("S1", "Some text.", True)]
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
