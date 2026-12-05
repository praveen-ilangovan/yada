"""Resuming with the models a turn last ran with, or substituting either (product decision of 2026-12-05): the app's
resumes rebuild the models from the turn's last recorded run, never from profile files; a person may replace the
investigator, the curator or both; every run records its own snapshot, earlier ones untouched. Switching models
across a resume works when their context budgets differ and when their providers do; the harness is unchanged."""

import shutil
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine
from test_agent import FakeToolbox, ScriptedLlm, answers, call, says
from test_investigations import _engine, jobs, requests, worker
from test_sessions import LEASE, Library

from yada.agent.context import estimate
from yada.agent.events import CallBudgeted, CurationFailed, Outcome
from yada.agent.harness import Agent, AgentLimits, Observer
from yada.executor import ASK, RESUME, job_selection, job_substitution
from yada.ids import CollectionId
from yada.llm import LlmError
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.session_repository import SessionRepository
from yada.run_configuration import (
    ModelSelection,
    ModelSubstitution,
    Recorded,
    ResolvedModels,
    RunConfiguration,
    SelectionError,
    resolve_resume,
    resolve_selection,
    resolve_settings,
    resolve_snapshot,
    substituted,
)
from yada.services.session_service import SessionService
from yada.settings import PROJECT_ROOT, Settings

SHIPPED = PROJECT_ROOT / "config" / "models"
CURATOR_TABLE = (
    '\n[curator]\nname = "small-curator:8b"\ncontext_window = 32768\nmax_output_tokens = 4096\ntemperature = 0.2\n'
)


@pytest.fixture
def library(engine: Engine, tmp_path: Path) -> Library:
    return Library(engine, tmp_path)


@pytest.fixture
def profiles(tmp_path: Path) -> Settings:
    """The shipped profiles, and two more: a small-window Ollama model that can also curate, and a big one."""
    directory = tmp_path / "models"
    shutil.copytree(SHIPPED, directory)
    (directory / "small.toml").write_text(
        'provider = "ollama"\nname = "small:8b"\ncontext_window = 12288\nmax_output_tokens = 2048\n' + CURATOR_TABLE
    )
    (directory / "big.toml").write_text(
        'provider = "ollama"\nname = "big:31b"\ncontext_window = 262144\nmax_output_tokens = 16384\n'
    )
    return Settings(_env_file=None, llm_profiles_dir=directory, llm_profile="gemma4-31b")


def recorded(models: ResolvedModels) -> Recorded:
    configured = RunConfiguration.of(models)
    return configured.investigator, configured.curator


# --- the rules -----------------------------------------------------------------------------------


def test_a_snapshot_rebuilds_exactly_the_models_it_records(profiles: Settings) -> None:
    models = resolve_selection(ModelSelection("qwen3.8-27b", "gemma4-31b"), profiles)

    assert resolve_snapshot(*recorded(models)) == models


def test_by_default_a_turn_resumes_with_its_recorded_models_whatever_the_profile_files_say_now(
    profiles: Settings,
) -> None:
    models = resolve_selection(ModelSelection("small", "small"), profiles)
    (profiles.llm_profiles_dir / "small.toml").unlink()  # removed since the turn ran

    rebuilt = resolve_resume(recorded(models), ModelSubstitution(), profiles)

    assert recorded(rebuilt) == recorded(models)  # the same configuration, rebuilt from the snapshot alone


@pytest.mark.parametrize(
    ("substitution", "investigator", "curator"),
    [
        (ModelSubstitution(investigator="small"), "small:8b", "gemma4:31b"),
        (ModelSubstitution(curator="small"), "qwen3.8:27b", "small-curator:8b"),
        (ModelSubstitution("small", "small"), "small:8b", "small-curator:8b"),
    ],
    ids=["investigator", "curator", "both"],
)
def test_either_model_can_be_substituted_and_the_other_is_kept(
    profiles: Settings, substitution: ModelSubstitution, investigator: str, curator: str
) -> None:
    before = resolve_selection(ModelSelection("qwen3.8-27b", "gemma4-31b"), profiles)

    after = resolve_resume(recorded(before), substitution, profiles)

    assert (after.investigator.name, after.curator.name) == (investigator, curator)


