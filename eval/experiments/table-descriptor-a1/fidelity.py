"""Input fidelity for A1: which information elements each input carries, and so which rubric targets it can support.

Computed before any model runs. For each table and part (context block, structure block, each table body, the page
images, each baseline) the carriage of every element is stated with its basis: B1's measurements (run-003) for the
observed extractions, construction for the ground-truth controls. An arm carries the best of its parts; a target's
input fidelity is the lowest carriage among the elements it requires.

Writes ``inputs/fidelity.json`` and ``inputs/FIDELITY.md``.

Usage (from the repository root): ``uv run python eval/experiments/table-descriptor-a1/fidelity.py``
"""

from __future__ import annotations

from common import B1_RESULTS, BASELINES, ELEMENTS, INPUTS, LEVELS, MODEL_ARMS, RUBRIC, TABLES, dump, load, min_level

MULTI_HEADER = {"T03", "T05"}
MERGED = {"T05"}
PAGED = {"T09"}  # runs over several pages


def b1(short: str, fmt: str) -> dict:
    return load(B1_RESULTS)[f"exp01|{TABLES[short]}|{fmt}"]


def body_carriage(short: str, body: str) -> dict[str, tuple[str, str]]:
    """(level, basis) for every element, for one table body."""
    c: dict[str, tuple[str, str]] = {e: ("no", "not in this input") for e in ELEMENTS}
    none_merged = ("yes", "the table has no merged body cells")
    if body == "I1":
        r = b1(short, "pdf")
        c["cell_text"] = (
            "yes" if r["body_cell_recall"] == 1 else "partial",
            f"B1: body cell text found {r['body_cell_recall']:.0%} (presence, not cell identity)",
        )
        c["leaf_headers"] = (
            "yes" if r["header_cell_recall"] == 1 else "partial",
            f"B1: header text found {r['header_cell_recall']:.0%}",
        )
        if short in MULTI_HEADER:
            c["header_paths"] = (
                "partial",
                "B1: header levels on separate lines with no alignment; paths must be inferred",
            )
            c["header_layout"] = ("no", "B1: flat text has no header cells or spans")
        else:
            c["header_paths"] = ("yes", "single header row: the header line gives each column's label")
            c["header_layout"] = (
                "yes",
                "single header row, shown as one line"
                + ("; blocks labelled by page, header on the first only" if short in PAGED else ""),
            )
        c["merge_coverage"] = (
            ("partial", "B1: a merged cell's text appears once; what it covers is not stated")
            if short in MERGED
            else none_merged
        )
        c["merge_layout"] = ("no", "B1: no spans in flat text") if short in MERGED else none_merged
        row = r["row_on_own_line"]
        c["row_boundaries"] = ("yes" if row == 1 else "partial", f"B1: rows on a line of their own {row:.0%}")
        c["cell_markers"] = {
            "T02": ("partial", "markers kept as a letter after a space ('WQ-07 a', '>400 b'), not marked as markers"),
            "T03": ("partial", "'Q4 p' on the second header line; which Q4 it belongs to must be inferred"),
        }.get(short, ("yes", "no note markers on cells in this table (T09's LOQ and H are Flag values)"))
        c["all_rows"] = ("yes", "B1: every row's text present")
    elif body == "I2":
        c["cell_text"] = ("yes", "B1: Markdown verbatim")
        c["leaf_headers"] = ("yes", "B1: Markdown verbatim")
        c["header_paths"] = (
            ("yes", "levels flattened into one header row ('2025 Q1'), so each path survives as text")
            if short in MULTI_HEADER
            else ("yes", "single header row")
        )
        c["header_layout"] = (
            ("no", "pipe tables have one header row: the levels and spans are gone")
            if short in MULTI_HEADER
            else (
                ("partial", "one header row; no pages, so not that it is unrepeated over pages")
                if short in PAGED
                else ("yes", "single header row")
            )
        )
        c["merge_coverage"] = (
            ("partial", "a merged cell is written once and its other positions are empty")
            if short in MERGED
            else none_merged
        )
        c["merge_layout"] = ("no", "pipe tables cannot express spans") if short in MERGED else none_merged
        c["row_boundaries"] = ("yes", "one line per row")
        c["cell_markers"] = ("yes", "markers in brackets ('[a]', '[p]')")
        c["all_rows"] = ("yes", "B1: every row")
    elif body in ("I3", "I4", "I5"):
        name = {
            "I3": "HTML grid (ground truth)",
            "I4": "cell JSON (ground truth)",
            "I5": "DOCX XML (B1: verbatim, spans as gridSpan/vMerge)",
        }[body]
        for e in (
            "cell_text",
            "leaf_headers",
            "header_paths",
            "merge_coverage",
            "merge_layout",
            "row_boundaries",
            "cell_markers",
            "all_rows",
        ):
            c[e] = ("yes", name)
        c["header_layout"] = (
            ("partial", f"{name}; no pages, so not that the header is unrepeated over pages")
            if short in PAGED
            else ("yes", name)
        )
    elif body == "image":
        for e in (
            "cell_text",
            "leaf_headers",
            "header_paths",
            "header_layout",
            "merge_coverage",
            "merge_layout",
            "row_boundaries",
            "cell_markers",
            "caption",
            "placement",
            "notes",
            "context",
            "all_rows",
        ):
            c[e] = ("yes", "rendered at 150 dpi; legibility to the model unverified")
    elif body == "structure":
        c["header_paths"] = ("yes", "structure block: every column's header path")
        c["header_layout"] = (
            ("partial", "structure block: header rows and spans, not pages")
            if short in PAGED
            else ("yes", "structure block: header rows and spanning header cells")
        )
        c["merge_coverage"] = ("yes", "structure block: each merged cell and what it covers")
        c["merge_layout"] = ("yes", "structure block: merged cells listed")
        c["all_rows"] = ("no", "structure block: row count only")
    elif body == "context":
        for e in ("caption", "placement", "notes", "context"):
            c[e] = (
                "yes",
                "context block (ground truth): caption or 'no caption', its position, notes with markers, heading and "
                "paragraphs",
            )
    return c


