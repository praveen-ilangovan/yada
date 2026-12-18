"""Each run of a session's turn records the configuration it was built with (``session_runs``), apart from the event
log: the log, the keys (``E#``) and the context the model is sent are exactly what they are without it (product
decision of 2026-12-05)."""

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, event
from test_agent import FakeToolbox, ScriptedLlm, answers, call, says
from test_sessions import LEASE, Library

from yada.agent.events import Curated, CurationFailed, from_json, to_json
from yada.agent.harness import Agent, AgentLimits, Observer
from yada.ids import CollectionId, SessionId
from yada.llm import LlmError
from yada.model_profile import ModelProfile, load_model_profile
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.session_repository import SessionRepository
from yada.run_configuration import (
    CURATOR_SAMPLING,
    ModelSelection,
    ResolvedModels,
    RunConfiguration,
    curator_snapshot,
    execution_configuration,
    investigator_snapshot,
    resolve_selection,
    resolve_settings,
    resolve_snapshot,
    settings_configuration,
)
from yada.services.session_service import SessionService
from yada.settings import PROJECT_ROOT, Settings

MODELS = resolve_settings(Settings(_env_file=None, llm_profile="gemma4-31b"))
CONFIGURED = RunConfiguration.of(MODELS)


@pytest.fixture
def library(engine: Any, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


def service(
    library: Library, llm: Any, limits: AgentLimits | None = None, models: ResolvedModels | None = MODELS
) -> SessionService:
    engine = create_engine(library.engine.url)
    event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys = ON"))

    def agents(collection_id: CollectionId, observer: Observer, models: ResolvedModels | None = None) -> Agent:
        return Agent(llm, FakeToolbox(), limits or AgentLimits(), observer)

    return SessionService(
        SessionRepository(engine),
        CollectionRepository(engine),
        agents,
        LEASE,
        timedelta(seconds=10),
        clock=library.clock,
        resolve=(lambda _selection: models) if models is not None else None,
    )


def investigate(library: Library, recorded: bool) -> tuple[SessionId, list[Any]]:
    """Two turns, the first paused at its step limit and resumed twice, the second a follow-up that sees the first
    turn's keys: every request the model was sent."""
    models = MODELS if recorded else None
    sent: list[Any] = []

    def run(llm: ScriptedLlm, limits: AgentLimits | None = None) -> SessionService:
        sent.append(llm.sent)
        return service(library, llm, limits, models)

    session = run(ScriptedLlm()).create(library.collection)
    run(ScriptedLlm(says("", call("c1", "a"))), AgentLimits(max_steps=1)).ask(session.id, "What is in it?")
    run(ScriptedLlm(says("", call("c2", "b"))), AgentLimits(max_steps=1)).resume(session.id)
    run(ScriptedLlm(says("", call("c3", "c")), answers())).resume(session.id)
    run(ScriptedLlm(says("", call("c4", "a")), answers("Again [S1]."))).ask(session.id, "And the first passage?")
    return session.id, sent


def test_recording_runs_changes_neither_the_log_nor_what_the_model_is_sent(library: Library) -> None:
    recorded, sent_recorded = investigate(library, recorded=True)
    unrecorded, sent_unrecorded = investigate(library, recorded=False)
    repository = SessionRepository(library.engine)

    def log(session_id: SessionId) -> list[str]:
        return [json.dumps(payload, sort_keys=True) for payload in stored_payloads(library, session_id)]

    assert log(recorded) == log(unrecorded)  # the same events, so the same E# keys
    assert sent_recorded == sent_unrecorded  # every request, every message and key in it
    assert len(repository.runs(recorded)) == 4 and repository.runs(unrecorded) == []


def stored_payloads(library: Library, session_id: SessionId) -> list[dict[str, Any]]:
    with library.engine.connect() as connection:
        rows = connection.exec_driver_sql(
            "select payload from session_events where session_id = ? order by position", (session_id,)
        ).all()
    return [json.loads(row[0]) for row in rows]


def test_each_attempt_is_recorded_once_as_it_begins_and_never_changed(library: Library) -> None:
    session_id, _ = investigate(library, recorded=True)

    runs = SessionRepository(library.engine).runs(session_id)
    events = len(stored_payloads(library, session_id))

    assert [(r.turn, r.attempt) for r in runs] == [(1, 1), (1, 2), (1, 3), (2, 1)]
    assert runs[0].first_event == 0
    assert runs[0].first_event < runs[1].first_event < runs[2].first_event < runs[3].first_event < events
    assert all((r.investigator, r.curator) == (CONFIGURED.investigator, CONFIGURED.curator) for r in runs)
    assert all(r.started_at == library.clock.now for r in runs)


def test_an_attempt_that_records_no_event_still_leaves_its_run(library: Library) -> None:
    failing = service(library, ScriptedLlm(says("", call("c1", "a")), LlmError("Ollama went away")))
    session = failing.create(library.collection)
    with pytest.raises(LlmError):
        failing.ask(session.id, "Q?")
    first = len(stored_payloads(library, session.id))

    def no_agent(collection_id: CollectionId, observer: Observer, models: ResolvedModels | None) -> Agent:
        raise LlmError("the model is not available")

    broken = service(library, ScriptedLlm())
    broken._agents = no_agent  # an attempt that fails before it records anything
    with pytest.raises(LlmError):
        broken.resume(session.id)
    service(library, ScriptedLlm(answers())).resume(session.id)

    runs = SessionRepository(library.engine).runs(session.id)
    assert [(r.attempt, r.first_event) for r in runs] == [(1, 0), (2, first), (3, first)]  # 2 and 3 begin together


def test_deleting_a_session_deletes_its_runs(library: Library) -> None:
    session_id, _ = investigate(library, recorded=True)
    repository = SessionRepository(library.engine)

    service(library, ScriptedLlm()).delete(session_id)

    assert repository.runs(session_id) == []


# --- snapshots ---------------------------------------------------------------------------------


def test_the_command_lines_runs_record_its_profile_and_its_settings_curator() -> None:
    settings = Settings(_env_file=None, llm_profile="gemma4-31b", llm_api_key="sk-never-recorded")
    profile = load_model_profile("gemma4-31b", PROJECT_ROOT / "config" / "models")

    configuration = settings_configuration(settings)

    assert configuration.investigator == {
        "profile": "gemma4-31b",
        "configuration": profile.model_dump(mode="json", exclude={"curator"}),
    }
    assert configuration.curator == {
        "source": "settings",
        "profile": None,
        "provider": "ollama",  # the protocol every curator is run over, recorded
        "configuration": {
            "name": "gemma4:31b",
            "url": "http://localhost:11434/",
            "context_window": 262_144,
            "max_output_tokens": 24_000,
            **CURATOR_SAMPLING,
            "timeout_seconds": 3600.0,
        },
    }
    assert "sk-never-recorded" not in json.dumps([configuration.investigator, configuration.curator])


def test_a_snapshot_keeps_no_credentials_from_a_url() -> None:
    profile = ModelProfile(
        provider="openai_compatible",
        name="m",
        url="https://user:pa55@models.example:8443/v1",
        context_window=8192,
        max_output_tokens=1024,
    )
    gemma = load_model_profile("gemma4-31b", PROJECT_ROOT / "config" / "models")
    assert gemma.curator is not None

    snapshot = investigator_snapshot("m", profile)

    assert snapshot["configuration"]["url"] == "https://models.example:8443/v1"
    assert "pa55" not in json.dumps(snapshot)
    assert curator_snapshot(gemma.curator, "gemma4-31b") == {
        "source": "profile",
        "profile": "gemma4-31b",
        "provider": "ollama",
        "configuration": gemma.curator.recorded(),  # as recorded before curators could run over another protocol
    }


def test_who_provides_a_model_is_configured_apart_from_the_protocol_and_never_changes_how_it_runs() -> None:
    gemma = load_model_profile("gemma4-31b", PROJECT_ROOT / "config" / "models")
    named = gemma.model_copy(update={"provider_name": "Acme Labs"})

    with pytest.raises(ValueError, match="provider_name must not be empty"):
        ModelProfile.model_validate({**gemma.model_dump(), "provider_name": " "})
    snapshot = investigator_snapshot("gemma4-31b", named)
    assert snapshot["configuration"]["provider_name"] == "Acme Labs"  # recorded with the run
    assert snapshot["configuration"]["provider"] == "ollama"  # the protocol, apart
    # Presentation only: two runs that differ in it alone are configured alike.
    assert execution_configuration(snapshot) == execution_configuration(investigator_snapshot("gemma4-31b", gemma))


def test_a_curator_chosen_by_its_profile_records_how_that_profile_shows_it(tmp_path: Path) -> None:
    gemma = load_model_profile("gemma4-31b", PROJECT_ROOT / "config" / "models")
    shown = (PROJECT_ROOT / "config" / "models" / "gemma4-31b.toml").read_text()
    shown = shown.replace('provider_name = "Ollama"\n', "")  # named here instead
    (tmp_path / "shown.toml").write_text('display_name = "Gemma"\nprovider_name = "Home lab"\n' + shown)
    settings = Settings(_env_file=None, llm_profiles_dir=tmp_path)

    models = resolve_selection(ModelSelection("shown", "shown"), settings)
    curator = RunConfiguration.of(models).curator

    assert (curator["provider"], curator["display_name"], curator["provider_name"]) == ("ollama", "Gemma", "Home lab")
    assert gemma.curator is not None
    # A run resumed from that snapshot records the same.
    assert RunConfiguration.of(resolve_snapshot(RunConfiguration.of(models).investigator, curator)).curator == curator


def test_a_curation_event_records_its_protocol_and_one_recorded_before_reads_as_unrecorded() -> None:
    curated = Curated(
        4, "h", ("E1",), 900, 0, 800, 800, 5000, 9, (), "gemma4:31b", 1, 1.0, 0.0, provider="ollama", revision="ab12"
    )
    failed = CurationFailed("too long", 5000, 9, "gemma4:31b", 1, 1.0, 0.0, provider="ollama", revision="ab12")

    assert from_json(to_json(curated)) == curated and from_json(to_json(failed)) == failed
    earlier = {k: v for k, v in to_json(curated).items() if k not in ("provider", "revision")}
    assert (from_json(earlier).provider, from_json(earlier).revision) == (None, None)  # type: ignore[union-attr]


def test_a_curator_tells_the_revision_its_server_has_as_an_analysing_model_does_and_nothing_when_it_cannot() -> None:
    from yada.agent.curation import OllamaCurator
    from yada.providers.ollama import OllamaUnreachableError

    digest = "ab12" * 16

    def served(method: str, path: str, body: Any) -> Any:
        if path == "/api/tags":
            return {"models": [{"name": "gemma4:31b", "digest": f"sha256:{digest}"}]}
        return {"capabilities": ["completion"], "model_info": {}}

    def unreachable(method: str, path: str, body: Any) -> Any:
        raise OllamaUnreachableError("no server")

    assert OllamaCurator(served, "gemma4:31b", {}).revision() == digest
    assert OllamaCurator(served, "other:1b", {}).revision() is None  # not in its store: not told
    assert OllamaCurator(unreachable, "gemma4:31b", {}).revision() is None  # curation goes ahead regardless
