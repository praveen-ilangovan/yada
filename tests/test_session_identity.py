"""What sessions are called and when they were active: numbers (in creation order, never reused), titles (``Session N``,
a person's title, a generated one only while still ``Session N``), activity (creation, and accepted questions and
resumes, by which sessions are listed), and the migration that gives existing sessions all of these.

The LLM is scripted, as in ``test_sessions``.
"""

import os
import sqlite3
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine
from test_agent import FakeToolbox, ScriptedLlm, answers, call, says
from test_sessions import Library

from yada.agent.events import Outcome
from yada.agent.harness import AgentLimits
from yada.database import create_db_engine
from yada.ids import SessionId
from yada.models import TitleSource
from yada.pagination import PageRequest
from yada.repositories.session_repository import SessionNotFoundError, SessionRepository
from yada.services.session_service import InvalidSessionTitleError, SessionService, UnfinishedTurnError
from yada.settings import PROJECT_ROOT, Settings


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def idle(library: Library) -> SessionService:
    """A service whose model is never asked."""
    return library.service(ScriptedLlm(), FakeToolbox())


# --- numbers and titles ----------------------------------------------------------------------


def test_sessions_are_numbered_in_creation_order_and_titled_from_their_number(library: Library) -> None:
    service = idle(library)

    created = [service.create(library.collection) for _ in range(3)]

    assert [(s.number, s.title, s.title_source) for s in created] == [
        (1, "Session 1", TitleSource.SEQUENTIAL),
        (2, "Session 2", TitleSource.SEQUENTIAL),
        (3, "Session 3", TitleSource.SEQUENTIAL),
    ]


def test_a_deleted_sessions_number_is_never_given_again(library: Library) -> None:
    service = idle(library)
    repository = SessionRepository(library.engine)
    first, second = service.create(library.collection), service.create(library.collection)

    repository.delete(second.id, library.clock.now)  # the latest: its number is not taken back
    third = service.create(library.collection)
    repository.delete(first.id, library.clock.now)
    repository.delete(third.id, library.clock.now)  # every session gone
    fourth = service.create(library.collection)

    assert (third.number, fourth.number) == (3, 4)
    with pytest.raises(SessionNotFoundError):
        repository.delete(second.id, library.clock.now)


