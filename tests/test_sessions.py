"""Agent sessions in the database: creating them, follow-up questions, interruption and resumption across
restarts (a new service and engine reading the stored log), the lease, and everything derived from the
log (turns, findings, keys, the model's memory of earlier turns).

The LLM is scripted and the toolbox counts what it executes (see ``test_agent``).
"""

import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, event
from test_agent import FakeToolbox, ScriptedLlm, answers, call, note, says
from test_retrieval import PRIVACY, Setup

from yada.agent.events import Finding as EventFinding
from yada.agent.events import Outcome, ToolFinished, ToolStarted, TurnEvent, TurnFinished, TurnPaused, TurnStarted
from yada.agent.harness import Agent, AgentLimits, Observer
from yada.agent.history import Finding, TokenUsage, TurnState, conversation, findings, turns
from yada.agent.refs import Entity, Ref, RefChanges, RefKind
from yada.ids import CollectionId, SessionId
from yada.llm import LlmError, Role, ToolCall, Usage
from yada.repositories.collection_repository import CollectionInUseError, CollectionNotFoundError, CollectionRepository
from yada.repositories.session_repository import SessionBusyError, SessionNotFoundError, SessionRepository
from yada.services.session_service import (
    InvalidQuestionError,
    NothingToResumeError,
    SessionService,
    UnfinishedTurnError,
)

LEASE = timedelta(seconds=30)


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 11, 24, 12, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


class Library:
    """A collection to investigate, and a way to make a ``SessionService`` as a new process would."""

    def __init__(self, engine: Engine, tmp_path: Path) -> None:
        self.engine = engine
        setup = Setup(engine, tmp_path)
        self.collections = setup.collections
        self.collection = setup.collections.create("Research", [setup.document("privacy.md", PRIVACY)]).id
        self.clock = Clock()

    def service(
        self,
        llm: Any,
        toolbox: FakeToolbox,
        limits: AgentLimits | None = None,
        lease: timedelta = LEASE,
        renew_every: timedelta = timedelta(seconds=10),
        real_time: bool = False,
    ) -> SessionService:
        """A service on a new engine (nothing shared with earlier services but the database)."""
        engine = create_engine(self.engine.url)
        event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys = ON"))

        def agents(collection_id: CollectionId, observer: Observer) -> Agent:
            return Agent(llm, toolbox, limits or AgentLimits(), observer)

        return SessionService(
            SessionRepository(engine),
            CollectionRepository(engine),
            agents,
            lease,
            renew_every,
            recent_turns=1,
            clock=(lambda: datetime.now(UTC)) if real_time else self.clock,
        )


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def stored_kinds(library: Library, session_id: SessionId) -> list[str]:
    return [type(e).__name__ for _, e in SessionRepository(library.engine).events(session_id)]


# --- sessions and follow-ups -----------------------------------------------------------------


def test_a_session_answers_a_question_and_its_log_is_stored(library: Library) -> None:
    service = library.service(
        ScriptedLlm(
            says("", call("c1", "a")),
            answers("The act protects privacy.", [("It protects privacy.", ["S1"])]),
        ),
        FakeToolbox(),
    )
    session = service.create(library.collection)

    run = service.ask(session.id, "  What does the act protect? ")

    assert (run.session_id, run.turn, run.result.outcome) == (session.id, 1, Outcome.ANSWERED)
    assert stored_kinds(library, session.id) == [
        "TurnStarted",
        "CallBudgeted",  # the first call's budget, decided before it
        "ModelResponded",
        "ToolStarted",
        "CallBudgeted",  # the next call's, decided when the round's result is given room
        "ToolFinished",
        "ModelResponded",  # submit_answer
        "ToolStarted",
        "TurnFinished",
    ]
    history = library.service(ScriptedLlm(), FakeToolbox()).history(session.id)  # read back by a new process
    (turn,) = history.turns
    assert (turn.question, turn.state, turn.outcome, turn.tool_calls) == (
        "What does the act protect?",
        TurnState.FINISHED,
        Outcome.ANSWERED,
        1,
    )
    assert history.findings == (Finding(1, "It protects privacy.", ("S1",)),)  # as the final answer stated it
    assert history.references.get("S1") == Ref("S1", RefKind.PASSAGE, Entity.BLOCK, "block-a")
    assert history.session.collection_id == library.collection and history.unfinished is None