@pytest.mark.parametrize(
    ("substitution", "message"),
    [
        (ModelSubstitution(investigator="no-such-model"), "model profile 'no-such-model' not found"),
        (ModelSubstitution(curator="qwen3.8-27b"), "'qwen3.8-27b' cannot curate"),
    ],
    ids=["unknown", "does-not-curate"],
)
def test_a_substitution_that_cannot_be_used_is_refused(
    profiles: Settings, substitution: ModelSubstitution, message: str
) -> None:
    before = resolve_selection(ModelSelection("qwen3.8-27b", "gemma4-31b"), profiles)

    with pytest.raises(SelectionError, match=message):
        resolve_resume(recorded(before), substitution, profiles)


def test_a_snapshot_that_no_longer_validates_asks_for_models_to_be_chosen(profiles: Settings) -> None:
    investigator, curator = recorded(resolve_selection(ModelSelection("small", "small"), profiles))
    del investigator["configuration"]["context_window"]  # as if the schema had changed since

    with pytest.raises(SelectionError, match=r"(?s)can no longer be used .*choose the models to resume with"):
        resolve_resume((investigator, curator), ModelSubstitution(), profiles)
    assert resolve_resume((investigator, curator), ModelSubstitution("small", "small"), profiles).investigator


def test_a_legacy_turn_resumes_only_with_both_models_named(profiles: Settings) -> None:
    assert resolve_resume(None, ModelSubstitution("small", "gemma4-31b"), profiles).investigator.name == "small:8b"
    for named in (ModelSubstitution(), ModelSubstitution(investigator="small")):  # never the environment's models
        with pytest.raises(SelectionError, match=r"no recorded configuration to resume with: name both"):
            resolve_resume(None, named, profiles)


def test_a_question_asked_again_keeps_its_selection_with_the_roles_substituted() -> None:
    asked = ModelSelection("qwen3.8-27b", "gemma4-31b")

    assert substituted(asked, ModelSubstitution()) == asked
    assert substituted(asked, ModelSubstitution(curator="small")) == ModelSelection("qwen3.8-27b", "small")
    assert substituted(None, ModelSubstitution("small", "small")) == ModelSelection("small", "small")
    for named in (ModelSubstitution(), ModelSubstitution(investigator="small")):
        with pytest.raises(SelectionError, match=r"without a selection .*name both"):
            substituted(None, named)


# --- runs ----------------------------------------------------------------------------------------


def app_service(
    library: Library, profiles: Settings, scripts: list[Any], built: list[ResolvedModels]
) -> SessionService:
    """A service as the app's worker has it: models resolved from selections, recorded runs and the settings; each
    run's agent a scripted model whose bounds are its investigator's (as ``create_agent`` builds it)."""
    engine = _engine(library)

    def agents(collection_id: CollectionId, observer: Observer, models: ResolvedModels | None) -> Agent:
        assert models is not None
        built.append(models)
        responses, limits, toolbox = scripts.pop(0)
        llm = ScriptedLlm(
            *responses,
            context_tokens=models.investigator.context_window,
            max_output_tokens=models.investigator.max_output_tokens,
        )
        return Agent(llm, toolbox, limits, observer)

    return SessionService(
        SessionRepository(engine),
        CollectionRepository(engine),
        agents,
        LEASE,
        clock=library.clock,
        resolve=lambda selection: resolve_selection(selection, profiles) if selection else resolve_settings(profiles),
        resolve_resume=lambda recorded, substitution: resolve_resume(recorded, substitution, profiles),
    )


