"""A session's investigation as jobs: questions and resumes accepted (``Investigations``), queued, and run by the worker
through the executor with ``SessionService``; the job's status kept apart from how the turn ended; a question that never
began kept and resumed; interruption and explicit recovery; and deletion refused while a job is active.

The LLM is scripted and the toolbox fake, as in ``test_sessions``; the worker runs in the test, one job at a time.
"""

import threading
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, event, text
from test_agent import FakeToolbox, ScriptedLlm, answers, call, says
from test_sessions import Library

from yada.agent.events import Outcome
from yada.agent.harness import AgentLimits
from yada.agent.history import TurnState
from yada.executor import ASK, RESUME, Executor, Investigation, Investigations
from yada.ids import CollectionId, SessionId
from yada.jobs.queue import JobQueue
from yada.jobs.worker import INTERRUPTED, STOPPED, Worker
from yada.llm import LlmModelUnavailableError
from yada.model_profile import ModelProfileError
from yada.models import Job, JobStatus
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.session_repository import SessionBusyError, SessionNotFoundError, SessionRepository
from yada.run_configuration import ModelSelection
from yada.services.session_service import (
    CollectionNotEligibleError,
    InvalidQuestionError,
    NothingToResumeError,
    SessionService,
    SessionUnreadableError,
    UnfinishedTurnError,
)
from yada.settings import Settings

SELECTED = ModelSelection("gemma4-31b", "gemma4-31b")


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def _engine(library: Library) -> Engine:
    """A new engine on the library's database, as another process would have."""
    engine = create_engine(library.engine.url)
    event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys = ON"))
    return engine


def requests(library: Library, check_settings: Callable[[], None] = lambda: None) -> Investigations:
    """Accepting requests as the API does (its own engine), with the library's clock."""
    return Investigations(_engine(library), check_settings, library.clock)


def worker(library: Library, service: SessionService, tmp_path: Path) -> Worker:
    """The worker, running jobs with ``service`` (its own engine)."""
    settings = Settings(_env_file=None, database_url=str(library.engine.url))
    return Worker(JobQueue(_engine(library)), Executor(settings, sessions=service), tmp_path / "worker.lock")


def jobs(library: Library, session_id: str) -> list[Job]:
    with library.engine.connect() as connection:
        ids = connection.execute(
            text("select id from jobs where resource_type = 'session' and resource_id = :s order by created_at, id"),
            {"s": session_id},
        ).scalars()
        return [JobQueue(library.engine).get(job_id) for job_id in ids]


def latest(library: Library, session_id: str) -> Investigation:
    return requests(library).latest([SessionId(session_id)])[SessionId(session_id)]


# --- accepted, queued and run ---------------------------------------------------------------------------------------


def test_a_question_is_accepted_queued_and_run_by_the_worker_and_its_acceptance_is_the_activity(
    library: Library, tmp_path: Path
) -> None:
    service = library.service(
        ScriptedLlm(says("", call("c1", "a")), answers("It protects privacy [S1].")), FakeToolbox()
    )
    session = service.create(library.collection)
    library.clock.now += timedelta(minutes=1)
    accepted_at = library.clock.now

    accepted = requests(library).ask(session.id, "  What does it protect?  ")

    assert (accepted.operation, accepted.status, accepted.turn, accepted.question, accepted.started) == (
        ASK,
        JobStatus.QUEUED,
        1,
        "What does it protect?",
        False,
    )
    assert accepted.unstarted_question == "What does it protect?"  # queued: in no turn yet
    assert SessionRepository(library.engine).get(session.id).last_active_at == accepted_at
    assert service.history(session.id).turns == ()  # nothing runs until the worker does

    library.clock.now += timedelta(minutes=1)
    assert worker(library, service, tmp_path).run_next()

    ran = latest(library, session.id)
    assert (ran.status, ran.started, ran.unstarted_question, ran.error) == (JobStatus.SUCCEEDED, True, None, None)
    assert ran.id == accepted.id == jobs(library, session.id)[0].id  # the same job's investigation, read again
    (turn,) = service.history(session.id).turns
    assert (turn.state, turn.outcome, turn.question) == (TurnState.FINISHED, Outcome.ANSWERED, "What does it protect?")
    assert SessionRepository(library.engine).get(session.id).last_active_at == accepted_at  # not again when it ran


