"""``yada ask``: starting a session, following up, resuming, and what it shows. The session service is the
real one, on the test database, with a scripted LLM and a counting toolbox (see ``test_agent``)."""

from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine
from test_agent import FakeToolbox, ScriptedLlm, answers, call, says
from test_sessions import Library
from typer.testing import CliRunner, Result

from yada.agent.harness import AgentLimits
from yada.cli import app
from yada.ids import SessionId
from yada.llm import LlmModelUnavailableError
from yada.repositories.session_repository import SessionRepository
from yada.settings import Settings

runner = CliRunner()


class Cli:
    def __init__(self, library: Library, monkeypatch: pytest.MonkeyPatch) -> None:
        self.library = library
        self.monkeypatch = monkeypatch

    def ask(
        self,
        *args: str,
        llm: ScriptedLlm | None = None,
        toolbox: FakeToolbox | None = None,
        limits: AgentLimits | None = None,
    ) -> Result:
        """``yada ask`` as a new process would run it: a new service, the session only in the database."""
        service = self.library.service(llm or ScriptedLlm(), toolbox or FakeToolbox(), limits)
        self.monkeypatch.setattr("yada.cli.create_session_service", lambda settings: service)
        return runner.invoke(app, ["ask", *args])


@pytest.fixture
def cli(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Cli:
    monkeypatch.setenv("YADA_LLM_PROFILE", "gpt-oss-20b")  # a shipped profile; the scripted LLM stands in for it
    return Cli(Library(engine, tmp_path), monkeypatch)


def investigation() -> ScriptedLlm:
    return ScriptedLlm(
        says("", call("c1", "a")),
        answers("The act protects privacy [S1]."),
    )


def session_of(output: str) -> str:
    return output.splitlines()[0].split()[1]


def test_a_new_session_shows_its_id_progress_answer_sources_and_validation(cli: Cli) -> None:
    result = cli.ask("-c", cli.library.collection, "What does the act protect?", llm=investigation())

    assert result.exit_code == 0, result.stderr
    session = session_of(result.stderr)
    assert result.stderr.splitlines() == [
        f"Session {session} (collection {cli.library.collection})",
        "Investigating: What does the act protect?",
        "  ✓ lookup a: [S1] Some text.",
        "Tokens for this question (all runs): model 200 in, 20 out",  # as the providers report them, every run
        "Tokens for this session: model 200 in, 20 out",
    ]
    assert result.stdout.splitlines() == [
        "The act protects privacy [S1].",
        "",
        "Sources",
        "  [S1] paper.pdf > Results · p.4",
        "",
        "Citations: valid",
        "",
        f'Session {session}  (follow up: yada ask -s {session} "...")',
    ]


def test_a_follow_up_continues_the_session(cli: Cli) -> None:
    session = session_of(
        cli.ask("-c", cli.library.collection, "What does the act protect?", llm=investigation()).stderr
    )
    llm = ScriptedLlm(says("", call("c2", "b")), answers("More [S1, S2]."))

    result = cli.ask("-s", session, "And what else?", llm=llm)

    assert result.exit_code == 0, result.stderr
    assert (
        "More [S1, S2]." in result.stdout and "  [S1] paper.pdf > Results · p.4" in result.stdout
    )  # S1 is turn 1's key
    assert llm.sent[0][1].content == "What does the act protect?"  # turn 1, whole, before this turn's question


def test_an_interrupted_investigation_is_resumed_by_a_later_process(cli: Cli) -> None:
    started = cli.ask(
        "-c",
        cli.library.collection,
        "What is in it?",
        llm=ScriptedLlm(says("", call("c1", "a"), call("c2", "b"))),
        toolbox=FakeToolbox(fail_on="b"),
    )
    session = session_of(started.stderr)

    assert started.exit_code == 130
    assert started.stderr.splitlines()[-1] == f"Interrupted. Resume with: yada ask -s {session}"
    refused = cli.ask("-s", session, "Something else?")
    assert refused.exit_code == 1
    assert refused.stderr.splitlines()[1:] == [  # nothing said to be investigated
        f"Error: session {session!r} has an unfinished turn (interrupted): resume it first (yada ask -s {session})"
    ]

    toolbox = FakeToolbox()
    resumed = cli.ask("-s", session, llm=ScriptedLlm(answers()), toolbox=toolbox)

    assert resumed.exit_code == 0, resumed.stderr
    assert "Resuming turn 1: What is in it? (1 tool result(s) kept)" in resumed.stderr
    assert toolbox.executed == ["c2"] and resumed.stdout.startswith("The paper finds X [S1].")
    nothing = cli.ask("-s", session)
    assert nothing.exit_code == 1 and f'(yada ask -s {session} "...")' in nothing.stderr


def test_resuming_an_interrupted_turn_says_so_and_counts_the_tokens_of_every_run(cli: Cli) -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), KeyboardInterrupt())  # Ctrl-C during the second model call
    started = cli.ask("-c", cli.library.collection, "Q?", llm=llm)
    session = session_of(started.stderr)

    resumed = cli.ask("-s", session, llm=ScriptedLlm(answers("Nothing on this.")))

    assert started.exit_code == 130 and resumed.exit_code == 0
    assert resumed.stderr.splitlines()[1:] == [
        "Resuming turn 1: Q? (1 tool result(s) kept)",
        "Tokens for this question (all runs): model 200 in, 20 out",  # the interrupted run's call, and this run's
        "Tokens for this session: model 200 in, 20 out",
    ]


