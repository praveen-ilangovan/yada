"""DOCX D/E experiment, step 1 (table-ter's isolated environment, docling-core as pinned there): representations D
(header-bound records) and E (value statements) for every DOCX table block of expansion-001.

The input is each table block's content exactly as YADA's DOCX parser and content reader returned it (the ``w:tbl``
XML; ``../expansion/work/<doc>.json``, checked against the ``content_sha256`` expansion-001 recorded for that block).
D and E are made by table-ter's ``generate.py`` functions, imported unchanged: ``read_wtbl`` (docling-core
``TableData``; header rows are the rows the document marks ``w:tblHeader``), ``structure``, ``representation_d``,
``representation_e`` and ``check`` (applied as written, and with paragraphs stripped: see ``tolerant_missing``). No
Docling converter, no parser change, no caption, no synthetic logical JSON.

A table is **constructible** only when its header comes from the document: at least one leading row is marked
``w:tblHeader``, ``structure`` finds those rows as the header, at least one body row follows, and ``check`` finds every
header and body paragraph (stripped of surrounding whitespace) in D and in E. Otherwise it is recorded as not
constructible, with the reason, and no representation is written (no header is inferred).

Information loss is recorded per table: ``check``'s missing paragraphs, and the share of the block's ``w:t`` text
characters (whitespace removed) that D and E contain.

Writes ``representations/<table_id>/{D,E}.txt`` and ``construct.json``.

Usage (from eval/experiments/table-ter): uv run python ../table-raw-baseline/docx-ter/construct.py
"""

import hashlib
import importlib.metadata as md
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASELINE = HERE.parent
TER = BASELINE.parent / "table-ter"
sys.path.insert(0, str(TER))
import generate as ter  # noqa: E402  (table-ter's D/E generator, unchanged)

DOCS = ["privacy", "concrete"] + [f"t{n:02d}-docx" for n in range(1, 13)]


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def wt_text(xml: str) -> str:
    return "".join(re.findall(r"<w:t(?:\s[^>]*)?>([^<]*)</w:t>", xml))


def squeeze(text: str) -> str:
    return re.sub(r"\s+", "", text)


def tolerant_missing(data, text: str, name: str) -> list[str]:
    """``ter.check`` with each paragraph stripped of surrounding whitespace before it is looked for (``check``
    compares an unstripped paragraph with stripped lines, so a paragraph ending in a space before a line break is
    reported missing although D and E hold it)."""
    lines = [ln.strip() for ln in text.splitlines()]
    out = []
    for cell in data.table_cells:
        for para in (p.strip() for p in cell.text.split("\n")):
            if para and not any(ln == para or ln.endswith(para) or para in ln for ln in lines):
                out.append(f"{name}: r{cell.start_row_offset_idx}c{cell.start_col_offset_idx}: {para[:60]}")
    return out


def recorded_hashes() -> dict[str, str]:
    state = json.loads((BASELINE / "runs" / "expansion-001" / "run.json").read_text())
    out = {}
    for name in ("A", "B-docx"):
        for key, d in state["libraries"][name]["raw"]["documents"].items():
            for t in d["tables"]:
                out[f"{key}:T{t['table']}"] = t["content_sha256"]
    return out


def main() -> None:
    hashes = recorded_hashes()
    records = []
    for doc in DOCS:
        snapshot = json.loads((BASELINE / "expansion" / "work" / f"{doc}.json").read_text())
        for block in snapshot["blocks"]:
            if not block.get("table_id"):
                continue
            tid, xml = block["table_id"], block["text"]
            if hashes.get(tid) != sha256(xml):
                sys.exit(f"{tid}: block content differs from expansion-001's record")
            rec = {"table_id": tid, "document": doc, "block_chars": len(xml)}
            reasons = []
            try:
                data, facts = ter.read_wtbl(xml)
            except ValueError as e:
                data, facts = None, {}
                reasons.append(f"not read: {e}")
            rec["facts"] = {
                k: v for k, v in facts.items() if k in ("rows", "grid_columns", "cells", "header_rows_marked")
            }
            rec["facts"] |= {
                k: len(v)
                for k, v in facts.items()
                if k in ("column_spans", "row_spans", "multi_paragraph_cells", "empty_cells")
            }
            if data is not None:
                s = ter.structure(data)
                rec["header_rows_found"] = s["header_rows"]
                rec["identifier_column"] = s["identifier"]
                marked = facts["header_rows_marked"]
                if not marked:
                    reasons.append("no row is marked w:tblHeader: header information unavailable")
                elif marked != list(range(len(marked))):
                    reasons.append(f"marked header rows are not the leading rows: {marked[:10]}")
                elif s["header_rows"] != len(marked):
                    reasons.append(f"structure found {s['header_rows']} header rows, {len(marked)} marked")
                if not s["body"]:
                    reasons.append("no body row")
                if not reasons:
                    d_text = ter.representation_d(s, data.num_cols)
                    e_text = ter.representation_e(s, data.num_cols)
                    raw_missing = ter.check(data, d_text, "D") + ter.check(data, e_text, "E")
                    if raw_missing:
                        rec["check_raw_missing"] = raw_missing[:20]
                    missing = tolerant_missing(data, d_text, "D") + tolerant_missing(data, e_text, "E")
                    if missing:
                        reasons.append(f"check: {len(missing)} paragraph(s) missing")
                        rec["check_missing"] = missing[:20]
            rec["constructible"] = not reasons
            rec["reasons"] = reasons
            if not reasons:
                source = squeeze(wt_text(xml))
                out = HERE / "representations" / tid.replace(":", "_")
                out.mkdir(parents=True, exist_ok=True)
                for name, text in (("D", d_text), ("E", e_text)):
                    (out / f"{name}.txt").write_text(text, encoding="utf-8")
                    have = Counter(squeeze(text))
                    need = Counter(source)
                    covered = sum(min(c, have[ch]) for ch, c in need.items())
                    rec[name] = {
                        "chars": len(text),
                        "tokens_approx": math.ceil(len(text) / 4),
                        "records_or_statements": text.count("\n\n") + 1,
                        "sha256": sha256(text),
                        "wt_char_coverage": round(covered / len(source), 4) if source else None,
                    }
                rec["identifier_positional"] = s["identifier"] is None
            records.append(rec)
            print(tid, "constructible" if not reasons else f"NOT: {reasons}", flush=True)
    versions = {p: md.version(p) for p in ("docling-core", "pydantic")}
    summary = {
        "versions": versions,
        "generate_py_sha256": hashlib.sha256((TER / "generate.py").read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "tables": records,
    }
    (HERE / "construct.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