def test_default_resume_rebuilds_the_last_runs_models_and_every_run_keeps_its_own_snapshot(
    library: Library, profiles: Settings
) -> None:
    built: list[ResolvedModels] = []
    scripts: list[Any] = [
        ([says("", call("c1", "a"))], AgentLimits(max_steps=1), FakeToolbox()),
        ([says("", call("c2", "b"))], AgentLimits(max_steps=1), FakeToolbox()),
        ([answers()], AgentLimits(), FakeToolbox()),
    ]
    service = app_service(library, profiles, scripts, built)
    session = service.create(library.collection)
    repository = SessionRepository(library.engine)

    service.ask(session.id, "What is in it?", selection=ModelSelection("qwen3.8-27b", "gemma4-31b"))
    first = repository.runs(session.id)[0].model_dump()
    service.resume(session.id, recorded=True)  # by default: as it last ran
    service.resume(session.id, recorded=True, substitution=ModelSubstitution(curator="small"))

    runs = repository.runs(session.id)
    assert [r.attempt for r in runs] == [1, 2, 3]
    assert runs[0].model_dump() == first  # earlier snapshots untouched
    assert (runs[1].investigator, runs[1].curator) == (runs[0].investigator, runs[0].curator)
    assert runs[2].investigator == runs[0].investigator and runs[2].curator["profile"] == "small"
    assert [m.curator.name for m in built] == ["gemma4:31b", "gemma4:31b", "small-curator:8b"]


def test_the_command_lines_resume_keeps_using_its_settings(library: Library, profiles: Settings) -> None:
    built: list[ResolvedModels] = []
    scripts: list[Any] = [
        ([says("", call("c1", "a"))], AgentLimits(max_steps=1), FakeToolbox()),
        ([answers()], AgentLimits(), FakeToolbox()),
    ]
    service = app_service(library, profiles, scripts, built)
    session = service.create(library.collection)
    service.ask(session.id, "What is in it?", selection=ModelSelection("qwen3.8-27b", "small"))

    service.resume(session.id)  # as `yada ask -s` does: no recorded=True

    assert built[1] == resolve_settings(profiles)


# --- switching budgets and providers -----------------------------------------------------------


def test_switching_to_a_smaller_window_on_resume_reduces_the_context_to_its_budget(
    library: Library, profiles: Settings
) -> None:
    passage = "A long passage of the document, read in full. " * 300  # about 3,400 tokens a lookup
    lookups = [says("", call(f"c{n}", f"p{n}")) for n in range(1, 4)]
    big: list[Any] = [(lookups, AgentLimits(max_steps=3), FakeToolbox(text=passage))]
    small_llm: list[ScriptedLlm] = []
    built: list[ResolvedModels] = []
    service = app_service(library, profiles, big, built)
    session = service.create(library.collection)
    service.ask(session.id, "What does it say?", selection=ModelSelection("big", "gemma4-31b"))
    events_before = len(SessionRepository(library.engine).events(session.id))

    def capturing(collection_id: CollectionId, observer: Observer, models: ResolvedModels | None) -> Agent:
        assert models is not None
        llm = ScriptedLlm(
            answers("It says X [S1]."),
            context_tokens=models.investigator.context_window,
            max_output_tokens=models.investigator.max_output_tokens,
        )
        small_llm.append(llm)
        return Agent(llm, FakeToolbox(text=passage), AgentLimits(), observer)

    service._agents = capturing
    turn = service.resume(session.id, recorded=True, substitution=ModelSubstitution(investigator="small"))

    events = [e for _, e in SessionRepository(library.engine).events(session.id)][events_before:]
    budgets = [e for e in events if isinstance(e, CallBudgeted)]
    assert turn.result.outcome is Outcome.ANSWERED
    assert budgets and all(b.prompt_tokens == 12288 - 2048 - 1024 for b in budgets)  # the small model's budget
    assert any(isinstance(e, CurationFailed) for e in events)  # no curator here: the harness compacted, unchanged
    assert all(estimate(sent) <= 12288 - 2048 - 1024 for sent in small_llm[0].sent)


def test_switching_to_a_larger_window_on_resume_needs_no_reduction(library: Library, profiles: Settings) -> None:
    built: list[ResolvedModels] = []
    scripts: list[Any] = [
        ([says("", call("c1", "a"))], AgentLimits(max_steps=1), FakeToolbox()),
        ([answers()], AgentLimits(), FakeToolbox()),
    ]
    service = app_service(library, profiles, scripts, built)
    session = service.create(library.collection)
    service.ask(session.id, "What is in it?", selection=ModelSelection("small", "small"))

    turn = service.resume(session.id, recorded=True, substitution=ModelSubstitution(investigator="big"))

    assert turn.result.outcome is Outcome.ANSWERED
    assert [m.investigator.name for m in built] == ["small:8b", "big:31b"]


