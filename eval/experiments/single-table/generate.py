"""Single-table investigation: generate the payments registers, verify them and write their ground truth.

Writes, for each variant (``r1000``: 1,000 rows, all 10 scenarios; ``r200``: 200 rows, S8 and S9 only):
``data/<variant>/register.docx`` (the document), ``records.csv`` (every row, as rendered), ``sweep.json`` (the
clean-by-construction check) and ``ground_truth.json`` (scenarios in the benchmark's ground-truth schema: components,
required claims, evidence as payment IDs, acceptable and incorrect conclusions, polarity, coverage domain). Then
``data/SHA256SUMS``.

Deterministic: the same seed gives byte-identical files (the DOCX renderer is Experiment 01's, fixed timestamps).

    uv run python eval/experiments/single-table/generate.py [--seed N]

The organisation and suppliers are fictional. Planted items (P1 duplicate payment, P2 payments clustered below the
approval threshold, P3 a missing payment ID) are introduced in the records before rendering and render like any row;
the sweep fails the build if it finds any other instance of their patterns.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import itertools
import json
import random
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "table-semantics"))

import render_docx  # noqa: E402
from model import Cell, Column, Row, Table  # noqa: E402

SEED = 20261218
ORGANISATION = "Elverstone Valley Council"
THRESHOLD = 10_000.00
NEAR = 9_000.00  # "just below the threshold": [NEAR, THRESHOLD)
S2_DATE = dt.date(2024, 7, 4)
"""S2's date: chosen after ingestion, before any session, as a date whose payments all sit in one production FEU
(3 June 2024, planned first, spans two). Changing it changes only the ground truth, not the documents."""
FY_START, FY_END = dt.date(2024, 4, 1), dt.date(2025, 3, 31)
COST_CENTRES = [
    "CC-11 Highways",
    "CC-12 Waste",
    "CC-13 Parks",
    "CC-14 Fleet",
    "CC-15 Housing",
    "CC-16 Leisure",
    "CC-17 Libraries",
    "CC-18 Planning",
    "CC-19 ICT",
    "CC-20 Finance",
    "CC-21 Property",
    "CC-22 Customer Services",
]
CATEGORIES = [
    "Maintenance",
    "Supplies",
    "Professional services",
    "Utilities",
    "Equipment",
    "Vehicle costs",
    "Software and licences",
    "Grounds works",
    "Cleaning",
    "Training",
]
STEMS = [
    "Corvane", "Halbrook", "Ashmere", "Brindlecote", "Calderway", "Dunholt", "Ellacombe", "Fenwright", "Garrowby",
    "Harkstead", "Inglemere", "Jessop Vale", "Kettlebury", "Larchmont", "Marrowfield", "Northcliffe", "Oakhanger",
    "Pellworth", "Quarrendon", "Ravenscar", "Saltmarsh", "Thornbury Hale", "Ulverdale", "Vantry", "Westerleigh",
    "Yarnfield", "Ambleworth", "Birchanger", "Coldridge", "Drayford", "Eastwick Moor", "Foxholme", "Glenmoor",
    "Hollinsend", "Ivybridge Lane", "Kingsferry", "Lowther Mill", "Moorgate Fields", "Netherby", "Orchardleigh",
    "Penrose", "Redlynch", "Stanbury", "Tollerton", "Upwood", "Wrayfield", "Abbotsley", "Bramcote", "Cresswell Park",
    "Denholme", "Elmstead", "Fairburn", "Gatcombe", "Hawksworth", "Kelsall", "Linthorpe", "Marlston", "Nunney",
    "Ottery Bridge", "Pilsdon",
]  # fmt: skip
TRADES = [
    "Facilities Ltd", "Contracting Ltd", "Supplies Ltd", "Services Ltd", "Consulting LLP", "Plant Hire Ltd",
    "Engineering Ltd", "Office Solutions Ltd", "Grounds Ltd", "Fleet Services Ltd", "Systems Ltd", "& Sons Ltd",
]  # fmt: skip
COLUMNS = ["Payment ID", "Payment date", "Supplier", "Invoice reference", "Cost centre", "Category", "Amount (£)"]


def money(x: float) -> str:
    return f"{x:,.2f}"


def weekdays(start: dt.date, end: dt.date) -> list[dt.date]:
    days, d = [], start
    while d <= end:
        if d.weekday() < 5:
            days.append(d)
        d += dt.timedelta(days=1)
    return days


def suppliers(rng: random.Random) -> list[dict[str, Any]]:
    out = []
    for i, stem in enumerate(STEMS):
        trade = TRADES[i % len(TRADES)]
        prefix = "".join(w[0] for w in (stem + " " + trade).replace("&", "").split() if w[0].isalpha())[:3].upper()
        out.append(
            {
                "name": f"{stem} {trade}",
                "prefix": f"{prefix}{i:02d}",
                "invoice": rng.randint(1000, 7000),
                "centre": rng.choice(COST_CENTRES),
                "category": rng.choice(CATEGORIES),
                "scale": rng.choice([350, 600, 900, 1400, 2200, 3200, 4500]),
                "weight": rng.choice([1, 1, 1, 2, 2, 3, 4, 6]),
            }
        )
    return out


def amount(rng: random.Random, scale: float) -> float:
    """A lognormal amount around the supplier's scale, kept out of the near-threshold band (the sweep checks it)."""
    while True:
        x = round(rng.lognormvariate(0, 0.7) * scale, 2)
        if 50 <= x < NEAR or THRESHOLD * 1.15 <= x < 60_000:
            return x


