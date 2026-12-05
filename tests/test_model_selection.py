"""Models chosen per turn (product decision of 2026-12-05): a selection names the investigator's and the curator's
profiles; it is checked when the question is accepted, carried by its job, resolved once as the run begins, and the
run is built with, and records, exactly what it resolved to. Without a selection, the settings' models, as before."""

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine
from test_agent import FakeToolbox, ScriptedLlm, answers
from test_investigations import _engine, jobs, requests, worker
from test_sessions import LEASE, Library

from yada.agent import create_agent
from yada.agent.curation import OllamaCurator
from yada.agent.harness import Agent, AgentLimits, Observer
from yada.executor import ASK, job_selection
from yada.ids import CollectionId
from yada.models import JobStatus
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.session_repository import SessionRepository
from yada.run_configuration import (
    ModelSelection,
    ResolvedModels,
    RunConfiguration,
    SelectionError,
    resolve_selection,
    resolve_settings,
)
from yada.services.session_service import SessionService
from yada.settings import Settings

SETTINGS = Settings(_env_file=None)
QWEN_WITH_GEMMA = ModelSelection("qwen3.8-27b", "gemma4-31b")


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


# --- resolving ---------------------------------------------------------------------------------


def test_a_selection_resolves_to_its_investigator_and_its_curators_table() -> None:
    models = resolve_selection(QWEN_WITH_GEMMA, SETTINGS)

    assert (models.investigator.name, models.investigator_profile) == ("qwen3.8:27b", "qwen3.8-27b")
    assert (models.curator.name, models.curator_profile) == ("gemma4:31b", "gemma4-31b")
    assert RunConfiguration.of(models).curator["source"] == "profile"


@pytest.mark.parametrize(
    ("selection", "message"),
    [
        (ModelSelection("no-such-model", "gemma4-31b"), "model profile 'no-such-model' not found"),
        (ModelSelection("gemma4-31b", "no-such-curator"), "model profile 'no-such-curator' not found"),
        (ModelSelection("gemma4-31b", "qwen3.8-27b"), "'qwen3.8-27b' cannot curate: it declares no curator table"),
    ],
    ids=["unknown-investigator", "unknown-curator", "curator-that-does-not-curate"],
)
def test_a_selection_that_cannot_be_used_is_refused_with_why(selection: ModelSelection, message: str) -> None:
    with pytest.raises(SelectionError, match=message):
        resolve_selection(selection, SETTINGS)