def test_a_follow_up_sees_earlier_answers_findings_and_keys(library: Library) -> None:
    first_answer = answers("It protects privacy.", [("It protects privacy.", ["S1"])])
    first = library.service(ScriptedLlm(says("", call("c1", "a")), first_answer), FakeToolbox())
    session = first.create(library.collection)
    first.ask(session.id, "What does the act protect?")

    llm = ScriptedLlm(
        says("", call("c2", "b")),
        answers("Privacy, and more.", [("As before.", ["S1"]), ("Also this.", ["S2"])]),
    )
    toolbox = FakeToolbox()
    follow_up = library.service(llm, toolbox).ask(session.id, "And what else?")

    system, summary, earlier_question, earlier_answer, question, *_ = llm.sent[0]
    assert "Earlier in this conversation" not in system.content  # the summary is the conversation's, not the system's
    assert summary.role is Role.SYSTEM and summary.content.startswith("Earlier in this conversation")
    assert 'Turn 1: "What does the act protect?" (answered)' in summary.content
    assert "  - It protects privacy. [S1]" in summary.content  # its finding, in the summary
    assert (earlier_question.content, earlier_answer.role, earlier_answer.content) == (
        "What does the act protect?",
        Role.ASSISTANT,
        "It protects privacy.",
    )
    assert question.content == "And what else?"
    assert follow_up.turn == 2 and follow_up.result.outcome is Outcome.ANSWERED
    assert [r.key for r in follow_up.result.citations] == ["S1", "S2"]  # S1 is turn 1's: keys last the session
    assert follow_up.result.citations_valid and toolbox.executed == ["c2"]
    turn_used = TokenUsage(Usage(200, 20, None))  # each turn: two calls of 100 tokens in, 10 out
    assert follow_up.result.turn_usage == turn_used
    history = library.service(ScriptedLlm(), FakeToolbox()).history(session.id)
    assert [t.usage for t in history.turns] == [turn_used, turn_used]
    assert follow_up.session_usage == history.usage == TokenUsage(Usage(400, 40, None))  # every turn's


def test_a_follow_up_can_look_back_at_everything_earlier_turns_did(library: Library) -> None:
    first = ScriptedLlm(says("", call("c1", "a")), answers("A.", [("A holds.", ["S1"])]))
    session = library.service(first, FakeToolbox(text="First text.")).create(library.collection)
    library.service(first, FakeToolbox(text="First text.")).ask(session.id, "What about a?")
    second = ScriptedLlm(says("", ToolCall("h1", "list_events", {"turn": 1, "kinds": ["tool_finished"]})), answers())

    library.service(second, FakeToolbox()).ask(session.id, "And then?")

    looked = [e for _, e in SessionRepository(library.engine).events(session.id) if isinstance(e, ToolFinished)][-1]
    assert looked.content.startswith("list_events turn 1: 1 event(s) in all")
    assert (
        '[E6] turn 1 · tool_finished · 26 chars: lookup {"passage": "a"} → lookup a: [S1] First text.' in looked.content
    )


def test_questions_and_sessions_are_checked(library: Library) -> None:
    service = library.service(ScriptedLlm(), FakeToolbox())

    with pytest.raises(CollectionNotFoundError):
        service.create(CollectionId("nope"))
    session = service.create(library.collection)
    with pytest.raises(InvalidQuestionError):
        service.ask(session.id, "  ")
    with pytest.raises(SessionNotFoundError):
        service.ask(SessionId("nope"), "Q?")
    with pytest.raises(NothingToResumeError):
        service.resume(session.id)


# --- interruption and resumption across restarts ----------------------------------------


