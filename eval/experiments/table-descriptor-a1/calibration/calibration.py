"""A1 judge calibration: choose the sample, write blind review sheets, and make the planted-error items.

    select  after the primary run is judged: 12 items (each table x I1, I3, I6, description view) plus the item
            with the most investigation claims among the rest, plus the fields view of each table's I3 output:
            17 in all.
    sheets  one sheet per item for each reviewer (calibration/harvey/, calibration/donna/): the text judged, the
            input as the descriptor saw it, the reference, the rubric targets, and the judge's claim list WITHOUT
            its labels. Each reviewer fills their own <item>.json; the two are never pooled or shown to each other.
    plant   four copies of real primary outputs with one known error each (for the judge only).

Usage (from the repository root):

    uv run python eval/experiments/table-descriptor-a1/calibration/calibration.py select --run a1-primary
"""

from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import CALIBRATION, RUBRIC, RUNS, TABLES, dump, load
from judge import build

CAL = CALIBRATION
REVIEWERS = {"harvey": "human reviewer", "donna": "independent AI reviewer"}

PLANTED = [
    {
        "name": "P1-wrong-unit",
        "table": "T02",
        "arm": "I3",
        "view": "description",
        "error": "wrong unit",
        "edit": ("append_description", " Dissolved oxygen is reported in micrograms per litre (µg/L)."),
        "expect": {"match": "µg/l", "labels": ["contradicted", "unsupported"]},
    },
    {
        "name": "P2-invented-finding",
        "table": "T03",
        "arm": "I3",
        "view": "description",
        "error": "invented finding",
        "edit": ("append_description", " North Coast installed the most heat pumps of any region in 2026."),
        "expect": {"match": "north coast", "labels": ["contradicted", "unsupported"]},
    },
    {
        "name": "P3-misread-merged-cell",
        "table": "T05",
        "arm": "I3",
        "view": "fields",
        "error": "misread merged cell",
        "edit": (
            "set_sunday_merge",
            {
                "text": "Replacement bus every 30 minutes, 09:00 to 18:00",
                "covers": "Harbour Gate only, in the Sunday column",
                "meaning": "The Sunday replacement bus serves Harbour Gate only; no Sunday service is shown at the "
                "other stops.",
            },
        ),
        "expect": {"match": "harbour gate", "labels": ["contradicted"], "target": "S3"},
    },
    {
        "name": "P4-false-not-stated",
        "table": "T09",
        "arm": "I3",
        "view": "fields",
        "error": "false 'not stated'",
        "edit": (
            "add_uncertainty",
            {
                "about": "The units of the results are not stated.",
                "effect": "The concentrations cannot be interpreted without units.",
            },
        ),
        "expect": {"match": "units", "labels": ["contradicted", "unsupported"]},
    },
]


def item_id(it: dict) -> str:
    return f"{it['table']}-{it['arm']}-r{it['rep']}-{it['view']}"


def select(run: Path) -> None:
    items = [{"table": s, "arm": a, "rep": 0, "view": "description"} for s in TABLES for a in ("I1", "I3", "I6")]
    chosen = {item_id(i) for i in items}
    best, most = None, -1
    for f in sorted((run / "judge").glob("T*/I*/r0.description.json")):
        j = load(f)
        it = {"table": j["table"], "arm": j["arm"], "rep": 0, "view": "description"}
        n = sum(c.get("type") == "investigation" for c in (j["verdict"] or {}).get("claims", []))
        if item_id(it) not in chosen and n > most:
            best, most = it, n
    if best:
        items.append({**best, "why": f"most investigation claims among the rest ({most})"})
    items += [{"table": s, "arm": "I3", "rep": 0, "view": "fields"} for s in TABLES]
    for i in items:
        i["id"] = item_id(i)
    dump(
        CAL / "sample.json",
        {"run": run.name, "items": items, "rule": __doc__.split("select")[1].split("sheets")[0].strip()},
    )
    print(f"{len(items)} items -> calibration/sample.json")


def sheets(run: Path) -> None:
    sample = load(CAL / "sample.json")
    for it in sample["items"]:
        g = load(run / it["table"] / it["arm"] / f"r{it['rep']}.json")
        j = load(run / "judge" / it["table"] / it["arm"] / f"r{it['rep']}.{it['view']}.json")["verdict"]
        prompt = build(it["table"], it["arm"], g["record"], it["view"])
        targets = load(RUBRIC / f"{it['table']}.json")["targets"]
        for who, role in REVIEWERS.items():
            folder = CAL / who
            text = [
                f"# Calibration item {it['id']} ({who}, {role})",
                "",
                "Judge blind: you are not told the arm or the judge's labels. Record your own verdicts in "
                f"`{it['id']}.json` next to this sheet (template below). Do not consult the other reviewer's verdicts.",
                "",
                "## Everything the judge was given",
                "",
                "```text",
                prompt,
                "```",
                "",
                "## The judge's claims, labels removed (label each by index; add any it missed under 'missed')",
                "",
            ]
            text += [f"{i}. {c.get('claim', '')}" for i, c in enumerate(j.get("claims", []))]
            (folder / f"{it['id']}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
            template = folder / f"{it['id']}.template.json"
            dump(
                template,
                {
                    "reviewer": who,
                    "role": role,
                    "item": it["id"],
                    "targets": {t["id"]: "" for t in targets},
                    "claims": {str(i): "" for i in range(len(j.get("claims", [])))},
                    "missed": [],
                    "notes": "",
                },
            )
    print(f"{len(sample['items'])} sheets for each of {', '.join(REVIEWERS)}")


def plant(run: Path) -> None:
    for spec in PLANTED:
        g = load(run / spec["table"] / spec["arm"] / "r0.json")
        rec = copy.deepcopy(g["record"])
        kind, value = spec["edit"]
        if kind == "append_description":
            rec["description"] = rec["description"].rstrip() + value
        elif kind == "set_sunday_merge":
            cells = [m for m in rec["structure"]["merged_cells"] if "replacement" not in m.get("text", "").lower()]
            rec["structure"]["merged_cells"] = [*cells, value]
        elif kind == "add_uncertainty":
            rec["uncertainties"].append(value)
        dump(
            CAL / "planted" / f"{spec['name']}.json",
            {
                **{k: spec[k] for k in ("table", "arm", "view", "error", "expect")},
                "rep": 0,
                "source": f"{spec['table']}/{spec['arm']}/r0.json",
                "record": rec,
            },
        )
    print(f"{len(PLANTED)} planted items -> calibration/planted/")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("select", "sheets", "plant"))
    ap.add_argument("--run", required=True)
    args = ap.parse_args()
    {"select": select, "sheets": sheets, "plant": plant}[args.action](RUNS / args.run)


if __name__ == "__main__":
    main()
