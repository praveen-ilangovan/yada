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