def test_an_interrupted_turn_resumes_in_a_new_process_at_the_unfinished_tool_call(library: Library) -> None:
    finish = answers("A, B, C.", [("A, B and C.", ["S1", "S2", "S3"])])
    interrupted = library.service(
        ScriptedLlm(says("", call("c1", "a"), call("c2", "b"), call("c3", "c"))), FakeToolbox(fail_on="b")
    )
    session = interrupted.create(library.collection)
    with pytest.raises(KeyboardInterrupt):
        interrupted.ask(session.id, "What is in it?")

    history = library.service(ScriptedLlm(), FakeToolbox()).history(session.id)
    assert history.unfinished is not None and history.unfinished.state is TurnState.INTERRUPTED
    with pytest.raises(UnfinishedTurnError, match="unfinished turn \\(interrupted\\): resume it first"):
        library.service(ScriptedLlm(), FakeToolbox()).ask(session.id, "Something else?")

    toolbox = FakeToolbox()
    resumed = library.service(ScriptedLlm(finish), toolbox).resume(session.id)  # the lease was given up

    assert (resumed.turn, resumed.result.outcome) == (1, Outcome.ANSWERED)
    assert toolbox.executed == ["c2", "c3"]  # c1's stored result is reused
    events = [e for _, e in SessionRepository(library.engine).events(session.id)]
    started = [e.call.id for e in events if isinstance(e, ToolStarted) and e.call.name == "lookup"]
    assert started == ["c1", "c2", "c3"]  # none recorded twice
    assert [r.block_ids for r in resumed.result.citations] == [("block-a",), ("block-b",), ("block-c",)]


def test_a_turn_paused_at_a_limit_is_recorded_and_resumed(library: Library) -> None:
    paused = library.service(ScriptedLlm(says("", call("c1", "a"))), FakeToolbox(), AgentLimits(max_steps=1))
    session = paused.create(library.collection)

    run = paused.ask(session.id, "What is in it?")

    assert run.result.outcome is Outcome.STEP_LIMIT
    unfinished = paused.history(session.id).unfinished
    assert unfinished is not None and (unfinished.state, unfinished.outcome) == (TurnState.PAUSED, Outcome.STEP_LIMIT)

    toolbox = FakeToolbox()
    resumed = library.service(ScriptedLlm(answers()), toolbox).resume(session.id)
    assert resumed.result.outcome is Outcome.ANSWERED and toolbox.executed == []
    assert stored_kinds(library, session.id)[-4:] == ["TurnPaused", "ModelResponded", "ToolStarted", "TurnFinished"]


def test_a_failed_model_call_leaves_the_turn_to_resume(library: Library) -> None:
    failing = library.service(ScriptedLlm(says("", call("c1", "a")), LlmError("Ollama went away")), FakeToolbox())
    session = failing.create(library.collection)
    with pytest.raises(LlmError):
        failing.ask(session.id, "Q?")

    toolbox = FakeToolbox()
    resumed = library.service(ScriptedLlm(answers()), toolbox).resume(session.id)

    assert resumed.result.outcome is Outcome.ANSWERED and toolbox.executed == []


# --- the lease ----------------------------------------------------------------------------------


def test_a_session_in_use_by_another_run_is_refused_until_its_lease_expires(library: Library) -> None:
    service = library.service(ScriptedLlm(says("No."), answers("Nothing.", [], "not_found")), FakeToolbox())
    session = service.create(library.collection)
    sessions = SessionRepository(library.engine)
    sessions.acquire(session.id, "other-run", library.clock.now, library.clock.now + LEASE)  # e.g. a killed process

    with pytest.raises(SessionBusyError, match="in use by another run; if that run was stopped, it is free in 31s"):
        service.ask(session.id, "Q?")
    library.clock.now += LEASE + timedelta(seconds=1)
    assert service.ask(session.id, "Q?").result.outcome is Outcome.NOT_FOUND
    with pytest.raises(SessionBusyError, match="no longer holds"):  # the other run may not write any more
        sessions.append(
            session.id, "other-run", 1, TurnPaused(Outcome.STEP_LIMIT), library.clock.now, library.clock.now
        )
    assert SessionRepository(library.engine).get(session.id).lease_owner is None  # given up after the run


