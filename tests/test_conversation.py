"""A session's conversation, as a person reads it: derived from its log, with each answer's sources described from
the content they cite and what the investigation did told in words, never its reasoning, the model's responses, a
tool's raw arguments or its results. The LLM is scripted and the toolbox fake, as in ``test_sessions``.
"""

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine
from test_agent import DOC, FakeToolbox, ScriptedLlm, answers, call, says
from test_sessions import Library

from yada.agent.conversation import INTERRUPTED, PAUSED, conversation
from yada.agent.events import Outcome, Retrying, ToolFinished, ToolStarted, TurnEvent, TurnStarted
from yada.agent.final import Validation
from yada.agent.harness import AgentLimits
from yada.agent.history import Turn, TurnState
from yada.agent.refs import Entity, Ref, RefChanges, References, RefKind
from yada.ids import SessionId
from yada.llm import ToolCall
from yada.repositories.session_repository import SessionRepository
from yada.services.session_service import SessionUnreadableError

SECRET = "SECRET"
"""Written into the model's reasoning, its responses and the tools' results: it must never reach the conversation."""


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def test_an_answered_turn_is_its_question_answer_described_sources_and_activity_and_nothing_internal(
    library: Library,
) -> None:
    service = library.service(
        ScriptedLlm(
            says(f"{SECRET} thinking aloud", call("c1", "a"), reasoning=f"{SECRET} reasoning"),
            answers("It protects privacy [S1]."),
        ),
        FakeToolbox(text=f"{SECRET} tool result"),
    )
    session = service.create(library.collection)
    service.ask(session.id, "What does the act protect?")

    read = service.conversation(session.id)

    (turn,) = read.turns
    assert (turn.number, turn.question, turn.state, turn.outcome, turn.reason) == (
        1,
        "What does the act protect?",
        TurnState.FINISHED,
        Outcome.ANSWERED,
        None,
    )
    assert (turn.answer, turn.citations, turn.validation, turn.warnings) == (
        "It protects privacy [S1].",
        ("S1",),
        Validation.VALID,
        (),
    )
    (source,) = turn.sources
    assert (source.key, source.entity, source.id, source.available) == ("S1", Entity.BLOCK, "block-a", True)
    assert (source.document_id, source.document_name, source.block_ids, source.pages, source.section) == (
        DOC,
        "paper.pdf",
        ("block-a",),
        (4,),  # its page, numbered from 1
        "Results",
    )
    # Not one of this version's tools: told by the name it was recorded under.
    assert [(a.kind, a.text, a.failed) for a in turn.activity] == [("tool", "Used lookup.", False)]
    assert SECRET not in repr(read)
    assert read.summary.session.id == session.id and read.summary.collection_name == "Research"


def test_a_paused_turn_says_why_and_an_interrupted_one_that_it_stopped(library: Library) -> None:
    paused = library.service(ScriptedLlm(says("", call("c1", "a"))), FakeToolbox(), limits=AgentLimits(max_steps=1))
    session = paused.create(library.collection)
    paused.ask(session.id, "First?")
    interrupted = library.service(ScriptedLlm(says("", call("c2", "b"))), FakeToolbox(fail_on="b"))
    other = interrupted.create(library.collection)
    with pytest.raises(KeyboardInterrupt):  # stopped in a tool call, before its result was recorded
        interrupted.ask(other.id, "Second?")

    (stepped,) = paused.conversation(session.id).turns
    (stopped,) = interrupted.conversation(other.id).turns

    assert (stepped.state, stepped.outcome, stepped.reason) == (
        TurnState.PAUSED,
        Outcome.STEP_LIMIT,
        PAUSED[Outcome.STEP_LIMIT],
    )
    assert (stopped.state, stopped.outcome, stopped.reason) == (TurnState.INTERRUPTED, None, INTERRUPTED)
    assert stopped.activity == ()  # its tool call never completed
    assert stepped.answer is None and stepped.sources == ()


def test_a_source_whose_content_is_gone_is_kept_marked_unavailable(library: Library) -> None:
    service = library.service(ScriptedLlm(says("", call("c1", "a")), answers("Privacy [S1].")), FakeToolbox())
    session = service.create(library.collection)
    service.ask(session.id, "What does it protect?")
    gone = library.service(ScriptedLlm(), FakeToolbox(gone={"S1"}))  # its document deleted since

    (turn,) = gone.conversation(session.id).turns

    (source,) = turn.sources
    assert (source.key, source.entity, source.id, source.available) == ("S1", Entity.BLOCK, "block-a", False)
    assert (source.document_id, source.document_name, source.pages, source.section) == (None, None, (), None)
    assert (turn.citations, turn.validation) == (("S1",), Validation.VALID)  # as it was when the answer was given


