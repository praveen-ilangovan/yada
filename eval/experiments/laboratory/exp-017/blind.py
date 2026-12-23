"""Experiment 017: blinded answer packages for judging (see ``judge.md``).

    uv run python eval/experiments/laboratory/exp-017/blind.py runs/eval-001

From ``answers.jsonl`` (``analyse.py``), for each question, writes ``blind/<question>.md``: the question, then that
question's answers in a random order, each under a random label, with nothing else: no model, condition, outcome or
trace. A missing answer is included as "(no answer)", so that the judge sees how many sessions there were.

The labels are kept in ``blind/key.json``, which the judge does not see. Everything here is kept locally: answers
quote the benchmark editions.
"""

from __future__ import annotations

import json
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    out = HERE / sys.argv[1]
    folder = out / "blind"
    if (folder / "key.json").exists():
        raise SystemExit("blind/key.json exists: packages are made once")
    folder.mkdir()
    answers = [json.loads(line) for line in (out / "answers.jsonl").read_text(encoding="utf-8").splitlines()]
    questions = {q["id"]: q for q in json.loads((HERE / "questions.json").read_text(encoding="utf-8"))["questions"]}
    key: dict[str, str] = {}
    for question_id, question in questions.items():
        mine = [a for a in answers if a["question"] == question_id]
        order = sorted(mine, key=lambda _: secrets.randbits(64))
        lines = [f"# {question_id}", "", f"**Question:** {question['question']}", ""]
        for answer in order:
            label = f"{question_id}-{secrets.token_hex(3).upper()}"
            key[label] = answer["id"]
            lines += [f"## Answer {label}", "", (answer["answer"] or "(no answer)").strip(), ""]
        (folder / f"{question_id}.md").write_text("\n".join(lines), encoding="utf-8")
    (folder / "key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    print(f"{len(key)} answers in {len(questions)} packages")


if __name__ == "__main__":
    main()
