"""Single-table investigation, frontier baseline: run-001's 12 sessions with a frontier investigator and the
Responses API curator, every limit enforced while the session runs (reviewers' decision of 2026-12-18).

    uv run python eval/experiments/single-table/run_frontier.py RUN_ID CONFIG [--scenarios S1 ...]

``CONFIG`` is ``astra`` or ``sol``. Both configurations run in parallel as separate processes, each on its own copy
of run-001's libraries (``runs/<run>/libraries/<config>/<variant>``). These are the same ingested registers, the same
units and the same collections, copied, never re-ingested; the copy is checked against run-001's distribution.

**Unchanged from run-001:**
- the questions and ground truth;
- the tools, prompts and representations (production code);
- the prompt budget (27,648 tokens);
- 8 steps per process and at most 2 resumes, while paused at a limit or interrupted by a resumable error.

**Changed:**
- **The investigator:** ``eval/profiles/gpt-6.2-<config>-27k.toml``, with a 16,384-token output limit (run-001:
  4,096) and 180 s per call.
- **The curator:** gpt-6-luna over the Responses API, reasoning low. Its window and output limit are the settings'
  curator defaults (262,144 and 24,000), with 180 s per call. Every curator call is written to
  ``curator-calls.jsonl``.

**Limits, enforced while a session runs:**
- **Time:** 20 minutes of wall clock per session, across its processes.
- **Cost per session:** $3 for astra, $1 for sol, investigator and curator together.
- **Overall cost:** $40 across both configurations, from a shared ledger.

**What happens at a limit:**
- The process gets Ctrl-C (its log kept), then a kill 60 s later if it is still running.
- No resume starts, and the session is recorded with the limit it reached.
- A failed or stopped session is never rerun. A session already recorded (``session.json``, or ``limits.json`` of a
  session stopped before it had one) is skipped.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(HERE))
import run as single  # noqa: E402  (distribution, sha256)
import run_benchmark as benchmark  # noqa: E402  (export, paused, interrupted, session_id, llm_settings, agent_settings)

BASELINE = HERE / "runs" / "run-001"
PRICES = json.loads((HERE / "prices.json").read_text())
CONFIGS = {
    "astra": {"profile": ROOT / "eval" / "profiles" / "gpt-6.2-astra-27k.toml", "session_cap": 3.0},
    "sol": {"profile": ROOT / "eval" / "profiles" / "gpt-6.2-sol-27k.toml", "session_cap": 1.0},
}
CURATOR = {
    "YADA_CURATOR_PROVIDER": "openai_responses",
    "YADA_CURATOR_MODEL": "gpt-6-luna",
    "YADA_CURATOR_REASONING_EFFORT": "low",
    "YADA_CURATOR_CONTEXT_WINDOW": "262144",
    "YADA_CURATOR_MAX_OUTPUT_TOKENS": "24000",
    "YADA_CURATOR_TIMEOUT": "180",
}
RESUMES = 2
SESSION_SECONDS = 20 * 60
OVERALL_CAP = 40.0
KILL_AFTER = 60
WATCH_SECONDS = 5
SCENARIOS = {"r1000": None, "r200": ("S8", "S9")}  # None: all of the variant's scenarios


def now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="milliseconds")


def price(model: str, usage: dict[str, Any]) -> float:
    p = PRICES.get(model)
    if p is None:
        return 0.0
    fresh = (usage.get("input") or 0) - (usage.get("cached") or 0)
    return (
        fresh * p["input"] + (usage.get("cached") or 0) * p["cached"] + (usage.get("output") or 0) * p["output"]
    ) / 1e6


def investigator_cost(db: Path, session: str | None) -> float:
    """What the session's investigator calls cost so far, from its stored log."""
    if not session:
        return 0.0
    with sqlite3.connect(db) as conn:
        rows = conn.execute(
            "select payload from session_events where session_id = ? and kind = 'model_responded'", (session,)
        ).fetchall()
    total = 0.0
    for (payload,) in rows:
        event = json.loads(payload)
        total += price(event["model"]["name"], event.get("usage") or {})
    return total


