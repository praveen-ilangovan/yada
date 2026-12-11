"""Track B, stage B1: a deterministic fidelity audit of YADA's table extraction as it is today.

For every table with ground truth, it extracts the source document with YADA's production parsers and content readers
(read-only: nothing is stored, no database, no Library) and measures, feature by feature, what the content the agent
would receive keeps of the table. No model is called (the PDF parser runs YADA's local layout model, as ingestion does).

Ground truth (verification level recorded with every result):
- Experiment 01 (`../table-semantics/dataset/`): 12 synthetic tables, each rendered as Markdown, DOCX and PDF from its
  logical table: **constructed** (every cell, span, header path, row role, note and caption known).
- Experiment 02 (`../table-retrieval/tables/`): 15 real tables: **reference**, at the level recorded in its provenance
  (8 PDF tables transcribed by hand, numbers verified against the text layer; 6 DOCX converted from XML; 1 Markdown
  verbatim). Structure-dependent measures are not computed against reference tables where their structure is not
  established (see LEVELS).

Usage (from the repository root): ``uv run python eval/experiments/table-access-b1/b1.py [run-id]``
"""

from __future__ import annotations

import datetime
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXP01 = ROOT / "eval/experiments/table-semantics"
EXP02 = ROOT / "eval/experiments/table-retrieval"
for name in [n for n in os.environ if n.startswith("YADA_")]:
    del os.environ[name]

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
FORMATS = {"md": "md", "docx": "docx", "pdf": "pdf"}
EXP02_SOURCES = {
    "bert": ("pdf", ROOT / "eval/corpus/pdf/files/document-001.pdf", ["BT1", "BT2", "BT3", "BT6", "BT8"]),
    "wellbeing": ("pdf", ROOT / "eval/corpus/pdf/files/document-006.pdf", ["WF1", "WF2", "WA1"]),
    "concrete": ("docx", ROOT / "eval/corpus/docx/files/document-006.docx", ["CB2", "CB3", "CB5", "CB8"]),
    "privacy-act": ("docx", ROOT / "eval/corpus/docx/files/document-004.docx", ["PGS", "PRP"]),
    "github-guide": ("md", ROOT / "eval/corpus/markdown/files/document-005.md", ["MDS"]),
}
LEVELS = {
    "exp01": "constructed",
    "pdf": "reference: transcribed (numbers verified against the text layer; structure read from the page image by "
    "one transcriber)",
    "docx": "reference: converted deterministically from the document's XML",
    "md": "reference: verbatim source lines",
}


# --- extraction (YADA's production parsers and content readers, read-only) ---------------------------------------


def extract(path: Path, file_type: str) -> dict[str, Any]:
    from yada.content import create_content_reader
    from yada.models import Block, BlockType, FileType
    from yada.parsers import create_parser

    ft = FileType(file_type)
    data = path.read_bytes()
    parsed = create_parser(ft).parse(io.BytesIO(data))
    flat: list[tuple[int, Any]] = []

    def walk(blocks: list[Any], depth: int) -> None:
        for b in blocks:
            flat.append((depth, b))
            walk(b.children, depth + 1)

    walk(parsed.blocks, 0)
    blocks = [
        Block(document_id="b1auditdocument000001", type=b.type, position=i, source_location=b.source_location)
        for i, (_, b) in enumerate(flat)
    ]
    readable = [b for b in blocks if b.type in (BlockType.SECTION, BlockType.BODY, BlockType.TABLE)]
    contents = {c.block_id: c for c in create_content_reader(ft).read(io.BytesIO(data), readable)}
    out = []
    for (depth, pb), blk in zip(flat, blocks, strict=True):
        content = contents.get(blk.id)
        text = None
        if content is not None and content.data is not None:
            text = content.data.decode("utf-8", "replace") if isinstance(content.data, bytes) else content.data
        loc = pb.source_location
        pages = [loc.get("start_page"), loc.get("end_page")] if "start_page" in loc else None
        out.append({"index": len(out), "type": pb.type.value, "depth": depth, "pages": pages, "content": text or ""})
    return {"provenance": parsed.provenance, "blocks": out}


# --- normalising and reading table content ---------------------------------------------------------------------


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\\|", "|").replace("**", "")
    text = re.sub(r"[‘’]", "'", text)  # noqa: RUF001
    text = re.sub(r"[“”]", '"', text)
    text = re.sub(r"[‐‑‒–—]", "-", text)  # noqa: RUF001
    return re.sub(r"\s+", " ", text).strip().lower()


