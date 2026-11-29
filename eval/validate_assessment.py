"""Validate a judge's assessment sheet against a hybrid evaluation package's schema and the approved rubric.

Checks: the header and column order are the package template's; one row per package item, no more and no fewer, with
the template's ``question``, ``core_count`` and ``gate`` defaults; the gate is ``pass`` or ``fail`` for a question
whose criteria in the package's rubric (``rubric.md``, section 3) have a gate, ``n/a`` for any other, and a failed
gate leaves the scores blank; exactly ``core_count`` core marks, each ``met``, ``partial`` or
``missing``, and none beyond; ``correctness``, ``grounding``, ``reasoning`` and ``clarity`` integers 0-4; every
dimension below 4 justified by a deduction naming it, and every deduction in the form ``dimension: deficiency`` with
a known dimension (``completeness`` allowed, case ignored). A correctness deduction without a severity tag
(``[minor]``, ``[major]``, ``[critical]``) is a warning: the package asks for it by example only. Exits 1 on any error.

    uv run python eval/validate_assessment.py PACKAGE SHEET
"""

import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_evaluation_package import rubric_questions

DIMENSIONS = ("correctness", "grounding", "reasoning", "clarity")
DEDUCTION = re.compile(r"^\s*(correctness|completeness|grounding|reasoning|clarity)\s*:\s*\S", re.IGNORECASE)
SPLIT = re.compile(r"[;\n]\s*(?=(?:correctness|completeness|grounding|reasoning|clarity)\s*:)", re.IGNORECASE)
MARKS = {"met", "partial", "missing"}


def deductions(text: str) -> list[str]:
    """The sheet's deductions: a new one starts where a dimension name and a colon follow a ``;`` or a line break (a
    deduction's own text may contain semicolons)."""
    return [p.strip() for p in SPLIT.split(text) if p.strip()]


def validate(package: Path, sheet: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    template = list(csv.DictReader((package / "assessments" / "template.csv").open()))
    columns = list(template[0].keys())
    with sheet.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            return [f"header {reader.fieldnames} is not the template's {columns}"], []
        rows = list(reader)
    expected = {row["item"]: row for row in template}
    gated = {question for question, (_, gate) in rubric_questions(package / "rubric.md").items() if gate}
    seen = [row["item"] for row in rows]
    if sorted(seen) != sorted(expected) or len(seen) != len(set(seen)):
        errors.append(
            f"items differ from the package: missing {sorted(set(expected) - set(seen))}, "
            f"extra {sorted(set(seen) - set(expected))}, duplicated {len(seen) != len(set(seen))}"
        )
    for row in rows:
        item = row["item"]
        if item not in expected:
            continue
        t = expected[item]
        for fixed in ("question", "core_count"):
            if row[fixed] != t[fixed]:
                errors.append(f"{item}: {fixed} changed ({row[fixed]!r}, template {t[fixed]!r})")
        gate = row["gate"].strip()
        if t["question"] in gated:
            if gate not in ("pass", "fail"):
                errors.append(f"{item}: gate must be pass or fail, not {gate!r}")
        elif gate != "n/a":
            errors.append(f"{item}: gate must be n/a, not {gate!r}")
        if gate == "fail":
            if any(row[d].strip() for d in DIMENSIONS) or any(row[f"core_{i}"].strip() for i in range(1, 6)):
                errors.append(f"{item}: a failed gate leaves the core marks and scores blank")
            continue
        n = int(t["core_count"])
        for i in range(1, 6):
            mark = row[f"core_{i}"].strip()
            if i <= n and mark not in MARKS:
                errors.append(f"{item}: core_{i} must be met, partial or missing, not {mark!r}")
            if i > n and mark:
                errors.append(f"{item}: core_{i} must be empty ({t['question']} has {n} core criteria)")
        listed = deductions(row["deductions"])
        for entry in listed:
            if not DEDUCTION.match(entry):
                errors.append(f"{item}: deduction not in 'dimension: deficiency' form: {entry[:80]!r}")
            elif entry.lower().startswith("correctness") and not re.search(r"\[(minor|major|critical)\]", entry):
                warnings.append(f"{item}: correctness deduction without a severity tag: {entry[:70]!r}")
        named = {m.group(1).lower() for e in listed if (m := DEDUCTION.match(e))}
        for d in DIMENSIONS:
            value = row[d].strip()
            if not (value.isdigit() and 0 <= int(value) <= 4):
                errors.append(f"{item}: {d} must be an integer 0-4, not {value!r}")
            elif int(value) < 4 and d not in named:
                errors.append(f"{item}: {d} is {value} with no deduction naming it")
    return errors, warnings


def main() -> None:
    package, sheet = Path(sys.argv[1]), Path(sys.argv[2])
    errors, warnings = validate(package, sheet)
    for error in errors:
        print("error:", error)
    for warning in warnings:
        print("warning:", warning)
    print(f"{sheet}: {'valid' if not errors else f'{len(errors)} error(s)'}, {len(warnings)} warning(s)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