def test_the_agent_is_built_from_the_resolved_models(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YADA_DATA_DIR", str(tmp_path))
    models = resolve_selection(QWEN_WITH_GEMMA, Settings(_env_file=None))

    agent = create_agent(Settings(_env_file=None), CollectionId("c" * 21), models=models)

    curator = agent._curator
    assert agent._llm.model().name == "qwen3.8:27b"
    assert isinstance(curator, OllamaCurator)
    assert (curator.model, curator.options) == ("gemma4:31b", models.curator.options())


# --- a run --------------------------------------------------------------------------------------


def selecting_service(library: Library, llm: Any, resolve: Any, built: list[Any]) -> SessionService:
    engine = _engine(library)

    def agents(collection_id: CollectionId, observer: Observer, models: ResolvedModels | None) -> Agent:
        built.append(models)
        return Agent(llm, FakeToolbox(), AgentLimits(), observer)

    return SessionService(
        SessionRepository(engine), CollectionRepository(engine), agents, LEASE, clock=library.clock, resolve=resolve
    )


def test_a_run_is_built_with_and_records_what_its_selection_resolved_to_once(library: Library) -> None:
    resolved: list[ResolvedModels] = []
    built: list[Any] = []

    def resolve(selection: ModelSelection | None) -> ResolvedModels:
        models = resolve_selection(selection, SETTINGS) if selection else resolve_settings(SETTINGS)
        resolved.append(models)
        return models

    service = selecting_service(library, ScriptedLlm(answers()), resolve, built)
    session = service.create(library.collection)

    service.ask(session.id, "What is in it?", selection=QWEN_WITH_GEMMA)

    (models,) = resolved  # resolved once
    assert built == [models]  # the agent is built from that very resolution
    (run,) = SessionRepository(library.engine).runs(session.id)
    configured = RunConfiguration.of(models)
    assert (run.investigator, run.curator) == (configured.investigator, configured.curator)
    assert run.investigator["profile"] == "qwen3.8-27b" and run.curator["profile"] == "gemma4-31b"


def test_a_selection_that_no_longer_resolves_records_no_run_and_no_event(library: Library) -> None:
    def gone(selection: ModelSelection | None) -> ResolvedModels:
        raise SelectionError("model profile 'qwen3.8-27b' not found")

    service = selecting_service(library, ScriptedLlm(answers()), gone, [])
    session = service.create(library.collection)

    with pytest.raises(SelectionError):
        service.ask(session.id, "What is in it?", selection=QWEN_WITH_GEMMA)

    repository = SessionRepository(library.engine)
    assert repository.runs(session.id) == [] and repository.events(session.id) == []


# --- accepting, and the job ----------------------------------------------------------------------


def unconfigured() -> None:
    raise AssertionError("the settings are not consulted for a selection")


def test_a_selection_is_checked_and_carried_by_the_job_with_no_model_configured(library: Library) -> None:
    session = library.service(ScriptedLlm(), FakeToolbox()).create(library.collection)
    accepting = requests(library, unconfigured)
    accepting._check_selection = lambda selection: resolve_selection(selection, SETTINGS)

    accepting.ask(session.id, "What is in it?", QWEN_WITH_GEMMA)

    (job,) = jobs(library, session.id)
    assert job.input == {
        "question": "What is in it?",
        "turn": 1,
        "investigator": "qwen3.8-27b",
        "curator": "gemma4-31b",
    }
    assert job_selection(job.input) == QWEN_WITH_GEMMA


def test_a_selection_that_cannot_be_used_is_refused_and_nothing_is_queued(library: Library) -> None:
    session = library.service(ScriptedLlm(), FakeToolbox()).create(library.collection)
    accepting = requests(library, unconfigured)
    accepting._check_selection = lambda selection: resolve_selection(selection, SETTINGS)

    with pytest.raises(SelectionError, match="cannot curate"):
        accepting.ask(session.id, "What is in it?", ModelSelection("gemma4-31b", "qwen3.8-27b"))

    assert jobs(library, session.id) == []


def test_without_a_selection_the_settings_are_checked_and_the_job_names_no_models(library: Library) -> None:
    session = library.service(ScriptedLlm(), FakeToolbox()).create(library.collection)
    checked: list[str] = []

    requests(library, lambda: checked.append("settings")).ask(session.id, "What is in it?")

    (job,) = jobs(library, session.id)
    assert checked == ["settings"] and job.input == {"question": "What is in it?", "turn": 1}
    assert job_selection(job.input) is None


def test_the_worker_runs_a_question_with_its_jobs_selection(library: Library, tmp_path: Path) -> None:
    built: list[Any] = []
    service = selecting_service(
        library,
        ScriptedLlm(answers()),
        lambda selection: resolve_selection(selection, SETTINGS) if selection else resolve_settings(SETTINGS),
        built,
    )
    session = service.create(library.collection)
    requests(library).ask(session.id, "What is in it?", QWEN_WITH_GEMMA)

    worker(library, service, tmp_path).run_next()

    (models,) = built
    assert models.investigator_profile == "qwen3.8-27b" and models.curator_profile == "gemma4-31b"
    assert [j.status for j in jobs(library, session.id)] == [JobStatus.SUCCEEDED]


def test_a_question_that_never_started_is_asked_again_with_its_selection(library: Library, tmp_path: Path) -> None:
    def unavailable(selection: ModelSelection | None) -> ResolvedModels:
        raise SelectionError("model profile 'qwen3.8-27b' not found")

    failing = selecting_service(library, ScriptedLlm(), unavailable, [])
    session = failing.create(library.collection)
    requests(library).ask(session.id, "What is in it?", QWEN_WITH_GEMMA)
    worker(library, failing, tmp_path).run_next()  # fails before its turn begins

    again = requests(library).resume(session.id)

    assert (again.operation, again.question) == (ASK, "What is in it?")
    assert job_selection(jobs(library, session.id)[-1].input) == QWEN_WITH_GEMMA
