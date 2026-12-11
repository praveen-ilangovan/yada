"""Shared definitions for A1 (Track A, representation): paths, tables, information elements, helpers.

Experimental code only. Reads Experiment 01 (``../table-semantics``) and B1 (``../table-access-b1``) read-only;
writes only inside this folder. Experiment 01's tables are rebuilt from its code and checked against its frozen JSON
before use.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
EXP01 = HERE.parent / "table-semantics"
B1_RESULTS = HERE.parent / "table-access-b1" / "results" / "run-003" / "results.json"
INPUTS = HERE / "inputs"
RUBRIC = HERE / "rubric" / "v2"
PROMPTS = HERE / "prompts"
RUNS = Path(os.environ.get("A1_RUNS", HERE / "runs"))  # A1_RUNS, A1_CAL: for self-tests outside this folder
CALIBRATION = Path(os.environ.get("A1_CAL", HERE / "calibration"))

TABLES = {
    "T02": "t02_water_quality_units_notes",
    "T03": "t03_hierarchical_quarters",
    "T05": "t05_timetable_merged_nocaption",
    "T09": "t09_large_assay_no_repeated_header",
}
MODEL_ARMS = ("I1", "I2", "I3", "I4", "I5", "I6", "I7", "I8", "I9")
BASELINES = ("B1", "B2", "B3", "B4")
IMAGE_ARMS = ("I6", "I7", "I8")
DPI = 150

# Information elements a rubric target may require and an input may carry (revised for A1 v2: physical layout is
# separated from logical organisation, so a flattened header can carry header paths without carrying header rows).
ELEMENTS: dict[str, str] = {
    "cell_text": "the text of the body cells",
    "leaf_headers": "the leaf column header labels",
    "header_paths": "each column's full header path (e.g. 2025 > Q1), however written (logical)",
    "header_layout": "the physical header rows and which header cells span which columns",
    "merge_coverage": "which positions a merged body cell applies to (logical)",
    "merge_layout": "that a body cell is physically merged across rows or columns",
    "row_boundaries": "which cells belong to the same row",
    "cell_markers": "note markers attached to specific cells or headers",
    "caption": "the caption text, or that there is none",
    "placement": "where the caption and notes sit relative to the table",
    "notes": "the text of the notes and source line",
    "context": "the section heading and paragraphs around the table",
    "all_rows": "every body row",
}
LEVELS = ("no", "partial", "yes")


def sha256(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def est_tokens(text: str) -> int:
    """A rough count (characters / 4), used only until a run records real counts."""
    return round(len(text) / 4)


def dump(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def exp01_modules() -> tuple[Any, Any, Any]:
    if str(EXP01) not in sys.path:
        sys.path.insert(0, str(EXP01))
    import catalogue
    import generate
    import representations

    return catalogue, generate, representations


def tables() -> dict[str, Any]:
    """A1's four tables as Experiment 01 ``Table`` objects, after checking they match the frozen dataset."""
    catalogue, generate, _ = exp01_modules()
    built = {t.id: t for t in catalogue.build_all(catalogue.MASTER_SEED)}
    out = {}
    for short, tid in TABLES.items():
        frozen = load(EXP01 / "dataset" / "tables" / f"{tid}.json")
        if json.loads(json.dumps(generate.table_json(built[tid]))) != frozen:
            raise SystemExit(f"{tid}: Experiment 01's code no longer reproduces its frozen table")
        out[short] = built[tid]
    return out


def min_level(levels: list[str]) -> str:
    return LEVELS[min(LEVELS.index(x) for x in levels)] if levels else "yes"