def baseline_carriage(short: str, b: str) -> dict[str, tuple[str, str]]:
    c: dict[str, tuple[str, str]] = {e: ("no", "not in this baseline") for e in ELEMENTS}
    c["caption"] = ("yes", "baseline text starts with the caption or '(no caption)'")
    if b in ("B2", "B3", "B4"):
        c["leaf_headers"] = ("yes", "header paths listed")
        c["header_paths"] = ("yes", "header paths listed")
    if b in ("B3", "B4"):
        c["notes"] = ("yes", "notes appended")
    if b == "B4":
        for e in ("row_boundaries", "cell_markers", "all_rows"):
            c[e] = ("yes", "every cell as 'row header, column header = value'")
        c["cell_text"] = ("partial", "every non-empty cell; empty cells omitted, as Docling does")
        c["merge_coverage"] = (
            ("yes", "a merged cell's text repeated at every position it covers")
            if short in MERGED
            else ("yes", "no merged body cells")
        )
    return c


def combine(parts: list[dict[str, tuple[str, str]]]) -> dict[str, dict]:
    out = {}
    for e in ELEMENTS:
        best = max(parts, key=lambda p: LEVELS.index(p[e][0]))[e]
        out[e] = {"level": best[0], "basis": best[1]}
    return out


ARM_PARTS = {
    "I1": ["I1"],
    "I2": ["I2"],
    "I3": ["I3"],
    "I4": ["I4"],
    "I5": ["I5"],
    "I6": ["image"],
    "I7": ["image", "I1"],
    "I8": ["image", "structure"],
    "I9": ["I1", "structure"],
}

EXTRAS = {
    "I4": "Adds interpretation the table does not state: each column's unit, kind and role and each cell's kind, from "
    "the "
    "generator (e.g. T03 'heat pumps installed (count)', stated in the table only through the caption; T09 'ISO "
    "date').",
    "I6": "A full-page image also shows layout (alignment, rules, bold headers), the page's other text (heading, "
    "paragraphs, "
    "caption, notes, already in the context block) and, for T09, the page breaks; none of this is in the text arms.",
    "I5": "XML markup (fonts, widths, run formatting) the other arms lack; 19-27 times the tokens of Markdown (B1).",
}
EXTRAS["I7"] = EXTRAS["I8"] = EXTRAS["I6"]


def main() -> None:
    out: dict = {
        "elements": ELEMENTS,
        "note": "Practical representations, not information-equivalent ones: see 'extras'.",
        "extras": EXTRAS,
        "tables": {},
    }
    md = [
        "# A1 input fidelity (computed before any model run)",
        "",
        "Generated by `fidelity.py`. Every arm also has the context block "
        "(caption or 'no caption', its position, notes, heading, paragraphs), so caption, notes, placement and "
        "context are "
        "carried everywhere; the table body is what varies. **yes** / partial / no: whether the input carries the "
        "information "
        "elements the target requires (the lowest among them). A target an input cannot carry never counts against "
        "the descriptor.",
        "",
        "Image arms (I6-I8) are marked as carrying what the page shows; whether the model could read it at 150 dpi is "
        "unverified, and the judge cannot see the images (see DESIGN.md §6).",
        "",
        "Arms are practical representations, not information-equivalent ones:",
        "",
    ]
    md += [f"- **{k}**: {v}" for k, v in EXTRAS.items() if k in ("I4", "I5", "I6")] + ["- **I7, I8**: as I6.", ""]
    for short in TABLES:
        rubric = load(RUBRIC / f"{short}.json")
        ctx = body_carriage(short, "context")
        arms = {a: combine([ctx] + [body_carriage(short, p) for p in ARM_PARTS[a]]) for a in MODEL_ARMS}
        arms.update({b: combine([baseline_carriage(short, b)]) for b in BASELINES})
        targets = {}
        for t in rubric["targets"]:
            targets[t["id"]] = {a: min_level([arms[a][e]["level"] for e in t["requires"]]) for a in arms}
        out["tables"][short] = {"carries": arms, "targets": targets}
        md += [
            f"## {short}",
            "",
            "| Target | Dim. | Mat. | Requires | " + " | ".join(arms) + " |",
            "|---|---|---|---|" + "---|" * len(arms),
        ]
        for t in rubric["targets"]:
            cells = [("**yes**" if v == "yes" else v) for v in targets[t["id"]].values()]
            md.append(
                f"| {t['id']} | {t['dimension'][:4]} | {t['materiality'][:3]} | {', '.join(t['requires'])} | "
                + " | ".join(cells)
                + " |"
            )
        md += ["", "Element carriage where an arm is below 'yes' (model arms):", ""]
        for a in MODEL_ARMS:
            gaps = [f"{e} {v['level']} ({v['basis']})" for e, v in arms[a].items() if v["level"] != "yes"]
            if gaps:
                md.append(f"- {a}: " + "; ".join(gaps))
        md.append("")
    dump(INPUTS / "fidelity.json", out)
    (INPUTS / "FIDELITY.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[-60:]))


if __name__ == "__main__":
    main()