def test_a_collection_with_sessions_is_not_deleted(library: Library) -> None:
    library.service(ScriptedLlm(), FakeToolbox()).create(library.collection)

    with pytest.raises(CollectionInUseError, match="has agent sessions"):
        library.collections.delete(library.collection)


# --- derived from the log ------------------------------------------------------------------------


def finished(
    number: int, question: str, answer: str, outcome: Outcome, found: tuple[EventFinding, ...]
) -> list[tuple[int, TurnEvent]]:
    citations = tuple(dict.fromkeys(k for f in found for k in f.citations))
    return [
        (number, TurnStarted(question, "[D1] a.md", RefChanges())),
        (number, TurnFinished(outcome, answer, found, citations)),
    ]


def test_findings_are_the_final_answers_structured_findings_not_its_sentences() -> None:
    log = [
        *finished(
            1,
            "Q1?",
            "It protects privacy [S1]. It applies widely [S2].",  # its prose is not mined for findings
            Outcome.ANSWERED,
            (EventFinding("The act protects privacy.", ("S1",)), EventFinding("It applies widely.", ("S1", "S2"))),
        ),
        *finished(
            2, "Q2?", "Nothing about fees.", Outcome.NOT_FOUND, (EventFinding("Fees are not covered.", ("S3",)),)
        ),
        *finished(3, "Q3?", "Nothing about dates.", Outcome.NOT_FOUND, ()),
    ]

    assert findings(turns(log)) == [
        Finding(1, "The act protects privacy.", ("S1",)),
        Finding(1, "It applies widely.", ("S1", "S2")),
        Finding(2, "Fees are not covered.", ("S3",)),  # a not-found answer may cite what it checked
    ]


def test_the_conversation_gives_recent_turns_verbatim_and_a_memory_of_all() -> None:
    log = [
        event
        for n in (1, 2, 3)
        for event in finished(n, f"Q{n}?", f"Answer {n}.", Outcome.ANSWERED, (EventFinding(f"Fact {n}.", (f"S{n}",)),))
    ]

    prior, memory = conversation(turns(log), recent=1)

    assert [(p.question, p.answer) for p in prior] == [("Q3?", "Answer 3.")]
    assert memory.splitlines() == [
        '- Turn 1: "Q1?" (answered)',
        "  - Fact 1. [S1]",
        '- Turn 2: "Q2?" (answered)',
        "  - Fact 2. [S2]",
        '- Turn 3: "Q3?" (answered)',
        "  - Fact 3. [S3]",
    ]


def test_a_log_whose_turn_does_not_begin_with_its_question_is_refused() -> None:
    with pytest.raises(ValueError, match="does not begin with its question"):
        turns([(1, TurnPaused(Outcome.STEP_LIMIT))])


# --- the lease is short, and kept alive by the running process ----------------------------------


class SlowLlm:
    """Takes ``seconds`` to answer each call (as a large local model can), running ``during`` meanwhile."""

    def __init__(self, llm: ScriptedLlm, seconds: float, during: Any = None) -> None:
        self.llm, self.seconds, self.during = llm, seconds, during

    def model(self) -> Any:
        return self.llm.model()

    def chat(self, *args: Any, **kwargs: Any) -> Any:
        time.sleep(self.seconds / 2)
        if self.during is not None:
            self.during()
        time.sleep(self.seconds / 2)
        return self.llm.chat(*args, **kwargs)


