"""Experiment 007: an explicit planning stage before the investigation, against a baseline in the same sitting.

    uv run python eval/experiments/laboratory/exp-007/run.py --models gemma4-31b --out runs/eval-001

Experiment 006's runner, unchanged except for the two conditions:
- ``baseline``: ``investigate()`` exactly as in Experiment 006;
- ``planning``: ``investigate()`` with ``PLAN_PROMPT`` and ``PROCEED_PROMPT``. After the question, the model is asked
  ``PLAN_PROMPT`` with no tool offered; its plan stays in the conversation; then ``PROCEED_PROMPT`` starts the
  unchanged loop with its full 20-response limit (``laboratory/agent.py``).

The same collection (``payments-r1000-with-context``), question (Experiment 005's Q2, read verbatim), profiles,
image, ``bash`` tool, system instructions, limits and output policy as Experiment 006. For each model, ``--conditions``
run in the order given, each in a fresh session and conversation; the model stays loaded between them.

Each run is one JSON line in ``<out>/runs.jsonl`` with its ``condition`` and, for planning, the prompts and the plan
(``plan``: text, reasoning, tokens, time). Artefacts go to ``<out>/artefacts/<condition>/<profile>/<question>/``.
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
PLAN_PROMPT = "Read the user's question. How would you go about investigating it?"
PROCEED_PROMPT = "Now carry out the investigation."
PROMPTS = {"baseline": {}, "planning": {"plan_prompt": PLAN_PROMPT, "proceed_prompt": PROCEED_PROMPT}}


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
    parser.add_argument("--conditions", default="baseline,planning")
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
            for condition in args.conditions.split(","):
                for qid in args.questions.split(","):
                    started = dt.datetime.now(dt.UTC).isoformat()
                    with Session(collection=COLLECTION) as session:
                        run = investigate(llm, session, QUESTIONS[qid], max_steps=20, **PROMPTS[condition])
                        artefacts = keep_artefacts(session, out / "artefacts" / condition / name / qid)
                    record = {"condition": condition, "profile": name, "question_id": qid, "started_at": started,
                              "collection": COLLECTION, "image": IMAGE, "instructions": INSTRUCTIONS,
                              "prompts": PROMPTS[condition], "artefacts": artefacts,
                              "settings": profile.model_dump(mode="json", exclude_none=True),
                              **dataclasses.asdict(run)}  # fmt: skip
                    log.write(json.dumps(record) + "\n")
                    log.flush()
                    planned = f", plan {run.plan.model_seconds:.1f} s" if run.plan else ""
                    print(f"{name} {condition} {qid}: {run.outcome}, {len(run.steps)} steps, {run.seconds:.1f} s"
                          f"{planned}, {len(artefacts)} artefacts", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
