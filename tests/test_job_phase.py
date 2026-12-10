"""A running investigation's current phase, recorded on its job (transient execution metadata, apart from the
session's log): set as the run begins a model call, a curation or a tool call, cleared as each ends, written only while
the job runs and the run holds the session's lease, and cleared with the job's status when it leaves ``running``
(succeeded, failed, interrupted). Never inferred: nothing is recorded that the harness did not say it was doing."""

from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine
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
    says,
)
from test_investigations import latest, requests, worker
from test_sessions import LEASE, Library

from yada.agent.events import (
    Curated,
    MemoryTurnLog,
    ModelResponded,
    ToolFinished,
    ToolStarted,
    TurnFinished,
)
from yada.agent.harness import Agent, Curating, ModelCalling
from yada.agent.refs import RefChanges, References
from yada.api.sessions_view import investigation_out
from yada.jobs.queue import JobQueue
from yada.jobs.worker import INTERRUPTED
from yada.llm import ToolCall
from yada.models import JobStatus
from yada.repositories.session_repository import SessionRepository
from yada.run_configuration import ModelSelection
from yada.services.session_service import phase_of

SELECTED = ModelSelection("gemma4-31b", "gemma4-31b")


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def claimed(library: Library) -> tuple[Any, str, str]:
    """A session with a question queued, its job claimed (running) and the session's lease taken by a run."""
    service = library.service(ScriptedLlm(answers("x")), FakeToolbox())
    session = service.create(library.collection)
    requests(library).ask(session.id, "Q?", SELECTED)
    job = JobQueue(library.engine).claim_next()
    assert job is not None
    SessionRepository(library.engine).acquire(session.id, "run-1", library.clock.now, library.clock.now + LEASE)
    return session, job.id, "run-1"


def test_a_phase_is_recorded_only_by_the_run_that_holds_the_lease_while_its_job_runs(library: Library) -> None:
    session, job_id, owner = claimed(library)
    sessions, now = SessionRepository(library.engine), library.clock.now

    assert sessions.record_phase(session.id, owner, job_id, "model", None, now)
    phase = latest(library, session.id)
    assert (phase.phase, phase.phase_started_at, phase.phase_detail) == ("model", now, None)
    # Another run (one that lost the lease) records nothing; neither does this one once its lease has expired.
    assert not sessions.record_phase(session.id, "run-2", job_id, "tool", {"action": "read_section"}, now)
    assert not sessions.record_phase(session.id, owner, job_id, "curating", None, now + LEASE + timedelta(seconds=1))
    assert latest(library, session.id).phase == "model"


def test_a_phase_is_cleared_with_the_job_as_it_succeeds_fails_or_is_found_interrupted(library: Library) -> None:
    sessions, queue, now = SessionRepository(library.engine), JobQueue(library.engine), library.clock.now
    for finish in (
        queue.succeed,
        lambda job_id: queue.fail(job_id, "boom"),
        lambda _: queue.fail_interrupted(INTERRUPTED),
    ):
        session, job_id, owner = claimed(library)
        sessions.record_phase(session.id, owner, job_id, "tool", {"action": "search_passages", "query": "q"}, now)
        finish(job_id)
        job = queue.get(job_id)
        assert job.status is not JobStatus.RUNNING
        assert (job.phase, job.phase_started_at, job.phase_detail) == (None, None, None)
        # A run that goes on after losing its job (a worker restarted under it) records nothing more.
        assert not sessions.record_phase(session.id, owner, job_id, "model", None, now)
        sessions.release(session.id, owner)


def test_a_worker_run_records_each_phase_as_it_happens_and_none_once_done(library: Library, tmp_path: Path) -> None:
    seen: list[tuple[str | None, dict[str, Any] | None]] = []
    session_id: list[str] = []

    def phase_now() -> None:
        found = latest(library, session_id[0])
        seen.append((found.phase, found.phase_detail))

    class Watching(ScriptedLlm):
        def chat(self, *args: Any, **kwargs: Any) -> Any:
            phase_now()  # what another process (the API) reads while the model is asked
            return super().chat(*args, **kwargs)

    class WatchingToolbox(FakeToolbox):
        def run(self, *args: Any, **kwargs: Any) -> Any:
            phase_now()
            return super().run(*args, **kwargs)

    llm = Watching(says("", call("c1", "a")), answers("It protects privacy [S1]."))
    service = library.service(llm, WatchingToolbox())
    session = service.create(library.collection)
    session_id.append(session.id)
    requests(library).ask(session.id, "What does it protect?", SELECTED)

    worker(library, service, tmp_path).run_next()

    assert seen == [("model", None), ("tool", {"action": None}), ("model", None)]  # a fake tool: not described
    done = latest(library, session.id)
    assert (done.status, done.phase, done.phase_started_at) == (JobStatus.SUCCEEDED, None, None)
    assert investigation_out(done).phase is None


def test_each_notice_begins_or_ends_a_phase_with_only_curated_facts_of_a_tool() -> None:
    search = ToolCall("c1", "search_collection", {"query": " privacy ", "method": "lexical", "limit": 5})
    note = ToolCall("c2", "create_note", {"text": "the model's own words", "passage": "S1"})
    page = ToolCall("c3", "read_page", {"document": "D1", "page": 4})

    assert phase_of(ModelCalling(1, 100, 0)) == ("model", None)
    assert phase_of(Curating()) == ("curating", None)
    assert phase_of(ToolStarted(search)) == ("tool", {"action": "search_passages", "query": "privacy"})
    assert phase_of(ToolStarted(note)) == ("tool", {"action": "create_note"})  # never a note's text
    assert phase_of(ToolStarted(page)) == ("tool", {"action": "read_page", "page": 4})
    for ends in (ToolFinished("c1", "r", False, RefChanges()), TurnFinished("A.", (), (), None, ())):
        assert phase_of(ends) == (None, None)


def test_the_harness_says_when_it_asks_the_curator_and_records_nothing_for_it() -> None:
    notices: list[Any] = []
    passages = ["a", "b", "c"]
    llm = ScriptedLlm(*(says("", call(f"c{n}", p)) for n, p in enumerate(passages, 1)), answers(), context_tokens=8192)
    agent = Agent(
        llm,
        SizedToolbox(**dict.fromkeys(passages, MEDIUM)),
        SMALL,
        curator=FakeCurator(every_entry),
        observer=notices.append,
    )
    log = MemoryTurnLog()

    agent.run(log, References(), "What does the paper find?")

    curating = next(i for i, n in enumerate(notices) if isinstance(n, Curating))
    assert isinstance(next(n for n in notices[curating:] if isinstance(n, Curated | ModelResponded)), Curated)
    assert not any(isinstance(event, Curating) for event in log.events())  # not in the log: replay is unchanged