def docx_cells(xml: str) -> tuple[list[list[str]], dict[str, int]]:
    """Rows of cell texts from a w:tbl XML, and counts of the structural markup it carries."""
    if "xmlns:w=" not in xml:  # YADA returns the bare <w:tbl> fragment: declare the prefixes it uses to parse it
        prefixes = sorted(
            set(re.findall(r"</?([A-Za-z][\w.-]*):", xml)) | set(re.findall(r"\s([A-Za-z][\w.-]*):[\w.-]+=", xml))
        )
        declared = " ".join(
            f'xmlns:{p}="{W[1:-1] if p == "w" else "urn:b1:" + p}"' for p in prefixes if p not in ("xml", "xmlns")
        )
        xml = f"<b1root {declared}>{xml}</b1root>"
    root = ET.fromstring(xml)
    tbl = root if root.tag == W + "tbl" else root.find(f".//{W}tbl")
    rows = []
    marks = {"gridSpan": 0, "vMerge": 0, "tblHeader": 0}
    for tr in tbl.findall(f"{W}tr"):
        if tr.find(f"{W}trPr/{W}tblHeader") is not None:
            marks["tblHeader"] += 1
        row = []
        for tc in tr.findall(f"{W}tc"):
            if tc.find(f"{W}tcPr/{W}gridSpan") is not None:
                marks["gridSpan"] += 1
            if tc.find(f"{W}tcPr/{W}vMerge") is not None:
                marks["vMerge"] += 1
            row.append(" ".join("".join(t.text or "" for t in p.iter(W + "t")) for p in tc.findall(f"{W}p")))
        rows.append(row)
    return rows, marks


def md_cells(text: str) -> list[list[str]]:
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip("|"))]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows


def plain(block: dict[str, Any], fmt: str) -> str:
    """A non-table block's text as a reader sees it: DOCX blocks are XML, so take the text of their runs."""
    c = block["content"]
    if fmt == "docx" and c.lstrip().startswith("<"):
        c = re.sub(r"</w:p>", " ", c)
        c = re.sub(r"<[^>]+>", "", c)
        c = (
            c.replace("&amp;", "&")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
            .replace("&quot;", '"')
            .replace("&apos;", "'")
        )
    return c


def content_text(block: dict[str, Any], fmt: str) -> tuple[str, list[list[str]] | None, dict[str, int] | None]:
    """The block's text as a reader sees it, its cells where they are delimited, and DOCX markup counts."""
    if fmt == "docx" and block["content"].lstrip().startswith("<"):
        rows, marks = docx_cells(block["content"])
        return "\n".join(" | ".join(r) for r in rows), rows, marks
    if fmt == "md":
        rows = md_cells(block["content"])
        return block["content"], rows, None
    return block["content"], None, None


def is_notation(cell: str) -> bool:
    """A short cell whose exact writing carries meaning: censored values, signs, units, percentages, qualifiers."""
    c = cell.strip()
    return 0 < len(c) <= 30 and bool(re.search(r"[<>±%£$€]|^[-–—]$|\d.*\(|\(.*\d|^\d+(\.\d+)?\s*[a-zA-Zµ]", c))  # noqa: RUF001


def source_pages(tid: str) -> set[int] | None:
    """0-based pages from a reference table's provenance comment ("page 34", "pages 52-53"), for PDF tables."""
    m = re.search(r"pages? (\d+)(?:-(\d+))?", (EXP02 / "tables" / f"{tid}.md").read_text())
    if not m:
        return None
    a = int(m.group(1))
    b = int(m.group(2) or a)
    return set(range(a - 1, b))


# --- ground truth ------------------------------------------------------------------------------------------------


