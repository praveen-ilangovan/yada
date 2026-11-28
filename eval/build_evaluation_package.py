"""Build an anonymised, shuffled evaluation package for judging benchmark answers under the hybrid rubric
(``eval/corpus/benchmark/hybrid-rubric.md``).

For each run's submitted answers (a question whose run finished, i.e. ``submit_answer`` was accepted), the package
holds:

- the answer's prose exactly as submitted (never scanned or changed), and its findings, each with the passage keys
  (``S#``) it cites, as the investigator gave them;
- each passage the findings cite, under its original key: its text as the source has it (the FEU or block the key
  names), with its document, location label and pages;
- the answer's own declared status (``answered`` or ``not_found``), which is part of what it says.

Answers are shuffled within each question (seeded per question) and given item IDs (``W3-01``...). Execution status,
investigation and operational measures, model names and the original scores are not in the judges' files; they are
in ``sealed/key.json`` only. An original score is the run-004 rubric's (``results/<run>/scores.json``), which only
runs scored by it have; for any other run it is ``null``. The questions' criteria come from the rubric's section 3
and their evidence from ``ground_truth/``.

    uv run python eval/build_evaluation_package.py --out DIR [--seed N] RUN [RUN ...]
"""

import argparse
import csv
import json
import os
import random
import sqlite3
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BENCHMARK = Path(__file__).resolve().parent / "corpus" / "benchmark"
RUBRIC = BENCHMARK / "hybrid-rubric.md"
DATABASE = Path(os.environ.get("YADA_BENCHMARK_DB", "~/.local/share/yada-benchmark/yada.db")).expanduser()
QUESTIONS = ("W3", "R4", "M4", "X3", "U4")
CORE_COUNT = {"W3": 4, "R4": 4, "M4": 5, "X3": 4, "U4": 3}
MAX_CORE = max(CORE_COUNT.values())
SEPARATOR = "\n\n"
"""What joins a unit's segments."""


def passages(database: sqlite3.Connection) -> tuple[dict[str, str], dict[str, str]]:
    """Unit texts by unit ID, and block texts by block ID, rebuilt from the units.

    A unit's text is its spans' segments joined by a blank line, in order; a span ``[block, start, end, pages]`` is
    the block's characters ``start:end`` (offsets in the block's own text, not the unit's). A block split across
    units is its segments in order of ``start``."""
    units: dict[str, str] = {}
    blocks: dict[str, dict[int, str]] = {}
    for unit_id, text, spans in database.execute("select id, text, spans from units"):
        units[unit_id] = text
        at = 0
        for block, start, end, *_ in json.loads(spans):
            blocks.setdefault(block, {})[start] = text[at : at + end - start]
            at += end - start + len(SEPARATOR)
    return units, {block: _assemble(parts) for block, parts in blocks.items()}


def _assemble(parts: dict[int, str]) -> str:
    """A block's text from its segments, each at its own offset. Where a block is split across units the character
    at the split (a space or line break) is in neither unit; it is restored as a space."""
    text: list[str] = []
    for start in sorted(parts):
        text.extend(" " * (start - len(text)))
        text[start : start + len(parts[start])] = parts[start]
    return "".join(text)


def passage_text(citation: dict[str, Any], units: dict[str, str], blocks: dict[str, str]) -> str:
    if citation.get("unit_id") and citation["unit_id"] in units:
        return units[citation["unit_id"]]
    texts = [blocks[b] for b in citation.get("block_ids") or [] if b in blocks]
    return "\n\n".join(texts) if texts else "(the passage's text could not be resolved)"


def render(
    item: str, question: dict[str, Any], session: dict[str, Any], units: dict[str, str], blocks: dict[str, str]
) -> str:
    lines = [
        f"# {item}",
        "",
        f"**Question ({question['id']}):** {question['question']}",
        "",
        f"**Status declared by the answer:** {session['outcome']}",
        "",
        "## Answer",
        "",
        session["answer"] or "",
        "",
        "## Findings",
        "",
    ]
    lines += [
        f"{i}. {f['text']}" + (f" [{', '.join(f['citations'])}]" if f["citations"] else "")
        for i, f in enumerate(session["findings"], 1)
    ] or ["(none)"]
    lines += ["", "## Cited passages", ""]
    for citation in session["citations"]:
        if not citation.get("resolved", True):
            lines += [f"### {citation['key']}", "", "(the key names nothing shown in the session)", ""]
            continue
        pages = ", ".join(str(p) for p in citation.get("pages") or []) or "?"
        text = passage_text(citation, units, blocks).strip()
        lines += [f"### {citation['key']}: {citation.get('label', '')} (PDF p. {pages})", "", text, ""]
    if not session["citations"]:
        lines.append("(none)")
    return "\n".join(lines).rstrip() + "\n"


