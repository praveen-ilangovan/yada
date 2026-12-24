"""Experiment 018: pooled, blinded answer packages for judging (the reviewers' decision of 2026-12-24).

    uv run python eval/experiments/laboratory/exp-018/blind.py runs/eval-001

For each question, one package (``blind/<question>.md``) holds:
- Experiment 018's two answers (gpt-6.2-sol, gpt-6-luna);
- Experiment 017's four condition C answers (its ``runs/eval-001/answers.jsonl``), so six answers per question;
- all in a random order under new random labels, with nothing else: no experiment, model, condition, outcome or
  trace;
- a missing answer as "(no answer)", as in Experiment 017.

The Experiment 017 answers are judged afresh here, under new labels. Their original judgements (Experiment 017's
``scores.json``) stay as they were.

The key (``blind/key.json``: label to ``"017/<session>"`` or ``"018/<session>"``) is kept from the judges. The judges
get Experiment 017's ``judge.md``, unchanged, with the rubric, the ground truth and, for S3 and S10, the register.
Everything here stays local (gitignored): the answers quote the benchmark editions.

``--pool-dir`` writes the packages somewhere else, for validation.
"""

from __future__ import annotations

import json
import secrets
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
EXP017 = HERE.parent / "exp-017"
QUESTIONS = json.loads((EXP017 / "questions.json").read_text(encoding="utf-8"))["questions"]


def answers_of(path: Path, experiment: str, condition: str | None = None) -> list[dict[str, Any]]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return [{**r, "experiment": experiment} for r in rows if condition is None or r["id"].endswith(f"--{condition}")]


def write_packages(folder: Path, answers: list[dict[str, Any]]) -> dict[str, str]:
    if (folder / "key.json").exists():
        raise SystemExit(f"{folder / 'key.json'} exists: packages are made once")
    folder.mkdir(parents=True, exist_ok=True)
    key: dict[str, str] = {}
    for question in QUESTIONS:
        mine = sorted((a for a in answers if a["question"] == question["id"]), key=lambda _: secrets.randbits(64))
        lines = [f"# {question['id']}", "", f"**Question:** {question['question']}", ""]
        for answer in mine:
            label = f"{question['id']}-{secrets.token_hex(3).upper()}"
            while label in key:
                label = f"{question['id']}-{secrets.token_hex(3).upper()}"
            key[label] = f"{answer['experiment']}/{answer['id']}"
            lines += [f"## Answer {label}", "", (answer["answer"] or "(no answer)").strip(), ""]
        (folder / f"{question['id']}.md").write_text("\n".join(lines), encoding="utf-8")
    (folder / "key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    return key


def main() -> None:
    out = HERE / sys.argv[1]
    folder = out / "blind"
    if "--pool-dir" in sys.argv:
        folder = Path(sys.argv[sys.argv.index("--pool-dir") + 1])
    pooled = answers_of(out / "answers.jsonl", "018") + answers_of(
        EXP017 / "runs" / "eval-001" / "answers.jsonl", "017", condition="C"
    )
    key = write_packages(folder, pooled)
    per = {q["id"]: sum(1 for v in key if v.startswith(q["id"] + "-")) for q in QUESTIONS}
    print(f"{len(key)} answers in {len(QUESTIONS)} packages: {per}")


if __name__ == "__main__":
    main()
