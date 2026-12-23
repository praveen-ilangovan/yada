"""Experiment 009: condition D, familiarisation without explicit planning, with qwen3.8-27b only (see PROTOCOL.md).

    uv run python eval/experiments/laboratory/exp-009/run.py --out runs/eval-001

Condition ``D``: after the system instructions and the question, Experiment 008's familiarisation prompt with ``bash``
for up to 5 responses; then, with no planning stage, Experiment 008's transition prompt and the unchanged 20-response
investigation (``laboratory/agent.py``).

The prompts, the familiarisation limit, the artefact archiving and every constant of the setup (collection, question,
profile) are imported from Experiment 008's runner, so they are identical by construction. ``--runs`` sessions run in
order, each in a fresh session and conversation; the model stays loaded throughout.

Each run is one JSON line in ``<out>/runs.jsonl`` (``condition`` "D", ``round``, the stages and the whole record), in
the shape Experiment 008's ``summarise.py`` reads. Artefacts go to ``<out>/artefacts/D/<round>/<question>/``.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import importlib.util
import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("exp008_run", HERE.parent / "exp-008" / "run.py")
assert _spec and _spec.loader
exp008 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp008)  # also puts the repository root on sys.path, for `laboratory`

from laboratory.agent import INSTRUCTIONS, investigate  # noqa: E402
from laboratory.session import IMAGE, Session  # noqa: E402
from yada.llm import llm_for_profile  # noqa: E402
from yada.model_profile import load_model_profile  # noqa: E402

CONDITIONS: dict[str, dict[str, Any]] = {
    "D": {
        "familiarise_prompt": exp008.FAMILIARISE_PROMPT,
        "familiarise_steps": exp008.FAMILIARISE_STEPS,
        "proceed_prompt": exp008.PROCEED_PROMPT,
    },
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    profile = load_model_profile(exp008.PROFILE, exp008.GARDEN)
    llm = llm_for_profile(profile)
    with (out / "runs.jsonl").open("a") as log:
        for round_ in range(1, args.runs + 1):
            for condition, stages in CONDITIONS.items():
                for qid, question in exp008.QUESTIONS.items():
                    started = dt.datetime.now(dt.UTC).isoformat()
                    with Session(collection=exp008.COLLECTION) as session:
                        run = investigate(llm, session, question, max_steps=20, **stages)
                        artefacts = exp008.keep_artefacts(session, out / "artefacts" / condition / str(round_) / qid)
                    record = {"condition": condition, "round": round_, "profile": exp008.PROFILE, "question_id": qid,
                              "started_at": started, "collection": exp008.COLLECTION, "image": IMAGE,
                              "instructions": INSTRUCTIONS, "stages": stages, "artefacts": artefacts,
                              "settings": profile.model_dump(mode="json", exclude_none=True),
                              **dataclasses.asdict(run)}  # fmt: skip
                    log.write(json.dumps(record) + "\n")
                    log.flush()
                    print(f"{condition}{round_} {qid}: {run.outcome[:120]}, familiarisation "
                          f"{len(run.familiarisation)} ({run.familiarisation_ended}), investigation "
                          f"{len(run.steps)} responses, {run.seconds:.1f} s", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