def exp01_truth(tid: str) -> dict[str, Any]:
    t = json.loads((EXP01 / "dataset/tables" / f"{tid}.json").read_text())
    inv = json.loads((EXP01 / "dataset/inventories" / f"{tid}.json").read_text())
    header = [[c for c in r["cells"]] for r in t["header_rows"]]
    body = [r for r in t["body_rows"]]
    spans = sum(
        1
        for r in t["header_rows"] + t["body_rows"]
        for c in r["cells"]
        if c.get("colspan", 1) > 1 or c.get("rowspan", 1) > 1
    )
    empties = sum(1 for r in t["body_rows"] for c in r["cells"] if c["kind"] == "empty")
    return {
        "level": LEVELS["exp01"],
        "header_cells": [c["text"] for r in header for c in r if c["text"]],
        "header_levels": len(t["header_rows"]),
        "body_rows": [[c["text"] for c in r["cells"] if c["text"]] for r in body],
        "row_roles": [r["role"] for r in body],
        "spans": spans,
        "empty_cells": empties,
        "special_values": sorted({c["text"] for r in body for c in r["cells"] if is_notation(c["text"])}),
        "note_markers": sum(len(c.get("notes", [])) for r in t["header_rows"] + t["body_rows"] for c in r["cells"]),
        "caption": inv.get("caption"),
        "notes": [n["text"] for n in inv["footnotes"]],
        "context": inv["context"].get("before", []) + inv["context"].get("after", []),
        "structure_established": True,
    }


def exp02_truth(tid: str, fmt: str) -> dict[str, Any]:
    text = (EXP02 / "tables" / f"{tid}.md").read_text()
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    lines = text.splitlines()
    rows = md_cells(text)
    caption_line = next((ln.strip("* ") for ln in lines if ln.startswith("**")), None)
    table_end = max((i for i, ln in enumerate(lines) if ln.startswith("|")), default=0)
    notes = [ln.strip() for ln in lines[table_end + 1 :] if ln.strip()]
    ctx = (EXP02 / "context" / f"{tid}.md").read_text()
    context = [ln[2:].strip() for ln in ctx.splitlines() if ln.startswith("> ") and not ln.startswith("> (")]
    header, body = (rows[0], rows[1:]) if rows else ([], [])
    return {
        "level": LEVELS[fmt],
        "header_cells": [c for c in header if c],
        "header_levels": None,  # flattened in the reference; not established
        "body_rows": [[c for c in r if c] for r in body],
        "row_roles": None,
        "spans": None,
        "empty_cells": None,
        "special_values": sorted({c for r in body for c in r if is_notation(c)}),
        "note_markers": None,
        "caption": caption_line,
        "notes": notes,
        "context": context,
        "structure_established": False,
    }


# --- measures ---------------------------------------------------------------------------------------------------


def found(needle: str, hay_norm: str) -> bool:
    n = norm(needle)
    if not n:
        return False
    if n in hay_norm:
        return True
    # PDF text breaks words at line ends ("check- points"); join such breaks on both sides and compare again
    dehyph = re.sub(r"(\w)- (\w)", r"\1\2", hay_norm)
    return re.sub(r"(\w)- (\w)", r"\1\2", n) in dehyph


def row_integrity(rows: list[list[str]], content: str) -> float | None:
    """Share of rows whose cells appear in order on one line of the content (PDF flat text)."""
    lines = [norm(ln) for ln in content.splitlines()]
    ok = 0
    for row in rows:
        cells = [norm(c) for c in row if norm(c)]
        if not cells:
            continue
        for line in lines:
            pos, good = 0, True
            for c in cells:
                i = line.find(c, pos)
                if i < 0:
                    good = False
                    break
                pos = i + len(c)
            if good:
                ok += 1
                break
    total = sum(1 for r in rows if any(norm(c) for c in r))
    return ok / total if total else None


def own_line(rows: list[list[str]], content: str) -> float | None:
    """Share of rows that sit on a line of their own.

    A row is on its own line when a line starts with the row's first cell and ends with its last.
    """
    lines = [norm(ln) for ln in content.splitlines()]
    ok = total = 0
    for row in rows:
        cells = [norm(c) for c in row if norm(c)]
        if not cells:
            continue
        total += 1
        if any(ln.startswith(cells[0]) and ln.endswith(cells[-1]) for ln in lines):
            ok += 1
    return ok / total if total else None


def word_recall(texts: list[str], hay: str) -> float | None:
    words = {w for t in texts for w in re.findall(r"[\w#%]+", norm(t)) if len(w) > 1 or w.isdigit()}
    hay_words = set(re.findall(r"[\w#%]+", hay))
    return round(sum(w in hay_words for w in words) / len(words), 3) if words else None