# --- a call that went unanswered, then a switch ---------------------------------------------------

BIG = (262144 - 16384 - 1024, 16384)  # every call's prompt and output budget, by profile
SMALL = (12288 - 2048 - 1024, 2048)


def unanswered(library: Library, profiles: Settings, investigator: str) -> tuple[SessionService, Any, int]:
    """A turn whose first call was answered (a lookup) and whose second went unanswered (the provider failed): its
    budget is recorded, its response is not. The service, the session, and how many events the log holds."""
    passage = "A long passage of the document, read in full. " * 300
    scripts: list[Any] = [
        ([says("", call("c1", "a")), LlmError("Ollama did not answer")], AgentLimits(), FakeToolbox(text=passage))
    ]
    service = app_service(library, profiles, scripts, [])
    session = service.create(library.collection)
    with pytest.raises(LlmError):
        service.ask(session.id, "What does it say?", selection=ModelSelection(investigator, "gemma4-31b"))
    events = SessionRepository(library.engine).events(session.id)
    assert [(e.step, e.prompt_tokens, e.output_tokens) for _, e in events if isinstance(e, CallBudgeted)][-1][0] == 2
    return service, session, len(events)


def resumed(service: SessionService, session: Any, substitution: ModelSubstitution) -> tuple[Any, ScriptedLlm]:
    llms: list[ScriptedLlm] = []

    def capturing(collection_id: CollectionId, observer: Observer, models: ResolvedModels | None) -> Agent:
        assert models is not None
        llm = ScriptedLlm(
            answers("It says X [S1]."),
            context_tokens=models.investigator.context_window,
            max_output_tokens=models.investigator.max_output_tokens,
        )
        llms.append(llm)
        return Agent(llm, FakeToolbox(), AgentLimits(), observer)

    service._agents = capturing
    turn = service.resume(session.id, recorded=True, substitution=substitution)
    return turn, llms[0]


def budgets_from(library: Library, session: Any, position: int) -> list[tuple[int, int, int]]:
    events = SessionRepository(library.engine).events(session.id)[position:]
    return [(e.step, e.prompt_tokens, e.output_tokens) for _, e in events if isinstance(e, CallBudgeted)]


@pytest.mark.parametrize(
    ("before", "after", "budget"),
    [("big", "small", SMALL), ("small", "big", BIG)],
    ids=["large-to-small", "small-to-large"],
)
def test_after_an_unanswered_call_another_investigator_budgets_the_call_again(
    library: Library, profiles: Settings, before: str, after: str, budget: tuple[int, int]
) -> None:
    service, session, position = unanswered(library, profiles, before)

    turn, llm = resumed(service, session, ModelSubstitution(investigator=after))

    assert turn.result.outcome is Outcome.ANSWERED
    assert budgets_from(library, session, position) == [(2, *budget)]  # recorded again, for the same step
    assert llm.outputs == [budget[1]]  # the call asks for no more than its model's output limit
    assert estimate(llm.sent[0]) <= budget[0]


def test_after_an_unanswered_call_the_same_configuration_reuses_its_budget(
    library: Library, profiles: Settings
) -> None:
    (profiles.llm_profiles_dir / "big-again.toml").write_text(  # the same model, shown and selected otherwise
        'provider = "ollama"\nname = "big:31b"\ndisplay_name = "Big, again"\ncontext_window = 262144\n'
        "max_output_tokens = 16384\n"
    )
    for substitution in (ModelSubstitution(), ModelSubstitution(investigator="big-again")):
        service, session, position = unanswered(library, profiles, "big")

        turn, llm = resumed(service, session, substitution)

        assert turn.result.outcome is Outcome.ANSWERED
        assert budgets_from(library, session, position) == []  # the recorded budget, as before
        assert llm.outputs == [BIG[1]]


