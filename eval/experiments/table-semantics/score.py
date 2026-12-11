"""Deterministic scoring of descriptions against the inventories (the cheap, reproducible layer of the scoring).

For every description in ``runs/<run>/`` it reports:

- **check pass rate**: the share of inventory facts with a deterministic ``check`` whose check passes (numbers present
  within tolerance; required terms present). A pass is evidence a fact is conveyed, not proof: the judge decides.
- **check pass rate by requirement**: the same, split by whether the representation carried everything the fact
  requires (``requires`` within the manifest's ``carries`` = yes), so recall can be read against availability.
- **unverified numbers**: figures in the description that occur nowhere in the source document or the inventory.
  These are candidates for numeric hallucination (or legitimate calculations), for the judge or a human to settle.

Usage: ``uv run python eval/experiments/table-semantics/score.py --run smoke-2026-12-10``
"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DATASET = HERE / "dataset"
NUMBER = re.compile(r"(?<![\w.])-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\w.])-?\d+(?:\.\d+)?")


LIST_MARKER = re.compile(r"^\s*\d+[.)]\s", re.MULTILINE)


def numbers_in(text: str) -> list[float]:
    """Every figure in ``text`` (thousands separators allowed), ignoring list numbering such as "1. "."""
    out = []
    for match in NUMBER.findall(LIST_MARKER.sub(" ", text)):
        try:
            out.append(float(match.replace(",", "")))
        except ValueError:
            continue
    return out


def _close(a: float, b: float, rel: float) -> bool:
    return math.isclose(abs(a), abs(b), rel_tol=rel, abs_tol=1e-9)


def run_check(check: dict[str, Any], text: str, found: list[float]) -> bool:
    kind = check["type"]
    if kind == "numbers":
        return all(any(_close(v, f, check["rel_tol"]) for f in found) for v in check["values"])
    if kind == "terms":
        low = text.lower()
        return all(any(alt.lower() in low for alt in group) for group in check["all_of"])
    if kind == "all":
        return all(run_check(c, text, found) for c in check["checks"])
    raise ValueError(kind)


def available(fact: dict[str, Any], carries: dict[str, str]) -> bool:
    return all(carries.get(e) == "yes" for e in fact["requires"])


def score_one(record: dict[str, Any]) -> dict[str, Any]:
    table, rep = record["table"], record["representation"]
    inv = json.loads((DATASET / "inventories" / f"{table}.json").read_text(encoding="utf-8"))
    manifest = {
        m["id"]: m
        for m in json.loads((DATASET / "representations" / table / "manifest.json").read_text(encoding="utf-8"))
    }
    carries = manifest[rep]["carries"]
    text = record["description"]
    found = numbers_in(text)
    rows = []
    for fact in inv["facts"]:
        if "check" not in fact or fact["polarity"] != "present":
            continue
        rows.append(
            {
                "id": fact["id"],
                "importance": fact["importance"],
                "available": available(fact, carries),
                "pass": run_check(fact["check"], text, found),
            }
        )
    source = (DATASET / "documents" / "md" / f"{table}.md").read_text(encoding="utf-8")
    known = set(numbers_in(source))
    for fact in inv["facts"]:
        known |= set(numbers_in(fact["statement"]))
    unverified = sorted({f for f in found if not any(_close(f, k, 0.0005) for k in known)})

    def rate(sel: list[dict[str, Any]]) -> float | None:
        return round(sum(r["pass"] for r in sel) / len(sel), 3) if sel else None

    return {
        "table": table,
        "representation": rep,
        "model": record["model"],
        "checked_facts": len(rows),
        "check_pass_rate": rate(rows),
        "core_pass_rate": rate([r for r in rows if r["importance"] == "core"]),
        "pass_rate_when_available": rate([r for r in rows if r["available"]]),
        "pass_rate_when_not_available": rate([r for r in rows if not r["available"]]),
        "unverified_numbers": unverified,
        "words": len(text.split()),
        "facts": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    args = ap.parse_args()
    root = HERE / "runs" / args.run
    results = [
        score_one(json.loads(p.read_text(encoding="utf-8")))
        for p in sorted(root.rglob("*.json"))
        if p.name != "scores.json"
    ]
    (root / "scores.json").write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{'model':<16} {'table':<34} {'representation':<22} pass  core  avail  n/a   words unverified")
    for r in results:

        def f(x: float | None) -> str:
            return "  -  " if x is None else f"{x:5.2f}"

        print(
            f"{r['model']:<16} {r['table']:<34} {r['representation']:<22} {f(r['check_pass_rate'])} "
            f"{f(r['core_pass_rate'])} {f(r['pass_rate_when_available'])} {f(r['pass_rate_when_not_available'])} "
            f"{r['words']:5d} {r['unverified_numbers']}"
        )


if __name__ == "__main__":
    main()
