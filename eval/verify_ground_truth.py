"""Verify the benchmark's ground truth against the original PDFs, independently of YADA.

For every case in ``eval/corpus/benchmark/ground_truth/*.json``:

- every evidence quote is found on its stated PDF page (or running onto the next), in the text PyMuPDF extracts
  from the PDF itself; comparison ignores whitespace, line-end hyphenation, soft hyphens, typographic ligatures and
  the style of quotation marks, nothing else;
- every evidence ID a component cites exists, and every evidence passage is cited by some component;
- the question text matches ``questions.json``.

Exits 1 if anything fails.

    uv run python eval/verify_ground_truth.py
"""

import json
import re
import sys
import unicodedata
from functools import cache
from pathlib import Path

import pymupdf

BENCHMARK = Path(__file__).resolve().parent / "corpus" / "benchmark"
_QUOTES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})  # curly to plain quotes


def canonical(text: str) -> str:
    """``text`` reduced for comparison: NFKC, plain quotes, no whitespace, hyphens or soft hyphens."""
    text = unicodedata.normalize("NFKC", text).translate(_QUOTES)
    return re.sub(r"[\s\-\u00ad]+", "", text)


@cache
def pages(filename: str) -> list[str]:
    with pymupdf.open(BENCHMARK / "files" / filename) as document:
        return [canonical(page.get_text()) for page in document]


def main() -> int:
    manifest = {entry["id"]: entry for entry in json.loads((BENCHMARK / "manifest.json").read_text())}
    questions = {q["id"]: q for q in json.loads((BENCHMARK / "questions.json").read_text())["questions"]}
    failures = 0
    for path in sorted((BENCHMARK / "ground_truth").glob("*.json")):
        case = json.loads(path.read_text())
        problems = []
        question = questions.get(case["question_id"])
        if question is None or question["question"] != case["question"]:
            problems.append("the question differs from questions.json")
        evidence = {e["id"]: e for e in case["evidence"]}
        for item in case["evidence"]:
            text = pages(manifest[item["document"]]["filename"])
            index = item["pdf_page"] - 1
            window = text[index] + (text[index + 1] if index + 1 < len(text) else "")
            if canonical(item["quote"]) not in window:
                problems.append(f"{item['id']}: quote not found on PDF page {item['pdf_page']}")
        cited = {e for c in case["components"] for claim in c["required_claims"] for e in claim["evidence"]}
        problems += [f"a component cites unknown evidence {e}" for e in sorted(cited - evidence.keys())]
        problems += [f"{e} is not cited by any component" for e in sorted(evidence.keys() - cited)]
        status = "ok" if not problems else "FAILED"
        print(f"{case['question_id']}: {status} ({len(evidence)} passages, {len(case['components'])} components)")
        for problem in problems:
            print(f"  - {problem}")
        failures += bool(problems)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