def test_the_budget_is_compared_with_the_run_that_recorded_it_not_the_last_attempt(
    library: Library, profiles: Settings
) -> None:
    service, session, position = unanswered(library, profiles, "big")

    def no_agent(collection_id: CollectionId, observer: Observer, models: ResolvedModels | None) -> Agent:
        raise LlmError("the model is not available")

    service._agents = no_agent  # an attempt with the small model that records nothing
    with pytest.raises(LlmError):
        service.resume(session.id, recorded=True, substitution=ModelSubstitution(investigator="small"))
    turn, llm = resumed(service, session, ModelSubstitution())  # the small model again, as last run

    assert turn.result.outcome is Outcome.ANSWERED
    assert budgets_from(library, session, position) == [(2, *SMALL)]
    assert llm.outputs == [SMALL[1]]


def test_a_budget_recorded_before_runs_were_is_asked_for_again(library: Library, profiles: Settings) -> None:
    service, session, position = unanswered(library, profiles, "big")
    with library.engine.begin() as connection:  # as a turn recorded before configurations were
        connection.exec_driver_sql("delete from session_runs where session_id = ?", (session.id,))

    turn, llm = resumed(service, session, ModelSubstitution("big", "gemma4-31b"))

    assert turn.result.outcome is Outcome.ANSWERED
    assert budgets_from(library, session, position) == [(2, *BIG)]  # the same figures, asked for again
    assert llm.outputs == [BIG[1]]


def harness_context_after_a_switch() -> tuple[list[Any], list[Any]]:
    """The context the harness assembles for a resumed run, after a run that reasoned and called a tool: what a
    substituted model of any provider is sent."""
    from yada.agent.events import MemoryTurnLog, TurnPaused
    from yada.agent.refs import References

    first = ScriptedLlm(says("", call("c1", "a"), reasoning="Look it up first."))
    log = MemoryTurnLog()
    Agent(first, FakeToolbox(), AgentLimits(max_steps=1)).run(log, References(), "What is in it?")
    assert isinstance(log.events()[-1], TurnPaused)
    resumed = ScriptedLlm(answers())
    Agent(resumed, FakeToolbox(), AgentLimits()).run(log, References(), None)
    return list(resumed.sent[0]), list(resumed.tools[0])


def test_a_resumed_context_is_a_valid_request_for_every_provider() -> None:
    import test_llm
    import test_llm_openai_compatible as compatible
    import test_llm_openai_responses as responses

    messages, tools = harness_context_after_a_switch()

    ollama = test_llm.FakeOllama()
    ollama.replies.append(test_llm.answer("It is X."))
    test_llm.llm(ollama).chat(messages, tools)
    (chat,) = ollama.chats()
    assistant = next(m for m in chat["messages"] if m.get("tool_calls"))
    assert assistant["thinking"] == "Look it up first."  # Ollama is sent the reasoning back
    assert any(m["role"] == "tool" for m in chat["messages"])

    hosted = responses.FakeService()
    hosted.replies.append(responses.response(responses.text("It is X.")))
    responses.llm(hosted).chat(messages, tools)
    (request,) = hosted.sent()
    calls = [item for item in request["input"] if item.get("type") == "function_call"]
    outputs = [item for item in request["input"] if item.get("type") == "function_call_output"]
    assert [c["call_id"] for c in calls] == [o["call_id"] for o in outputs] == ["c1"]  # every call has its result
    assert not [item for item in request["input"] if item.get("type") == "reasoning"]  # not its own: not sent

    service = compatible.FakeService()
    service.replies.append(compatible.completion("It is X."))
    compatible.llm(service).chat(messages, tools)
    (completion,) = service.chats()
    with_calls = next(m for m in completion["messages"] if m.get("tool_calls"))
    assert [m["tool_call_id"] for m in completion["messages"] if m["role"] == "tool"] == [
        c["id"] for c in with_calls["tool_calls"]
    ]


# --- accepting a resume ------------------------------------------------------------------------


