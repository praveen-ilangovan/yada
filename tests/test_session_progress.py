"""Following a session's investigation from a cursor (``SessionService.progress``): each update once, in order, at its
event's position, in the conversation's words; nothing read when nothing is new; a log this version cannot read refused
as the conversation refuses it. Logs are recorded event by event, as a running turn records them.
"""

import json
import sqlite3
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine
from test_agent import DOC, FakeToolbox, ScriptedLlm
from test_sessions import Library

from yada.agent.conversation import PAUSED
from yada.agent.events import (
    Outcome,
    ToolFinished,
    ToolStarted,
    TurnEvent,
    TurnFinished,
    TurnPaused,
    TurnStarted,
)
from yada.agent.final import Validation
from yada.agent.refs import Entity, Ref, RefChanges, RefKind
from yada.ids import SessionId
from yada.llm import ToolCall
from yada.repositories.session_repository import SessionNotFoundError, SessionRepository
from yada.services.session_service import InvalidCursorError, SessionService, SessionUnreadableError

DOCUMENT_KEY = RefChanges((Ref("D1", RefKind.DOCUMENT, Entity.DOCUMENT, DOC),))

LOG: list[tuple[int, TurnEvent]] = [  # two turns: the second uses a key the first assigned
    (1, TurnStarted("What is it about?", "Research", DOCUMENT_KEY)),
    (1, ToolStarted(ToolCall("c1", "list_documents", {}))),
    (1, ToolFinished("c1", "the documents", False, RefChanges())),
    (1, TurnPaused(Outcome.STEP_LIMIT)),
    (2, TurnStarted("And its date?", "Research", RefChanges())),
    (2, ToolStarted(ToolCall("c2", "read_document_info", {"document": "D1"}))),
    (2, ToolFinished("c2", "its info", False, RefChanges())),
    (2, TurnFinished("It is from 2024.", (), (), Validation.VALID, ())),
]


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def service(library: Library) -> SessionService:
    return library.service(ScriptedLlm(), FakeToolbox())


def record(library: Library, session_id: SessionId, events: list[tuple[int, TurnEvent]]) -> None:
    """Append ``events`` to the session's log, as a run holding its lease does."""
    repository = SessionRepository(library.engine)
    now = library.clock.now
    repository.acquire(session_id, "run", now, now + timedelta(seconds=30))
    for turn, event in events:
        repository.append(session_id, "run", turn, event, now, now + timedelta(seconds=30))
    repository.release(session_id, "run")


def told(progress_updates: tuple[object, ...]) -> list[tuple[object, ...]]:
    return [
        (u.position, u.turn, u.kind, u.question, u.activity.text if u.activity else None, u.outcome, u.reason)  # type: ignore[attr-defined]
        for u in progress_updates
    ]


def test_updates_are_the_logs_question_activity_and_ends_each_at_its_events_position(library: Library) -> None:
    sessions = service(library)
    session = sessions.create(library.collection)
    record(library, session.id, LOG)

    progress = sessions.progress(session.id, 0, readable=True)

    assert progress.cursor == len(LOG)
    assert told(progress.updates) == [
        (0, 1, "started", "What is it about?", None, None, None),
        (2, 1, "activity", None, "Listed the collection's documents.", None, None),
        (3, 1, "paused", None, None, Outcome.STEP_LIMIT, PAUSED[Outcome.STEP_LIMIT]),
        (4, 2, "started", "And its date?", None, None, None),
        (6, 2, "activity", None, "Looked up paper.pdf.", None, None),  # named by a key from turn 1
        (7, 2, "finished", None, None, Outcome.ANSWERED, None),
    ]
    conversation = sessions.conversation(session.id)
    assert conversation.cursor == len(LOG)
    assert [u.activity for u in progress.updates if u.activity] == [a for t in conversation.turns for a in t.activity]


def test_a_reader_following_the_log_as_it_grows_gets_every_update_once(library: Library) -> None:
    sessions = service(library)
    whole = sessions.create(library.collection)
    record(library, whole.id, LOG)
    expected = told(sessions.progress(whole.id, 0, readable=True).updates)
    followed = sessions.create(library.collection)

    seen: list[tuple[object, ...]] = []
    cursor = sessions.conversation(followed.id).cursor  # nothing yet
    for event in LOG:  # an event recorded, then a poll; and a poll with nothing new
        record(library, followed.id, [event])
        for _ in range(2):
            progress = sessions.progress(followed.id, cursor, readable=True)
            seen += told(progress.updates)
            cursor = progress.cursor

    assert seen == expected
    assert cursor == len(LOG)


def test_from_a_cursor_within_a_turn_only_later_updates_come_and_a_tool_call_is_paired_with_its_start(
    library: Library,
) -> None:
    sessions = service(library)
    session = sessions.create(library.collection)
    record(library, session.id, LOG)

    for readable in (True, False):
        progress = sessions.progress(session.id, 6, readable=readable)  # its call (5) is before the cursor

        assert [(u.position, u.kind) for u in progress.updates] == [(6, "activity"), (7, "finished")]
        assert progress.updates[0].activity is not None and progress.updates[0].activity.text == "Looked up paper.pdf."


def test_with_nothing_new_no_event_is_read(library: Library, monkeypatch: pytest.MonkeyPatch) -> None:
    sessions = service(library)
    session = sessions.create(library.collection)
    record(library, session.id, LOG)
    read: list[object] = []

    def counted(payload: object) -> TurnEvent:
        read.append(payload)
        raise AssertionError("an event was read")

    monkeypatch.setattr("yada.repositories.session_repository.from_json", counted)

    progress = sessions.progress(session.id, len(LOG), readable=True)

    assert (progress.cursor, progress.updates, read) == (len(LOG), (), [])


def test_a_cursor_outside_the_log_or_an_unknown_session_is_refused(library: Library) -> None:
    sessions = service(library)
    session = sessions.create(library.collection)
    record(library, session.id, LOG[:2])

    for readable in (True, False):
        for cursor in (-1, 3):
            with pytest.raises(InvalidCursorError, match="not in session"):
                sessions.progress(session.id, cursor, readable=readable)
        with pytest.raises(SessionNotFoundError):
            sessions.progress(SessionId("nope"), 0, readable=readable)
    assert sessions.progress(service(library).create(library.collection).id, 0, readable=True).updates == ()


def test_a_log_this_version_cannot_read_is_refused_from_any_cursor_unless_it_runs(library: Library) -> None:
    sessions = service(library)
    session = sessions.create(library.collection)
    old = {"type": "turn_started", "question": "Q?", "documents": "R", "changes": {"refs": [{"key": "S1"}]}}
    with sqlite3.connect(library.engine.url.database or "") as connection:  # a key from before keys had entities
        connection.execute(
            "insert into session_events (session_id, position, turn, kind, payload, created_at)"
            " values (?, 0, 1, 'turn_started', ?, '2026-11-24')",
            (session.id, json.dumps(old)),
        )

    for cursor in (0, 1):  # also with nothing new: the same answer as the conversation's
        with pytest.raises(SessionUnreadableError, match="recorded by an earlier version of YADA"):
            sessions.progress(session.id, cursor)  # by default, the log is validated
