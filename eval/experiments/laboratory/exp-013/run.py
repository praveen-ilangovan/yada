"""Experiment 013: benchmark question W3 on War and Peace, in the enriched image, with context observability.

    uv run python eval/experiments/laboratory/exp-013/run.py --models gemma4-31b --out runs/eval-001

See PROTOCOL.md for the full design.

**As in Experiment 012:**
- the image, ``yada-laboratory:002``;
- the system instructions: ``INSTRUCTIONS``, a blank line, then Experiment 012's ``environment.txt``, unchanged;
- the ``bash`` tool, the loop, the 20-response limit, the resource limits and the output bound;
- the four garden models at their profiles.

**New:**
- **The collection,** ``exp013-war-and-peace``: only the benchmark's War and Peace PDF, checked against the
  benchmark manifest's SHA-256.
- **The question:** W3, verbatim from ``eval/corpus/benchmark/questions.json``.
- **One session per model.**
- **Context observability** (``laboratory.context``):
  - the model client is wrapped, and each response's occupancy is recorded;
  - after the session, every request is sent again with ``truncate: false`` to confirm or rule out truncation.

  Nothing about the conversation changes.

**Kept locally, not committed** (``.gitignore``; ``eval/corpus/benchmark/EXCLUDED.md``): the raw traces
(``runs.jsonl``) and the workspace artefacts, because they reproduce the edition's text.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
_spec = importlib.util.spec_from_file_location("exp010_run", HERE.parent / "exp-010" / "run.py")
assert _spec and _spec.loader
exp010 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp010)  # also puts the repository root on sys.path, for `laboratory`

from laboratory.agent import INSTRUCTIONS, investigate  # noqa: E402
from laboratory.context import ObservedLlm, Occupancy, verify  # noqa: E402
from laboratory.session import Session  # noqa: E402
from yada.llm import llm_for_profile  # noqa: E402
from yada.model_profile import load_model_profile  # noqa: E402

ENVIRONMENT = (HERE.parent / "exp-012" / "environment.txt").read_text(encoding="utf-8").rstrip("\n")
SYSTEM = f"{INSTRUCTIONS}\n\n{ENVIRONMENT}"
IMAGE = "yada-laboratory:002"
COLLECTION = "exp013-war-and-peace"
BENCHMARK = ROOT / "eval" / "corpus" / "benchmark"
QUESTION_ID = "W3"


def question() -> str:
    questions = json.loads((BENCHMARK / "questions.json").read_text(encoding="utf-8"))["questions"]
    return str(next(q for q in questions if q["id"] == QUESTION_ID)["question"])


def checked_collection() -> dict[str, str]:
    """The collection's only file and its SHA-256, which must be the benchmark manifest's."""
    files = sorted((ROOT / "laboratory" / "collections" / COLLECTION).iterdir())
    assert len(files) == 1, f"{COLLECTION} must hold only the PDF"
    entry = next(e for e in json.loads((BENCHMARK / "manifest.json").read_text()) if e["id"] == "war-and-peace")
    digest = hashlib.sha256(files[0].read_bytes()).hexdigest()
    assert files[0].name == entry["filename"] and digest == entry["sha256"], "not the benchmark's PDF"
    return {"filename": files[0].name, "sha256": digest}


def context_summary(records: list[Occupancy], outcome: str, max_steps: int, steps: int) -> dict[str, Any]:
    reported = [r for r in records if r.input_tokens is not None]
    return {
        "responses": len(records),
        "peak_input_tokens": max((r.input_tokens or 0 for r in reported), default=None),
        "peak_occupancy": max((r.occupancy or 0.0 for r in reported), default=None),
        "least_remaining": min((r.remaining or 0 for r in reported), default=None),
        "output_tokens": sum(r.output_tokens or 0 for r in reported),
        "suspected_truncation": [r.response for r in records if r.truncation == "suspected"],
        "refuted_truncation": [r.response for r in records if r.truncation == "refuted"],
        "confirmed_truncation": [r.response for r in records if r.truncation == "confirmed"],
        "unverified": [r.response for r in records if (r.verified or "").startswith("not verified")],
        "window_reached": [r.response for r in records if r.window_reached],
        "output_limit_reached": [r.response for r in records if r.output_limit_reached],
        "response_limit_reached": outcome == "step limit" and steps == max_steps,
        "context_limit_reached": any(r.truncation == "confirmed" or r.window_reached for r in records),
        "termination": outcome,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "system-instructions.txt").write_text(SYSTEM + "\n", encoding="utf-8")
    text = question()
    document = checked_collection()
    environment_sha256 = hashlib.sha256(ENVIRONMENT.encode()).hexdigest()
    with (out / "runs.jsonl").open("a") as log, (out / "context.jsonl").open("a") as context_log:
        for name in args.models.split(","):
            profile = load_model_profile(name, exp010.GARDEN)
            observed = ObservedLlm(llm_for_profile(profile), profile.context_window, profile.max_output_tokens)
            started = dt.datetime.now(dt.UTC).isoformat()
            with Session(image=IMAGE, collection=COLLECTION) as session:
                run = investigate(observed, session, text, max_steps=20, instructions=SYSTEM)
                artefacts = exp010.keep_artefacts(session, out / "artefacts" / name)
            verified_at = dt.datetime.now(dt.UTC).isoformat()
            verify(observed, profile.name)
            summary = context_summary(observed.records, run.outcome, 20, len(run.steps))
            context = {"profile": name, "started_at": started, "verified_at": verified_at, "summary": summary,
                       "responses": [r.as_record() for r in observed.records]}  # fmt: skip
            record = {"profile": name, "question_id": QUESTION_ID, "question": text, "started_at": started,
                      "collection": COLLECTION, "document": document, "image": IMAGE, "instructions": SYSTEM,
                      "environment": ENVIRONMENT, "environment_sha256": environment_sha256, "artefacts": artefacts,
                      "settings": profile.model_dump(mode="json", exclude_none=True), "context": context,
                      **dataclasses.asdict(run)}  # fmt: skip
            log.write(json.dumps(record) + "\n")
            log.flush()
            context_log.write(json.dumps(context) + "\n")
            context_log.flush()
            print(f"{name}: {run.outcome[:100]}, {len(run.steps)} responses, {run.seconds:.1f} s, "
                  f"{len(artefacts)} artefacts; peak prompt {summary['peak_input_tokens']} of "
                  f"{profile.context_window}; truncation confirmed {summary['confirmed_truncation']}, "
                  f"suspected {summary['suspected_truncation']}", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