def test_a_resume_is_checked_against_the_last_run_and_carries_its_substitution(
    library: Library, profiles: Settings, tmp_path: Path
) -> None:
    built: list[ResolvedModels] = []
    scripts: list[Any] = [([says("", call("c1", "a"))], AgentLimits(max_steps=1), FakeToolbox())]
    service = app_service(library, profiles, scripts, built)
    session = service.create(library.collection)
    service.ask(session.id, "What is in it?", selection=ModelSelection("qwen3.8-27b", "gemma4-31b"))
    accepting = requests(library, lambda: None)
    accepting._check_resume = lambda recorded, substitution: resolve_resume(recorded, substitution, profiles)

    with pytest.raises(SelectionError, match="cannot curate"):
        accepting.resume(session.id, ModelSubstitution(curator="qwen3.8-27b"))
    assert jobs(library, session.id) == []
    queued = accepting.resume(session.id, ModelSubstitution(investigator="small"))

    (job,) = jobs(library, session.id)
    assert queued.operation == RESUME and job.input == {"turn": 1, "recorded": True, "investigator": "small"}
    assert job_substitution(job.input) == ModelSubstitution(investigator="small")


def test_a_legacy_turn_needs_both_models_named_to_substitute(library: Library, profiles: Settings) -> None:
    legacy = library.service(ScriptedLlm(says("", call("c1", "a"))), FakeToolbox(), AgentLimits(max_steps=1))
    session = legacy.create(library.collection)
    legacy.ask(session.id, "What is in it?")  # recorded no run
    accepting = requests(library, lambda: None)
    accepting._check_resume = lambda recorded, substitution: resolve_resume(recorded, substitution, profiles)

    with pytest.raises(SelectionError, match="name both"):
        accepting.resume(session.id, ModelSubstitution(investigator="small"))
    accepting.resume(session.id, ModelSubstitution("small", "small"))

    (job,) = jobs(library, session.id)
    assert job.input == {"turn": 1, "recorded": True, "investigator": "small", "curator": "small"}


def test_a_question_that_never_started_can_be_asked_again_with_a_model_substituted(
    library: Library, profiles: Settings, tmp_path: Path
) -> None:
    def unavailable(selection: ModelSelection | None) -> ResolvedModels:
        raise SelectionError("the model is gone")

    failing = app_service(library, profiles, [], [])
    failing._resolve = unavailable
    session = failing.create(library.collection)
    requests(library).ask(session.id, "What is in it?", ModelSelection("qwen3.8-27b", "gemma4-31b"))
    worker(library, failing, tmp_path).run_next()  # fails before its turn begins

    again = requests(library).resume(session.id, ModelSubstitution(investigator="small"))

    assert again.operation == ASK
    assert job_selection(jobs(library, session.id)[-1].input) == ModelSelection("small", "gemma4-31b")


# --- what the composer is told -----------------------------------------------------------------


def test_the_conversation_says_what_an_unfinished_turn_resumes_with_and_nothing_for_a_legacy_one(
    library: Library, profiles: Settings
) -> None:
    built: list[ResolvedModels] = []
    toolbox = FakeToolbox()
    scripts: list[Any] = [([says("", call("c1", "a"))], AgentLimits(max_steps=1), toolbox)]
    service = app_service(library, profiles, scripts, built)
    service._describers = lambda _collection: toolbox.describe
    session = service.create(library.collection)
    service.ask(session.id, "What is in it?", selection=ModelSelection("qwen3.8-27b", "gemma4-31b"))
    legacy = library.service(ScriptedLlm(says("", call("c1", "a"))), toolbox, AgentLimits(max_steps=1))
    old = legacy.create(library.collection)
    legacy.ask(old.id, "What is in it?")  # no run recorded

    models = service.conversation(session.id).resume_models

    assert models is not None
    assert (models[0].profile, models[0].name, models[1].profile) == ("qwen3.8-27b", "qwen3.8:27b", "gemma4-31b")
    assert legacy.conversation(old.id).resume_models is None


def test_an_investigation_names_the_models_its_request_named(library: Library) -> None:
    session = library.service(ScriptedLlm(), FakeToolbox()).create(library.collection)

    asked = requests(library).ask(session.id, "What is in it?", ModelSelection("qwen3.8-27b", "gemma4-31b"))

    assert (asked.investigator, asked.curator) == ("qwen3.8-27b", "gemma4-31b")
