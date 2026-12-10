"""Stopping an investigation on request, and resuming it.

The agent: it checks for a stop before each model call (also once the context is prepared, which may have asked the
curator) and before each tool call; what it started is finished and recorded first; a final answer already given still
finishes the turn; once stopped it starts nothing more, and resuming continues from the log with every tool call made
exactly once and the model shown each result after its call.

The jobs: a queued job is cancelled (never run, its question kept); a running one is asked to stop and pauses its turn
as stopped (its job succeeded); asking again changes nothing; a job that completes first wins; the worker never claims a
job cancelled while it was claiming it. The LLM is scripted and the toolbox fake, as in ``test_agent``.
"""

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, event
from test_agent import (
    MEDIUM,
    SMALL,
    FakeCurator,
    FakeToolbox,
    ScriptedLlm,
    SizedToolbox,
    answers,
    call,
    every_entry,
    kinds,
    restarted,
    says,
)
from test_investigations import _engine, jobs, latest, requests, worker
from test_sessions import Library

from yada.agent.conversation import PAUSED
from yada.agent.events import Curated, CurationFailed, MemoryTurnLog, ModelResponded, Outcome, TurnPaused
from yada.agent.harness import Agent
from yada.agent.history import TurnState
from yada.agent.refs import References
from yada.agent.toolbox import ToolResult
from yada.executor import ASK, RESUME, NothingToStopError
from yada.ids import SessionId
from yada.jobs.queue import JobQueue
from yada.llm import Role, ToolCall
from yada.models import JobStatus
from yada.repositories.session_repository import SessionNotFoundError
from yada.run_configuration import ModelSelection
from yada.services.session_service import NothingToResumeError

# --- the agent: where it stops, and resuming --------------------------------------------------------------------------

SELECTED = ModelSelection("gemma4-31b", "gemma4-31b")


def start(agent: Agent, log: MemoryTurnLog, stop: Callable[[], bool]) -> Any:
    return agent.run(log, References(), "What does the paper find?", stop_requested=stop)


def resume(agent: Agent, log: MemoryTurnLog) -> tuple[Any, MemoryTurnLog]:
    """Continue the turn as a new process would: from the log read back from storage."""
    again = restarted(log)
    return agent.run(again, References(), None), again


def tool_results(messages: tuple[Any, ...]) -> list[str | None]:
    return [m.tool_call_id for m in messages if m.role is Role.TOOL]


def test_stopped_between_tool_calls_the_rest_are_made_on_resume_each_once_and_in_order() -> None:
    llm = ScriptedLlm(says("", call("c1", "a"), call("c2", "b")), answers("It finds X [S1] and Y [S2]."))
    toolbox = FakeToolbox()
    agent = Agent(llm, toolbox)
    log = MemoryTurnLog()

    stopped = start(agent, log, lambda: len(toolbox.executed) >= 1)  # asked during the first call

    assert stopped.outcome is Outcome.STOPPED and not stopped.finished
    assert kinds(log)[-4:] == ["ModelResponded", "ToolStarted", "ToolFinished", "TurnPaused"]  # c1 finished first
    assert toolbox.executed == ["c1"] and len(llm.sent) == 1

    answered, resumed = resume(agent, log)

    assert answered.outcome is Outcome.ANSWERED
    assert toolbox.executed == ["c1", "c2"]  # c1 is not made again
    assert tool_results(llm.sent[1]) == ["c1", "c2"]  # each result after the model's call, in order
    assert [e.outcome for e in resumed.events() if isinstance(e, TurnPaused)] == [Outcome.STOPPED]  # kept


def test_stopped_during_inference_the_response_is_kept_and_its_tool_calls_are_made_on_resume() -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), answers("It finds X [S1]."))
    toolbox = FakeToolbox()
    agent = Agent(llm, toolbox)
    log = MemoryTurnLog()

    stopped = start(agent, log, lambda: len(llm.sent) >= 1)  # asked while the model responds

    assert stopped.outcome is Outcome.STOPPED
    assert kinds(log)[-2:] == ["ModelResponded", "TurnPaused"] and toolbox.executed == []  # nothing more started

    answered, _ = resume(agent, log)

    assert answered.outcome is Outcome.ANSWERED
    assert (toolbox.executed, len(llm.sent)) == (["c1"], 2)  # its call made, then the model asked once more


