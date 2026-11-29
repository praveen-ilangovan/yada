"""Build an anonymised, shuffled evaluation package for judging benchmark answers under the hybrid rubric
(``eval/corpus/benchmark/hybrid-rubric.md``).

For each run's final answers (a question whose run finished), the package holds:

- the answer's prose exactly as the model gave it (never scanned or changed);
- each passage it cites (the citations YADA recorded for it, ADR 0001), under its original
  key: its text as the source has it (the FEU or block the key names), with its document, location label and pages;
  and each citation that did not resolve, as YADA's validation warned;
- for runs before the final answer was a reply (logs with ``findings``), its findings and its declared status
  (``answered`` or ``not_found``), as those answers stated them.

With ``--revalidated``, each answer's citations, sources, validation and warnings are taken from
``revalidate_citations.py``'s output instead of its recorded session (the answer and the rest are the recording's).

Answers are shuffled within each question (seeded per question) and given item IDs (``W3-01``...). Execution status,
investigation and operational measures, model names and the original scores are not in the judges' files; they are
in ``sealed/key.json`` only. An original score is the run-004 rubric's (``results/<run>/scores.json``), which only
runs scored by it have; for any other run it is ``null``. The questions' criteria come from the rubric's section 3
and their evidence from ``ground_truth/``; the questions are those the rubric's section 3 has criteria for, each with
as many core criteria as its table lists.

    uv run python eval/build_evaluation_package.py --out DIR [--seed N] RUN [RUN ...]
"""

import argparse
import csv
import json
import os
import random
import re
import sqlite3
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BENCHMARK = Path(__file__).resolve().parent / "corpus" / "benchmark"
RUBRIC = BENCHMARK / "hybrid-rubric.md"
DATABASE = Path(os.environ.get("YADA_BENCHMARK_DB", "~/.local/share/yada-benchmark/yada.db")).expanduser()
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


def passage_text(
    citation: dict[str, Any], units: dict[str, str], blocks: dict[str, str], session: dict[str, Any] | None = None
) -> str:
    """A cited passage's text: its unit's, or its blocks' rebuilt from the units; for a block in no unit (a table of
    contents), the text the session's tools showed under its key, marked as such."""
    if citation.get("unit_id") and citation["unit_id"] in units:
        return units[citation["unit_id"]]
    texts = [blocks[b] for b in citation.get("block_ids") or [] if b in blocks]
    if texts:
        return "\n\n".join(texts)
    shown = shown_text(citation["key"], session) if session is not None else None
    if shown:
        return f"(as the session's tools showed it; the block is in no passage of the database)\n\n{shown}"
    return "(the passage's text could not be resolved)"


_SHOWN_KEY = re.compile(r"^\s*\[[A-Z]\d+\]", re.MULTILINE)


def shown_text(key: str, session: dict[str, Any]) -> str | None:
    """The text a tool result showed under ``[key]`` (its heading line dropped), up to the next key's line: the first
    result that shows it."""
    for call in session.get("tool_calls", []):
        result = call.get("result") or ""
        start = re.search(rf"^\s*\[{re.escape(key)}\][^\n]*\n", result, re.MULTILINE)
        if start is None:
            continue
        following = _SHOWN_KEY.search(result, start.end())
        return result[start.end() : following.start() if following else len(result)].strip() or None
    return None


def rubric_questions(rubric: Path = RUBRIC) -> dict[str, tuple[int, bool]]:
    """The questions the rubric's section 3 has criteria for, in its order: each with how many core criteria its table
    lists, and whether it has a gate (a ``| **Gate** |`` row). ``rubric``: the approved rubric, or a package's copy
    (which may end with section 3)."""
    text = rubric.read_text()
    start = text.index("\n## 3.")
    end = text.find("\n## ", start + 1)
    section = text[start : end if end != -1 else len(text)]
    found: dict[str, tuple[int, bool]] = {}
    for block in section.split("\n### ")[1:]:
        question = block.split(":", 1)[0].strip()
        cores = sum(1 for line in block.splitlines() if line.startswith("| Core "))
        gate = any(line.startswith("| **Gate**") for line in block.splitlines())
        found[question] = (cores, gate)
    return found


def render(
    item: str, question: dict[str, Any], session: dict[str, Any], units: dict[str, str], blocks: dict[str, str]
) -> str:
    lines = [
        f"# {item}",
        "",
        f"**Question ({question['id']}):** {question['question']}",
        "",
    ]
    legacy = "findings" in session  # an answer submitted with findings and a declared status
    if legacy:
        lines += [f"**Status declared by the answer:** {session['outcome']}", ""]
    lines += ["## Answer", "", session["answer"] or "", ""]
    if legacy:
        lines += ["## Findings", ""]
        lines += [
            f"{i}. {f['text']}" + (f" [{', '.join(f['citations'])}]" if f["citations"] else "")
            for i, f in enumerate(session["findings"], 1)
        ] or ["(none)"]
        lines.append("")
    cited = session["citations"] if legacy else session.get("sources", [])
    lines += ["## Cited passages", ""]
    for citation in cited:
        if not citation.get("resolved", True):
            lines += [f"### {citation['key']}", "", "(the key names nothing shown in the session)", ""]
            continue
        pages = ", ".join(str(p) for p in citation.get("pages") or []) or "?"
        text = passage_text(citation, units, blocks, session).strip()
        lines += [f"### {citation['key']}: {citation.get('label', '')} (PDF p. {pages})", "", text, ""]
    if not cited:
        lines.append("(none)")
    unresolved = [] if legacy else session.get("warnings", [])
    if unresolved:
        lines += ["", "## Citations that did not resolve", ""] + [f"- {warning}" for warning in unresolved]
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
    parser.add_argument(
        "--revalidated",
        type=Path,
        help="a revalidate_citations.py output: each answer's citations, sources, validation and warnings from it",
    )
    parser.add_argument("runs", nargs="+")
    options = parser.parse_args()
    out: Path = options.out
    out.mkdir(parents=True, exist_ok=False)
    questions = {q["id"]: q for q in json.loads((BENCHMARK / "questions.json").read_text())["questions"]}
    criteria_of = rubric_questions()
    QUESTIONS = tuple(criteria_of)
    max_core = max(cores for cores, _ in criteria_of.values())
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
            if options.revalidated is not None:
                revised = json.loads((options.revalidated / run / f"{q}.json").read_text())
                assert revised["session_id"] == session["session_id"], f"{run} {q}: another session"
                session = {**session, **{k: revised[k] for k in ("citations", "sources", "validation", "warnings")}}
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
        "revalidated": str(options.revalidated) if options.revalidated is not None else None,
        "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "runs": options.runs,
        "questions": list(QUESTIONS),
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
            cores, gated = criteria_of[q]
            rows.append({"item": item, "question": q, "core_count": cores, "gate": "" if gated else "n/a"})
    (out / "sealed" / "key.json").write_text(json.dumps(key, indent=1, ensure_ascii=False) + "\n")

    columns = ["item", "question", "core_count", "gate"] + [f"core_{n}" for n in range(1, max_core + 1)]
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
