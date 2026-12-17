"""repeat-001: the blind judging packet for the 144 answers (run-001's 48 table-question answers and the 96 new ones).

The packet holds run-001's judging material for the 24 questions with a gold table (questions, expected answers,
evidence, the tables as parsed) and every answer verbatim from its ``session.json`` (``answer``: the reply without the
CLI's sources, citation status and session lines, as run-001's packet used it), under fresh random IDs, shuffled. The
key (answer ID -> run, condition, question) is written outside the repository, to be moved into ``judging/`` only
after the judge has finished.

    uv run python eval/experiments/table-raw-baseline/runs/bert/repeat-001/build_packet.py KEY_PATH
"""

import json
import random
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BERT = HERE.parent
RUNS = {name: BERT / name for name in ("run-001", "run-002-qwen3.6", "run-002-gemma4")}
CONDITIONS = ("base", "raw")


def main() -> None:
    key_path = Path(sys.argv[1])
    original = json.loads((BERT / "run-001" / "judging" / "packet.json").read_text())
    questions = [q for q in original["questions"] if q["gold"]]
    assert len(questions) == 24, len(questions)
    answers, key = [], {}
    for run, folder in RUNS.items():
        for condition in CONDITIONS:
            for q in questions:
                text = json.loads((folder / "analyser" / condition / q["id"] / "session.json").read_text())["answer"]
                answer_id = "X" + secrets.token_hex(4)
                answers.append({"answer_id": answer_id, "question_id": q["id"], "answer": text})
                key[answer_id] = {"run": run, "condition": condition, "question": q["id"]}
    assert len(answers) == 144
    random.SystemRandom().shuffle(answers)
    answers.sort(key=lambda a: [q["id"] for q in questions].index(a["question_id"]))
    by_question: dict[str, list] = {}
    for a in answers:
        by_question.setdefault(a["question_id"], []).append(a)
    for group in by_question.values():
        random.SystemRandom().shuffle(group)
    packet = {
        "instructions": "see prompt",
        "tables_as_parsed": original["tables_as_parsed"],
        "questions": questions,
        "answers": [a for q in questions for a in by_question[q["id"]]],
    }
    (HERE / "judging").mkdir(exist_ok=True)
    (HERE / "judging" / "packet.json").write_text(json.dumps(packet, indent=1, ensure_ascii=False) + "\n")
    key_path.write_text(json.dumps(key, indent=1) + "\n")
    print(f"packet: {len(packet['answers'])} answers, {len(questions)} questions; key at {key_path}")


if __name__ == "__main__":
    main()
