"""Experiment 012: Experiment 011 repeated in the enriched image, yada-laboratory:002 (see PROTOCOL.md).

    uv run python eval/experiments/laboratory/exp-012/run.py --models gemma4-31b --out runs/eval-001

**The changes from Experiment 011:**
- the image: ``IMAGE_012`` (built from ``laboratory/image-002/``) instead of ``yada-laboratory:001``;
- the environment description: this folder's ``environment.txt``, updated for that image. The system instructions
  are ``INSTRUCTIONS`` (unchanged), a blank line and that text, passed through ``investigate(..., instructions=...)``.

**Imported from Experiment 010's runner, so identical by construction:** the prompt, the collections
(``exp010-a1-{pdf,docx,md,xlsx}``), the per-model format order and the artefact archiving.

The image, tool, loop, response limit, resource limits and output policy are unchanged. Each run's record holds the
effective ``instructions`` and the ``environment`` text, as well as the full trace.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("exp010_run", HERE.parent / "exp-010" / "run.py")
assert _spec and _spec.loader
exp010 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp010)  # also puts the repository root on sys.path, for `laboratory`

from laboratory.agent import INSTRUCTIONS, investigate  # noqa: E402
from laboratory.session import Session  # noqa: E402
from yada.llm import llm_for_profile  # noqa: E402
from yada.model_profile import load_model_profile  # noqa: E402

ENVIRONMENT = (HERE / "environment.txt").read_text(encoding="utf-8").rstrip("\n")
SYSTEM = f"{INSTRUCTIONS}\n\n{ENVIRONMENT}"
IMAGE_012 = "yada-laboratory:002"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "system-instructions.txt").write_text(SYSTEM + "\n", encoding="utf-8")
    environment_sha256 = hashlib.sha256(ENVIRONMENT.encode()).hexdigest()
    with (out / "runs.jsonl").open("a") as log:
        for name in args.models.split(","):
            profile = load_model_profile(name, exp010.GARDEN)
            llm = llm_for_profile(profile)
            for fmt in exp010.ORDER[name]:
                collection = f"exp010-a1-{fmt}"
                started = dt.datetime.now(dt.UTC).isoformat()
                with Session(image=IMAGE_012, collection=collection) as session:
                    run = investigate(llm, session, exp010.PROMPT, max_steps=20, instructions=SYSTEM)
                    artefacts = exp010.keep_artefacts(session, out / "artefacts" / name / fmt)
                record = {"profile": name, "format": fmt, "question_id": f"A1-{fmt}", "started_at": started,
                          "collection": collection, "image": IMAGE_012, "instructions": SYSTEM,
                          "environment": ENVIRONMENT, "environment_sha256": environment_sha256,
                          "prompt": exp010.PROMPT, "artefacts": artefacts,
                          "settings": profile.model_dump(mode="json", exclude_none=True),
                          **dataclasses.asdict(run)}  # fmt: skip
                log.write(json.dumps(record) + "\n")
                log.flush()
                print(f"{name} {fmt}: {run.outcome[:100]}, {len(run.steps)} steps, {run.seconds:.1f} s, "
                      f"{len(artefacts)} artefacts", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
