"""Experiment 010: one document (A1) in four formats, one summary prompt, four models (see PROTOCOL.md).

    uv run python eval/experiments/laboratory/exp-010/run.py --models gemma4-31b --out runs/eval-001

Experiment 006's runner, unchanged except for what is asked and where:
- the prompt: ``PROMPT``, the same in every session;
- the collections: ``exp010-a1-{pdf,docx,md,xlsx}``, each holding only ``document.<ext>``;
- the order of formats per model: ``ORDER`` (a Latin square).

The same image, ``bash`` tool, instructions, loop, response limit, resource limits and output policy as before
(``laboratory/``, unchanged). Each (model, format) gets a fresh session and conversation, and one JSON line in
``<out>/runs.jsonl``. ``/workspace`` and ``/tmp`` are archived after each session under
``<out>/artefacts/<profile>/<format>/``.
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
PROMPT = "Read the document in the collection and summarise its contents."
ORDER = {
    "gemma4-31b": ["pdf", "docx", "md", "xlsx"],
    "gpt-oss-20b": ["docx", "md", "xlsx", "pdf"],
    "qwen3.6-35b-a3b": ["md", "xlsx", "pdf", "docx"],
    "qwen3.8-27b": ["xlsx", "pdf", "docx", "md"],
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
    parser.add_argument("--models", required=True)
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
            for fmt in ORDER[name]:
                collection = f"exp010-a1-{fmt}"
                started = dt.datetime.now(dt.UTC).isoformat()
                with Session(collection=collection) as session:
                    run = investigate(llm, session, PROMPT, max_steps=20)
                    artefacts = keep_artefacts(session, out / "artefacts" / name / fmt)
                record = {"profile": name, "format": fmt, "question_id": f"A1-{fmt}", "started_at": started,
                          "collection": collection, "image": IMAGE, "instructions": INSTRUCTIONS, "prompt": PROMPT,
                          "artefacts": artefacts, "settings": profile.model_dump(mode="json", exclude_none=True),
                          **dataclasses.asdict(run)}  # fmt: skip
                log.write(json.dumps(record) + "\n")
                log.flush()
                print(f"{name} {fmt}: {run.outcome[:100]}, {len(run.steps)} steps, {run.seconds:.1f} s, "
                      f"{len(artefacts)} artefacts", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
