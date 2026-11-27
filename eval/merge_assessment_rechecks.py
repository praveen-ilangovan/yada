"""Merge a judge's core re-mark and grounding re-check into their assessment sheet, logging every decision.

Inputs: the judge's sheet in the package format (``assessments/<judge>.csv``), a core re-mark
(``item, question, core_count, gate, core_1..core_4, notes``) and a grounding re-check, headerless or not
(``item, grounding, other_changes, deductions, notes``; ``other_changes`` as ``dimension: a -> b; ...``).

For a re-marked item: its gate and core marks are the re-mark's, its notes the re-mark's notes. For a re-checked item:
grounding is the re-check's; each ``other_changes`` dimension takes its new value (its stated old value must be the
sheet's); the sheet's deductions for grounding and for each changed dimension are replaced by the re-check's
deductions for them, except that when grounding stays below 4 and the re-check gives no grounding deduction (it says
the original is retained), the original grounding deduction is carried forward. Other deductions and scores are kept.
"None" as a deduction is no deduction. The re-check's notes are appended.

    uv run python eval/merge_assessment_rechecks.py SHEET REMARK RECHECK --out SHEET --log LOG.md
"""

import argparse
import csv
import re
from pathlib import Path

SPLIT = re.compile(r"[;\n]\s*(?=(?:correctness|completeness|grounding|reasoning|clarity)\s*:)", re.IGNORECASE)
DIMENSION = re.compile(r"^\s*(correctness|completeness|grounding|reasoning|clarity)\s*:", re.IGNORECASE)
CHANGE = re.compile(r"^\s*(correctness|grounding|reasoning|clarity)\s*:\s*(\d)\s*->\s*(\d)\s*$", re.IGNORECASE)
RECHECK = ["item", "grounding", "other_changes", "deductions", "notes"]


def deductions(text: str) -> list[str]:
    return [] if text.strip().lower() in ("", "none") else [p.strip() for p in SPLIT.split(text) if p.strip()]


def dimension(deduction: str) -> str | None:
    match = DIMENSION.match(deduction)
    return match.group(1).lower() if match else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("sheet", type=Path)
    parser.add_argument("remark", type=Path)
    parser.add_argument("recheck", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    options = parser.parse_args()

    with options.sheet.open(newline="") as handle:
        reader = csv.DictReader(handle)
        columns = list(reader.fieldnames or [])
        rows = {row["item"]: row for row in reader}
    remark = {r["item"]: r for r in csv.DictReader(options.remark.open(newline=""))}
    raw = list(csv.reader(options.recheck.open(newline="")))
    recheck = {r[0]: dict(zip(RECHECK, r, strict=True)) for r in raw if r and r[0] != "item"}

    log = [
        "# Merge log",
        "",
        f"Sheet `{options.sheet.name}`, re-mark `{options.remark.name}`, re-check `{options.recheck.name}`.",
        "",
    ]
    for item, row in rows.items():
        entries = []
        if item in remark:
            r = remark[item]
            for field in ("question", "core_count"):
                if r[field] != row[field]:
                    raise SystemExit(f"{item}: re-mark {field} {r[field]!r} is not the sheet's {row[field]!r}")
            row["gate"] = r["gate"]
            for i in range(1, 6):
                row[f"core_{i}"] = r.get(f"core_{i}", "") or ""
            row["notes"] = r["notes"].strip()
            marks = ", ".join(row[f"core_{i}"] for i in range(1, int(row["core_count"]) + 1))
            entries.append(
                f"core marks from the re-mark ({marks})" + (f", gate {row['gate']}" if row["gate"] != "n/a" else "")
            )
        if item in recheck:
            c = recheck[item]
            original = deductions(row["deductions"])
            replaced = {"grounding"}
            old_grounding = row["grounding"]
            row["grounding"] = c["grounding"].strip()
            entries.append(f"grounding {old_grounding} -> {row['grounding']}")
            for change in [x for x in re.split(r";\s*(?=[a-z]+\s*:)", c["other_changes"], flags=re.I) if x.strip()]:
                m = CHANGE.match(change)
                if not m:
                    raise SystemExit(f"{item}: cannot read other_changes {change!r}")
                d, before, after = m.group(1).lower(), m.group(2), m.group(3)
                if row[d] != before:
                    raise SystemExit(f"{item}: {d} is {row[d]} on the sheet, the re-check says {before}")
                row[d] = after
                replaced.add(d)
                entries.append(f"{d} {before} -> {after}")
            new = deductions(c["deductions"])
            new_dims = {dimension(x) for x in new}
            kept = [x for x in original if dimension(x) not in replaced]
            if int(row["grounding"]) < 4 and "grounding" not in new_dims:
                carried = [x for x in original if dimension(x) == "grounding"]
                kept += carried
                entries.append("original grounding deduction carried forward (the re-check retains it)")
            dropped = [x for x in original if dimension(x) in replaced and x not in kept]
            if dropped:
                entries.append("replaced: " + " | ".join(x[:90] + ("…" if len(x) > 90 else "") for x in dropped))
            if new:
                entries.append("added: " + " | ".join(x[:90] + ("…" if len(x) > 90 else "") for x in new))
            order = ["correctness", "completeness", "grounding", "reasoning", "clarity"]
            merged = sorted(kept + new, key=lambda x: order.index(dimension(x)) if dimension(x) in order else 9)
            row["deductions"] = "; ".join(merged)
            note = c["notes"].strip()
            row["notes"] = (row["notes"] + " | " if row["notes"].strip() else "") + f"Grounding re-check: {note}"
        elif row["notes"].startswith("Core marks (and U4's gate) pending"):
            row["notes"] = ""
        if row["deductions"].strip().lower() == "none":
            row["deductions"] = ""
        if entries:
            log.append(f"- **{item}**: " + "; ".join(entries))
    with options.out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows.values())
    options.log.write_text("\n".join(log) + "\n")


if __name__ == "__main__":
    main()