def where(text: str | None, table_blocks: list[dict[str, Any]], others: list[dict[str, Any]], fmt: str) -> str:
    if not text:
        return "none in source"
    if any(found(text, norm(content_text(b, fmt)[0])) for b in table_blocks):
        return "inside the table block"
    opening = norm(text)[:40]
    if len(norm(text)) > 40 and any(opening in norm(content_text(b, fmt)[0]) for b in table_blocks):
        return "inside the table block (opening matched; full text differs)"
    for b in others:
        t = norm(plain(b, fmt))
        if found(text, t) or (len(norm(text)) > 40 and norm(text)[:40] in t):
            return f"separate {b['type']} block"
    return "in no block"


def measure(
    truth: dict[str, Any], table_blocks: list[dict[str, Any]], all_blocks: list[dict[str, Any]], fmt: str
) -> dict[str, Any]:
    texts, cell_rows, marks = [], [], {"gridSpan": 0, "vMerge": 0, "tblHeader": 0}
    for b in table_blocks:
        t, rows, m = content_text(b, fmt)
        texts.append(t)
        if rows:
            cell_rows += rows
        if m:
            for k in marks:
                marks[k] += m[k]
    joined = "\n".join(texts)
    hay = norm(joined)
    body_cells = [c for r in truth["body_rows"] for c in r]
    others = [b for b in all_blocks if b not in table_blocks]
    result: dict[str, Any] = {
        "ground_truth_level": truth["level"],
        "table_blocks": len(table_blocks),
        "pages": sorted({p for b in table_blocks if b["pages"] for p in range(b["pages"][0], b["pages"][1] + 1)}),
        "content_characters": sum(len(b["content"]) for b in table_blocks),
        "content_tokens_estimate": sum((len(b["content"]) + 3) // 4 for b in table_blocks),
        "cells_delimited": cell_rows != [] if fmt != "pdf" else False,
        "body_cell_recall": round(sum(found(c, hay) for c in body_cells) / len(body_cells), 3) if body_cells else None,
        "header_cell_recall": round(sum(found(c, hay) for c in truth["header_cells"]) / len(truth["header_cells"]), 3)
        if truth["header_cells"]
        else None,
        "header_word_recall": word_recall(truth["header_cells"], hay),
        "row_cells_in_order_on_one_line": round(row_integrity(truth["body_rows"], joined), 3) if fmt == "pdf" else None,
        "row_on_own_line": round(own_line(truth["body_rows"], joined), 3) if fmt == "pdf" else None,
        "extracted_lines": len([ln for ln in joined.splitlines() if ln.strip()]) if fmt == "pdf" else None,
        "body_rows_truth": len(truth["body_rows"]),
        "special_values_verbatim": {v: (v in joined) for v in truth["special_values"]},
        "special_values_whitespace_normalised": {
            v: (" ".join(v.split()) in " ".join(joined.split())) for v in truth["special_values"]
        },
        "caption": where(truth["caption"], table_blocks, others, fmt),
        "notes": {n[:60]: where(n, table_blocks, others, fmt) for n in truth["notes"]},
        "context_inside_table_block": [c[:60] for c in truth["context"] if len(c) > 25 and found(c, hay)],
        "header_on_every_block": all(
            sum(found(h, norm(content_text(b, fmt)[0])) for h in truth["header_cells"])
            >= max(1, len(truth["header_cells"]) // 2)
            for b in table_blocks
        )
        if table_blocks and truth["header_cells"]
        else None,
    }
    if fmt == "docx":
        result["docx_markup"] = marks
    if truth["structure_established"]:
        result["header_levels_truth"] = truth["header_levels"]
        result["spans_truth"] = truth["spans"]
        result["empty_cells_truth"] = truth["empty_cells"]
        result["note_markers_truth"] = truth["note_markers"]
        result["rows_truth"] = len(truth["body_rows"])
        if fmt == "md":
            result["rows_delimited"] = max(len(cell_rows) - 1, 0)  # minus the header row
        if fmt == "docx":
            result["rows_delimited"] = max(len(cell_rows) - truth["header_levels"], 0)
    return result


def pick_blocks(
    truth: dict[str, Any], blocks: list[dict[str, Any]], fmt: str, pages: set[int] | None = None
) -> list[dict[str, Any]]:
    """The TABLE blocks holding this table: those where most of its body cells are found.

    Several blocks for a table continued over pages.
    For reference PDF tables, only blocks on the source pages recorded in the reference's provenance are candidates."""
    cells = [c for r in truth["body_rows"] for c in r if len(norm(c)) > 1]
    scored = []
    for b in blocks:
        if b["type"] != "table":
            continue
        if pages is not None and not (b["pages"] and set(range(b["pages"][0], b["pages"][1] + 1)) & pages):
            continue
        hay = norm(content_text(b, fmt)[0])
        share = sum(found(c, hay) for c in cells) / len(cells) if cells else 0
        scored.append((share, b))
    if not scored:
        return []
    best = max(s for s, _ in scored)
    if pages is not None:  # a reference PDF table: its best block, plus fragments of its cells on later source pages
        top = max(scored, key=lambda x: x[0])[1]
        ref = norm(" ".join(c for r in truth["body_rows"] for c in r))
        keep = [top] + [
            b
            for _, b in scored
            if b is not top and b["pages"][0] > top["pages"][0] and norm(content_text(b, fmt)[0])[:30] in ref
        ]
        return keep
    keep = [b for s, b in scored if s >= 0.15 and s >= best * 0.15]
    if best >= 0.5 and fmt != "pdf":  # in MD and DOCX one table is one block: keep the best only
        keep = [max(scored, key=lambda x: x[0])[1]]
    return keep


REUSE: Path | None = None  # set by --reuse <run>: measure that run's saved extractions instead of parsing again


def get_extraction(path: Path, fmt: str, saved: str) -> dict[str, Any]:
    if REUSE is not None:
        return json.loads((REUSE / "extractions" / saved).read_text())
    return extract(path, fmt)


def main() -> None:
    global REUSE
    args = sys.argv[1:]
    if "--reuse" in args:
        i = args.index("--reuse")
        REUSE = HERE / "results" / args[i + 1]
        del args[i : i + 2]
    run = args[0] if args else "run-001"
    out = HERE / "results" / run
    if out.exists():
        sys.exit(f"{out} exists")
    (out / "extractions").mkdir(parents=True)
    git = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain", "--", "src"], capture_output=True, text=True, cwd=ROOT
        ).stdout.strip()
    )
    results: dict[str, Any] = {}
    provenance: dict[str, Any] = {}
    # Experiment 01: 12 tables x 3 formats
    tids = [t["id"] for t in json.loads((EXP01 / "dataset/dataset.json").read_text())["tables"]]
    for tid in tids:
        truth = exp01_truth(tid)
        for fmt, ext in (("md", "md"), ("docx", "docx"), ("pdf", "pdf")):
            path = EXP01 / "dataset/documents" / fmt / f"{tid}.{ext}"
            extraction = get_extraction(path, fmt, f"exp01-{tid}-{fmt}.json")
            provenance[f"exp01/{fmt}"] = extraction["provenance"]
            (out / "extractions" / f"exp01-{tid}-{fmt}.json").write_text(json.dumps(extraction, indent=1, default=str))
            blocks = pick_blocks(truth, extraction["blocks"], fmt)
            results[f"exp01|{tid}|{fmt}"] = measure(truth, blocks, extraction["blocks"], fmt)
            print(f"  exp01 {tid} {fmt}: {len(blocks)} table block(s)", flush=True)
    # Experiment 02: 15 tables from 5 source documents
    for name, (fmt, path, ids) in EXP02_SOURCES.items():
        extraction = get_extraction(path, fmt, f"exp02-{name}.json")
        provenance[f"exp02/{name}"] = extraction["provenance"]
        (out / "extractions" / f"exp02-{name}.json").write_text(json.dumps(extraction, indent=1, default=str))
        for tid in ids:
            truth = exp02_truth(tid, fmt)
            blocks = pick_blocks(truth, extraction["blocks"], fmt, source_pages(tid) if fmt == "pdf" else None)
            results[f"exp02|{tid}|{fmt}"] = measure(truth, blocks, extraction["blocks"], fmt)
            print(f"  exp02 {tid} {fmt}: {len(blocks)} table block(s)", flush=True)
    meta = {
        "run": run,
        "extractions_reused_from": REUSE.name if REUSE else None,
        "finished_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "yada_commit": git,
        "yada_src_modified": dirty,
        "parse_provenance": provenance,
        "ground_truth_levels": LEVELS,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "exp02_freeze_sha256": hashlib.sha256((EXP02 / "FREEZE.json").read_bytes()).hexdigest(),
    }
    (out / "run.json").write_text(json.dumps(meta, indent=1, default=str))
    (out / "results.json").write_text(json.dumps(results, indent=1, default=str))
    print(f"done: {out}")


if __name__ == "__main__":
    main()