def test_what_the_investigation_did_is_told_in_words_with_queries_and_names_only() -> None:
    refs = References()
    refs.apply(
        RefChanges(
            (
                Ref("D1", RefKind.DOCUMENT, Entity.DOCUMENT, DOC),
                Ref("H1", RefKind.SECTION, Entity.BLOCK, "section-1"),
            )
        )
    )
    calls: list[tuple[str, dict[str, Any]]] = [
        ("search_collection", {"query": " privacy law ", "method": "semantic", "scope": "D1", "limit": 5}),
        ("search_sections", {"query": "rights"}),
        ("list_documents", {}),
        ("read_document_info", {"document": "D1"}),
        ("list_sections", {"scope": "D1"}),
        ("list_feus", {"scope": "H1"}),
        ("read_section", {"section": "H1", "chars": 6000}),
        ("read_page", {"document": "D1", "page": 3}),
        ("create_note", {"text": f"{SECRET} the model's note"}),
        ("search_notes", {"query": f"{SECRET} its own words"}),
        ("list_events", {}),
        ("search_passages", {"query": "an earlier version's tool"}),
        ("read_section", {"section": "H9"}),  # a key never shown
        ("summarise", {"text": "a tool made up"}),
    ]
    events: list[TurnEvent] = [TurnStarted("Q?", "Research", RefChanges())]
    for number, (name, arguments) in enumerate(calls):
        events += [
            ToolStarted(ToolCall(f"c{number}", name, arguments)),
            ToolFinished(
                f"c{number}", f"{SECRET} result", name in ("read_section", "summarise") and number > 7, RefChanges()
            ),
        ]
    events.append(Retrying(f"{SECRET} instruction"))

    (turn,) = conversation([Turn(1, tuple(events))], refs, FakeToolbox().describe)

    assert [a.text for a in turn.activity] == [
        "Searched the collection for “privacy law” in paper.pdf.",
        "Searched section titles for “rights”.",
        "Listed the collection's documents.",
        "Looked up paper.pdf.",
        "Looked at the sections of paper.pdf.",
        "Looked through Results.",
        "Read Results.",
        "Read page 3 of paper.pdf.",
        "Made a note.",
        "Reviewed its notes.",
        "Looked back at its analysis.",
        "Used search_passages.",  # an earlier version's tool, by the name it was recorded under
        "Read a section.",
        "Tried a tool it does not have.",
        "A response could not be used: the model was asked again.",
    ]
    # Completed by event 2, begun by event 1 (positions from 0).
    assert (turn.activity[0].position, turn.activity[0].kind, turn.activity[0].started) == (2, "tool", 1)
    # Only the step whose text names its tool gives the name apart; the others tell what the tool did instead.
    assert [a.tool for a in turn.activity if a.tool] == ["search_passages"]
    assert [a.failed for a in turn.activity][-4:] == [False, True, True, False]
    assert SECRET not in repr(turn)


def test_a_log_this_version_cannot_read_is_refused_and_kept(library: Library) -> None:
    service = library.service(ScriptedLlm(), FakeToolbox())
    session = service.create(library.collection)
    old = {"type": "TurnStarted", "question": "Q?", "documents": "Research", "changes": {"refs": [{"key": "S1"}]}}
    with sqlite3.connect(library.engine.url.database or "") as connection:  # a key from before keys had entities
        connection.execute(
            "insert into session_events (session_id, position, turn, kind, payload, created_at)"
            " values (?, 0, 1, 'TurnStarted', ?, '2026-11-24')",
            (session.id, json.dumps(old)),
        )

    with pytest.raises(SessionUnreadableError, match="recorded by an earlier version of YADA"):
        service.conversation(session.id)

    with sqlite3.connect(library.engine.url.database or "") as connection:  # kept as it was
        assert connection.execute("select payload from session_events").fetchone() == (json.dumps(old),)
    assert service.summary(SessionId(session.id)).session.id == session.id  # its summary still reads
    assert SessionRepository(library.engine).get(session.id).title == "Session 1"


def test_each_conversation_read_describes_with_a_new_toolbox_over_shared_services(engine: Engine) -> None:
    from yada.agent import toolboxes
    from yada.ids import CollectionId
    from yada.settings import Settings

    make = toolboxes(Settings(_env_file=None, database_url=str(engine.url)))

    first, second = make(CollectionId("c")), make(CollectionId("c"))

    assert first is not second
    assert first._outlines == {} and second._outlines is not first._outlines  # nothing cached outlives a read
    assert first._navigation is second._navigation  # the services, made once, read the database on every call
