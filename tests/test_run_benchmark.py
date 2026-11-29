"""The benchmark runner's question selection: an explicit choice between ``--questions`` and ``--all-questions``,
refused before anything runs otherwise, and what it says it is about to run."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


def load() -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "eval" / "run_benchmark.py"
    spec = importlib.util.spec_from_file_location("run_benchmark", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("run_benchmark", module)
    spec.loader.exec_module(module)
    return module


runner = load()
QUESTIONS = [{"id": "W3", "question": "Trace ..."}, {"id": "R4", "question": "Does ..."}, {"id": "M4", "question": "?"}]


@pytest.mark.parametrize(
    "argv",
    [
        ["--run-id", "r"],
        ["--run-id", "r", "--questions", "W3", "--all-questions"],
        ["--run-id", "r", "--questions"],
    ],
    ids=["neither", "both", "no-ids"],
)
def test_the_questions_must_be_chosen_explicitly_one_way(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        runner.parse(argv)

    assert exited.value.code == 2
    assert "--questions" in capsys.readouterr().err


def test_the_chosen_questions_are_asked_in_the_benchmarks_order_or_all_of_them() -> None:
    named = runner.parse(["--run-id", "r", "--questions", "M4", "W3"])
    every = runner.parse(["--run-id", "r", "--all-questions"])

    assert [q["id"] for q in runner.select(QUESTIONS, named.questions)] == ["W3", "M4"]
    assert every.all_questions and runner.select(QUESTIONS, None) == QUESTIONS


def test_a_question_the_benchmark_does_not_have_is_refused() -> None:
    with pytest.raises(SystemExit, match="no such question: Q9, W9"):
        runner.select(QUESTIONS, ["W3", "W9", "Q9"])


def test_no_choice_stops_before_any_setup_or_model_call(monkeypatch: pytest.MonkeyPatch) -> None:
    def must_not_run(*_: Any) -> Any:
        raise AssertionError("ran before the questions were chosen")

    monkeypatch.setattr(runner, "llm_settings", must_not_run)
    monkeypatch.setattr(runner, "yada", must_not_run)
    monkeypatch.setattr(Path, "read_text", must_not_run)

    with pytest.raises(SystemExit) as exited:
        runner.main(["--run-id", "never-made"])
    assert exited.value.code == 2


def test_the_model_and_question_count_are_said_before_running() -> None:
    llm = {"provider": "openai_responses", "model": "gpt-6.2-sol", "reasoning_effort": "high", "temperature": None}

    assert runner.describe(llm, QUESTIONS[:2]) == (
        "model: openai_responses gpt-6.2-sol (reasoning_effort high)\nquestions: 2 (W3 R4)"
    )
    assert runner.describe({"provider": "ollama", "model": "gpt-oss:20b"}, QUESTIONS).startswith(
        "model: ollama gpt-oss:20b\nquestions: 3"
    )


# --- resuming: paused and interrupted investigations, within the resume limit ----------------------------------

R4_TIMEOUT = (  # the overnight run's Qwen3.8 R4 (2026-11-29), as ``yada ask`` reported it
    "Session luq4jj9as1vi6zcj59c38 (collection ngrua15baq41maets5nuc)\n"
    "Investigating: Does Russell's treatment of induction sit comfortably with his account of a priori knowledge?\n"
    "  ✓ read_section [H4] ON OUR KNOWLEDGE OF GENERAL PRINCIPLES ([D2] russell-problems-of-philosophy.pdf), part 1\n"
    "Error: Ollama at http://localhost:11434 did not answer within 600 seconds; resume the investigation with: "
    "yada ask -s luq4jj9as1vi6zcj59c38\n"
)
ANSWERED = {"exit_code": 0, "stdout": "Russell's treatment ...", "stderr": "Session luq4jj9as1vi6zcj59c38 (...)\n"}
PAUSED = {
    "exit_code": 0,
    "stdout": "The investigation paused: it reached the step limit.",
    "stderr": "Session s1 (c)\n",
}
TIMED_OUT = {"exit_code": 1, "stdout": "", "stderr": R4_TIMEOUT}


class Script:
    """Stands in for ``yada``: gives the scripted processes in order, recording what it was asked."""

    def __init__(self, *processes: dict[str, Any]) -> None:
        self.processes = list(processes)
        self.asked: list[tuple[str, ...]] = []

    def __call__(self, env: dict[str, str], *args: str) -> dict[str, Any]:
        self.asked.append(args)
        return self.processes.pop(0)


def test_an_investigation_interrupted_by_an_error_it_can_resume_from_is_resumed() -> None:
    script = Script(TIMED_OUT, ANSWERED)

    processes, session = runner.ask({}, "ngrua15baq41maets5nuc", "Does Russell ...?", 3, script)

    assert session == "luq4jj9as1vi6zcj59c38" and processes == [TIMED_OUT, ANSWERED]
    assert script.asked == [
        ("ask", "-c", "ngrua15baq41maets5nuc", "Does Russell ...?"),
        ("ask", "-s", "luq4jj9as1vi6zcj59c38"),  # as yada ask said to
    ]


def test_paused_and_interrupted_investigations_share_the_resume_limit() -> None:
    script = Script(TIMED_OUT, PAUSED, TIMED_OUT, PAUSED, ANSWERED)

    processes, _ = runner.ask({}, "c", "Q?", 3, script)

    assert processes == [TIMED_OUT, PAUSED, TIMED_OUT, PAUSED]  # the question and three resumes, no more
    assert runner.ask({}, "c", "Q?", 0, Script(TIMED_OUT))[0] == [TIMED_OUT]


@pytest.mark.parametrize(
    "process",
    [
        {"exit_code": 130, "stdout": "", "stderr": "Session s1 (c)\n\nInterrupted. Resume with: yada ask -s s1\n"},
        {"exit_code": 1, "stdout": "", "stderr": "Session s1 (c)\nError: session 's1' is in use by another run\n"},
        {"exit_code": 1, "stdout": "", "stderr": "Error: no collection has ID 'c'\n"},
    ],
    ids=["ctrl-c", "error-not-resumable", "no-session"],
)
def test_other_failures_are_not_resumed(process: dict[str, Any]) -> None:
    script = Script(process)

    processes, _ = runner.ask({}, "c", "Q?", 3, script)

    assert processes == [process] and len(script.asked) == 1
    assert not runner.interrupted(process)


def test_the_reference_failure_is_an_interruption_not_a_pause() -> None:
    assert runner.interrupted(TIMED_OUT) and not runner.paused(TIMED_OUT)
    assert runner.paused(PAUSED) and not runner.interrupted(PAUSED)


# --- Ollama's parser failures, recorded per investigation ----------------------------------------------------

DROPPED = (
    'time=2026-11-29T01:34:16.447Z level=WARN source=gemma4.go:321 msg="gemma4 tool call parsing failed" '
    "error=\"invalid character 'S' looking for beginning of value\\nrepair failed to produce valid JSON arguments\" "
    'content="call:submit_answer{answer:<|\\"|>Prince Andrei...<|\\"|>,findings:[{citations:[S15]}]}"\n'
)
CURATOR_DROPPED = DROPPED.replace("call:submit_answer", "call:submit_selection").replace("01:34", "04:51")
EVENT_DROPPED = DROPPED.replace("call:submit_answer", "call:read_event")
OTHER = 'time=2026-11-29T01:34:17.000Z level=INFO source=server.go:1 msg="request" status=200\n'


def test_the_tool_calls_ollama_dropped_during_an_investigation_are_recorded_by_whose_they_were(tmp_path: Path) -> None:
    log = tmp_path / "ollama.log"
    log.write_text(DROPPED + OTHER)
    since = runner.log_size(log)
    with log.open("a") as more:
        more.write(DROPPED + OTHER + CURATOR_DROPPED + EVENT_DROPPED)

    failures = runner.parser_failures(log, since)

    assert failures is not None and [(f["tool"], f["role"]) for f in failures] == [
        ("submit_answer", "investigator"),
        ("submit_selection", "curator"),
        ("read_event", "either"),  # both have the event tools
    ]  # only what was logged since the investigation began
    assert failures[0]["time"] == "2026-11-29T01:34:16.447Z" and failures[0]["parser"] == "gemma4"
    assert failures[0]["error"].startswith("invalid character 'S' looking for beginning of value")
    assert runner.failure_counts(failures) == {"investigator": 1, "curator": 1, "either": 1}


def test_without_a_log_to_read_nothing_is_claimed(tmp_path: Path) -> None:
    missing = tmp_path / "none.log"

    assert runner.log_size(missing) is None and runner.parser_failures(missing, None) is None
    assert runner.failure_counts(None) is None
