"""Frontier baseline (run-002): latency, tokens and cost per session, investigator and curator apart.

    uv run python eval/experiments/single-table/analyse_frontier.py RUN_ID

**Per configuration and session:** read from the session's ``limits.json``, its events in the configuration's
library (with the time each was stored) and its ``curator-calls.jsonl``.

- **Investigator calls:** each call's latency is the time from its ``call_budgeted`` (or, when its context was
  curated, from the curation's end) to its ``model_responded``. Also
  its tokens, including reasoning, and its cost.
- **Curations:** each latency, from ``call_budgeted`` to ``curated`` or ``curation_failed``; the outcome, selection
  and condensation seconds as recorded.
- **Curator calls:** their stage, seconds, tokens and cost.

Writes ``runs/<run>/frontier-facts.json`` and prints a summary.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PRICES = json.loads((HERE / "prices.json").read_text())


def cost(model: str, usage: dict[str, Any]) -> float:
    p = PRICES.get(model)
    if p is None:
        return 0.0
    cached = usage.get("cached") or 0
    fresh = (usage.get("input") or 0) - cached
    return (fresh * p["input"] + cached * p["cached"] + (usage.get("output") or 0) * p["output"]) / 1e6


def stamp(text: str) -> dt.datetime:
    return dt.datetime.fromisoformat(text)


def session_facts(db: Path, folder: Path) -> dict[str, Any]:
    limits = json.loads((folder / "limits.json").read_text())
    out: dict[str, Any] = {"limits": limits}
    sid = limits.get("session")
    if not sid:
        return out
    with sqlite3.connect(db) as conn:
        rows = conn.execute(
            "select kind, payload, created_at from session_events where session_id = ? order by position", (sid,)
        ).fetchall()
    calls, curations, budgeted = [], [], None
    for kind, payload, created in rows:
        event = json.loads(payload)
        at = stamp(created)
        if kind == "call_budgeted":
            budgeted = at
        elif kind == "model_responded":
            usage = event.get("usage") or {}
            reasoning = (event["model"].get("properties") or {}).get("reasoning_tokens")
            calls.append(
                {
                    "seconds": round((at - budgeted).total_seconds(), 2) if budgeted else None,
                    "usage": {**usage, "reasoning": int(reasoning) if reasoning is not None else None},
                    "cost": cost(event["model"]["name"], usage),
                    "stop": event.get("stop"),
                }
            )
            budgeted = None
        elif kind in ("curated", "curation_failed"):
            curations.append(
                {
                    "outcome": kind,
                    "seconds": round((at - budgeted).total_seconds(), 2) if budgeted else None,
                    "select_seconds": event.get("select_seconds"),
                    "condense_seconds": event.get("condense_seconds"),
                    "condensed": event.get("condensed"),
                    "selected_tokens": event.get("selected_tokens"),
                    "history_tokens": event.get("history_tokens"),
                    "budget": event.get("budget"),
                    "reason": event.get("reason"),
                    "history": (event.get("history") or "")[:400],
                }
            )
            budgeted = at  # the call's own latency starts once its context is ready
    curator_log = folder / "curator-calls.jsonl"
    curator = [json.loads(x) for x in curator_log.read_text().splitlines() if x.strip()] if curator_log.exists() else []
    for c in curator:
        c["cost"] = cost(c["model"], c.get("usage") or {})

    def total(items: list[dict[str, Any]], key: str) -> int:
        return sum((i.get("usage") or {}).get(key) or 0 for i in items)

    out |= {
        "investigator": {
            "calls": len(calls),
            "seconds": round(sum(c["seconds"] or 0 for c in calls), 1),
            "latency_median": sorted(c["seconds"] or 0 for c in calls)[len(calls) // 2] if calls else None,
            "latency_max": max((c["seconds"] or 0 for c in calls), default=None),
            "tokens": {k: total(calls, k) for k in ("input", "cached", "output", "reasoning")},
            "cost": round(sum(c["cost"] for c in calls), 4),
            "length_stops": sum(c["stop"] == "length" for c in calls),
        },
        "curations": curations,
        "curator": {
            "calls": len(curator),
            "seconds": round(sum(c["seconds"] for c in curator), 1),
            "by_stage": {s: sum(c["stage"] == s for c in curator) for s in ("select", "condense")},
            "tokens": {k: total(curator, k) for k in ("input", "cached", "output", "reasoning")},
            "cost": round(sum(c["cost"] for c in curator), 4),
            "errors": [c["error"] for c in curator if c.get("error")],
            "calls_detail": [
                {k: c.get(k) for k in ("started_at", "stage", "step", "seconds", "usage", "stop", "cost")}
                | {"output_chars": len(c.get("content") or "")}
                for c in curator
            ],
        },
    }
    return out


def main() -> None:
    run = HERE / "runs" / sys.argv[1]
    facts: dict[str, Any] = {}
    for config_dir in sorted(p for p in run.iterdir() if (p / "run.json").exists()):
        config = config_dir.name
        for variant_dir in sorted((config_dir / "sessions").iterdir()):
            db = run / "libraries" / config / variant_dir.name / "yada.db"
            for folder in sorted(variant_dir.iterdir(), key=lambda p: int(p.name[1:])):
                if (folder / "limits.json").exists():
                    facts[f"{config}/{variant_dir.name}/{folder.name}"] = session_facts(db, folder)
    (run / "frontier-facts.json").write_text(json.dumps(facts, indent=1, ensure_ascii=False) + "\n")
    print(f"{'session':<18} {'outcome':<11} {'limit':<17} {'s':>6} {'inv calls':>9} {'inv s':>6} "
          f"{'cur n':>5} {'cur s':>6} {'in tok':>8} {'out tok':>7} {'reas':>6} {'$inv':>7} {'$cur':>6}")  # fmt: skip
    for key, f in facts.items():
        lim, inv, cur = f["limits"], f.get("investigator") or {}, f.get("curator") or {}
        tok = inv.get("tokens") or {}
        print(
            f"{key:<18} {lim.get('outcome') or '-':<11} {lim.get('limit') or '-':<17} {lim.get('seconds') or 0:>6} "
            f"{inv.get('calls', 0):>9} {inv.get('seconds', 0):>6} {len(f.get('curations') or []):>5} "
            f"{cur.get('seconds', 0):>6} {tok.get('input', 0):>8} {tok.get('output', 0):>7} "
            f"{tok.get('reasoning', 0):>6} {inv.get('cost', 0):>7.3f} {cur.get('cost', 0):>6.3f}"
        )


if __name__ == "__main__":
    main()