def test_a_session_still_leased_by_a_killed_process_is_refused_without_claiming_to_resume(cli: Cli) -> None:
    started = cli.ask(
        "-c", cli.library.collection, "Q?", llm=ScriptedLlm(says("", call("c1", "a")), KeyboardInterrupt())
    )
    session = session_of(started.stderr)
    now = cli.library.clock.now
    SessionRepository(cli.library.engine).acquire(SessionId(session), "killed-run", now, now + timedelta(seconds=30))

    refused = cli.ask("-s", session)

    assert refused.exit_code == 1
    assert refused.stderr.splitlines()[1:] == [
        f"Error: session {session!r} is in use by another run; if that run was stopped, it is free in 31s"
    ]


def test_a_paused_investigation_says_how_to_continue(cli: Cli) -> None:
    result = cli.ask(
        "-c", cli.library.collection, "Q?", llm=ScriptedLlm(says("", call("c1", "a"))), limits=AgentLimits(max_steps=1)
    )

    session = session_of(result.stderr)
    assert result.exit_code == 0
    assert result.stdout.splitlines() == [
        "The investigation paused: it reached the step limit (agent_max_steps).",
        "",
        f"Session {session}  (continue: yada ask -s {session})",
    ]


def test_an_answer_whose_citations_do_not_resolve_is_shown_with_its_validation_and_warnings(cli: Cli) -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), answers("Fees are not covered [S1, S9]."))
    result = cli.ask("-c", cli.library.collection, "Fees?", llm=llm)

    assert result.exit_code == 0
    session = session_of(result.stderr)
    assert result.stdout.splitlines() == [
        "Fees are not covered [S1, S9].",  # the answer as given
        "",
        "Sources",
        "  [S1] paper.pdf > Results · p.4",
        "",
        "Citations: partially valid",
        "  - S9 was never shown in this session",
        "",
        f'Session {session}  (follow up: yada ask -s {session} "...")',
    ]


def test_an_error_during_the_investigation_leaves_it_to_resume(cli: Cli) -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), LlmModelUnavailableError("Ollama is not reachable"))

    result = cli.ask("-c", cli.library.collection, "Q?", llm=llm)

    session = session_of(result.stderr)
    assert result.exit_code == 1
    assert result.stderr.splitlines()[-1] == (
        f"Error: Ollama is not reachable; resume the investigation with: yada ask -s {session}"
    )


def test_errors_before_an_investigation_begins_have_no_resume_hint(cli: Cli) -> None:
    unknown = cli.ask("-s", "nope", "Q?")
    missing = cli.ask("-c", "nope", "Q?")

    assert (unknown.exit_code, unknown.stderr) == (1, "Error: no session has ID 'nope'\n")
    assert (missing.exit_code, missing.stderr) == (1, "Error: no collection has ID 'nope'\n")


@pytest.mark.parametrize(
    "args",
    [["Q?"], ["-c", "c", "-s", "s", "Q?"], ["-c", "c"], ["-c", "c", " "]],
    ids=["neither", "both", "no-question", "blank-question"],
)
def test_invalid_usage_is_refused(cli: Cli, args: list[str]) -> None:
    assert cli.ask(*args).exit_code == 2


def test_quiet_shows_only_the_answer(cli: Cli) -> None:
    result = cli.ask("-q", "-c", cli.library.collection, "What does the act protect?", llm=investigation())

    assert result.exit_code == 0 and result.stderr == ""
    assert result.stdout.startswith("The act protects privacy [S1].")


def test_the_analyse_stub_is_gone() -> None:
    assert runner.invoke(app, ["analyse", "-c", "x", "-q", "Q?"]).exit_code == 2


def test_an_empty_reply_is_shown_as_progress(cli: Cli) -> None:
    llm = ScriptedLlm(says(""), answers("Nothing on this."))

    result = cli.ask("-c", cli.library.collection, "Q?", llm=llm)

    assert result.exit_code == 0, result.stderr
    assert result.stderr.splitlines()[2:] == [
        "  Replied with neither text nor a tool call",
        "Tokens for this question (all runs): model 200 in, 20 out",
        "Tokens for this session: model 200 in, 20 out",
    ]


def test_asking_without_a_model_profile_names_the_profiles_and_starts_nothing(
    cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("YADA_LLM_PROFILE")
    monkeypatch.setattr("yada.cli.Settings", lambda: Settings(_env_file=None))

    result = cli.ask("-c", cli.library.collection, "What does the act protect?", llm=investigation())

    assert result.exit_code == 1
    assert "no model profile selected: set YADA_LLM_PROFILE" in result.stderr
    assert "gpt-6.2-sol" in result.stderr
    assert "Session" not in result.stderr
