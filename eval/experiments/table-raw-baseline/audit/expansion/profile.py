"""Profile of candidate documents for the cross-document Raw baseline: read-only, nothing stored, no model called
(except YADA's own local PDF layout model, as ingestion runs it).

For every table block YADA's production parser and content reader produce: format, pages, characters, the unit
counter's tokens, how YADA's unit builder (configured budget and counter, the table offered as a body block, exactly as
``run.py`` does) would split it, the share of DOCX XML that is cell text, units without cell text, its structural
section path, a label found in or beside it ("Table 3", "Table B-3", "Table A1.1"), and the sections whose body text
names that label (semantic association, where identifiable). Writes ``profile.json``.

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/audit/expansion/profile.py [name ...]
"""

import io
import json
import re
import sys
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
CORPUS = ROOT / "eval" / "corpus"
SYNTH = ROOT / "eval" / "experiments" / "table-semantics" / "dataset" / "documents"
CANDIDATES = {
    "pdf/document-001 (BERT)": (CORPUS / "pdf/files/document-001.pdf", "pdf"),
    "pdf/document-006 (wellbeing guidance)": (CORPUS / "pdf/files/document-006.pdf", "pdf"),
    "docx/document-004 (Privacy Act)": (CORPUS / "docx/files/document-004.docx", "docx"),
    "docx/document-006 (concrete appendices)": (CORPUS / "docx/files/document-006.docx", "docx"),
    "md/document-004 (Node.js fs)": (CORPUS / "markdown/files/document-004.md", "md"),
    "md/document-005 (GitHub writing)": (CORPUS / "markdown/files/document-005.md", "md"),
}
for fmt, ext in (("md", "md"), ("docx", "docx"), ("pdf", "pdf")):
    for path in sorted((SYNTH / fmt).glob(f"*.{ext}")):
        CANDIDATES[f"exp01/{fmt}/{path.stem}"] = (path, fmt)
LABEL = re.compile(r"\bTable\s+([A-Z]?\d*[-.]?\d+(?:\.\d+)?)\b")


def blocks_of(path: Path, fmt: str):
    from yada.content import create_content_reader
    from yada.models import Block, BlockType, FileType
    from yada.parsers import create_parser
    from yada.projection import create_text_projector

    ft = FileType(fmt)
    data = path.read_bytes()
    parsed = create_parser(ft).parse(io.BytesIO(data))
    flat = []

    def walk(bs, parents):
        for b in bs:
            flat.append((b, parents))
            walk(b.children, [*parents, len(flat) - 1] if b.type is BlockType.SECTION else parents)

    walk(parsed.blocks, [])
    models = [
        Block(document_id="profiledocument000001", type=b.type, position=i, source_location=b.source_location)
        for i, (b, _) in enumerate(flat)
    ]
    wanted = [m for m in models if m.type in (BlockType.SECTION, BlockType.BODY, BlockType.TABLE)]
    contents = {c.block_id: c for c in create_content_reader(ft).read(io.BytesIO(data), wanted)}
    projector = create_text_projector(ft)
    out = []
    for (pb, parents), m in zip(flat, models, strict=True):
        c = contents.get(m.id)
        text, raw = "", None
        if c is not None and c.data is not None:
            raw = c.data.decode("utf-8") if isinstance(c.data, bytes) else c.data
            text = projector.project(m, c) if m.type in (BlockType.SECTION, BlockType.BODY) else raw
        loc = pb.source_location or {}
        out.append(
            {
                "type": pb.type.value,
                "parents": parents,
                "text": text,
                "raw": raw,
                "model": m,
                "pages": [loc["start_page"] + 1, loc["end_page"] + 1] if "start_page" in loc else None,
            }
        )
    return out


def cell_text(xml: str) -> str:
    return "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", xml))


def main() -> None:
    from yada.models import BlockType
    from yada.settings import Settings
    from yada.units import approximate_tokens, build_units

    budget = Settings(_env_file=None).unit_token_budget
    names = sys.argv[1:] or list(CANDIDATES)
    report = json.loads((HERE / "profile.json").read_text()) if (HERE / "profile.json").exists() else {}
    for name in names:
        path, fmt = CANDIDATES[name]
        blocks = blocks_of(path, fmt)
        heading = lambda i: blocks[i]["text"].strip()[:70]  # noqa: E731, B023 (only called in this iteration)
        rows = []
        n = 0
        for i, b in enumerate(blocks):
            if b["type"] != "table" or b["raw"] is None:
                continue
            n += 1
            raw = b["raw"]
            built = build_units(
                [(b["model"].model_copy(update={"type": BlockType.BODY}), raw)], budget, approximate_tokens
            )
            spans = [u.spans[0] for u in built]
            visible = cell_text(raw) if fmt == "docx" else raw
            # A label inside the block (PDF caption) or in the body block just before or after it (MD/DOCX caption).
            near = [raw if fmt == "pdf" else ""] + [
                blocks[j]["text"] for j in (i - 1, i + 1) if 0 <= j < len(blocks) and blocks[j]["type"] == "body"
            ]
            label = next((m.group(0) for t in near for m in [LABEL.search(t[-400:] if fmt == "pdf" else t)] if m), None)
            if fmt == "docx" and label is None:
                m = LABEL.search(cell_text(raw)[:200])
                label = m.group(0) if m else None
            discussed = []
            if label:
                pat = re.compile(re.escape(label) + r"\b")
                for j, other in enumerate(blocks):
                    if other["type"] == "body" and j not in (i - 1, i + 1) and pat.search(other["text"]):
                        path_ = " > ".join(heading(p) for p in other["parents"][1:]) or "(top level)"
                        if path_ not in discussed:
                            discussed.append(path_)
            structural = " > ".join(heading(p) for p in b["parents"][1:]) or "(top level)"
            rows.append(
                {
                    "table": n,
                    "pages": b["pages"],
                    "chars": len(raw),
                    "tokens_counter": approximate_tokens(raw),
                    "units": len(built),
                    "unit_chars_max": max(len(u.text) for u in built),
                    "cuts_inside_xml_tag": sum(
                        raw.rfind("<", 0, s.start) > raw.rfind(">", 0, s.start) for s in spans[1:]
                    )
                    if fmt == "docx"
                    else 0,
                    "only_whitespace_lost": all(not raw[a.end : c.start].strip() for a, c in pairwise(spans)),
                    "cell_text_chars": len(re.sub(r"\s+", "", visible)),
                    "units_without_cell_text": sum(1 for u in built if not re.sub(r"\s+", "", cell_text(u.text)))
                    if fmt == "docx"
                    else 0,
                    "label": label,
                    "structural_section": structural,
                    "discussed_in": discussed,
                    "aligned": (structural in discussed) if discussed else None,
                    "start": re.sub(r"\s+", " ", cell_text(raw) if fmt == "docx" else raw)[:90],
                }
            )
        report[name] = {
            "format": fmt,
            "file": str(path.relative_to(ROOT)),
            "tables": rows,
            "blocks": len(blocks),
            "body_blocks": sum(1 for b in blocks if b["type"] == "body"),
        }
        print(f"{name}: {len(rows)} tables, units {[r['units'] for r in rows]}", flush=True)
        (HERE / "profile.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