def criteria(question_id: str) -> str:
    """The question's section of the rubric (section 3)."""
    text = RUBRIC.read_text()
    start = text.index(f"### {question_id}:")
    end = min([i for i in (text.find("\n### ", start + 1), text.find("\n## ", start + 1)) if i > 0])
    return text[start:end].strip()


def evidence(question_id: str) -> str:
    truth = json.loads((BENCHMARK / "ground_truth" / f"{question_id}.json").read_text())
    lines = [f"# {question_id}: criteria and source evidence", "", criteria(question_id), "", "## Source evidence", ""]
    for note in truth.get("notes") or []:
        lines.append(f"- Note: {note}")
    lines.append("")
    for item in truth["evidence"]:
        lines += [
            f"### {item['id']} ({item['location']}; PDF p. {item['pdf_page']})",
            "",
            f"> {item['quote']}",
            "",
            item["states"],
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261126)
    parser.add_argument("runs", nargs="+")
    options = parser.parse_args()
    out: Path = options.out
    out.mkdir(parents=True, exist_ok=False)
    questions = {q["id"]: q for q in json.loads((BENCHMARK / "questions.json").read_text())["questions"]}
    units, blocks = passages(sqlite3.connect(DATABASE))

    collected: dict[str, list[dict[str, Any]]] = {q: [] for q in QUESTIONS}
    for run in options.runs:
        folder = BENCHMARK / "results" / run
        summary = json.loads((folder / "run.json").read_text())
        scored = folder / "scores.json"  # run-004 rubric scores: only the runs scored by it have them
        scores = json.loads(scored.read_text())["questions"] if scored.exists() else None
        for q in QUESTIONS:
            info = summary["questions"].get(q, {})
            path = folder / q / "session.json"
            if info.get("status") != "finished" or not path.exists():
                continue
            session = json.loads(path.read_text())
            if session["answer"] is None:
                continue
            original = scores.get(q, {}).get("score") if scores is not None else None
            entry = {"run": run, "session": session, "original_score": original, "scored": scores is not None}
            collected[q].append(entry)

    (out / "answers").mkdir()
    (out / "questions").mkdir()
    (out / "assessments").mkdir()
    (out / "sealed").mkdir()
    (out / "rubric.md").write_text(RUBRIC.read_text())
    key: dict[str, Any] = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "seed": options.seed,
        "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "runs": options.runs,
        "items": {},
    }
    rows = []
    for q in QUESTIONS:
        (out / "questions" / f"{q}.md").write_text(evidence(q))
        (out / "answers" / q).mkdir()
        entries = collected[q]
        random.Random(f"{options.seed}-{q}").shuffle(entries)
        for i, entry in enumerate(entries, 1):
            item = f"{q}-{i:02d}"
            session = entry["session"]
            (out / "answers" / q / f"{item}.md").write_text(render(item, questions[q], session, units, blocks))
            key["items"][item] = {
                "question": q,
                "run": entry["run"],
                "model": session["model"],
                "original_score": entry["original_score"],
                "original_rubric": "run-004 (results/<run>/scores.json)" if entry["scored"] else None,
            }
            rows.append({"item": item, "question": q, "core_count": CORE_COUNT[q], "gate": "" if q == "U4" else "n/a"})
    (out / "sealed" / "key.json").write_text(json.dumps(key, indent=1, ensure_ascii=False) + "\n")

    columns = ["item", "question", "core_count", "gate"] + [f"core_{n}" for n in range(1, MAX_CORE + 1)]
    columns += ["correctness", "grounding", "reasoning", "clarity", "deductions", "notes"]
    for name in ("template", "donna", "mike"):
        with (out / "assessments" / f"{name}.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            for row in rows:
                writer.writerow({c: row.get(c, "") for c in columns})
    print(json.dumps({q: len(collected[q]) for q in QUESTIONS}), "answers;", len(rows), "items")


if __name__ == "__main__":
    main()