def test_a_paused_turn_is_a_succeeded_job_and_resuming_it_is_a_new_job_for_that_turn(
    library: Library, tmp_path: Path
) -> None:
    service = library.service(  # one model call per run: the question pauses, the resume answers
        ScriptedLlm(says("", call("c1", "a")), answers("It protects privacy [S1].")),
        FakeToolbox(),
        limits=AgentLimits(max_steps=1),
    )
    session = service.create(library.collection)
    run = worker(library, service, tmp_path)
    requests(library).ask(session.id, "What does it protect?")
    run.run_next()

    paused = latest(library, session.id)
    assert (paused.status, paused.error) == (JobStatus.SUCCEEDED, None)  # the work ran: the turn paused
    (turn,) = service.history(session.id).turns
    assert (turn.state, turn.outcome) == (TurnState.PAUSED, Outcome.STEP_LIMIT)
    with pytest.raises(UnfinishedTurnError):
        requests(library).ask(session.id, "Another question?")

    resumed = requests(library).resume(session.id)
    assert (resumed.operation, resumed.status, resumed.turn, resumed.question, resumed.started) == (
        RESUME,
        JobStatus.QUEUED,
        1,
        None,
        True,
    )
    run.run_next()

    (turn,) = service.history(session.id).turns
    assert (turn.state, turn.outcome) == (TurnState.FINISHED, Outcome.ANSWERED)
    assert [(j.operation, j.status) for j in jobs(library, session.id)] == [
        (ASK, JobStatus.SUCCEEDED),
        (RESUME, JobStatus.SUCCEEDED),
    ]
    with pytest.raises(NothingToResumeError):
        requests(library).resume(session.id)


# --- refused ----------------------------------------------------------------------------------------------------------


def test_requests_are_refused_without_queuing_anything_or_counting_as_activity(library: Library) -> None:
    service = library.service(ScriptedLlm(), FakeToolbox())
    session = service.create(library.collection)
    created = SessionRepository(library.engine).get(session.id).last_active_at
    library.clock.now += timedelta(minutes=1)

    def unconfigured() -> None:
        raise ModelProfileError("no model profile selected")

    with pytest.raises(InvalidQuestionError):
        requests(library).ask(session.id, "   ")
    with pytest.raises(SessionNotFoundError):
        requests(library).ask(SessionId("nope"), "What?")
    with pytest.raises(NothingToResumeError):
        requests(library).resume(session.id)  # nothing asked yet
    with pytest.raises(ModelProfileError, match="no model profile selected"):
        requests(library, unconfigured).ask(session.id, "What?")

    assert jobs(library, session.id) == []
    assert SessionRepository(library.engine).get(session.id).last_active_at == created


def test_a_session_already_being_investigated_is_refused_while_its_job_is_active_or_a_run_holds_it(
    library: Library,
) -> None:
    service = library.service(ScriptedLlm(), FakeToolbox())
    session = service.create(library.collection)
    accept = requests(library)
    accept.ask(session.id, "What does it protect?")

    refusals: list[Callable[[], Investigation]] = [
        lambda: accept.ask(session.id, "Another?"),
        lambda: accept.resume(session.id),
    ]
    for refused in refusals:
        with pytest.raises(SessionBusyError, match=r"already being analysed .* queued"):
            refused()
    JobQueue(library.engine).claim_next()  # running
    with pytest.raises(SessionBusyError, match="running"):
        accept.ask(session.id, "Another?")

    other = service.create(library.collection)
    repository = SessionRepository(library.engine)
    repository.acquire(other.id, "cli", library.clock.now, library.clock.now + timedelta(seconds=30))  # e.g. the CLI
    with pytest.raises(SessionBusyError, match="in use by another run; if that run was stopped, it is free in 31s"):
        accept.ask(other.id, "What?")
    library.clock.now += timedelta(seconds=31)  # its lease expired: that run was stopped
    assert accept.ask(other.id, "What?").status is JobStatus.QUEUED


