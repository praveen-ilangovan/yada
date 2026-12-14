"""Per-table integrity records for the cross-document Raw baseline (frozen with the questions).

Measured fields come from ``work/<doc>.json`` (YADA's parse and unit builder, ``prepare.py``): pages, characters,
units and their counter tokens, structural section, where the caption is (inside the block or in a paragraph or heading
outside it), for DOCX the cell-text share, units without cell text and cuts inside tags. Annotated fields (kind,
characteristics, semantic section, known extraction limits) are written below from reading the sources, the BERT
section trace (``../audit/sections``), Track B1 and the DOCX investigation (``../audit/docx``). Ollama token counts
are added at build time by the run, not here. Writes ``integrity.json``.

Usage: python3 eval/experiments/table-raw-baseline/expansion/integrity.py
"""

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
A_DOCS = ["bert", "wellbeing", "privacy", "concrete", "nodefs", "github"]
B1 = "Track B1 (table-access-b1/FINDINGS.md)"

# kind, characteristics, semantic section ("=structural" when the structural section is the one that discusses it)
ANNOT = {
    "bert:T1": (
        "table",
        "wide (10 columns); unlabelled row of training-set sizes; metrics defined in the caption",
        "4.1 GLUE (=structural)",
    ),
    "bert:T2": ("table", "two-level header (Dev/Test x EM/F1); row groups; '-' cells", "4.2 SQuAD v1.1 (=structural)"),
    "bert:T3": ("table", "two-level header; row groups; near miss of T2", "4.3 SQuAD v2.0 (structural: 4.2)"),
    "bert:T4": ("table", "small; dagger note in caption", "4.4 SWAG (structural: 4.3)"),
    "bert:T5": (
        "table",
        "two header rows (task over metric)",
        "5.1 Effect of Pre-training Tasks (structural: its parent 5)",
    ),
    "bert:T6": (
        "table",
        "two-level header; all-numeric rows; abbreviations in caption",
        "5.2 Effect of Model Size (structural: 5.3)",
    ),
    "bert:T7": ("table", "row groups (fine-tuning / feature-based)", "5.3 (=structural)"),
    "bert:T8": ("table", "two-level header; percentages", "C.2 (=structural)"),
}
W = {
    1: ("table", "Table 1, text-heavy framework table; caption inside block"),
    2: ("table", "Table 2, text-heavy"),
    3: ("table", "Table 3, text-heavy"),
    4: ("continuation", "continuation of Table 3 (p.23), no header"),
    5: ("continuation", "continuation of Table 3 (p.24), no header"),
    6: ("table", "Table 4, approaches for monetising"),
    7: ("continuation", "continuation of Table 4 (p.29), header repeated"),
    8: ("table", "WF1: flooding wellbeing coefficients; title in block, no number; near miss of T9/T10"),
    9: ("table", "WF2: flooding impacts in money; note marker (compensating surplus1)"),
    10: ("table", "stated-preference flooding valuations (Triangulation); near miss of T8/T9"),
    11: ("layout box (not a data table)", "Box 10 option panels detected as a table"),
    12: ("table", "Figure 5 decision grid, captioned as a figure (caption outside block)"),
    13: ("continuation", "continuation of Figure 5 grid (p.40)"),
    14: ("layout box (not a data table)", "Box 11 text with a one-row shaded panel"),
    15: ("table", "Table A1.1 ONS4 measures; caption is the section heading (outside block); preamble inside block"),
    16: ("continuation", "continuation of Table A1.1 on p.53: the end of one cell only"),
    17: ("layout box (not a data table)", "Box A1.2 Scotland's framework (text box)"),
    18: ("table", "WTP-WELLBY values low/central/high (no number)"),
    19: ("table", "CS/ES vs WTP/WTA 2x2 (no number)"),
    20: ("table", "Annex 2 literature values table, page 1 of 10 (p.64), with header"),
    30: ("table", "Table A4.1 ONS dimensions with examples"),
    31: ("continuation", "continuation of Table A4.1 (p.77)"),
    32: ("table", "Table A4.2 programme types"),
    33: ("continuation", "continuation of Table A4.2 (p.78)"),
}
for n in range(21, 30):
    W[n] = ("continuation", f"Annex 2 literature values table, page {n - 19} of 10 (p.{n + 44}), no header")
