"""Experiment 008: informed against uninformed planning, against a baseline, with qwen3.8-27b only (see PROTOCOL.md).

    uv run python eval/experiments/laboratory/exp-008/run.py --out runs/eval-001

Experiment 007's runner, with three conditions (``laboratory/agent.py``):
- ``A``, baseline: ``investigate()`` unchanged;
- ``B``, uninformed planning: a structured plan (``PLAN_SCHEMA``), asked with ``PLAN_PROMPT`` and no tool, right after
  the question; then ``PROCEED_PROMPT`` and the unchanged 20-response investigation;
- ``C``, informed planning: first ``FAMILIARISE_PROMPT`` with ``bash``, up to 5 responses; then as ``B``.

A planning-stage failure (tool calls, or no structurally valid plan) ends the run, recorded; nothing is retried.

The same collection (``payments-r1000-with-context``), question (Experiment 005's Q2, verbatim), profile, image, tool,
system instructions, limits and output policy as Experiments 006 and 007. ``--rounds`` rounds of ``--conditions`` in
order (A, B, C, A, B, C, …), each in a fresh session and conversation; the model stays loaded throughout.

Each run is one JSON line in ``<out>/runs.jsonl``: its ``condition``, ``round``, prompts and the whole record
(familiarisation, plan, investigation; every response, reasoning, tool call and result). Artefacts go to
``<out>/artefacts/<condition>/<round>/<question>/``.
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
from typing import Any

from yada.llm import llm_for_profile
from yada.model_profile import load_model_profile

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))  # the repository root, for `laboratory`

from laboratory.agent import INSTRUCTIONS, PLAN_SCHEMA, investigate
from laboratory.session import IMAGE, Session

HERE = Path(__file__).resolve().parent
GARDEN = HERE.parents[3] / "config" / "models"
COLLECTION = "payments-r1000-with-context"
EXP_005 = json.loads((HERE.parent / "exp-005" / "expected.json").read_text())
QUESTIONS = {q["id"]: q["question"] for q in EXP_005["questions"] if q["id"] == "Q2"}
PROFILE = "qwen3.8-27b"
FAMILIARISE_PROMPT = (
    "Familiarise yourself with the available documents and the context relevant to the user's question. Do not "
    "attempt to answer the question or conduct the investigation yet."
)
PLAN_PROMPT = (
    "Based on the information currently available to you, produce a plan for investigating the user's question. "
    "Describe the checks you intend to perform and how you intend to perform them. Do not execute the plan or answer "
    "the user's question yet."
)
PROCEED_PROMPT = "Now carry out the investigation."
FAMILIARISE_STEPS = 5
PLANNED: dict[str, Any] = {"plan_prompt": PLAN_PROMPT, "proceed_prompt": PROCEED_PROMPT, "plan_schema": PLAN_SCHEMA}
CONDITIONS: dict[str, dict[str, Any]] = {
    "A": {},
    "B": PLANNED,
    "C": {"familiarise_prompt": FAMILIARISE_PROMPT, "familiarise_steps": FAMILIARISE_STEPS, **PLANNED},
}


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
    parser.add_argument("--conditions", default="A,B,C")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    profile = load_model_profile(PROFILE, GARDEN)
    llm = llm_for_profile(profile)
    with (out / "runs.jsonl").open("a") as log:
        for round_ in range(1, args.rounds + 1):
            for condition in args.conditions.split(","):
                for qid, question in QUESTIONS.items():
                    started = dt.datetime.now(dt.UTC).isoformat()
                    with Session(collection=COLLECTION) as session:
                        run = investigate(llm, session, question, max_steps=20, **CONDITIONS[condition])
                        artefacts = keep_artefacts(session, out / "artefacts" / condition / str(round_) / qid)
                    record = {"condition": condition, "round": round_, "profile": PROFILE, "question_id": qid,
                              "started_at": started, "collection": COLLECTION, "image": IMAGE,
                              "instructions": INSTRUCTIONS, "stages": CONDITIONS[condition], "artefacts": artefacts,
                              "settings": profile.model_dump(mode="json", exclude_none=True),
                              **dataclasses.asdict(run)}  # fmt: skip
                    log.write(json.dumps(record) + "\n")
                    log.flush()
                    print(f"{condition}{round_} {qid}: {run.outcome[:120]}, familiarisation "
                          f"{len(run.familiarisation)} ({run.familiarisation_ended}), plan "
                          f"{len(run.plan_steps) if run.plan_steps else '-'} steps, investigation "
                          f"{len(run.steps)} responses, {run.seconds:.1f} s", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
