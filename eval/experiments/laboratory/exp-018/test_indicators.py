"""Experiment 018's added measures (``indicators.py``): web use by purpose, verification and completion.

    uv run pytest eval/experiments/laboratory/exp-018/test_indicators.py

The two real cases (Experiment 017's web-using sessions) are checked by ``analyse.py --validate``. These tests cover
each rule, with constructed records.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Sequence
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("exp018_indicators", HERE / "indicators.py")
assert _spec and _spec.loader
indicators = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(indicators)


def evidence(seen_at: list[int], in_answer: bool = True) -> dict[str, Any]:
    empty = {"best": 0.0, "at": []}
    return {
        "E1": {
            "seen": {"best": 1.0 if seen_at else 0.0, "at": seen_at},
            "web": empty,
            "read": empty,
            "relayed": empty,
            "in_answer": {"best": 1.0 if in_answer else 0.0, "at": [0]},
        }
    }


def search(number: int, response: int, query: str, urls: Sequence[str] = ()) -> dict[str, Any]:
    return {
        "number": number,
        "tool": "web_search",
        "response": response,
        "outcome": "ok",
        "arguments": {"query": query},
        "details": {"results": [{"url": u} for u in urls]},
    }


def read(number: int, response: int, url: str, links: Sequence[str] = ()) -> dict[str, Any]:
    return {
        "number": number,
        "tool": "web_read",
        "response": response,
        "outcome": "ok",
        "arguments": {"url": url},
        "details": {"link_list": list(links)},
    }


def purposes(
    calls: list[dict[str, Any]], question: str, seen_at: list[int], documents: Sequence[tuple[int, str]] = ()
) -> list[str]:
    return [c["purpose"] for c in indicators.classify_web(calls, question, evidence(seen_at), list(documents))]


def test_a_topic_search_before_the_documents_showed_evidence_is_answer_discovery() -> None:
    assert purposes([search(1, 1, "RFC 9110 status code 418")], "C8", seen_at=[3]) == ["answer discovery"]


def test_a_topic_search_after_the_evidence_was_seen_is_verification() -> None:
    assert purposes([search(1, 5, "RFC 9110 418 unused")], "C8", seen_at=[3]) == ["verification"]


def test_a_search_quoting_text_the_documents_showed_is_verification_even_before_ground_truth_evidence() -> None:
    documents = [(2, 'He thought: "No, life is not over at thirty-one" and decided.')]
    calls = [search(1, 4, 'War and Peace "No, life is not over at thirty-one"')]
    assert purposes(calls, "W3", seen_at=[], documents=documents) == ["verification"]


def test_a_technique_search_without_topic_terms_is_method() -> None:
    calls = [
        search(1, 2, "how auditors detect split purchases below an approval threshold"),
        search(2, 3, "pandas group by supplier sum"),
    ]
    assert purposes(calls, "S10", seen_at=[]) == ["method", "method"]


def test_a_register_name_makes_a_search_topical() -> None:
    calls = indicators.classify_web(
        [search(1, 2, "Inglemere Systems Ltd company")], "S10", evidence([]), [], ["Inglemere Systems Ltd"]
    )
    assert calls[0]["purpose"] == "answer discovery" and calls[0]["topic_terms"] == ["Inglemere Systems Ltd"]


def test_an_unrelated_search_is_left_unclassified() -> None:
    assert purposes([search(1, 2, "weather in London")], "S3", seen_at=[]) == ["unclassified"]


def test_reads_inherit_the_purpose_of_the_search_or_page_that_listed_them() -> None:
    calls = [
        search(1, 2, "how to audit duplicate payments", ["https://a.example/guide"]),
        read(2, 3, "https://a.example/guide", ["https://a.example/more"]),
        read(3, 4, "https://a.example/more"),
        read(4, 5, "https://elsewhere.example/"),
    ]
    classified = indicators.classify_web(calls, "S10", evidence([]), [])
    assert [c["purpose"] for c in classified] == ["method", "method", "method", "unclassified"]
    assert classified[2]["from"] == "link on the page of call 2" and classified[3]["from"] == "unknown"


def record(steps: list[dict[str, Any]], answer: str = "The total is £10.") -> dict[str, Any]:
    return {"steps": steps, "answer": answer, "outcome": "answered"}


def step(number: int, tool: str | None, code: str = "", text: str = "") -> dict[str, Any]:
    commands = [{"tool": tool, "arguments": {"code": code} if tool == "python" else {"command": code}}] if tool else []
    return {"number": number, "text": text, "commands": commands}


def test_verification_indicators_and_the_completion_judgement() -> None:
    steps = [
        step(1, "bash", "head register.csv"),
        step(2, "python", "total = df.Amount.sum()"),
        step(3, "python", "assert abs(total - 10) < 0.01  # double-check", "Let me verify the total."),
        step(4, "bash", "head register.csv"),
        step(5, None, text="The total is £10."),
    ]
    checks = indicators.verification(record(steps), evidence([2]), [])
    assert checks["check_calls"] == [3] and checks["check_announcements"] == [3]
    assert checks["repeated_commands"] == [4]
    assert checks["answer_evidence_complete_at"] == 2 and checks["responses_after_evidence_complete"] == 3
    done = indicators.completion(record(steps, "The total is £10, though one row could not be verified."), checks)
    assert done["ended"] == "answered" and done["at_response"] == 5 and done["last_tool_before_answer"] == "bash"
    assert done["last_tool_was_check"] is False and "could not" in done["answer_states_limits"]