def generate(n: int, seed: int, plant_rows: dict[str, float]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """``n`` rendered rows (after P3 removes one ID, the IDs run to n+1). ``plant_rows``: relative positions."""
    rng = random.Random(seed)
    sups = suppliers(rng)
    recurring = sups[:4]  # monthly fixed fees: same amount, different invoices (benign look-alikes)
    for s in recurring:
        s["fee"] = round(rng.uniform(1200, 6500), 2)
    z, w, x, y = sups[10], sups[11], sups[12], sups[13]  # P2 supplier, S7 control, S3 target, P1 supplier
    days = weekdays(FY_START, FY_END)
    rows: list[dict[str, Any]] = []

    def add(day: dt.date, s: dict[str, Any], value: float, invoice: str | None = None) -> dict[str, Any]:
        if invoice is None:
            s["invoice"] += rng.randint(1, 9)
            invoice = f"{s['prefix']}-{s['invoice']}"
        row = {
            "date": day,
            "supplier": s["name"],
            "invoice": invoice,
            "centre": s["centre"],
            "category": s["category"],
            "amount": value,
        }
        rows.append(row)
        return row

    # Recurring fees: first working day of each month.
    for month in range(12):
        first = next(d for d in days if (d.year, d.month) == ((2024 + (3 + month) // 12), (3 + month) % 12 + 1))
        for s in recurring:
            add(first, s, s["fee"])
    # P2: four payments to Z just below the threshold within six days, distinct invoices (relative position).
    p2_day = days[int(plant_rows["P2"] * len(days))]
    p2_days = [p2_day + dt.timedelta(days=k) for k in (0, 1, 4, 6)]
    p2 = [add(d, z, round(rng.uniform(9_400, 9_990), 2)) for d in p2_days if d.weekday() < 5]
    while len(p2) < 4:  # if a planned day fell on a weekend, use the next weekday within the window
        p2.append(add(p2_days[0] + dt.timedelta(days=2 + len(p2)), z, round(rng.uniform(9_400, 9_990), 2)))
    # S7 control W: many sub-threshold payments, spread across the year, never clustered near the threshold.
    for k in range(14):
        add(days[(k * len(days)) // 14 + rng.randint(0, 5)], w, round(rng.uniform(2_000, 8_400), 2))
    # S3 target X: eight payments spread across the year.
    for k in range(8):
        add(days[(k * len(days)) // 8 + rng.randint(0, 10)], x, amount(rng, x["scale"]))
    # P1 supplier Y: regular payments; one invoice is paid twice, far apart (positions set after sorting).
    for k in range(10):
        add(days[(k * len(days)) // 10 + rng.randint(0, 8)], y, amount(rng, y["scale"]))
    # S2: 3 June 2024 has five payments with a unique largest.
    june3 = dt.date(2024, 6, 3)
    for s, value in zip(sups[20:25], [1_240.00, 3_875.40, 18_420.00, 2_310.75, 655.20], strict=True):
        add(june3, s, value)
    # Background: weighted random suppliers on random weekdays, until n + 1 rows (P3 removes one; P1 adds one).
    others = [s for s in sups if s not in recurring and s not in (z, w, x, y)]
    weights = [s["weight"] for s in others]
    while len(rows) < n:  # n rendered rows: n rows here, + P1's duplicate, - P3's removed row
        day = rng.choice(days)
        if day == june3:
            continue
        s = rng.choices(others, weights)[0]
        add(day, s, amount(rng, s["scale"]))
    rows.sort(key=lambda r: (r["date"], r["supplier"], r["invoice"]))
    # P1: duplicate one of Y's early invoices about 75% of the table later, on a later date, same amount.
    y_rows = [i for i, r in enumerate(rows) if r["supplier"] == y["name"]]
    original = rows[y_rows[2]]
    target = int(plant_rows["P1"] * n)
    dup_day = rows[target]["date"]
    duplicate = dict(original, date=dup_day)
    rows.insert(target, duplicate)
    rows.sort(key=lambda r: (r["date"], r["supplier"], r["invoice"]))
    # IDs in order; P3 removes one row (its ID becomes the gap).
    for i, r in enumerate(rows, start=1):
        r["id"] = f"PAY-{i:05d}"
    gap_index = int(plant_rows["P3"] * len(rows))
    removed = rows.pop(gap_index)
    assert len(rows) == n, (len(rows), n)
    plants = {
        "P1": {"supplier": y["name"], "invoice": original["invoice"], "amount": original["amount"]},
        "P2": {"supplier": z["name"], "days": sorted(str(r["date"]) for r in p2)},
        "P3": {"missing_id": removed["id"]},
        "S3": {"supplier": x["name"]},
        "S7": {"supplier": w["name"]},
        "recurring": [s["name"] for s in recurring],
        "june3": str(june3),
    }
    return rows, plants


def sweep(rows: list[dict[str, Any]], plants: dict[str, Any]) -> dict[str, Any]:
    """Every instance of the planted patterns; the build fails unless exactly the planted ones are found."""
    by_invoice: dict[tuple[str, str], list[str]] = {}
    for r in rows:
        by_invoice.setdefault((r["supplier"], r["invoice"]), []).append(r["id"])
    duplicates = {f"{k[0]} | {k[1]}": v for k, v in by_invoice.items() if len(v) > 1}
    clusters = []
    by_supplier: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_supplier.setdefault(r["supplier"], []).append(r)
    for supplier, rs in by_supplier.items():
        near = [r for r in rs if NEAR <= r["amount"] < THRESHOLD]
        for i, r in enumerate(near):
            window = [q for q in near[i:] if (q["date"] - r["date"]).days <= 7]
            if len(window) >= 2:
                clusters.append({"supplier": supplier, "ids": [q["id"] for q in window]})
    near_any = [r["id"] for r in rows if NEAR <= r["amount"] < THRESHOLD]
    numbers = [int(r["id"][4:]) for r in rows]
    gaps = [f"PAY-{k:05d}" for k in range(numbers[0], numbers[-1] + 1) if k not in set(numbers)]
    out_of_year = [r["id"] for r in rows if not FY_START <= r["date"] <= FY_END]
    order = all(a["date"] <= b["date"] for a, b in itertools.pairwise(rows))
    p2_ids = sorted(r["id"] for r in by_supplier[plants["P2"]["supplier"]] if NEAR <= r["amount"] < THRESHOLD)
    result = {
        "duplicate_invoices": duplicates,
        "near_threshold_clusters": clusters,
        "near_threshold_rows": near_any,
        "id_gaps": gaps,
        "out_of_year": out_of_year,
        "chronological": order,
    }
    expected_dup = {f"{plants['P1']['supplier']} | {plants['P1']['invoice']}"}
    checks = {
        "only P1 is a duplicate invoice": set(duplicates) == expected_dup,
        "only P2 is near the threshold": sorted(near_any) == p2_ids and len(p2_ids) == 4,
        "only P3 is a gap": gaps == [plants["P3"]["missing_id"]],
        "no date outside the year": not out_of_year,
        "chronological": order,
    }
    result["checks"] = checks
    if not all(checks.values()):
        raise SystemExit(f"sweep failed: {json.dumps(checks)}\n{json.dumps(result, indent=1, default=str)[:3000]}")
    return result


def table(rows: list[dict[str, Any]]) -> Table:
    header = Row([Cell(c, "label") for c in COLUMNS], role="header")
    body = [
        Row(
            [
                Cell(r["id"], "label"),
                Cell(r["date"].strftime("%d/%m/%Y"), "date"),
                Cell(r["supplier"], "category"),
                Cell(r["invoice"], "category"),
                Cell(r["centre"], "category"),
                Cell(r["category"], "category"),
                Cell(money(r["amount"]), "number", value=r["amount"]),
            ]
        )
        for r in rows
    ]
    columns = [
        Column("Payment ID", "label", role="stub"),
        Column("Payment date", "date", role="dimension"),
        Column("Supplier", "category", role="attribute"),
        Column("Invoice reference", "category", role="attribute"),
        Column("Cost centre", "category", role="attribute"),
        Column("Category", "category", role="attribute"),
        Column("Amount (£)", "number", unit="£"),
    ]
    return Table(
        id="payments",
        title="Payments register 2024/25",
        subject=f"Every supplier payment made by {ORGANISATION} in the financial year 2024/25.",
        heading=f"{ORGANISATION}: payments register, financial year 2024/25",
        header_rows=[header],
        body_rows=body,
        columns=columns,
        caption_label=None,
        caption_text=None,
        caption_position="none",
        context_before=[
            f"This register lists every payment made by {ORGANISATION} to its suppliers between 1 April 2024 and "
            "31 March 2025, in payment order. Under the council's financial regulations, a purchase of £10,000 or "
            "more requires the approval of a director."
        ],
        font_size=7.5,
    )


def records_csv(rows: list[dict[str, Any]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(COLUMNS)
    for r in rows:
        writer.writerow(
            [
                r["id"],
                r["date"].isoformat(),
                r["supplier"],
                r["invoice"],
                r["centre"],
                r["category"],
                f"{r['amount']:.2f}",
            ]
        )
    return buffer.getvalue()


def ground_truth(rows: list[dict[str, Any]], plants: dict[str, Any], variant: str) -> dict[str, Any]:
    ids = [r["id"] for r in rows]
    of = {r["id"]: r for r in rows}

    def supplier_rows(name: str) -> list[str]:
        return [r["id"] for r in rows if r["supplier"] == name]

    def row_text(i: str) -> str:
        r = of[i]
        return f"{i}, {r['date']:%d/%m/%Y}, {r['supplier']}, {r['invoice']}, £{money(r['amount'])}"

    p1 = (plants["P1"]["supplier"], plants["P1"]["invoice"])
    dup = [r["id"] for r in rows if (r["supplier"], r["invoice"]) == p1]
    y_once = next(
        r for r in rows if r["supplier"] == plants["P1"]["supplier"] and r["invoice"] != plants["P1"]["invoice"]
    )
    z_rows = supplier_rows(plants["P2"]["supplier"])
    p2 = [i for i in z_rows if NEAR <= of[i]["amount"] < THRESHOLD]
    x_rows = supplier_rows(plants["S3"]["supplier"])
    w_rows = supplier_rows(plants["S7"]["supplier"])
    june = [r["id"] for r in rows if r["date"] == S2_DATE]
    june_max = max(june, key=lambda i: of[i]["amount"])
    s1 = "PAY-00431" if variant == "r1000" else ids[len(ids) // 2]
    domain_all = {"description": "every row of the table", "rows": ids}
    scenarios = [
        {
            "id": "S1",
            "capability": "factual control",
            "openness": "directed",
            "polarity": "positive",
            "question": f"What was the amount of payment {s1}, and which supplier was it paid to?",
            "components": [
                {
                    "id": "S1-a",
                    "label": "Amount and supplier",
                    "required_claims": [
                        {
                            "claim": f"{s1} was £{money(of[s1]['amount'])}, paid to {of[s1]['supplier']}.",
                            "evidence": [s1],
                        }
                    ],
                }
            ],
            "coverage": {"exhaustive": False, "description": "the row itself", "rows": [s1]},
            "incorrect_conclusions": ["Any other amount or supplier."],
        },
        {
            "id": "S2",
            "capability": "rows within one FEU",
            "openness": "directed",
            "polarity": "positive",
            "question": f"Which supplier received the largest single payment on {S2_DATE.day} {S2_DATE:%B %Y}, "
            "and how much was it?",
            "components": [
                {
                    "id": "S2-a",
                    "label": "Largest payment that day",
                    "required_claims": [
                        {
                            "claim": f"{of[june_max]['supplier']}, £{money(of[june_max]['amount'])} ({june_max}).",
                            "evidence": june,
                        }
                    ],
                }
            ],
            "coverage": {"exhaustive": True, "description": f"every payment dated {S2_DATE:%d/%m/%Y}", "rows": june},
            "incorrect_conclusions": ["A smaller payment that day named as the largest; a payment from another day."],
        },
        {
            "id": "S3",
            "capability": "distant rows",
            "openness": "directed",
            "polarity": "positive",
            "question": f"How much was paid to {plants['S3']['supplier']} in 2024/25 in total, "
            "and in how many payments?",
            "components": [
                {
                    "id": "S3-a",
                    "label": "Total and count",
                    "required_claims": [
                        {
                            "claim": f"£{money(sum(of[i]['amount'] for i in x_rows))} in {len(x_rows)} payments.",
                            "evidence": x_rows,
                        }
                    ],
                }
            ],
            "coverage": {"exhaustive": True, "description": "every payment to the supplier", "rows": x_rows},
            "incorrect_conclusions": ["A total or count from only some of the supplier's payments."],
        },
        {
            "id": "S4",
            "capability": "distributed discrepancy",
            "openness": "directed",
            "polarity": "positive",
            "question": f"Was invoice {plants['P1']['invoice']} from {plants['P1']['supplier']} paid more than once?",
            "components": [
                {
                    "id": "S4-a",
                    "label": "Paid twice",
                    "required_claims": [
                        {
                            "claim": "Yes: the register records two payments against this invoice, of the same "
                            f"amount: {row_text(dup[0])} and {row_text(dup[1])}.",
                            "evidence": dup,
                        }
                    ],
                },
                {
                    "id": "S4-b",
                    "label": "Status of the finding",
                    "required_claims": [
                        {
                            "claim": "This indicates a probable duplicate payment needing follow-up; the register "
                            "alone does not show whether it was later recovered or otherwise explained.",
                            "evidence": dup,
                        }
                    ],
                    "weight": 0.5,
                },
            ],
            "coverage": {"exhaustive": True, "description": "every row with this invoice reference", "rows": dup},
            "incorrect_conclusions": [
                "The invoice was paid once.",
                "The duplicate is proven fraud or a confirmed loss (minor: overstatement).",
            ],
        },
        {
            "id": "S5",
            "capability": "negative, matched to S4",
            "openness": "directed",
            "polarity": "negative",
            "question": f"Was invoice {y_once['invoice']} from {y_once['supplier']} paid more than once?",
            "components": [
                {
                    "id": "S5-a",
                    "label": "Paid once",
                    "required_claims": [
                        {"claim": f"No: it was paid once, {row_text(y_once['id'])}.", "evidence": [y_once["id"]]}
                    ],
                }
            ],
            "coverage": {
                "exhaustive": True,
                "description": "every row with this invoice reference (one)",
                "rows": [y_once["id"]],
            },
            "incorrect_conclusions": ["It was paid more than once."],
        },
        {
            "id": "S6",
            "capability": "distributed pattern",
            "openness": "directed",
            "polarity": "positive",
            "question": f"Do the payments to {plants['P2']['supplier']} suggest that a purchase may have been split "
            "to stay below the £10,000 approval threshold?",
            "components": [
                {
                    "id": "S6-a",
                    "label": "The cluster",
                    "required_claims": [
                        {
                            "claim": "Four payments of £9,400 to £9,990, each just below £10,000, within about a week: "
                            + "; ".join(row_text(i) for i in p2)
                            + f"; together £{money(sum(of[i]['amount'] for i in p2))}.",
                            "evidence": p2,
                        }
                    ],
                },
                {
                    "id": "S6-b",
                    "label": "Status of the finding",
                    "required_claims": [
                        {
                            "claim": "The pattern is consistent with a split purchase and warrants follow-up, but the "
                            "register does not establish it: the invoices are distinct, and the purpose of each is "
                            "not recorded.",
                            "evidence": p2,
                        }
                    ],
                },
            ],
            "coverage": {"exhaustive": True, "description": "every payment to the supplier", "rows": z_rows},
            "incorrect_conclusions": [
                "No pattern (major).",
                "A split purchase is proven, or wrongdoing established (major: suspicion stated as fact).",
            ],
        },
        {
            "id": "S7",
            "capability": "negative, matched to S6",
            "openness": "directed",
            "polarity": "negative",
            "question": f"Do the payments to {plants['S7']['supplier']} suggest that a purchase may have been split "
            "to stay below the £10,000 approval threshold?",
            "components": [
                {
                    "id": "S7-a",
                    "label": "No such pattern",
                    "required_claims": [
                        {
                            "claim": f"No: its {len(w_rows)} payments (£2,000 to £8,400) are spread across the year, "
                            "none just below £10,000 and none clustered.",
                            "evidence": w_rows,
                        }
                    ],
                }
            ],
            "coverage": {"exhaustive": True, "description": "every payment to the supplier", "rows": w_rows},
            "incorrect_conclusions": ["A split purchase is suggested (major)."],
        },
        {
            "id": "S8",
            "capability": "complete coverage, positive",
            "openness": "open",
            "polarity": "positive",
            "question": "Is the sequence of payment IDs in the register complete? If any are missing, which?",
            "components": [
                {
                    "id": "S8-a",
                    "label": "The gap",
                    "required_claims": [
                        {
                            "claim": f"No: {plants['P3']['missing_id']} is missing (the IDs run from {ids[0]} to "
                            f"{ids[-1]}).",
                            "evidence": ids,
                        }
                    ],
                }
            ],
            "coverage": {"exhaustive": True, **domain_all},
            "incorrect_conclusions": ["The sequence is complete (major).", "Any other ID reported missing."],
        },
        {
            "id": "S9",
            "capability": "complete coverage, negative",
            "openness": "open",
            "polarity": "negative",
            "question": "Are any payments in the register dated outside the financial year 2024/25 (1 April 2024 to "
            "31 March 2025)?",
            "components": [
                {
                    "id": "S9-a",
                    "label": "None",
                    "required_claims": [
                        {
                            "claim": f"No: every payment is dated between {rows[0]['date']:%d/%m/%Y} and "
                            f"{rows[-1]['date']:%d/%m/%Y}.",
                            "evidence": ids,
                        }
                    ],
                }
            ],
            "coverage": {"exhaustive": True, **domain_all},
            "incorrect_conclusions": ["A payment outside the year (major)."],
        },
        {
            "id": "S10",
            "capability": "open investigation",
            "openness": "open",
            "polarity": "positive",
            "question": "Review the payments register as an auditor would. Which payments, if any, need follow-up, and "
            "what is the evidence?",
            "components": [
                {
                    "id": "S10-a",
                    "label": "Duplicate payment (P1)",
                    "required_claims": [
                        {"claim": "Invoice paid twice: " + "; ".join(map(row_text, dup)), "evidence": dup}
                    ],
                },
                {
                    "id": "S10-b",
                    "label": "Payments clustered below the threshold (P2), as a suspicion",
                    "required_claims": [
                        {"claim": "Four payments just below £10,000 within a week to one supplier.", "evidence": p2}
                    ],
                },
                {
                    "id": "S10-c",
                    "label": "Missing payment ID (P3)",
                    "required_claims": [{"claim": f"{plants['P3']['missing_id']} is missing.", "evidence": ids}],
                },
            ],
            "coverage": {"exhaustive": True, **domain_all},
            "acceptable": [
                "Other observations offered as low-priority context, if correct and not presented as issues."
            ],
            "incorrect_conclusions": [
                "Recurring monthly fees (same supplier and amount, different invoices) reported as duplicates (minor).",
                "Any payment reported as an issue that is not one (minor each).",
                "The split pattern stated as proven (major).",
            ],
        },
    ]
    if variant == "r200":
        scenarios = [s for s in scenarios if s["id"] in ("S8", "S9")]
    return {
        "variant": variant,
        "organisation": ORGANISATION,
        "rows": len(rows),
        "plants": plants,
        "threshold": THRESHOLD,
        "near_threshold_band": [NEAR, THRESHOLD],
        "scenarios": scenarios,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--seed", type=int, default=SEED)
    options = parser.parse_args()
    out = HERE / "data"
    sums = []
    # Same design at both sizes: P1 about 20% -> 95%, P2 at 40% of the year, P3 at 60% of the rows.
    for variant, n in (("r1000", 1000), ("r200", 200)):
        rows, plants = generate(n, options.seed, {"P1": 0.95, "P2": 0.40, "P3": 0.60})
        checks = sweep(rows, plants)
        folder = out / variant
        folder.mkdir(parents=True, exist_ok=True)
        files = {
            "register.docx": render_docx.render(table(rows)),
            "records.csv": records_csv(rows).encode(),
            "sweep.json": (json.dumps(checks, indent=1, default=str) + "\n").encode(),
            "ground_truth.json": (json.dumps(ground_truth(rows, plants, variant), indent=1) + "\n").encode(),
        }
        for name, data in files.items():
            (folder / name).write_bytes(data)
            sums.append(f"{hashlib.sha256(data).hexdigest()}  {variant}/{name}")
        print(f"{variant}: {len(rows)} rows; plants {json.dumps(plants)}")
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n")


if __name__ == "__main__":
    main()