W_SEMANTIC = {  # from reading the pages: the section that introduces or discusses each table
    1: "3.3 Drawing up and narrowing down the longlist (structural: Box 3 inside it, whose heading precedes the "
    "table): partly, parent",
    2: "3.3 Drawing up and narrowing down the longlist (structural: Box 3): partly, parent",
    3: "4.1 Overview (=structural)",
    4: "4.1 Overview (=structural)",
    5: "4.1 Overview (=structural)",
    6: "4.3 Social Cost Benefit Analysis (=structural)",
    7: "4.3 Social Cost Benefit Analysis (=structural)",
    8: "Box 7: Monetising life satisfaction impacts (=structural)",
    9: "Box 7 (=structural)",
    10: "Box 7 > Triangulation (=structural)",
    12: "4.5 Wellbeing CEA, where Figure 5 is introduced (structural: Box 10 inside it): partly, parent",
    13: "as T12: partly, parent",
    15: "Table A1.1's own heading (=structural)",
    16: "Table A1.1's own heading (=structural)",
    18: "Deriving the central recommended WELLBY value (=structural)",
    19: "Optional consideration: monetising non-marginal impacts (=structural)",
    30: "Annex 4 (=structural)",
    31: "Annex 4 (=structural)",
    32: "Annex 4 (=structural)",
    33: "Annex 4 (=structural)",
}
for n in range(20, 30):
    W_SEMANTIC[n] = "Selection of wellbeing values from literature (=structural)"
for n, (kind, chars) in W.items():
    ANNOT[f"wellbeing:T{n}"] = (kind, chars, W_SEMANTIC.get(n, "n/a (layout box)"))
for n, chars in {
    1: "PGS: title row (merged), two marked header rows, multi-paragraph cells; prose refers to columns",
    2: "CRB disclosures: title row, two-column condition table",
    3: "PRP retention periods: title row; near miss of T4",
    4: "PIR retention (insolvency): no title row; near miss of T3",
    5: "PCU uses: column-number header rows",
    6: "agencies and principal executives",
    7: "endnote abbreviation key (two-column list, no marked header)",
    8: "legislation history (Acts to 2019): 113 rows",
    9: "legislation history (Acts from 2019, with Register ID)",
    10: "amendment history: 859 rows, header marked once",
}.items():
    ANNOT[f"privacy:T{n}"] = ("table", chars, "the provision containing it (=structural)")
ANNOT["concrete:T1"] = (
    "table",
    "Table B-1 ACI mix design input sheet; caption paragraph before it; vertical merges",
    None,
)
ANNOT["concrete:T2"] = ("continuation", "Table B-1 continued (steps 7-8), no caption", None)
ANNOT["concrete:T3"] = ("continuation", "Table B-1 continued (step 9, lab batch), no caption", None)
for b in range(2, 11):
    ANNOT[f"concrete:T{b + 2}"] = (
        "table",
        f"Table B-{b} compressive strength results; caption paragraph before it; shared header with the other "
        "B-tables; vertical merges (slump, averages)",
        None,
    )
for n, chars in {
    1: "file-mode constants (Constant/Octal/Description); code identifiers; near miss of T2",
    2: "octal digit meanings (Number/Description); near miss of T1",
    3: "glob wildcards (Pattern/Matches); near miss of T4",
    4: "extended globs; near miss of T3",
}.items():
    ANNOT[f"nodefs:T{n}"] = ("table", chars, "its heading (=structural)")
for n, chars in {
    1: "text styles with syntax, shortcuts, examples; markup in cells",
    2: "colour models, images in cells",
    3: "relative image links",
}.items():
    ANNOT[f"github:T{n}"] = ("table", chars, "its heading (=structural)")
B_TABLES = {
    "t01": "tiny (5 rows)",
    "t02": "units in headers; notes and markers ([a], [b])",
    "t03": "two-level header (merged year groups); provisional marker [p]",
    "t04": "row groups and subtotals; note [a]",
    "t05": "merged cells (columns of journeys), no caption",
    "t06": "free-text cells",
    "t07": "wide (17 columns); note [a]",
    "t08": "large (260 rows), multi-page, repeated header",
    "t09": "large (147 rows), multi-page, no repeated header, no caption; notes",
    "t10": "three-level header",
    "t11": "time series; markers [p], [b]",
    "t12": "sparse matrix (blank cells meaningful); legend",
}
B_LIMITS = {
    "md": "pipe source: header levels flattened by the author; captions and notes are separate paragraphs (" + B1 + ")",
    "docx": "w:tbl XML: ~90-99% markup; header only in first units; markers fused to cell text as runs; "
    "captions and notes are separate paragraphs (" + B1 + "; ../audit/docx)",
    "pdf": "flat text: no columns or spans; header levels on separate lines; notes lost from every block for most "
    "tables; T09 caption and notes lost; T08/T09 split into page blocks (" + B1 + ")",
}


def docx_stats(raw: str, units: list[dict]) -> dict:
    cell = "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", raw))
    return {
        "cell_text_share": round(len(cell) / len(raw), 4),
        "units_without_cell_text": sum(
            1 for u in units if not re.sub(r"\s", "", "".join(re.findall(r">([^<]*)<", u["text"])))
        ),
        "unit_cuts_inside_tag": sum(
            1 for u in units[1:] if raw.rfind("<", 0, u["start"]) > raw.rfind(">", 0, u["start"])
        ),
    }


