"""Which collections a session can investigate: those with documents (every member is ready: only ready documents
join). A session is created only for one, and asked or resumed only while it still has documents; once emptied, its
sessions stay readable. The LLM is scripted, as in ``test_sessions``.
"""

from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine
from test_agent import FakeToolbox, ScriptedLlm, answers, call, says
from test_sessions import Library

from yada.agent.events import Outcome
from yada.agent.harness import AgentLimits
from yada.pagination import PageRequest
from yada.repositories.session_repository import SessionRepository
from yada.services.session_service import CollectionNotEligibleError


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def test_a_session_is_not_created_for_a_collection_without_documents(library: Library) -> None:
    service = library.service(ScriptedLlm(), FakeToolbox())
    empty = library.collections.create("Empty", []).id

    with pytest.raises(CollectionNotEligibleError, match="'Empty' has no documents: add documents to it"):
        service.create(empty)

    assert service.sessions(PageRequest()).total == 0
    assert service.create(library.collection).number == 1  # no number was taken by the refused one


def test_once_its_collection_is_emptied_a_session_is_not_asked_or_resumed_but_stays_readable(
    library: Library,
) -> None:
    service = library.service(  # one model call per run: the question pauses
        ScriptedLlm(says("", call("c1", "a")), answers("It protects privacy [S1].")),
        FakeToolbox(),
        limits=AgentLimits(max_steps=1),
    )
    session = service.create(library.collection)
    assert service.ask(session.id, "What does it protect?").result.outcome is Outcome.STEP_LIMIT
    events_before = SessionRepository(library.engine).events(session.id)
    active_before = SessionRepository(library.engine).get(session.id).last_active_at
    (document,) = library.collections.documents(library.collection)
    library.collections.remove_documents(library.collection, [document.id])
    library.clock.now += timedelta(minutes=1)

    with pytest.raises(CollectionNotEligibleError):
        service.resume(session.id)
    with pytest.raises(CollectionNotEligibleError):
        service.ask(session.id, "Another question?")

    history = service.history(session.id)  # still readable, as it was
    assert [(turn.question, turn.outcome) for turn in history.turns] == [("What does it protect?", Outcome.STEP_LIMIT)]
    assert SessionRepository(library.engine).events(session.id) == events_before  # nothing recorded
    assert SessionRepository(library.engine).get(session.id).last_active_at == active_before  # refused: no activity

    library.collections.add_documents(library.collection, [document.id])  # documents again: it continues
    assert service.resume(session.id).result.outcome is Outcome.ANSWERED
