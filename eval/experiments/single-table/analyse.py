"""Single-table investigation: acquisition, support and effort from the session traces (deterministic), and the judge
packet.

    uv run python eval/experiments/single-table/analyse.py RUN_ID facts     # writes facts.json, prints a summary
    uv run python eval/experiments/single-table/analyse.py RUN_ID packet KEY  # judging/packet.json; the key outside

**Acquisition:** a row is acquired when its payment ID and its amount occur in the same table row (``<tr``, ``<w:tr``
or, failing both, a line) of a tool result the model received. Tools whose results are not document evidence (notes,
coverage, events) are excluded, as in ``eval/benchmark_metrics.py``.

**Support:** every payment ID the answer states is checked against acquired rows; every amount against the text of
all tool results (an amount found in none is reported as not shown: derived or invented); and a total stated for S3
is checked against the sum of the rows actually acquired. Absence and completeness claims are judged against domain
coverage in the report, with the judge's reading of what the answer claims.
"""

from __future__ import annotations

import csv
import json
import random
import re
import secrets
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
NOT_EVIDENCE = frozenset(
    {
        "create_note",
        "update_note",
        "delete_note",
        "read_note",
        "search_notes",
        "list_notes",
        "read_coverage",
        "read_document_info",
        "list_events",
        "read_event",
        "search_events",
    }
)
PAYMENT = re.compile(r"PAY-\d{5}")
AMOUNT = re.compile(r"(?<![\d.])\d{1,3}(?:,\d{3})*\.\d{2}(?!\d)")


def load(path: Path) -> Any:
    return json.loads(path.read_text())


def records(variant: str) -> dict[str, dict[str, str]]:
    with open(HERE / "data" / variant / "records.csv", newline="") as f:
        return {r["Payment ID"]: r for r in csv.DictReader(f)}


def segments(text: str) -> list[str]:
    if "<w:tr" in text:
        return re.split(r"<w:tr[ >]", text)
    if "<tr" in text:
        return re.split(r"<tr[ >]", text)
    return text.splitlines()


def facts(variant: str, scenario: dict[str, Any], folder: Path, recs: dict[str, dict[str, str]]) -> dict[str, Any]:
    s = load(folder / "session.json")
    processes = load(folder / "process.json")
    amount_of = {i: f"{float(r['Amount (£)']):,.2f}" for i, r in recs.items()}
    acquired: dict[str, tuple[int, str]] = {}
    shown_text = []
    calls = s.get("tool_calls") or []
    for n, call in enumerate(calls, start=1):
        if call["name"] in NOT_EVIDENCE or call.get("failed"):
            continue
        result = call.get("result") or ""
        shown_text.append(result)
        for seg in segments(result):
            for i in PAYMENT.findall(seg):
                if i in amount_of and amount_of[i] in seg and i not in acquired:
                    acquired[i] = (n, call["name"])
    shown = "\n".join(shown_text)
    evidence = sorted({e for c in scenario["components"] for rc in c["required_claims"] for e in rc["evidence"]})
    domain = scenario["coverage"]["rows"]
    answer = s.get("answer") or ""
    stated_ids = sorted(set(PAYMENT.findall(answer)))
    stated_amounts = sorted(set(AMOUNT.findall(answer)))
    tokens = (s.get("tokens") or {}).get("model") or {}
    curator = (s.get("tokens") or {}).get("curator") or {}
    tools: dict[str, int] = {}
    for c in calls:
        tools[c["name"]] = tools.get(c["name"], 0) + 1
    out = {
        "variant": variant,
        "scenario": scenario["id"],
        "polarity": scenario["polarity"],
        "outcome": s.get("outcome"),
        "validation": s.get("validation"),
        "answer": answer,
        # acquisition
        "evidence_required": len(evidence),
        "evidence_acquired": sum(e in acquired for e in evidence),
        "evidence_first": {e: acquired[e] for e in evidence if e in acquired and len(evidence) <= 20},
        "domain_rows": len(domain),
        "domain_acquired": sum(i in acquired for i in domain),
        "domain_coverage": round(sum(i in acquired for i in domain) / len(domain), 3),
        "rows_acquired_total": len(acquired),
        "acquired_by_tool": {
            t: sum(1 for v in acquired.values() if v[1] == t) for t in sorted({v[1] for v in acquired.values()})
        },
        # support
        "stated_ids": stated_ids,
        "stated_ids_not_acquired": [i for i in stated_ids if i not in acquired],
        "stated_ids_nonexistent": [i for i in stated_ids if i not in recs],
        "stated_amounts": stated_amounts,
        "stated_amounts_not_shown": [a for a in stated_amounts if a not in shown],
        # effort
        "processes": len(processes),
        "seconds": round(sum(p["seconds"] for p in processes), 1),
        "pauses": [p.get("outcome") or p.get("exit_code") for p in processes],
        "model_calls": s.get("model_calls"),
        "tool_calls": len(calls),
        "tools": tools,
        "failed_tool_calls": sum(bool(c.get("failed")) for c in calls),
        "tokens_in": tokens.get("input"),
        "tokens_cached": tokens.get("cached"),
        "tokens_out": tokens.get("output"),
        "curated": curator.get("input") is not None,
        "calls": [
            {
                "n": n,
                "name": c["name"],
                "arguments": c.get("arguments"),
                "failed": c.get("failed"),
                "result_chars": len(c.get("result") or ""),
                "rows_in_result": len(
                    {
                        i
                        for seg in segments(c.get("result") or "")
                        for i in PAYMENT.findall(seg)
                        if i in amount_of and amount_of[i] in seg
                    }
                ),
            }
            for n, c in enumerate(calls, start=1)
        ],
    }
    if scenario["id"] == "S3":
        got = [e for e in evidence if e in acquired]
        out["sum_of_acquired_rows"] = f"{sum(float(recs[e]['Amount (£)']) for e in got):,.2f}"
    return out