def caption_location(blocks: list[dict], i: int, fmt: str) -> str:
    text = blocks[i]["text"]
    pattern = r"\b(Table|Figure)\s+[A-Z]?\d"
    if re.search(pattern, text[:200]) or (fmt == "pdf" and re.search(pattern, text[-600:])):
        return "inside the block"
    for j in (i - 1, i - 2, i + 1):
        if (
            0 <= j < len(blocks)
            and blocks[j]["type"] in ("body", "section")
            and re.match(r"\s*\**\s*(Table|Figure)\s+[A-Z]?[\d-]", blocks[j]["text"])
        ):
            return f"outside the block ({blocks[j]['type']} block {j})"
    if blocks[i]["section"] and re.match(r"(Table|Figure)\s", blocks[i]["section"][-1]):
        return "outside the block (section heading)"
    return "none found"


def record(data: dict, b: dict, annot: tuple | None, fmt: str) -> dict:
    blocks = data["blocks"]
    rec = {
        "table_id": b["table_id"],
        "document": data["source"],
        "format": fmt,
        "pages": b["pages"],
        "characters": len(b["text"]),
        "units": len(b["units"]),
        "unit_counter_tokens": [-(-len(u["text"]) // 4) for u in b["units"]],
        "structural_section": " > ".join(b["section"][1:]) or "(top level)",
        "caption": "n/a (continuation block; see the table's first block)"
        if annot and annot[0] == "continuation"
        else caption_location(blocks, b["index"], fmt),
        "truncation": "impossible (truncate: false; a unit over num_ctx stops the build)",
    }
    if annot:
        kind, chars, semantic = annot
        rec.update(kind=kind, characteristics=chars)
        if semantic:
            rec["semantic_section"] = semantic
            rec["aligned"] = (
                "n/a"
                if semantic.startswith("n/a")
                else "yes"
                if "=structural" in semantic
                else "partly"
                if "parent" in semantic
                else "no"
            )
        else:
            rec["semantic_section"] = "not identifiable from references"
            rec["aligned"] = "not identifiable"
    if fmt == "docx":
        rec.update(docx_stats(b["text"], b["units"]))
    rec["fragmentation"] = ("one unit" if len(b["units"]) == 1 else f"{len(b['units'])} units") + (
        "; table continues in other blocks" if annot and annot[0] == "continuation" else ""
    )
    return rec


def main() -> None:
    out = {
        "corpusA": [],
        "corpusB": [],
        "notes": [
            "markdown/document-004 (Node.js fs): five further tables written as HTML <table> under 'FS constants' are "
            "parsed "
            "by YADA as body blocks, so their markup is in text FEUs in both conditions and they have no table units "
            "(found by the independent question writer; blocks 1379, 1383, 1387, 1391, 1395).",
            "pdf/document-006 (wellbeing): of 33 table blocks, 3 are layout boxes, 13 are continuations of 6 tables, "
            "17 are "
            "tables or table starts; all stay in Raw as the pipeline produces them.",
        ],
    }
    for doc in A_DOCS:
        data = json.loads((HERE / "work" / f"{doc}.json").read_text())
        for b in data["blocks"]:
            if b.get("table_id"):
                out["corpusA"].append(record(data, b, ANNOT.get(b["table_id"]), data["format"]))
    for t, chars in B_TABLES.items():
        for fmt in ("md", "docx", "pdf"):
            data = json.loads((HERE / "work" / f"{t}-{fmt}.json").read_text())
            for b in data["blocks"]:
                if b.get("table_id"):
                    rec = record(
                        data,
                        b,
                        (
                            "table" if b["table_id"].endswith("T1") else "continuation",
                            chars,
                            "the document's single section (=structural)",
                        ),
                        fmt,
                    )
                    rec["logical_table"] = t
                    rec["known_extraction_limits"] = B_LIMITS[fmt]
                    out["corpusB"].append(rec)
    # Tables in the source that YADA does not recognise as table blocks: a table recognition limitation, kept apart
    # from Raw's table records because no Raw unit holds them; their content is in ordinary text units in both
    # conditions.
    nodefs = json.loads((HERE / "work" / "nodefs.json").read_text())
    out["table_recognition_limitations"] = [
        {
            "document": nodefs["source"],
            "block_index": b["index"],
            "parsed_as": b["type"],
            "section": " > ".join(b["section"][1:]),
            "characters": len(b["text"]),
            "source_form": "HTML <table> inside Markdown",
            "classification": "table recognition limitation: not a table block, so no Raw table unit; its markup is "
            "in ordinary text units (FEUs) in both Base and Raw",
        }
        for b in nodefs["blocks"]
        if b["type"] == "body" and b["text"].lstrip().startswith("<table")
    ]
    (HERE / "integrity.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    from collections import Counter

    print(
        "A",
        len(out["corpusA"]),
        Counter(r.get("kind") for r in out["corpusA"]),
        Counter(r.get("aligned") for r in out["corpusA"]),
    )
    print("B", len(out["corpusB"]), Counter(r["caption"].split(" (")[0] for r in out["corpusB"]))
    print("A captions", Counter(r["caption"].split(" (")[0] for r in out["corpusA"]))


if __name__ == "__main__":
    main()
