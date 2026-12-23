"""Experiment 015: persistent Python and programmatic model invocation, qwen3.8-27b on W3 (see PROTOCOL.md).

    uv run python eval/experiments/laboratory/exp-015/run.py --arms B,C --out runs/eval-001

**From Experiment 013's runner, unchanged:**
- the collection, which is checked;
- W3, verbatim;
- ``INSTRUCTIONS``;
- the context observability, with replay verification after each session.

**The baseline (arm A)** is Experiment 014's 100-response, undisclosed session (condition C). It is not re-run.

| Arm | Tools | System instructions |
|---|---|---|
| B | ``bash``, ``python`` (``llm_query``) | ``INSTRUCTIONS`` plus this folder's ``environment.txt`` |
| C | as B | as B, plus a one-entry skill catalogue; ``/skills/persistent-python`` mounted read-only |

**``environment.txt``:** Experiment 012's, plus factual lines on the new capabilities.

**The rest:** image 003, 100 responses, and the profile's model for both the investigator and ``llm_query``.

**Kept locally** (``.gitignore``): the raw traces and artefacts, and every ``llm_query`` prompt and reply
(``subcalls.jsonl``).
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
ROOT = HERE.parents[3]
_spec = importlib.util.spec_from_file_location("exp013_run", HERE.parent / "exp-013" / "run.py")
assert _spec and _spec.loader
exp013 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp013)  # also puts the repository root on sys.path, for `laboratory`

from laboratory.agent import INSTRUCTIONS, investigate  # noqa: E402
from laboratory.context import ObservedLlm, verify  # noqa: E402
from laboratory.llm_query import Broker  # noqa: E402
from laboratory.python_tool import PythonTool  # noqa: E402
from laboratory.session import Session  # noqa: E402
from yada.llm import llm_for_profile  # noqa: E402
from yada.model_profile import load_model_profile  # noqa: E402

IMAGE = "yada-laboratory:003"
PROFILE = "qwen3.8-27b"
MAX_STEPS = 100
SKILL = "persistent-python"
SKILL_FILE = ROOT / "laboratory" / "skills" / SKILL / "SKILL.md"
ENVIRONMENT = (HERE / "environment.txt").read_text(encoding="utf-8").rstrip("\n")


def skill_description() -> str:
    """The skill's ``description`` from its front matter, verbatim."""
    for line in SKILL_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("description:"):
            return line.removeprefix("description:").strip()
    raise ValueError("the skill has no description")


CATALOGUE = (
    "Skills: documentation for this environment is in /skills (read-only).\n"
    f"- {SKILL} (/skills/{SKILL}/SKILL.md): {skill_description()}"
)
SYSTEM = {
    "B": f"{INSTRUCTIONS}\n\n{ENVIRONMENT}",
    "C": f"{INSTRUCTIONS}\n\n{ENVIRONMENT}\n\n{CATALOGUE}",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--arms", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    question = exp013.question()
    document = exp013.checked_collection()
    profile = load_model_profile(PROFILE, exp013.exp010.GARDEN)
    skill_sha256 = hashlib.sha256(SKILL_FILE.read_bytes()).hexdigest()
    with (
        (out / "runs.jsonl").open("a") as log,
        (out / "context.jsonl").open("a") as context_log,
        (out / "subcalls.jsonl").open("a") as subcall_log,
    ):
        for arm in args.arms.split(","):
            instructions = SYSTEM[arm]
            (out / f"system-instructions-{arm}.txt").write_text(instructions + "\n", encoding="utf-8")
            observed = ObservedLlm(llm_for_profile(profile), profile.context_window, profile.max_output_tokens)
            broker = Broker(profile.name, profile.context_window, profile.max_output_tokens)
            skills = [SKILL] if arm == "C" else []
            started = dt.datetime.now(dt.UTC).isoformat()
            with Session(image=IMAGE, collection=exp013.COLLECTION, kernel=True, skills=skills) as session:
                tool = PythonTool(session, broker)
                run = investigate(observed, session, question, max_steps=MAX_STEPS, instructions=instructions,
                                  python=tool)  # fmt: skip
                artefacts = exp013.exp010.keep_artefacts(session, out / "artefacts" / arm)
                restarts = session.kernel_restarts
            verified_at = dt.datetime.now(dt.UTC).isoformat()
            verify(observed, profile.name)
            summary = exp013.context_summary(observed.records, run.outcome, MAX_STEPS, len(run.steps))
            context = {"arm": arm, "profile": PROFILE, "started_at": started, "verified_at": verified_at,
                       "summary": summary, "responses": [r.as_record() for r in observed.records]}  # fmt: skip
            record = {"arm": arm, "max_steps": MAX_STEPS, "profile": PROFILE, "question_id": exp013.QUESTION_ID,
                      "question": question, "started_at": started, "collection": exp013.COLLECTION,
                      "document": document, "image": IMAGE, "instructions": instructions,
                      "environment_sha256": hashlib.sha256(ENVIRONMENT.encode()).hexdigest(),
                      "skills": skills, "skill_sha256": skill_sha256 if skills else None,
                      "artefacts": artefacts, "kernel_restarts": restarts,
                      "python_seconds": round(tool.used_seconds, 1), "python_executions": tool.executions,
                      "subcalls": [c.as_record(prompt=False) for c in broker.records],
                      "settings": profile.model_dump(mode="json", exclude_none=True), "context": context,
                      **dataclasses.asdict(run)}  # fmt: skip
            log.write(json.dumps(record) + "\n")
            log.flush()
            context_log.write(json.dumps(context) + "\n")
            context_log.flush()
            for call in broker.records:
                subcall_log.write(json.dumps({"arm": arm, **call.as_record()}) + "\n")
            subcall_log.flush()
            print(f"{arm}: {run.outcome[:100]}, {len(run.steps)} responses, {run.seconds:.1f} s; "
                  f"{tool.executions} python calls, {len(broker.records)} llm_query calls, {restarts} restarts; "
                  f"peak prompt {summary['peak_input_tokens']}; truncation confirmed "
                  f"{summary['confirmed_truncation']}, suspected {summary['suspected_truncation']}",
                  flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