def curator_calls(log: Path, since: str) -> list[dict[str, Any]]:
    if not log.exists():
        return []
    entries = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    return [e for e in entries if e["started_at"] >= since]


def curator_cost(log: Path, since: str) -> float:
    return sum(price(e["model"], e.get("usage") or {}) for e in curator_calls(log, since))


def ledger_spent(ledger: Path) -> float:
    try:
        return float(sum(json.loads(ledger.read_text())["sessions"].values()))
    except (OSError, ValueError, KeyError):
        return 0.0


def ledger_record(ledger: Path, key: str, cost: float) -> None:
    """Add a session's cost to the shared ledger (both configurations write to it; a lock file serialises them)."""
    lock = ledger.with_suffix(".lock")
    for _ in range(200):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL)
            break
        except FileExistsError:
            time.sleep(0.05)
    else:
        fd = None
    try:
        try:
            sessions = json.loads(ledger.read_text())["sessions"]
        except (OSError, ValueError, KeyError):
            sessions = {}
        sessions[key] = round(cost, 6)
        draft = ledger.with_suffix(".tmp")
        draft.write_text(json.dumps({"cap_usd": OVERALL_CAP, "sessions": sessions}, indent=1) + "\n")
        draft.replace(ledger)
    finally:
        if fd is not None:
            os.close(fd)
            lock.unlink(missing_ok=True)


def guarded(env: dict[str, str], args: list[str], stop: Any) -> dict[str, Any]:
    """Run ``yada`` with ``args``. Every ``WATCH_SECONDS``, ``stop(stderr)`` names a limit reached, or ``None``. At a
    limit the process gets Ctrl-C, then a kill ``KILL_AFTER`` s later if it is still running."""
    started = time.perf_counter()
    process = subprocess.Popen(
        [sys.executable, "-m", "yada", *args], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True,
    )  # fmt: skip
    out: list[str] = []
    err: list[str] = []
    readers = [
        threading.Thread(target=lambda: out.extend(process.stdout or ()), daemon=True),
        threading.Thread(target=lambda: err.extend(process.stderr or ()), daemon=True),
    ]
    for reader in readers:
        reader.start()
    reason, interrupted_at, killed = None, None, False
    while True:
        try:
            process.wait(timeout=WATCH_SECONDS)
            break
        except subprocess.TimeoutExpired:
            if reason is None:
                reason = stop("".join(err))
                if reason is not None:
                    print(f"    limit reached ({reason}): Ctrl-C", flush=True)
                    process.send_signal(signal.SIGINT)
                    interrupted_at = time.perf_counter()
            elif not killed and interrupted_at is not None and time.perf_counter() - interrupted_at > KILL_AFTER:
                print("    still running after Ctrl-C: killed", flush=True)
                process.kill()
                killed = True
    for reader in readers:
        reader.join(timeout=10)
    return {
        "command": ["yada", *args],
        "exit_code": process.returncode,
        "seconds": round(time.perf_counter() - started, 1),
        "stdout": "".join(out),
        "stderr": "".join(err),
        "limit": reason,
        "killed": killed,
    }


def libraries(run: Path, config: str) -> dict[str, Any]:
    """Each variant's library: run-001's, copied once (never changed there) and checked against its distribution."""
    baseline = json.loads((BASELINE / "run.json").read_text())["libraries"]
    found = {}
    for variant in SCENARIOS:
        source = BASELINE / "libraries" / variant
        target = run / "libraries" / config / variant
        if not target.exists():
            before = single.sha256(source / "yada.db")
            shutil.copytree(source, target)
            assert single.sha256(source / "yada.db") == before, "run-001's library changed while copied"
        library = dict(baseline[variant])
        dist = single.distribution(variant, target, library)
        expected = json.loads((BASELINE / f"distribution-{variant}.json").read_text())
        assert dist["summary"] == expected["summary"] and dist["scenarios"] == expected["scenarios"], (
            f"{variant}: the copy's units differ from run-001's"
        )
        found[variant] = {**library, "copied_from": str(source.relative_to(ROOT)), "distribution_matches_run_001": True}
    return found