def test_sessions_created_at_the_same_time_never_share_a_number(library: Library) -> None:
    numbers: list[int] = []

    def create() -> None:
        numbers.append(idle(library).create(library.collection).number)  # each its own engine, as processes would

    threads = [threading.Thread(target=create) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(numbers) == list(range(1, 9))


def test_a_person_renames_a_session_by_the_rule_for_names(library: Library) -> None:
    service = idle(library)
    session = service.create(library.collection)
    other = service.create(library.collection)

    renamed = service.rename(session.id, "  Privacy questions  ")
    service.rename(other.id, "Privacy questions")  # titles may repeat

    assert (renamed.session.title, renamed.session.title_source) == ("Privacy questions", TitleSource.MANUAL)
    for title in ("   ", "ab", "x" * 101):
        with pytest.raises(InvalidSessionTitleError):
            service.rename(session.id, title)
    assert service.rename(session.id, "x" * 100).session.title == "x" * 100
    with pytest.raises(SessionNotFoundError):
        service.rename(SessionId("nope"), "A title")


def test_a_generated_title_replaces_only_session_n_and_never_a_persons(library: Library) -> None:
    service = idle(library)
    session, renamed_first, renamed_after = (service.create(library.collection) for _ in range(3))
    repository = SessionRepository(library.engine)

    assert service.retitle(session.id, "  Privacy law  ") is True
    service.rename(renamed_first.id, "Mine")
    assert service.retitle(renamed_first.id, "Generated") is False  # a person's title, given before: kept
    assert service.retitle(renamed_after.id, "Generated") is True
    service.rename(renamed_after.id, "Mine after")  # given after: it wins

    assert [
        (s.title, s.title_source) for s in map(repository.get, (session.id, renamed_first.id, renamed_after.id))
    ] == [
        ("Privacy law", TitleSource.GENERATED),
        ("Mine", TitleSource.MANUAL),
        ("Mine after", TitleSource.MANUAL),
    ]
    assert service.retitle(session.id, "Another") is False  # only Session N is replaced
    with pytest.raises(InvalidSessionTitleError):
        service.retitle(service.create(library.collection).id, "ab")  # generated titles follow the rule too
    with pytest.raises(SessionNotFoundError):
        service.retitle(SessionId("nope"), "A title")


# --- activity and listing -----------------------------------------------------------------------


def test_creation_and_accepted_questions_and_resumes_are_activity_and_nothing_else_is(library: Library) -> None:
    service = library.service(  # one model call per run: the question pauses, the resume answers
        ScriptedLlm(says("", call("c1", "a")), answers("It protects privacy [S1].")),
        FakeToolbox(),
        limits=AgentLimits(max_steps=1),
    )
    repository = SessionRepository(library.engine)
    session = service.create(library.collection)
    assert repository.get(session.id).last_active_at == library.clock.now  # created

    library.clock.now += timedelta(minutes=1)
    assert service.ask(session.id, "What does it protect?").result.outcome is Outcome.STEP_LIMIT
    asked = library.clock.now
    library.clock.now += timedelta(minutes=1)
    service.history(session.id)  # reading it
    service.rename(session.id, "Privacy")  # renaming it
    with pytest.raises(UnfinishedTurnError):  # a refused request
        service.ask(session.id, "Another question?")
    assert repository.get(session.id).last_active_at == asked

    library.clock.now += timedelta(minutes=1)
    assert service.resume(session.id).result.outcome is Outcome.ANSWERED
    assert repository.get(session.id).last_active_at == library.clock.now  # the accepted resume


def test_a_request_accepted_before_records_no_activity_when_it_runs(library: Library) -> None:
    service = library.service(ScriptedLlm(answers("It protects privacy.")), FakeToolbox())
    session = service.create(library.collection)
    library.clock.now += timedelta(minutes=5)

    service.ask(session.id, "What does it protect?", record_activity=False)  # as a queued job will

    assert SessionRepository(library.engine).get(session.id).last_active_at == library.clock.now - timedelta(minutes=5)


def test_sessions_are_listed_most_recently_active_first(library: Library) -> None:
    service = library.service(ScriptedLlm(answers("Privacy.")), FakeToolbox())
    first, second, third = (service.create(library.collection) for _ in range(3))
    for session in (first, second, third):
        library.clock.now += timedelta(seconds=1)
        SessionRepository(library.engine).record_activity(session.id, library.clock.now)
    library.clock.now += timedelta(seconds=1)
    service.ask(first.id, "What does it protect?")  # the most recently active now

    page = service.sessions(PageRequest(offset=0, limit=2))
    rest = service.sessions(PageRequest(offset=2, limit=2))

    assert [s.session.id for s in page.items + rest.items] == [first.id, third.id, second.id]
    assert (page.total, rest.total) == (3, 3)


def test_deleting_a_session_removes_its_log_but_never_its_collection(library: Library) -> None:
    service = library.service(ScriptedLlm(answers("Privacy.")), FakeToolbox())
    session = service.create(library.collection)
    service.ask(session.id, "What does it protect?")
    repository = SessionRepository(library.engine)

    repository.delete(session.id, library.clock.now)

    assert library.collections.get(library.collection).id == library.collection
    assert SessionRepository(library.engine).events(session.id) == []


# --- existing sessions --------------------------------------------------------------------------


def test_existing_sessions_are_numbered_titled_and_given_their_last_activity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    database = tmp_path / "yada.db"
    url = f"sqlite:///{database}"
    monkeypatch.setenv("YADA_DATABASE_URL", url)
    config = Config(PROJECT_ROOT / "alembic.ini")
    command.upgrade(config, "92e8b0c7863d")  # before sessions had numbers
    with sqlite3.connect(database) as connection:
        connection.execute("insert into collections (id, name, created_at) values ('c', 'Research', '2026-11-20')")
        for session_id, created in (("b", "2026-11-24 10:00:00"), ("a", "2026-11-24 09:00:00"), ("c", "2026-11-25")):
            connection.execute(
                "insert into sessions (id, collection_id, created_at) values (?, 'c', ?)", (session_id, created)
            )
        for position, at in enumerate(("2026-11-24 09:05:00", "2026-11-26 08:00:00")):  # a's last event: the latest
            connection.execute(
                "insert into session_events (session_id, position, turn, kind, payload, created_at)"
                " values ('a', ?, 1, 'TurnStarted', '{}', ?)",
                (position, at),
            )

    command.upgrade(config, "head")

    engine = create_db_engine(Settings(_env_file=None, database_url=url))
    repository = SessionRepository(engine)
    summary = [
        (s.id, s.number, s.title, s.title_source, s.last_active_at.isoformat())
        for s, _ in repository.page(PageRequest()).items
    ]
    assert summary == [  # most recently active first
        ("a", 1, "Session 1", TitleSource.SEQUENTIAL, "2026-11-26T08:00:00+00:00"),  # its last event
        ("c", 3, "Session 3", TitleSource.SEQUENTIAL, "2026-11-25T00:00:00+00:00"),  # no events: its creation
        ("b", 2, "Session 2", TitleSource.SEQUENTIAL, "2026-11-24T10:00:00+00:00"),
    ]
    assert repository.create(repository.get(SessionId("a")).collection_id, _utc("2026-12-03")).number == 4
    assert [kind for _, kind in _events(database, "a")] == ["TurnStarted", "TurnStarted"]  # every event kept
    engine.dispose()


def _events(database: Path, session_id: str) -> list[tuple[int, str]]:
    """Session ``session_id``'s events as stored: position and kind."""
    with sqlite3.connect(database) as connection:
        return connection.execute(
            "select position, kind from session_events where session_id = ? order by position", (session_id,)
        ).fetchall()


def _utc(day: str) -> datetime:
    return datetime.fromisoformat(day).replace(tzinfo=UTC)
