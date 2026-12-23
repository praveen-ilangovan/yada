"""Experiment 014: response budget awareness, qwen3.8-27b on W3 (see PROTOCOL.md).

    uv run python eval/experiments/laboratory/exp-014/run.py --conditions B,C,D --out runs/eval-001

**Everything is Experiment 013's, imported from its runner:**
- the collection, which is checked;
- W3, verbatim;
- image 002 and the system instructions;
- the context observability, with replay verification after each session.

**Only two things vary by condition:** the response limit (``max_steps``), and whether the budget is disclosed
(``investigate(..., disclose_budget=True)``).

| Condition | Responses | Budget disclosed |
|---|---|---|
| A (baseline) | 20 | no: Experiment 013's qwen3.8-27b session, not re-run |
| B | 20 | yes |
| C | 100 | no |
| D | 100 | yes |

Raw traces and artefacts are kept locally only, as in Experiment 013.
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
_spec = importlib.util.spec_from_file_location("exp013_run", HERE.parent / "exp-013" / "run.py")
assert _spec and _spec.loader
exp013 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp013)  # also puts the repository root on sys.path, for `laboratory`

from laboratory.agent import budget_instruction, investigate  # noqa: E402
from laboratory.context import ObservedLlm, verify  # noqa: E402
from laboratory.session import Session  # noqa: E402
from yada.llm import llm_for_profile  # noqa: E402
from yada.model_profile import load_model_profile  # noqa: E402

PROFILE = "qwen3.8-27b"
CONDITIONS = {"B": (20, True), "C": (100, False), "D": (100, True)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--conditions", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    text = exp013.question()
    document = exp013.checked_collection()
    profile = load_model_profile(PROFILE, exp013.exp010.GARDEN)
    with (out / "runs.jsonl").open("a") as log, (out / "context.jsonl").open("a") as context_log:
        for condition in args.conditions.split(","):
            max_steps, disclosed = CONDITIONS[condition]
            instructions = exp013.SYSTEM + (f"\n\n{budget_instruction(max_steps)}" if disclosed else "")
            (out / f"system-instructions-{condition}.txt").write_text(instructions + "\n", encoding="utf-8")
            observed = ObservedLlm(llm_for_profile(profile), profile.context_window, profile.max_output_tokens)
            started = dt.datetime.now(dt.UTC).isoformat()
            with Session(image=exp013.IMAGE, collection=exp013.COLLECTION) as session:
                run = investigate(observed, session, text, max_steps=max_steps, instructions=exp013.SYSTEM,
                                  disclose_budget=disclosed)  # fmt: skip
                artefacts = exp013.exp010.keep_artefacts(session, out / "artefacts" / condition)
            verified_at = dt.datetime.now(dt.UTC).isoformat()
            verify(observed, profile.name)
            summary = exp013.context_summary(observed.records, run.outcome, max_steps, len(run.steps))
            context = {"condition": condition, "profile": PROFILE, "started_at": started, "verified_at": verified_at,
                       "summary": summary, "responses": [r.as_record() for r in observed.records]}  # fmt: skip
            record = {"condition": condition, "max_steps": max_steps, "budget_disclosed": disclosed,
                      "profile": PROFILE, "question_id": exp013.QUESTION_ID, "question": text, "started_at": started,
                      "collection": exp013.COLLECTION, "document": document, "image": exp013.IMAGE,
                      "instructions": instructions, "environment_sha256":
                      hashlib.sha256(exp013.ENVIRONMENT.encode()).hexdigest(), "artefacts": artefacts,
                      "settings": profile.model_dump(mode="json", exclude_none=True), "context": context,
                      **dataclasses.asdict(run)}  # fmt: skip
            log.write(json.dumps(record) + "\n")
            log.flush()
            context_log.write(json.dumps(context) + "\n")
            context_log.flush()
            print(f"{condition}: {run.outcome[:100]}, {len(run.steps)} responses, {run.seconds:.1f} s; peak prompt "
                  f"{summary['peak_input_tokens']} of {profile.context_window}; truncation confirmed "
                  f"{summary['confirmed_truncation']}, suspected {summary['suspected_truncation']}",
                  flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
