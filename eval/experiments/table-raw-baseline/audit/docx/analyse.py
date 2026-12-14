"""DOCX raw representation: what the canonical table block holds, and what YADA's unit builder makes of it.

Read-only: YADA's DOCX parser and content reader extract each table block (as ingestion does); YADA's unit builder
splits it exactly as ``run.py`` does (the block offered as a body block, configured budget, ``approximate_tokens``).
Nothing is stored or embedded; no model is called.

For every DOCX table of the two Corpus A documents and Experiment 01's DOCX tables it records the character budget of
the XML by kind (cell text, formatting, revision and identity attributes, structure), and for every unit: its cell
text, the cells and rows it holds whole or in part, whether it starts or ends inside a tag, a cell or a text run,
and whether it holds the table's header rows. Writes ``analysis.json`` and, for the sample tables, every unit's text
under ``units/``.

Usage (from the repository root): uv run python eval/experiments/table-raw-baseline/audit/docx/analyse.py
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "expansion"))
from profile import CANDIDATES, blocks_of  # noqa: E402

DOCS = ["docx/document-004 (Privacy Act)", "docx/document-006 (concrete appendices)"] + [
    k for k in CANDIDATES if k.startswith("exp01/docx/")
]
SAMPLES = {  # small, medium, large, very large
    ("exp01/docx/t01_seed_bank_tiny", 1): "small",
    ("docx/document-004 (Privacy Act)", 1): "medium",
    ("docx/document-006 (concrete appendices)", 5): "large",
    ("docx/document-004 (Privacy Act)", 10): "very large",
    ("docx/document-006 (concrete appendices)", 3): "mix-design",
}
TEXT = re.compile(r"(<w:t(?: [^>]*)?>)([^<]*)(</w:t>)")
KINDS = [  # (kind, pattern); applied in order, each character counted once
    (
        "formatting",
        re.compile(
            r"<w:(?:rPr|pPr|tcPr|trPr|tblPr|tblGrid|tblPrEx|sectPr)\b.*?</w:(?:rPr|pPr|tcPr|trPr|tblPr|tblGrid|tblPrEx|sectPr)>",
            re.S,
        ),
    ),
    ("revision and identity attributes", re.compile(r'\s(?:w:rsid\w*|w14:paraId|w14:textId)="[^"]*"')),
    ("namespace declarations", re.compile(r'\sxmlns:\w+="[^"]*"')),
]


def budget(xml: str) -> dict[str, int]:
    """Characters of ``xml`` by kind: cell text (the content of w:t), formatting elements, revision and identity
    attributes, namespace declarations, and the remaining structure (tags of tables, rows, cells, paragraphs, runs)."""
    counts = {"cell text": sum(len(m.group(2)) for m in TEXT.finditer(xml))}
    rest = TEXT.sub(lambda m: m.group(1) + m.group(3), xml)
    for kind, pattern in KINDS:
        counts[kind] = sum(len(m.group(0)) for m in pattern.finditer(rest))
        rest = pattern.sub("", rest)
    counts["structure (tags of table, rows, cells, paragraphs, runs)"] = len(rest)
    return counts


def spans_of(xml: str, tag: str) -> list[tuple[int, int]]:
    """Start and end offsets of each ``<w:tag>…</w:tag>`` element (not nested in itself for tr/tc in these tables)."""
    out, depth, start = [], 0, 0
    for m in re.finditer(rf"<w:{tag}[ >]|<w:{tag}/>|</w:{tag}>", xml):
        if m.group(0).startswith(f"</w:{tag}"):
            depth -= 1
            if depth == 0:
                out.append((start, m.end()))
        elif m.group(0).endswith("/>"):
            continue
        else:
            if depth == 0:
                start = m.start()
            depth += 1
    return out


def header_rows(xml: str, rows: list[tuple[int, int]]) -> list[int]:
    return [i for i, (a, b) in enumerate(rows) if "<w:tblHeader" in xml[a:b]]


def main() -> None:
    from yada.models import BlockType
    from yada.settings import Settings
    from yada.units import approximate_tokens, build_units

    settings = Settings(_env_file=None)
    out = {"budget_tokens": settings.unit_token_budget, "counter": "approximate_tokens (ceil(chars / 4))", "tables": []}
    (HERE / "units").mkdir(exist_ok=True)
    for name in DOCS:
        path, fmt = CANDIDATES[name]
        n = 0
        for b in blocks_of(path, fmt):
            if b["type"] != "table" or b["raw"] is None:
                continue
            n += 1
            xml = b["raw"]
            units = build_units(
                [(b["model"].model_copy(update={"type": BlockType.BODY}), xml)],
                settings.unit_token_budget,
                approximate_tokens,
            )
            rows, cells = spans_of(xml, "tr"), spans_of(xml, "tc")
            heads = header_rows(xml, rows)
            texts = [(m.start(2), m.end(2)) for m in TEXT.finditer(xml)]
            per_unit = []
            for u in units:
                (s,) = u.spans
                a, z = s.start, s.end
                whole_cells = [c for c in cells if a <= c[0] and c[1] <= z]
                part_cells = [c for c in cells if c[0] < z and c[1] > a and c not in whole_cells]
                whole_rows = [i for i, r in enumerate(rows) if a <= r[0] and r[1] <= z]
                part_rows = [i for i, r in enumerate(rows) if r[0] < z and r[1] > a and i not in whole_rows]
                ctext = "".join(xml[max(x, a) : min(y, z)] for x, y in texts if x < z and y > a)
                per_unit.append(
                    {
                        "chars": z - a,
                        "tokens_counter": u.tokens,
                        "cell_text_chars": len(ctext),
                        "cell_text": re.sub(r"\s+", " ", ctext).strip()[:300],
                        "whole_cells": len(whole_cells),
                        "partial_cells": len(part_cells),
                        "whole_rows": len(whole_rows),
                        "partial_rows": len(part_rows),
                        "holds_header_row": any(i in heads for i in whole_rows + part_rows),
                        "starts_inside_tag": xml.rfind("<", 0, a) > xml.rfind(">", 0, a),
                        "ends_inside_tag": xml.rfind("<", 0, z) > xml.rfind(">", 0, z),
                        "cuts_a_text_run": any(x < a < y or x < z < y for x, y in texts),
                    }
                )
            record = {
                "document": name,
                "table": n,
                "chars": len(xml),
                "tokens_counter": approximate_tokens(xml),
                "units": len(units),
                "rows": len(rows),
                "cells": len(cells),
                "header_rows_marked": len(heads),
                "budget": budget(xml),
                "units_without_cell_text": sum(1 for p in per_unit if p["cell_text_chars"] == 0),
                "units_with_header_row": sum(1 for p in per_unit if p["holds_header_row"]),
                "cells_split_across_units": len({c for c in cells for u in units if c[0] < u.spans[0].end < c[1]}),
                "rows_split_across_units": len({r for r in rows for u in units if r[0] < u.spans[0].end < r[1]}),
                "unit_cuts_inside_tag": sum(1 for p in per_unit[1:] if p["starts_inside_tag"]),
                "unit_cuts_inside_text_run": sum(
                    1 for u in units[:-1] if any(x < u.spans[0].end < y for x, y in texts)
                ),
                "per_unit": per_unit,
            }
            label = SAMPLES.get((name, n))
            if label:
                record["sample"] = label
                folder = HERE / "units" / f"{label.replace(' ', '-')}"
                folder.mkdir(exist_ok=True)
                (folder / "block.xml").write_text(xml, encoding="utf-8")
                for k, u in enumerate(units, 1):
                    (folder / f"unit-{k:03d}.txt").write_text(u.text, encoding="utf-8")
            out["tables"].append(record)
        print(f"{name}: {n} tables", flush=True)
    (HERE / "analysis.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