def test_the_lease_is_renewed_while_a_long_model_call_runs(library: Library) -> None:
    sessions = SessionRepository(library.engine)
    attempts: list[str] = []

    def another_run_tries() -> None:  # a full lease after the run took it: only renewal keeps it held
        try:
            now = datetime.now(UTC)
            sessions.acquire(session.id, "other-run", now, now + timedelta(seconds=1))
            attempts.append("taken")
        except SessionBusyError:
            attempts.append("refused")

    llm = SlowLlm(ScriptedLlm(says("No."), answers("Nothing.", [], "not_found")), seconds=1.2, during=another_run_tries)
    service = library.service(
        llm, FakeToolbox(), lease=timedelta(seconds=0.5), renew_every=timedelta(seconds=0.1), real_time=True
    )
    session = service.create(library.collection)

    result = service.ask(session.id, "Q?")

    assert attempts == ["refused", "refused"]  # in both model calls, each longer than the lease
    assert result.result.outcome is Outcome.NOT_FOUND
    assert sessions.get(session.id).lease_owner is None  # given up at the end


def test_a_run_that_lost_its_lease_records_nothing_more(library: Library) -> None:
    sessions = SessionRepository(library.engine)

    def another_run_takes_over() -> None:  # e.g. this process was suspended past its lease, and another resumed
        later = datetime.now(UTC) + timedelta(minutes=5)
        sessions.acquire(session.id, "other-run", later, later + timedelta(minutes=5))

    llm = SlowLlm(ScriptedLlm(says("", call("c1", "a"))), seconds=0.4, during=another_run_takes_over)
    service = library.service(
        llm, FakeToolbox(), lease=timedelta(seconds=0.5), renew_every=timedelta(seconds=0.1), real_time=True
    )
    session = service.create(library.collection)

    with pytest.raises(SessionBusyError, match="no longer holds"):
        service.ask(session.id, "Q?")

    assert stored_kinds(library, session.id) == ["TurnStarted", "CallBudgeted"]  # the response was not recorded
    assert sessions.get(session.id).lease_owner == "other-run"  # and the other run keeps the session


def test_a_killed_runs_investigation_is_resumed_once_its_lease_expires(library: Library) -> None:
    killed = library.service(ScriptedLlm(says("", call("c1", "a"), call("c2", "b"))), FakeToolbox(fail_on="b"))
    session = killed.create(library.collection)
    with pytest.raises(KeyboardInterrupt):
        killed.ask(session.id, "What is in it?")
    sessions = SessionRepository(library.engine)  # a kill gives nothing up: the lease is still held
    sessions.acquire(session.id, "killed-run", library.clock.now, library.clock.now + LEASE)

    toolbox = FakeToolbox()
    resumer = library.service(ScriptedLlm(answers()), toolbox)
    with pytest.raises(SessionBusyError, match="free in 31s"):
        resumer.resume(session.id)
    library.clock.now += LEASE + timedelta(seconds=1)
    resumed = resumer.resume(session.id)

    assert resumed.result.outcome is Outcome.ANSWERED and toolbox.executed == ["c2"]  # c1's result reused


def test_the_lease_must_be_renewed_more_often_than_it_lasts(library: Library) -> None:
    with pytest.raises(ValueError, match="renewed more often"):
        library.service(ScriptedLlm(), FakeToolbox(), lease=timedelta(seconds=10), renew_every=timedelta(seconds=10))


def test_notes_carry_over_to_later_turns_and_through_a_paused_turns_resume(library: Library) -> None:
    first_answer = answers("It protects privacy.", [("It protects privacy.", ["S1"])])
    script = (says("", call("c1", "a")), says("", note("c2", "It protects privacy.")), first_answer)
    first = library.service(ScriptedLlm(*script), FakeToolbox())
    session = first.create(library.collection)
    first.ask(session.id, "What does the act protect?")

    llm = ScriptedLlm(says("", note("c3", "It also limits use.")))
    paused = library.service(llm, FakeToolbox(), AgentLimits(max_steps=1)).ask(session.id, "And what else?")
    library.service(ScriptedLlm(answers()), FakeToolbox()).resume(session.id)
    history = library.service(ScriptedLlm(), FakeToolbox()).history(session.id)

    assert paused.result.outcome is Outcome.STEP_LIMIT
    assert [(n.id, n.text) for n in history.notes.notes()] == [
        ("N1", "It protects privacy."),
        ("N2", "It also limits use."),
    ]