def main() -> None:
    """``RUN_ID`` may name a configuration's folder within a run (``run-002/astra``): its sessions are under it."""
    run_id, step = sys.argv[1], sys.argv[2]
    run = HERE / "runs" / run_id
    rows = []
    for variant in ("r1000", "r200"):
        truth = load(HERE / "data" / variant / "ground_truth.json")
        recs = records(variant)
        for scenario in truth["scenarios"]:
            folder = run / "sessions" / variant / scenario["id"]
            if (folder / "session.json").exists():
                rows.append((variant, scenario, folder, recs))
    if step == "facts":
        out = [facts(v, s, f, r) for v, s, f, r in rows]
        (run / "facts.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
        for x in out:
            print(
                f"{x['variant']} {x['scenario']:>3} {x['outcome']}: evidence {x['evidence_acquired']}/"
                f"{x['evidence_required']}, domain {x['domain_acquired']}/{x['domain_rows']}, "
                f"rows seen {x['rows_acquired_total']}, calls {x['tool_calls']} {x['tools']}, "
                f"{x['seconds']} s, {x['processes']} proc, in {x['tokens_in']}; "
                f"IDs not acquired {x['stated_ids_not_acquired']}, amounts not shown {x['stated_amounts_not_shown']}"
            )
    elif step == "packet":
        items, key = [], {}
        for variant, scenario, folder, _ in rows:
            answer_id = "A" + secrets.token_hex(3)
            key[answer_id] = {"variant": variant, "scenario": scenario["id"]}
            items.append(
                {
                    "answer_id": answer_id,
                    "question": scenario["question"],
                    "polarity": scenario["polarity"],
                    "ground_truth": {
                        "components": scenario["components"]
                        if scenario["coverage"]["rows"].__len__() < 100
                        else [
                            {
                                **c,
                                "required_claims": [
                                    {**rc, "evidence": f"{len(rc['evidence'])} rows (the whole table)"}
                                    if len(rc["evidence"]) > 100
                                    else rc
                                    for rc in c["required_claims"]
                                ],
                            }
                            for c in scenario["components"]
                        ],
                        "acceptable": scenario.get("acceptable", []),
                        "incorrect_conclusions": scenario["incorrect_conclusions"],
                    },
                    "answer": load(folder / "session.json").get("answer") or "",
                }
            )
        random.SystemRandom().shuffle(items)
        (run / "judging").mkdir(exist_ok=True)
        (run / "judging" / "packet.json").write_text(json.dumps({"items": items}, indent=1, ensure_ascii=False) + "\n")
        Path(sys.argv[3]).write_text(json.dumps(key, indent=1) + "\n")  # moved into judging/ after judging
        print(f"packet: {len(items)} answers")


if __name__ == "__main__":
    main()
