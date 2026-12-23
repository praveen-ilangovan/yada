"""Experiment 006: the Experiment 005 anomaly investigation (Q2), on a collection that adds the document's context.

    uv run python eval/experiments/laboratory/exp-006/run.py --models gemma4-31b --out runs/eval-001

Experiment 005's runner, unchanged except for two constants:
- collection ``payments-r1000-with-context`` (``register.csv`` and ``context.txt``; see ``build.py``);
- the question: Q2, read from Experiment 005's ``expected.json`` so the prompt is exactly the one asked there.

The same image, ``bash`` tool, instructions, loop, response limit, resource limits and output policy as Experiments
004 and 005 (``laboratory/``, unchanged). Each (model, question) gets a fresh session and conversation, and one JSON
line in ``<out>/runs.jsonl``.

**Artefacts.** ``/workspace`` and ``/tmp`` are ``tmpfs`` and vanish with the container. So after each run, before
the session closes, the harness archives both with its own ``docker exec`` (outside the model's tool, so not
bounded by the output policy) and unpacks them under ``<out>/artefacts/<profile>/<question>/``.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

from yada.llm import llm_for_profile
from yada.model_profile import load_model_profile
from yada.settings import LlmProvider, Settings

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))  # the repository root, for `laboratory`

from laboratory.agent import INSTRUCTIONS, investigate
from laboratory.session import IMAGE, Session

HERE = Path(__file__).resolve().parent
GARDEN = HERE.parents[3] / "config" / "models"
COLLECTION = "payments-r1000-with-context"
EXP_005 = json.loads((HERE.parent / "exp-005" / "expected.json").read_text())
QUESTIONS = {q["id"]: q["question"] for q in EXP_005["questions"] if q["id"] == "Q2"}


def keep_artefacts(session: Session, into: Path) -> list[str]:
    """Unpack the session's ``/workspace`` and ``/tmp`` under ``into``; the files kept, relative to it."""
    kept: list[str] = []
    for area in ("workspace", "tmp"):
        archive = subprocess.run(
            ["docker", "exec", str(session.container), "tar", "-C", f"/{area}", "-cf", "-", "."],
            capture_output=True,
            check=False,
        )
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
            members = [m for m in tar.getmembers() if m.isfile()]
            if members:
                tar.extractall(into / area, members=members, filter="data")
                kept += [f"{area}/{m.name.removeprefix('./')}" for m in members]
    return kept


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", required=True)
    parser.add_argument("--questions", default=",".join(QUESTIONS))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    settings = Settings()
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    with (out / "runs.jsonl").open("a") as log:
        for name in args.models.split(","):
            profile = load_model_profile(name, GARDEN)
            key = None
            if profile.provider is not LlmProvider.OLLAMA and settings.llm_api_key:
                key = settings.llm_api_key.get_secret_value()
            llm = llm_for_profile(profile, key)
            for qid in args.questions.split(","):
                started = dt.datetime.now(dt.UTC).isoformat()
                with Session(collection=COLLECTION) as session:
                    run = investigate(llm, session, QUESTIONS[qid], max_steps=20)
                    artefacts = keep_artefacts(session, out / "artefacts" / name / qid)
                record = {"profile": name, "question_id": qid, "started_at": started, "collection": COLLECTION,
                          "image": IMAGE, "instructions": INSTRUCTIONS, "artefacts": artefacts,
                          "settings": profile.model_dump(mode="json", exclude_none=True),
                          **dataclasses.asdict(run)}  # fmt: skip
                log.write(json.dumps(record) + "\n")
                log.flush()
                print(f"{name} {qid}: {run.outcome}, {len(run.steps)} steps, {run.seconds:.1f} s, "
                      f"{len(artefacts)} artefacts", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
