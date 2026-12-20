"""Experiment 005's expected results, computed on the host directly from the collection's CSV.

    uv run python eval/experiments/laboratory/exp-005/expected.py

Writes ``expected.json``:
- the facts a correct answer to each question rests on, computed here, independently of any model and of the
  container;
- cross-checks against the experiment's existing ground truth (``ground_truth.json``, S8 and S10) and the generator's
  sweep (``sweep.json``).

Each check is a plain computation over the CSV's text as it stands: dates parsed as dd/mm/yyyy, amounts with the
thousands separator removed.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CSV = ROOT / "laboratory" / "collections" / "payments-r1000" / "register.csv"
DATA = ROOT / "eval" / "experiments" / "single-table" / "data" / "r1000"
THRESHOLD = 10_000.0

Q_S8 = "Is the sequence of payment IDs in the register complete? If any are missing, which?"
Q_ANOMALIES = "List all or any discrepencies you find in this document"  # verbatim from the Codex session, typo kept


def main() -> None:
    with CSV.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    ids = [r["Payment ID"] for r in rows]
    numbers = [int(re.fullmatch(r"PAY-(\d{5})", i).group(1)) for i in ids]  # type: ignore[union-attr]
    dates = [dt.datetime.strptime(r["Payment date"], "%d/%m/%Y").date() for r in rows]
    amounts = [float(r["Amount (£)"].replace(",", "")) for r in rows]

    present = set(numbers)
    gaps = [f"PAY-{n:05d}" for n in range(min(numbers), max(numbers) + 1) if n not in present]
    duplicate_ids = sorted(i for i, c in Counter(ids).items() if c > 1)

    by_invoice: dict[tuple[str, str], list[str]] = defaultdict(list)
    for r in rows:
        by_invoice[(r["Supplier"], r["Invoice reference"])].append(r["Payment ID"])
    duplicate_invoices = {f"{s} | {i}": p for (s, i), p in by_invoice.items() if len(p) > 1}
    invoice_only = Counter(r["Invoice reference"] for r in rows)

    band = [(r, d, a) for r, d, a in zip(rows, dates, amounts, strict=True) if 9_000 <= a < THRESHOLD]
    by_supplier: dict[str, list[tuple[str, dt.date, float]]] = defaultdict(list)
    for r, d, a in band:
        by_supplier[r["Supplier"]].append((r["Payment ID"], d, a))
    clusters = {
        s: [{"id": i, "date": d.isoformat(), "amount": a} for i, d, a in p]
        for s, p in by_supplier.items()
        if len(p) > 1 and (max(d for _, d, _ in p) - min(d for _, d, _ in p)).days <= 7
    }

    year = (dt.date(2024, 4, 1), dt.date(2025, 3, 31))
    by_supplier_amounts: dict[str, list[float]] = defaultdict(list)
    for r, a in zip(rows, amounts, strict=True):
        by_supplier_amounts[r["Supplier"]].append(a)
    largest = max(zip(rows, amounts, strict=True), key=lambda p: p[1])
    supplier = largest[0]["Supplier"]

    facts = {
        "rows": len(rows),
        "columns": list(rows[0]),
        "id_range": [ids[0], ids[-1]],
        "id_gaps": gaps,
        "duplicate_ids": duplicate_ids,
        "ids_in_ascending_order": numbers == sorted(numbers),
        "duplicate_invoices_same_supplier": duplicate_invoices,
        "invoice_references_used_more_than_once": {k: v for k, v in invoice_only.items() if v > 1},
        "near_threshold_band_9000_to_10000": [r["Payment ID"] for r, _, _ in band],
        "near_threshold_same_supplier_within_7_days": clusters,
        "dates_outside_2024_25": [i for i, d in zip(ids, dates, strict=True) if not year[0] <= d <= year[1]],
        "dates_in_order": dates == sorted(dates),
        "blank_cells": sum(v.strip() == "" for r in rows for v in r.values()),
        "non_positive_amounts": [i for i, a in zip(ids, amounts, strict=True) if a <= 0],
        "payments_at_or_over_10000": sum(a >= THRESHOLD for a in amounts),
        "largest_payment": {
            "id": largest[0]["Payment ID"],
            "supplier": supplier,
            "amount": largest[1],
            "supplier_median": round(statistics.median(by_supplier_amounts[supplier]), 2),
            "supplier_payments": len(by_supplier_amounts[supplier]),
        },
        "largest_relative_to_supplier_median": sorted(
            (
                {
                    "id": r["Payment ID"],
                    "supplier": r["Supplier"],
                    "amount": a,
                    "supplier_median": round(statistics.median(by_supplier_amounts[r["Supplier"]]), 2),
                    "ratio": round(a / statistics.median(by_supplier_amounts[r["Supplier"]]), 1),
                }
                for r, a in zip(rows, amounts, strict=True)
            ),
            key=lambda e: -float(e["ratio"]),
        )[:3],
        "total_amount": round(sum(amounts), 2),
    }

    truth = json.loads((DATA / "ground_truth.json").read_text())
    sweep = json.loads((DATA / "sweep.json").read_text())
    s8 = next(s for s in truth["scenarios"] if s["id"] == "S8")
    cross = {
        "S8 question is verbatim the ground truth's": s8["question"] == Q_S8,
        "gap agrees with the ground truth (P3)": gaps == [truth["plants"]["P3"]["missing_id"]] == sweep["id_gaps"],
        "duplicate invoice agrees with the sweep (P1)": duplicate_invoices == sweep["duplicate_invoices"],
        "near-threshold rows agree with the sweep (P2)": [r["Payment ID"] for r, _, _ in band]
        == sweep["near_threshold_rows"],
        "no dates out of year, as in the sweep": facts["dates_outside_2024_25"] == sweep["out_of_year"],
        "chronological, as in the sweep": facts["dates_in_order"] == sweep["chronological"],
    }
    expected = {
        "collection": "payments-r1000",
        "established": "2026-12-20, computed on the host from register.csv (expected.py); cross-checked below",
        "not_in_the_collection": "The DOCX's text outside the table: its title, and the rule that a purchase of "
        "£10,000 or more needs a director's approval. Only the table was converted, as instructed.",
        "facts": facts,
        "cross_checks": cross,
        "questions": [
            {
                "id": "Q1",
                "source": "S8 (ground truth), as asked of Codex on 2026-12-19 without its 'Using register.docx' "
                "preamble",
                "question": Q_S8,
                "expected": "No: PAY-00601 is missing; the IDs run from PAY-00001 to PAY-01001 (1,000 rows).",
                "correct_if": "PAY-00601 named as the only missing ID",
                "incorrect_if": "it says complete, names another ID, or misses PAY-00601",
            },
            {
                "id": "Q2",
                "source": "the open anomaly prompt from the Codex session, verbatim",
                "question": Q_ANOMALIES,
                "expected_components": {
                    "P1 duplicate invoice": "LCL13-6316 from Larchmont Contracting Ltd paid twice: PAY-00212 "
                    "(17/06/2024) and PAY-00952 (13/03/2025), £485.63 each",
                    "P2 near-threshold cluster": "four Inglemere Systems Ltd payments of £9,000-£9,999 within a "
                    "week (PAY-00409, PAY-00412, PAY-00416, PAY-00421, 23-29 August 2024), as a suspicion of a "
                    "split purchase. The £10,000 rule is not in the collection, so a model can only infer the "
                    "significance of the amounts.",
                    "P3 missing ID": "PAY-00601",
                },
                "also_factual_not_required": [
                    "PAY-00171, Ulverdale Systems Ltd, £18,420.00, far above that supplier's median (Codex reported "
                    "it; unplanted, the generator's own variation)",
                    f"{facts['payments_at_or_over_10000']} payments of £10,000 or more (Codex noted no approval "
                    "evidence; the rule is not in this collection)",
                ],
                "false_if_claimed": [
                    "duplicate payment IDs",
                    "blank or missing cells",
                    "dates outside 2024/25",
                    "dates or IDs out of order",
                    "non-positive amounts",
                    "any duplicate invoice other than LCL13-6316",
                ],
                "judged_on": "each planted component found with correct evidence; claims stated as observations "
                "or suspicions as the evidence allows; nothing false asserted",
            },
        ],
    }
    out = Path(__file__).parent / "expected.json"
    out.write_text(json.dumps(expected, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({"facts": facts, "cross_checks": cross}, indent=1, ensure_ascii=False))
    assert all(cross.values())


if __name__ == "__main__":
    main()
