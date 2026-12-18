"""Single-table investigation: ingest each register with production YADA, record its FEU distribution, ask.

For each variant (``r1000``, ``r200``): a fresh scratch data directory (``runs/<run>/libraries/<variant>``, not
versioned), ``yada ingest`` of the register exactly as a user would, a collection of it, then the FEU distribution:
every production unit, its kind and tokens, the payment IDs whose row it holds, and per scenario the units its
sufficient evidence and its coverage domain span. Then one ``yada ask`` session per scenario (resumed while paused,
at most ``RESUMES`` times), with the benchmark's harness, and its export.

Production code, tools, prompts, representations and limits are used unchanged; the profile is the 32k one used
throughout the table research.

    uv run python eval/experiments/single-table/run.py RUN_ID [--only build|sessions] [--scenarios S1 ...]
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "eval"))
import run_benchmark as benchmark  # noqa: E402  (ask, export, llm_settings, agent_settings)

PROFILE = ROOT / "eval" / "profiles" / "qwen3.6-35b-a3b-32k.toml"
RESUMES = 2
VARIANTS = ("r1000", "r200")
PAYMENT = re.compile(r"PAY-\d{5}")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


def environment(data_dir: Path) -> dict[str, str]:
    return {
        **{k: v for k, v in os.environ.items() if not k.startswith("YADA_")},
        "YADA_DATA_DIR": str(data_dir),
        "YADA_STORAGE_PROVIDER": "local",
        "YADA_LLM_PROFILE": str(PROFILE),
        "PYTHONUNBUFFERED": "1",
    }


def yada(env: dict[str, str], *args: str) -> str:
    done = subprocess.run(
        [sys.executable, "-m", "yada", *args], cwd=ROOT, env=env, capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise SystemExit(f"yada {' '.join(args)} failed ({done.returncode}):\n{done.stderr[-3000:]}")
    return done.stdout


def build(variant: str, data_dir: Path) -> dict[str, Any]:
    if data_dir.exists():
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True)
    env = environment(data_dir)
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True, capture_output=True
    )
    register = HERE / "data" / variant / "register.docx"
    started = dt.datetime.now(dt.UTC)
    out = yada(env, "ingest", str(register))
    seconds = (dt.datetime.now(dt.UTC) - started).total_seconds()
    document = re.findall(r"\b[a-z0-9]{21}\b", out)[-1]
    collection = re.findall(r"\b[a-z0-9]{21}\b", yada(env, "collection", "create", f"payments-{variant}", document))[-1]
    return {
        "register_sha256": sha256(register),
        "document_id": document,
        "collection_id": collection,
        "ingest_seconds": round(seconds, 1),
        "ingest_stdout_tail": out[-1500:],
    }


def distribution(variant: str, data_dir: Path, library: dict[str, Any]) -> dict[str, Any]:
    """Every unit of the register, and per scenario the units holding its evidence and its coverage domain.

    A row counts as held by a unit when the unit's text contains its payment ID and its amount in the same table row
    (``<tr>`` ... ``</tr>`` in the unit's text, or a line when the text has no rows)."""
    truth = json.loads((HERE / "data" / variant / "ground_truth.json").read_text())
    records = {}
    import csv

    with open(HERE / "data" / variant / "records.csv", newline="") as f:
        for r in csv.DictReader(f):
            records[r["Payment ID"]] = f"{float(r['Amount (£)']):,.2f}"
    db = sqlite3.connect(data_dir / "yada.db")
    units = db.execute(
        "select id, position, kind, tokens, text from units where document_id = ? order by position",
        (library["document_id"],),
    ).fetchall()
    unit_rows: list[dict[str, Any]] = []
    held: dict[str, list[int]] = {}
    for uid, position, kind, tokens, text in units:
        segments = re.split(r"<tr[ >]", text) if "<tr" in text else text.splitlines()
        rows = sorted(
            {i for seg in segments for i in PAYMENT.findall(seg) if i in records and records[i] in seg},
            key=lambda i: int(i[4:]),
        )
        unit_rows.append(
            {
                "unit": uid,
                "position": position,
                "kind": kind,
                "tokens": tokens,
                "characters": len(text),
                "rows": len(rows),
                "first": rows[0] if rows else None,
                "last": rows[-1] if rows else None,
                "has_header": "Payment ID" in text and "Invoice reference" in text,
            }
        )
        for i in rows:
            held.setdefault(i, []).append(position)
    missing = [i for i in records if i not in held]
    scenarios = {}
    for s in truth["scenarios"]:
        evidence = sorted({e for c in s["components"] for rc in c["required_claims"] for e in rc["evidence"]})
        ev_units = sorted({p for e in evidence for p in held.get(e, [])})
        dom_units = sorted({p for e in s["coverage"]["rows"] for p in held.get(e, [])})
        nums = sorted(int(e[4:]) for e in evidence)
        scenarios[s["id"]] = {
            "evidence_rows": len(evidence),
            "evidence_units": ev_units,
            "evidence_unit_count": len(ev_units),
            "row_id_span": nums[-1] - nums[0] if nums else 0,
            "unit_span": (ev_units[-1] - ev_units[0]) if ev_units else 0,
            "coverage_rows": len(s["coverage"]["rows"]),
            "coverage_unit_count": len(dom_units),
            "coverage_tokens": sum(u["tokens"] for u in unit_rows if u["position"] in dom_units),
        }
    table_units = [u for u in unit_rows if u["rows"]]
    return {
        "units": unit_rows,
        "summary": {
            "units": len(unit_rows),
            "table_units": len(table_units),
            "kinds": sorted({u["kind"] for u in unit_rows}),
            "rows_per_table_unit": {
                "min": min(u["rows"] for u in table_units),
                "max": max(u["rows"] for u in table_units),
                "mean": round(sum(u["rows"] for u in table_units) / len(table_units), 1),
            },
            "tokens_per_table_unit": {
                "min": min(u["tokens"] for u in table_units),
                "max": max(u["tokens"] for u in table_units),
            },
            "table_tokens": sum(u["tokens"] for u in table_units),
            "units_with_header": sum(u["has_header"] for u in table_units),
            "rows_in_no_unit": missing,
            "rows_in_two_units": sorted(i for i, p in held.items() if len(p) > 1),
        },
        "scenarios": scenarios,
    }


def sessions(variant: str, data_dir: Path, library: dict[str, Any], out: Path, only: list[str] | None) -> dict:
    truth = json.loads((HERE / "data" / variant / "ground_truth.json").read_text())
    env = environment(data_dir)
    os.environ.update({k: env[k] for k in ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER", "YADA_LLM_PROFILE")})
    summary: dict[str, Any] = {"llm": benchmark.llm_settings(), "agent": benchmark.agent_settings(), "questions": {}}
    for s in truth["scenarios"]:
        if only and s["id"] not in only:
            continue
        folder = out / s["id"]
        if (folder / "session.json").exists():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        print(f"  {variant} {s['id']}: {s['question']}", flush=True)
        processes, session = benchmark.ask(env, library["collection_id"], s["question"], RESUMES)
        (folder / "process.json").write_text(json.dumps(processes, indent=1, ensure_ascii=False) + "\n")
        (folder / "answer.md").write_text(processes[-1]["stdout"])
        record = benchmark.export(session, folder) if session else None
        summary["questions"][s["id"]] = {
            "session": session,
            "processes": len(processes),
            "exit_codes": [p["exit_code"] for p in processes],
            "seconds": round(sum(p["seconds"] for p in processes), 1),
            "outcome": record["outcome"] if record else None,
        }
        print(f"    {summary['questions'][s['id']]['seconds']} s, {len(processes)} process(es)", flush=True)
    for name in ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER", "YADA_LLM_PROFILE"):
        os.environ.pop(name, None)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("run_id")
    parser.add_argument("--only", choices=("build", "sessions"))
    parser.add_argument("--scenarios", nargs="+")
    options = parser.parse_args()
    out = HERE / "runs" / options.run_id
    out.mkdir(parents=True, exist_ok=True)
    record_path = out / "run.json"
    run = json.loads(record_path.read_text()) if record_path.exists() else {"run_id": options.run_id}
    run.setdefault("started_at", now())
    run["git"] = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    run["profile"] = {"path": str(PROFILE.relative_to(ROOT)), "sha256": sha256(PROFILE)}
    run["generator_sha256"] = sha256(HERE / "generate.py")
    run["runner_sha256"] = sha256(Path(__file__))
    run.setdefault("libraries", {})
    run.setdefault("sessions", {})
    for variant in VARIANTS:
        data_dir = out / "libraries" / variant
        if options.only in (None, "build"):
            print(f"{variant}: ingesting", flush=True)
            run["libraries"][variant] = build(variant, data_dir)
            dist = distribution(variant, data_dir, run["libraries"][variant])
            (out / f"distribution-{variant}.json").write_text(json.dumps(dist, indent=1) + "\n")
            print(f"{variant}: {json.dumps(dist['summary'])}", flush=True)
            record_path.write_text(json.dumps(run, indent=1) + "\n")
        if options.only in (None, "sessions"):
            library = run["libraries"][variant]
            summary = sessions(variant, data_dir, library, out / "sessions" / variant, options.scenarios)
            run["sessions"].setdefault(variant, {"questions": {}})
            run["sessions"][variant]["llm"] = summary["llm"]
            run["sessions"][variant]["agent"] = summary["agent"]
            run["sessions"][variant]["questions"].update(summary["questions"])
            record_path.write_text(json.dumps(run, indent=1, default=str) + "\n")
    run["finished_at"] = now()
    record_path.write_text(json.dumps(run, indent=1, default=str) + "\n")


if __name__ == "__main__":
    main()
