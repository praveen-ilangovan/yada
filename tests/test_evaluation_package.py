"""The evaluation package for blinded judging: the questions and core criteria come from the rubric, and an answer is
rendered as the current contract records it (the reply, the passages it cites, citations that did not resolve), or as
an earlier version's submission (findings and declared status)."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType


def load() -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "eval" / "build_evaluation_package.py"
    spec = importlib.util.spec_from_file_location("build_evaluation_package", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("build_evaluation_package", module)
    spec.loader.exec_module(module)
    return module


package = load()
QUESTION = {"id": "C8", "question": "What does RFC 9110 say about status code 418?"}
CITED = {"key": "S2", "label": "rfc9110-http-semantics.pdf > 15.5.19. 418 (Unused)", "pages": [141], "unit_id": "u1"}


def test_the_questions_and_their_core_criteria_come_from_the_rubric() -> None:
    questions = package.rubric_questions()

    assert list(questions) == ["W3", "R4", "M4", "X3", "U4", "N1", "H3", "X2", "C8", "U2"]
    assert questions["U4"] == (3, True) and questions["U2"] == (2, True)  # the gated controls
    assert questions["W3"] == (4, False) and questions["C8"] == (3, False)


def test_an_answer_is_shown_as_given_with_the_passages_it_cites_and_those_that_did_not_resolve() -> None:
    session = {
        "answer": "418 is unused (S2), reserved [S9].",
        "citations": ["S2", "S9"],
        "sources": [CITED],
        "validation": "partially_valid",
        "warnings": ["S9 was never shown in this session"],
    }

    text = package.render("C8-01", QUESTION, session, {"u1": "418 (Unused) ..."}, {})

    assert "418 is unused (S2), reserved [S9]." in text  # the answer, unchanged
    assert "### S2: rfc9110-http-semantics.pdf > 15.5.19. 418 (Unused) (PDF p. 141)\n\n418 (Unused) ..." in text
    assert "## Citations that did not resolve\n\n- S9 was never shown in this session" in text
    assert "Status declared" not in text and "## Findings" not in text  # the current contract has neither


def test_an_earlier_versions_submission_keeps_its_findings_and_declared_status() -> None:
    session = {
        "answer": "Unused.",
        "outcome": "answered",
        "findings": [{"text": "418 is unused.", "citations": ["S2"]}],
        "citations": [CITED],
        "problems": [],
    }

    text = package.render("C8-01", QUESTION, session, {"u1": "418 (Unused) ..."}, {})

    assert "**Status declared by the answer:** answered" in text
    assert "## Findings\n\n1. 418 is unused. [S2]" in text and "### S2:" in text


def test_a_block_in_no_passage_is_shown_as_the_sessions_tools_showed_it() -> None:
    contents = {"key": "S29", "label": "mill-on-liberty.pdf > Contents", "pages": [3], "block_ids": ["b9"]}
    session = {
        "answer": "Nothing on Darwin [S29].",
        "citations": ["S29"],
        "sources": [contents],
        "validation": "valid",
        "warnings": [],
        "tool_calls": [
            {
                "result": "[D3] mill-on-liberty.pdf\n[S28] body · p.2\nPreface\n[S29] contents · p.3\nChapter 1 ... 6\n"
                "Chapter 2 ... 18\n  [S30] body · p.4\nOn Liberty"
            },
        ],
    }

    text = package.render("U2-01", QUESTION, session, {}, {})

    assert (
        "### S29: mill-on-liberty.pdf > Contents (PDF p. 3)\n\n(as the session's tools showed it; the block is in no "
        "passage of the database)\n\nChapter 1 ... 6\nChapter 2 ... 18\n" in text
    )


def test_a_cited_block_with_no_text_anywhere_says_so() -> None:
    lost = {"key": "S7", "label": "a.pdf > x", "pages": [1], "block_ids": ["b1"]}
    session = {"answer": "X [S7].", "citations": ["S7"], "sources": [lost], "validation": "valid", "warnings": []}

    assert "(the passage's text could not be resolved)" in package.render("C8-01", QUESTION, session, {}, {})
