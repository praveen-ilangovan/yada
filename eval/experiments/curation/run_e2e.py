"""Focused end-to-end evaluation: condensation (A) against deterministic assembly (B), reviewers' decision of
2026-12-19.

    uv run python eval/experiments/curation/run_e2e.py RUN_ID CONDITION

``CONDITION`` is ``A`` (``YADA_CURATION_METHOD=condensation``) or ``B`` (``assembly``). The two run in parallel, as
separate processes; each runs its three repetitions in turn, each repetition on its own copy of run-001's libraries.

**Everything else is run-002's Sol configuration, through run-002's own runner (``single-table/run_frontier.py``):**
- investigator ``eval/profiles/gpt-6.2-sol-27k.toml`` (reasoning high, 16,384 output tokens, 180 s per call);
- curator gpt-6-luna over the Responses API, reasoning low, every call logged;
- prompt budget 27,648 tokens, 8 steps per process, at most 2 resumes;
- limits: 20 minutes and $1 per session; here $20 overall (run-002: $40 across 24 sessions);
- no retries: a failed or stopped session is recorded, never rerun.

**Scenarios:** r200 S9, r1000 S8, r1000 S7 (Jessop), questions and ground truth unchanged.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SINGLE = ROOT / "eval" / "experiments" / "single-table"
sys.path.insert(0, str(SINGLE))
import run_frontier as rf  # noqa: E402

CONDITIONS = {"A": "condensation", "B": "assembly"}
SCENARIOS = (("r200", "S9"), ("r1000", "S8"), ("r1000", "S7"))
REPETITIONS = 3
OVERALL_CAP = 20.0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("run_id")
    parser.add_argument("condition", choices=sorted(CONDITIONS))
    options = parser.parse_args()
    rf.HERE = HERE  # the ledger: runs/<run_id>/ledger.json, here
    rf.OVERALL_CAP = OVERALL_CAP
    run = HERE / "runs" / options.run_id
    out = run / options.condition
    out.mkdir(parents=True, exist_ok=True)
    profile = rf.CONFIGS["sol"]["profile"]
    method = CONDITIONS[options.condition]
    record_path = out / "run.json"
    record = json.loads(record_path.read_text()) if record_path.exists() else {"run_id": options.run_id}
    record.setdefault("started_at", rf.now())
    record |= {
        "condition": options.condition,
        "curation_method": method,
        "git": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        "src_dirty": bool(subprocess.run(["git", "status", "--porcelain", "src"], cwd=ROOT, capture_output=True,
                                         text=True).stdout.strip()),
        "profile": {"path": str(profile.relative_to(ROOT)), "sha256": rf.single.sha256(profile)},
        "curator": rf.CURATOR,
        "limits": {"session_seconds": rf.SESSION_SECONDS, "session_cost_usd": rf.CONFIGS["sol"]["session_cap"],
                   "overall_cost_usd": OVERALL_CAP, "call_timeout_seconds": 180, "resumes": rf.RESUMES,
                   "max_steps": 8, "prompt_budget_tokens": 27_648, "max_output_tokens": 16_384},
        "runner_sha256": rf.single.sha256(Path(__file__)),
        "frontier_runner_sha256": rf.single.sha256(Path(rf.__file__)),
        "prices": rf.PRICES,
    }  # fmt: skip
    record.setdefault("sessions", {})
    for rep in range(1, REPETITIONS + 1):
        stream = f"{options.condition}{rep}"
        libraries = rf.libraries(run, stream)
        record.setdefault("libraries", {})[stream] = libraries
        record_path.write_text(json.dumps(record, indent=1, default=str) + "\n")
        for variant, scenario_id in SCENARIOS:
            data_dir = run / "libraries" / stream / variant
            env = rf.environment(data_dir, profile, out / "curator-calls.jsonl")
            env["YADA_CURATION_METHOD"] = method
            recorded = ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER", "YADA_LLM_PROFILE", *rf.CURATOR)
            os.environ.update({k: env[k] for k in recorded} | {"YADA_CURATION_METHOD": method})
            record["llm"] = rf.benchmark.llm_settings()
            record["agent"] = rf.benchmark.agent_settings()
            truth = json.loads((SINGLE / "data" / variant / "ground_truth.json").read_text())
            scenario = next(s for s in truth["scenarios"] if s["id"] == scenario_id)
            folder = out / f"rep{rep}" / variant / scenario_id
            if (folder / "session.json").exists() or (folder / "limits.json").exists():
                continue
            folder.mkdir(parents=True, exist_ok=True)
            print(f"  {options.condition} rep{rep} {variant} {scenario_id}: {scenario['question']}", flush=True)
            rf.CONFIGS[f"{options.condition}/rep{rep}"] = rf.CONFIGS["sol"]  # Sol's $1 session cap
            result = rf.session(
                options.run_id, f"{options.condition}/rep{rep}", variant, scenario, libraries[variant], folder, env
            )
            record["sessions"][f"rep{rep}/{variant}/{scenario_id}"] = result
            record_path.write_text(json.dumps(record, indent=1, default=str) + "\n")
            print(
                f"    {result.get('seconds')} s, {result.get('processes')} process(es), outcome {result.get('outcome')}"
                f", limit {result.get('limit')}, ${(result.get('cost_usd') or {}).get('total')}, overall "
                f"${rf.ledger_spent(run / 'ledger.json'):.2f}",
                flush=True,
            )
            for name in (*recorded, "YADA_CURATION_METHOD"):
                os.environ.pop(name, None)
    record["finished_at"] = rf.now()
    record_path.write_text(json.dumps(record, indent=1, default=str) + "\n")


if __name__ == "__main__":
    main()