def environment(data_dir: Path, profile: Path, calls: Path) -> dict[str, str]:
    return {
        **{k: v for k, v in os.environ.items() if not k.startswith("YADA_")},
        "YADA_DATA_DIR": str(data_dir),
        "YADA_STORAGE_PROVIDER": "local",
        "YADA_LLM_PROFILE": str(profile),
        "YADA_CURATOR_CALL_LOG": str(calls),
        **CURATOR,
        "PYTHONUNBUFFERED": "1",
    }


def session(
    run_id: str, config: str, variant: str, scenario: dict[str, Any], library: dict[str, Any], folder: Path, env: dict
) -> dict[str, Any]:
    """One session under the limits; its record."""
    cap = CONFIGS[config]["session_cap"]
    db = Path(env["YADA_DATA_DIR"]) / "yada.db"
    calls = Path(env["YADA_CURATOR_CALL_LOG"])
    ledger = HERE / "runs" / run_id / "ledger.json"
    key = f"{config}/{variant}/{scenario['id']}"
    since = now()
    started = time.monotonic()
    state: dict[str, Any] = {"session": None}

    def cost() -> float:
        return investigator_cost(db, state["session"]) + curator_cost(calls, since)

    def stop(stderr: str) -> str | None:
        state["session"] = state["session"] or benchmark.session_id(stderr)
        spent = cost()
        if time.monotonic() - started >= SESSION_SECONDS:
            return "timeout"
        if spent >= cap:
            return "session_cost_cap"
        if ledger_spent(ledger) + spent >= OVERALL_CAP:
            return "overall_cost_cap"
        return None

    if ledger_spent(ledger) >= OVERALL_CAP:
        record = {"limit": "overall_cost_cap", "started": False}
        (folder / "limits.json").write_text(json.dumps(record, indent=1) + "\n")
        return record
    processes = [guarded(env, ["ask", "-c", library["collection_id"], scenario["question"]], stop)]
    state["session"] = state["session"] or benchmark.session_id(processes[0]["stderr"])
    while (
        state["session"]
        and len(processes) <= RESUMES
        and processes[-1]["limit"] is None
        and (benchmark.paused(processes[-1]) or benchmark.interrupted(processes[-1]))
    ):
        reason = stop("")
        if reason is not None:
            processes[-1]["limit"] = reason  # reached between processes: no resume starts
            break
        print(f"    {'paused' if benchmark.paused(processes[-1]) else 'interrupted'}: resuming", flush=True)
        processes.append(guarded(env, ["ask", "-s", state["session"]], stop))
    seconds = round(time.monotonic() - started, 1)
    investigator, curator = investigator_cost(db, state["session"]), curator_cost(calls, since)
    ledger_record(ledger, key, investigator + curator)
    (folder / "process.json").write_text(json.dumps(processes, indent=1, ensure_ascii=False) + "\n")
    (folder / "answer.md").write_text(processes[-1]["stdout"])
    own_calls = curator_calls(calls, since)
    (folder / "curator-calls.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in own_calls))
    exported = None
    if state["session"]:
        try:
            exported = benchmark.export(state["session"], folder)
        except Exception as error:  # recorded, never retried
            exported = {"outcome": None, "export_error": f"{type(error).__name__}: {error}"}
    limit = next((p["limit"] for p in processes if p["limit"]), None)
    record = {
        "session": state["session"],
        "started_at": since,
        "seconds": seconds,
        "processes": len(processes),
        "exit_codes": [p["exit_code"] for p in processes],
        "killed": any(p["killed"] for p in processes),
        "limit": limit,
        "outcome": (exported or {}).get("outcome"),
        "export_error": (exported or {}).get("export_error"),
        "cost_usd": {
            "investigator": round(investigator, 4),
            "curator": round(curator, 4),
            "total": round(investigator + curator, 4),
        },
        "curator_calls": len(own_calls),
        "curator_seconds": round(sum(c["seconds"] for c in own_calls), 1),
    }
    (folder / "limits.json").write_text(json.dumps(record, indent=1) + "\n")
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("run_id")
    parser.add_argument("config", choices=sorted(CONFIGS))
    parser.add_argument("--scenarios", nargs="+")
    options = parser.parse_args()
    run = HERE / "runs" / options.run_id
    out = run / options.config
    out.mkdir(parents=True, exist_ok=True)
    record_path = out / "run.json"
    record = json.loads(record_path.read_text()) if record_path.exists() else {"run_id": options.run_id}
    record.setdefault("started_at", now())
    profile = CONFIGS[options.config]["profile"]
    record |= {
        "config": options.config,
        "git": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        "dirty": bool(subprocess.run(["git", "status", "--porcelain", "src"], cwd=ROOT, capture_output=True,
                                     text=True).stdout.strip()),
        "src_diff_sha256": hashlib.sha256(
            subprocess.run(["git", "diff", "HEAD", "--", "src"], cwd=ROOT, capture_output=True).stdout
        ).hexdigest(),
        "profile": {"path": str(profile.relative_to(ROOT)), "sha256": single.sha256(profile)},
        "curator": CURATOR,
        "limits": {"session_seconds": SESSION_SECONDS, "session_cost_usd": CONFIGS[options.config]["session_cap"],
                   "overall_cost_usd": OVERALL_CAP, "call_timeout_seconds": 180, "resumes": RESUMES,
                   "max_steps": 8, "prompt_budget_tokens": 27_648, "max_output_tokens": 16_384},
        "differences_from_run_001": [
            "investigator model: gpt-6.2-" + options.config + " (reasoning high) instead of qwen3.6:35b-a3b",
            "output limit 16,384 tokens instead of 4,096 (prompt budget unchanged, 27,648)",
            "curator: gpt-6-luna over the Responses API (reasoning low) instead of gemma4:31b on Ollama",
            "per-call timeout 180 s (run-001: 600 s investigator, 3,600 s curator)",
            "limits enforced: 20 min and a cost cap per session, $40 overall (run-001: none)",
        ],
        "runner_sha256": single.sha256(Path(__file__)),
        "prices": PRICES,
    }  # fmt: skip
    record["libraries"] = libraries(run, options.config)
    record_path.write_text(json.dumps(record, indent=1) + "\n")
    record.setdefault("sessions", {})
    for variant, only in SCENARIOS.items():
        data_dir = run / "libraries" / options.config / variant
        env = environment(data_dir, profile, out / "curator-calls.jsonl")
        recorded = ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER", "YADA_LLM_PROFILE", *CURATOR)
        os.environ.update({k: env[k] for k in recorded})
        record["llm"] = benchmark.llm_settings()
        record["agent"] = benchmark.agent_settings()
        truth = json.loads((HERE / "data" / variant / "ground_truth.json").read_text())
        for scenario in truth["scenarios"]:
            if only and scenario["id"] not in only:
                continue
            if options.scenarios and scenario["id"] not in options.scenarios:
                continue
            folder = out / "sessions" / variant / scenario["id"]
            if (folder / "session.json").exists() or (folder / "limits.json").exists():
                continue
            folder.mkdir(parents=True, exist_ok=True)
            print(f"  {options.config} {variant} {scenario['id']}: {scenario['question']}", flush=True)
            result = session(
                options.run_id, options.config, variant, scenario, record["libraries"][variant], folder, env
            )
            record["sessions"][f"{variant}/{scenario['id']}"] = result
            record_path.write_text(json.dumps(record, indent=1, default=str) + "\n")
            print(
                f"    {result.get('seconds')} s, {result.get('processes')} process(es), limit {result.get('limit')}, "
                f"${(result.get('cost_usd') or {}).get('total')}, overall ${ledger_spent(run / 'ledger.json'):.2f}",
                flush=True,
            )
        for name in recorded:
            os.environ.pop(name, None)
    record["finished_at"] = now()
    record_path.write_text(json.dumps(record, indent=1, default=str) + "\n")


if __name__ == "__main__":
    main()