def test_a_session_whose_collection_has_no_documents_or_whose_log_cannot_be_read_is_refused(
    library: Library, engine: Engine
) -> None:
    service = library.service(ScriptedLlm(), FakeToolbox())
    emptied, unreadable = service.create(library.collection), service.create(library.collection)
    with engine.begin() as connection:
        connection.execute(  # a key from before keys had entities
            text(
                "insert into session_events (session_id, position, turn, kind, payload, created_at) values"
                ' (:s, 0, 1, \'TurnStarted\', \'{"type": "TurnStarted", "question": "Q?", "documents": "R",'
                ' "changes": {"refs": [{"key": "S1"}]}}\', \'2026-11-24\')'
            ),
            {"s": unreadable.id},
        )
    with pytest.raises(SessionUnreadableError):
        requests(library).resume(unreadable.id)

    with engine.begin() as connection:
        connection.execute(text("delete from collection_documents"))
    with pytest.raises(CollectionNotEligibleError, match="'Research' has no documents"):
        requests(library).ask(emptied.id, "What?")
    assert jobs(library, emptied.id) == jobs(library, unreadable.id) == []


def test_of_requests_made_at_the_same_time_exactly_one_is_accepted(library: Library) -> None:
    session = library.service(ScriptedLlm(), FakeToolbox()).create(library.collection)
    outcomes: list[str] = []
    start = threading.Barrier(8)

    def ask(number: int) -> None:
        accept = requests(library)  # each its own engine, as processes would
        start.wait()
        try:
            accept.ask(session.id, f"Question {number}?")
            outcomes.append("accepted")
        except SessionBusyError:
            outcomes.append("refused")

    threads = [threading.Thread(target=ask, args=(n,)) for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(outcomes) == ["accepted"] + ["refused"] * 7
    assert len(jobs(library, session.id)) == 1


# --- a question that never began, interruption and recovery ----------------------------------------------------------


def _failing_service(library: Library) -> SessionService:
    """A service whose agent cannot be made (the model is unavailable): its runs fail before their turn begins."""

    def agents(collection_id: CollectionId, observer: object, models: object = None) -> object:
        raise LlmModelUnavailableError("the provider is unreachable")

    engine = _engine(library)
    return SessionService(SessionRepository(engine), CollectionRepository(engine), agents, clock=library.clock)  # type: ignore[arg-type]


def test_a_question_whose_job_fails_before_its_turn_begins_is_kept_and_resuming_asks_it_again(
    library: Library, tmp_path: Path
) -> None:
    service = library.service(ScriptedLlm(answers("It protects privacy.")), FakeToolbox())
    session = service.create(library.collection)
    requests(library).ask(session.id, "What does it protect?", SELECTED)
    worker(library, _failing_service(library), tmp_path).run_next()

    failed = latest(library, session.id)
    assert (failed.status, failed.started, failed.error) == (JobStatus.FAILED, False, "the provider is unreachable")
    assert failed.unstarted_question == "What does it protect?"  # kept, never in a turn: no event was made up
    assert SessionRepository(library.engine).events(session.id) == []
    assert SessionRepository(library.engine).get(session.id).lease_owner is None

    again = requests(library).resume(session.id)  # the question, asked again as the next turn
    assert (again.operation, again.question, again.turn) == (ASK, "What does it protect?", 1)
    worker(library, service, tmp_path).run_next()

    (turn,) = service.history(session.id).turns
    assert (turn.question, turn.outcome) == ("What does it protect?", Outcome.ANSWERED)
    assert [j.status for j in jobs(library, session.id)] == [JobStatus.FAILED, JobStatus.SUCCEEDED]  # both kept
    with pytest.raises(NothingToResumeError):
        requests(library).resume(session.id)


def test_a_worker_stopped_in_a_turn_fails_its_job_and_the_turn_is_resumed_only_when_asked(
    library: Library, tmp_path: Path
) -> None:
    interrupted = library.service(ScriptedLlm(says("", call("c1", "a"))), FakeToolbox(fail_on="a"))
    session = interrupted.create(library.collection)
    requests(library).ask(session.id, "What does it protect?")
    with pytest.raises(KeyboardInterrupt):  # Ctrl-C partway through a tool call
        worker(library, interrupted, tmp_path).run_next()

    stopped = latest(library, session.id)
    assert (stopped.status, stopped.started, stopped.error) == (JobStatus.FAILED, True, STOPPED)
    assert interrupted.history(session.id).unfinished is not None  # the turn is interrupted, kept
    assert jobs(library, session.id)[-1].status is JobStatus.FAILED  # nothing queued to resume it

    resumed = library.service(ScriptedLlm(answers("It protects privacy [S1].")), FakeToolbox())
    requests(library).resume(session.id)
    worker(library, resumed, tmp_path).run_next()

    (turn,) = resumed.history(session.id).turns
    assert (turn.state, turn.outcome) == (TurnState.FINISHED, Outcome.ANSWERED)


def test_a_job_left_running_by_a_killed_worker_is_failed_when_a_worker_starts_and_is_resumed_when_asked(
    library: Library, tmp_path: Path
) -> None:
    service = library.service(ScriptedLlm(answers("It protects privacy.")), FakeToolbox())
    session = service.create(library.collection)
    requests(library).ask(session.id, "What does it protect?", SELECTED)
    JobQueue(library.engine).claim_next()  # the killed worker had claimed it, and its run held the lease
    SessionRepository(library.engine).acquire(
        session.id, "killed", library.clock.now, library.clock.now + timedelta(seconds=30)
    )

    stop = threading.Event()
    stop.set()  # start (failing what was left running), then stop
    worker(library, service, tmp_path).run(stop)

    killed = latest(library, session.id)
    assert (killed.status, killed.error, killed.unstarted_question) == (
        JobStatus.FAILED,
        INTERRUPTED,
        "What does it protect?",
    )
    assert len(jobs(library, session.id)) == 1  # nothing is resumed automatically
    with pytest.raises(SessionBusyError, match="free in"):
        requests(library).resume(session.id)  # its lease has not expired yet
    library.clock.now += timedelta(seconds=31)
    requests(library).resume(session.id)
    worker(library, service, tmp_path).run_next()

    (turn,) = service.history(session.id).turns
    assert (turn.question, turn.outcome) == ("What does it protect?", Outcome.ANSWERED)


# --- deletion ---------------------------------------------------------------------------------------------------------


def test_a_session_is_not_deleted_while_its_job_is_active_and_its_jobs_go_with_it(
    library: Library, tmp_path: Path
) -> None:
    service = library.service(ScriptedLlm(answers("Privacy.")), FakeToolbox())
    session = service.create(library.collection)
    requests(library).ask(session.id, "What does it protect?")

    with pytest.raises(SessionBusyError, match="cannot be deleted until that ends"):
        service.delete(session.id)  # queued
    JobQueue(library.engine).claim_next()
    with pytest.raises(SessionBusyError):
        service.delete(session.id)  # running
    JobQueue(library.engine).succeed(jobs(library, session.id)[0].id)

    service.delete(session.id)

    assert jobs(library, session.id) == []
    with pytest.raises(SessionNotFoundError):
        service.summary(session.id)
    assert requests(library).latest([session.id]) == {}