def test_a_final_answer_given_while_a_stop_was_asked_finishes_the_turn() -> None:
    llm = ScriptedLlm(answers("It finds X."))
    log = MemoryTurnLog()

    result = start(Agent(llm, FakeToolbox()), log, lambda: len(llm.sent) >= 1)

    assert result.outcome is Outcome.ANSWERED and result.answer == "It finds X."
    assert not any(isinstance(e, TurnPaused) for e in log.events())


def test_asked_to_stop_before_anything_the_turn_starts_and_stops_without_calling_the_model() -> None:
    llm = ScriptedLlm(answers("It finds X."))
    log = MemoryTurnLog()

    stopped = start(Agent(llm, FakeToolbox()), log, lambda: True)

    assert stopped.outcome is Outcome.STOPPED and llm.sent == []
    assert kinds(log) == ["TurnStarted", "TurnPaused"]
    assert resume(Agent(llm, FakeToolbox()), log)[0].outcome is Outcome.ANSWERED


def test_asked_to_stop_while_the_curator_works_its_work_is_kept_and_the_model_is_not_called() -> None:
    asked: list[bool] = []

    def choose(entries: list[Any]) -> Any:
        asked.append(True)  # the stop is asked while the curator selects
        return every_entry(entries)

    passages = ["a", "b", "c"]
    script = [*(says("", call(f"c{n}", p)) for n, p in enumerate(passages, 1)), answers()]
    llm = ScriptedLlm(*script, context_tokens=8192)
    toolbox = SizedToolbox(**dict.fromkeys(passages, MEDIUM))
    agent = Agent(llm, toolbox, SMALL, curator=FakeCurator(choose))
    log = MemoryTurnLog()

    stopped = start(agent, log, lambda: bool(asked))

    events = list(log.events())
    curation = next(i for i, e in enumerate(events) if isinstance(e, Curated | CurationFailed))
    assert stopped.outcome is Outcome.STOPPED
    assert not any(isinstance(e, ModelResponded) for e in events[curation:])  # no model call after the curator's
    assert isinstance(events[-1], TurnPaused) and len(llm.sent) == sum(isinstance(e, ModelResponded) for e in events)

    answered, _ = resume(agent, log)

    assert answered.outcome is Outcome.ANSWERED
    assert sorted(toolbox.executed) == ["c1", "c2", "c3"]  # each call made once


# --- the jobs ---------------------------------------------------------------------------------------------------------


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


class StoppingToolbox(FakeToolbox):
    """Runs ``on_first`` while making its first call: someone asks to stop while a tool works."""

    def __init__(self, on_first: Callable[[], object]) -> None:
        super().__init__()
        self.on_first: Callable[[], object] | None = on_first

    def run(self, call: ToolCall, refs: Any, notes: Any, retrieved: Any) -> ToolResult:
        on_first, self.on_first = self.on_first, None
        if on_first is not None:
            on_first()
        return super().run(call, refs, notes, retrieved)


def test_a_queued_question_stopped_is_cancelled_never_run_and_resuming_asks_it(
    library: Library, tmp_path: Path
) -> None:
    service = library.service(ScriptedLlm(answers("It protects privacy.")), FakeToolbox())
    session = service.create(library.collection)
    requests(library).ask(session.id, "What does it protect?", SELECTED)

    stopped = requests(library).stop(session.id)

    assert (stopped.status, stopped.stop_requested_at, stopped.finished_at) == (
        JobStatus.CANCELLED,
        library.clock.now,
        library.clock.now,
    )
    assert stopped.unstarted_question == "What does it protect?"  # kept, never in a turn
    assert stopped.started_at is None  # it never ran: no run to time
    assert not worker(library, service, tmp_path).run_next()  # never claimed
    assert service.history(session.id).turns == ()
    with pytest.raises(NothingToStopError):
        requests(library).stop(session.id)

    again = requests(library).resume(session.id)  # no stop carried over
    assert (again.operation, again.question, again.stop_requested_at) == (ASK, "What does it protect?", None)
    worker(library, service, tmp_path).run_next()
    (turn,) = service.history(session.id).turns
    assert (turn.question, turn.outcome) == ("What does it protect?", Outcome.ANSWERED)


