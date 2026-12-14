"""Builds REVIEW.md from REVIEW.template.md and the generated files, so quoted outputs are copied, never retyped.

Standard library only. Usage (from this folder): python3 build_review.py
"""

import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PGS = HERE / "representations" / "PGS"
PROBES = HERE / "probes" / "representations"


def original_table(tabledata: dict) -> str:
    """The table as HTML (spans kept, one line per paragraph), from Docling's TableData as generate.py built it."""
    rows: dict[int, list[dict]] = {}
    for cell in tabledata["table_cells"]:
        rows.setdefault(cell["start_row_offset_idx"], []).append(cell)
    lines = ["<table>"]
    for r in range(tabledata["num_rows"]):
        cells = []
        for cell in sorted(rows.get(r, []), key=lambda c: c["start_col_offset_idx"]):
            tag = "th" if cell["column_header"] else "td"
            attrs = (f' colspan="{cell["col_span"]}"' if cell["col_span"] > 1 else "") + (
                f' rowspan="{cell["row_span"]}"' if cell["row_span"] > 1 else ""
            )
            text = "<br>".join(html.escape(p) for p in cell["text"].split("\n"))
            cells.append(f"<{tag}{attrs}>{text}</{tag}>")
        lines.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join([*lines, "</table>"])


def main() -> None:
    run = json.loads((PGS / "run.json").read_text(encoding="utf-8"))
    triplet = (PGS / "reference" / "docling-triplet.txt").read_text(encoding="utf-8")
    env = run["environment"]
    fill = {
        "ORIGINAL": original_table(json.loads((PGS / "reference" / "docling-tabledata.json").read_text())),
        "D": (PGS / "D.txt").read_text(encoding="utf-8"),
        "E": (PGS / "E.txt").read_text(encoding="utf-8"),
        "DOCLING_TRIPLET_HEAD": "\n".join(f"  {line}" for line in triplet.splitlines()[:6]),
        "ENV": ", ".join(f"{k} {v}" for k, v in env.items()),
        "SYN_D": (PROBES / "SYN-HIER" / "D.txt").read_text(encoding="utf-8"),
        "SYN_E": (PROBES / "SYN-HIER" / "E.txt").read_text(encoding="utf-8"),
        "SYN_TRIPLET": (PROBES / "SYN-HIER" / "reference" / "docling-triplet.txt").read_text(encoding="utf-8").strip(),
        "CB8_E_HEAD": "\n".join((PROBES / "CB8" / "E.txt").read_text(encoding="utf-8").splitlines()[:9]),
    }
    text = (HERE / "REVIEW.template.md").read_text(encoding="utf-8")
    for k, v in fill.items():
        text = text.replace("{{" + k + "}}", v)
    if "{{" in text:
        raise SystemExit("unfilled placeholder")
    (HERE / "REVIEW.md").write_text(text, encoding="utf-8")
    print("REVIEW.md", len(text))


if __name__ == "__main__":
    main()