def test_a_running_investigation_stops_between_tool_calls_and_resumes_where_it_stopped(
    library: Library, tmp_path: Path
) -> None:
    accept = requests(library)
    llm = ScriptedLlm(says("", call("c1", "a"), call("c2", "b")), answers("It protects privacy [S1] [S2]."))
    session_id: list[SessionId] = []
    toolbox = StoppingToolbox(lambda: accept.stop(session_id[0]))  # asked while c1 runs, from another process
    service = library.service(llm, toolbox)
    session = service.create(library.collection)
    session_id.append(session.id)
    accept.ask(session.id, "What does it protect?")

    worker(library, service, tmp_path).run_next()

    stopped = latest(library, session.id)
    assert (stopped.status, stopped.stop_requested_at is not None) == (JobStatus.SUCCEEDED, True)  # the work ran
    assert stopped.started_at is not None  # when its run began, as its job recorded it
    conversation = service.conversation(session.id)
    (turn,) = conversation.turns
    assert (turn.state, turn.outcome, turn.reason) == (TurnState.PAUSED, Outcome.STOPPED, PAUSED[Outcome.STOPPED])
    assert toolbox.executed == ["c1"]
    paused = service.progress(session.id, 0).updates[-1]
    assert (paused.kind, paused.outcome) == ("paused", Outcome.STOPPED)

    resumed = accept.resume(session.id)
    assert (resumed.operation, resumed.stop_requested_at, resumed.started_at) == (RESUME, None, None)  # queued: not yet
    worker(library, service, tmp_path).run_next()
    assert latest(library, session.id).started_at is not None  # the resume's own run, timed from its own start

    (resumed_turn,) = service.history(session.id).turns
    assert (resumed_turn.state, resumed_turn.outcome) == (TurnState.FINISHED, Outcome.ANSWERED)
    assert toolbox.executed == ["c1", "c2"]
    assert [m.tool_call_id for m in llm.sent[1] if m.role is Role.TOOL] == ["c1", "c2"]
    assert [j.status for j in jobs(library, session.id)] == [JobStatus.SUCCEEDED, JobStatus.SUCCEEDED]


def test_asking_to_stop_again_changes_nothing_and_with_nothing_running_it_is_refused(library: Library) -> None:
    session = library.service(ScriptedLlm(), FakeToolbox()).create(library.collection)
    accept = requests(library)
    with pytest.raises(NothingToStopError, match="nothing to stop"):
        accept.stop(session.id)
    with pytest.raises(SessionNotFoundError):
        accept.stop(SessionId("nope"))
    accept.ask(session.id, "What does it protect?")
    JobQueue(library.engine).claim_next()  # running
    first = accept.stop(session.id)
    asked_at = library.clock.now

    library.clock.now += timedelta(seconds=5)
    again = accept.stop(session.id)

    assert (first.status, again.status) == (JobStatus.RUNNING, JobStatus.RUNNING)  # stopping
    assert first.stop_requested_at == again.stop_requested_at == asked_at
    assert JobQueue(library.engine).stop_requested(jobs(library, session.id)[0].id)


def test_an_investigation_that_completes_before_its_stop_takes_effect_is_answered(
    library: Library, tmp_path: Path
) -> None:
    accept = requests(library)
    session_id: list[SessionId] = []

    class Answering(ScriptedLlm):
        def chat(self, *args: Any, **kwargs: Any) -> Any:
            accept.stop(session_id[0])  # asked while the model gives its final answer
            return super().chat(*args, **kwargs)

    service = library.service(Answering(answers("It protects privacy.")), FakeToolbox())
    session = service.create(library.collection)
    session_id.append(session.id)
    accept.ask(session.id, "What does it protect?")

    worker(library, service, tmp_path).run_next()

    done = latest(library, session.id)
    assert (done.status, done.stop_requested_at is not None) == (JobStatus.SUCCEEDED, True)
    (turn,) = service.history(session.id).turns
    assert (turn.state, turn.outcome) == (TurnState.FINISHED, Outcome.ANSWERED)
    with pytest.raises(NothingToStopError):
        accept.stop(session.id)  # it finished first
    with pytest.raises(NothingToResumeError):
        accept.resume(session.id)


def test_a_job_cancelled_while_the_worker_claims_it_is_never_run(library: Library, tmp_path: Path) -> None:
    service = library.service(ScriptedLlm(answers("It protects privacy.")), FakeToolbox())
    session = service.create(library.collection)
    accept = requests(library)
    accept.ask(session.id, "What does it protect?")
    claiming = _engine(library)
    stopped: list[bool] = []

    @event.listens_for(claiming, "before_cursor_execute")
    def stop_first(connection: Any, cursor: Any, statement: str, *args: Any) -> None:
        if statement.startswith("UPDATE jobs SET status") and not stopped:  # found queued; not yet marked running
            stopped.append(True)
            accept.stop(session.id)

    assert JobQueue(claiming).claim_next() is None

    assert stopped == [True]
    assert [j.status for j in jobs(library, session.id)] == [JobStatus.CANCELLED]
    assert service.history(session.id).turns == ()
