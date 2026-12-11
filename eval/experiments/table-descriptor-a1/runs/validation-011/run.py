"""Validation 011: the 15 real tables, inputs assembled as in validation 010 (canonical block order within the section).

Per table: document metadata (title, author, subject, where present at the top level of the document's own metadata)
and the section hierarchy; then the containing section's blocks in YADA's canonical order: body blocks as text,
headings of nested sections as text, other table blocks and other blocks as placeholders without contents, and the
target table at its own position between explicit markers. Target representation: PDF, the block's regions rendered
at 150 dpi, each placed with an "[img]" placeholder at the target's position (Ollama 0.34.3 replaces "[img]" in message
content with the image at that point; images without a placeholder go to the front of the message); DOCX, HTML from the
block's w:tbl XML; Markdown, the block content. Prompt describe-v4, qwen3.6:35b-a3b, settings unchanged.

Writes inputs/<ID>/ (prompt.txt, images, record.json) and REVIEW.md (original table and description only).

Usage (from the repository root): uv run python eval/experiments/table-descriptor-a1/runs/validation-011/run.py [--dry]
"""

import base64
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The A1 folder (common, describe), the B1 folder (b1) and validation 009's runner (run) are imported as modules.
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[2] / "table-access-b1"))
sys.path.insert(0, str(HERE.parent / "validation-009"))
import b1  # noqa: E402
import pymupdf  # noqa: E402
import run as v9  # noqa: E402  (parse, pick, docx_html, text_of, META_KEYS, settings)
from common import sha256  # noqa: E402
from describe import ollama  # noqa: E402

IDS = ["BT1", "BT2", "BT3", "BT6", "BT8", "WF1", "WF2", "WA1", "CB2", "CB3", "CB5", "CB8", "PGS", "PRP", "MDS"]


def assemble(blocks, meta, t, fmt, path):
    i = t["index"]
    chain, depth = [], t["depth"]
    for b in reversed(blocks[:i]):
        if b["type"] == "section" and b["depth"] < depth:
            chain.insert(0, b)
            depth = b["depth"]
    start = chain[-1]["index"] if chain else -1
    sd = chain[-1]["depth"] if chain else -1
    end = next((b["index"] for b in blocks[i + 1 :] if b["type"] == "section" and b["depth"] <= sd), len(blocks))
    ctx = ["CONTEXT (from the document)", f"Document: {path.name} ({'Markdown' if fmt == 'md' else fmt.upper()})"]
    for label, keys in v9.META_KEYS:
        v = next((meta[k] for k in keys if isinstance(meta.get(k), str) and meta[k].strip()), None)
        if v:
            ctx.append(f"{label.capitalize()}: {v.strip()}")
    if chain:
        ctx.append("Section: " + " > ".join(v9.text_of(b, fmt) for b in chain))
    seq = ["SECTION CONTENT, IN DOCUMENT ORDER (the content to describe is marked TARGET)"]
    images = []
    for b in blocks[start + 1 : end]:
        if b["index"] == i:
            seq.append("[TARGET TABLE: begin]")
            if fmt == "pdf":
                doc = pymupdf.open(path)
                for page, x0, y0, x1, y1 in t["loc"]["regions"]:
                    images.append(doc[page].get_pixmap(dpi=v9.DPI, clip=pymupdf.Rect(x0, y0, x1, y1)).tobytes("png"))
                    seq.append("[img]")
            elif fmt == "docx":
                seq.append(v9.docx_html(b["content"]))
            else:
                seq.append(b["content"])
            seq.append("[TARGET TABLE: end]")
        elif b["type"] == "table":
            seq.append("[Table: contents not included]")
        elif b["type"] in ("body", "section"):
            txt = v9.text_of(b, fmt)
            if txt:
                seq.append(txt)
        else:
            seq.append(f"[{b['type'].capitalize()}: contents not included]")
    return "\n".join(ctx), "\n".join(seq), images, [start, end]


def main(dry: bool) -> None:
    template = (v9.A1 / "prompts" / "describe-v4.md").read_text(encoding="utf-8")
    if not dry:
        digest = {m["name"]: m["digest"] for m in ollama(v9.URL, "/api/tags", None, 30)["models"]}[v9.MODEL]
        version = ollama(v9.URL, "/api/version", None, 30)["version"]
    for _name, (fmt, path, ids) in b1.EXP02_SOURCES.items():
        blocks, meta = v9.parse(path, fmt)
        for tid in ids:
            out = HERE / "inputs" / tid
            out.mkdir(parents=True, exist_ok=True)
            t = v9.pick(blocks, fmt, tid)
            ctx, seq, images, span = assemble(blocks, meta, t, fmt, path)
            prompt = template.replace("{{CONTEXT}}", ctx).replace("{{TABLE}}", seq)
            # every "[img" in the content must be one of our placeholders, one per image, inside the target markers
            assert prompt.count("[img") == prompt.count("[img]") == len(images), tid
            if images:
                inside = prompt.split("[TARGET TABLE: begin]")[1].split("[TARGET TABLE: end]")[0]
                assert inside.count("[img]") == len(images), tid
            (out / "prompt.txt").write_text(prompt, encoding="utf-8")
            for k, png in enumerate(images):
                (out / f"table-{k + 1}.png").write_bytes(png)
            info = {
                "id": tid,
                "document": path.name,
                "format": fmt,
                "table_block": t["index"],
                "section_blocks": span,
                "regions": t["loc"].get("regions"),
                "images": [sha256(p) for p in images],
                "prompt_chars": len(prompt),
            }
            print(json.dumps(info))
            if dry or (out / "record.json").exists():
                continue
            msg = {"role": "user", "content": prompt}
            if images:
                msg["images"] = [base64.b64encode(p).decode() for p in images]
            s = time.time()
            r = ollama(
                v9.URL,
                "/api/chat",
                {"model": v9.MODEL, "messages": [msg], "stream": False, "think": False, "options": v9.OPTIONS},
                3600,
            )
            rec = {
                **info,
                "prompt_version": "describe-v4",
                "prompt_sha256": sha256(prompt),
                "image_placement": "[img] placeholder at the target position" if images else None,
                "model": v9.MODEL,
                "model_digest": digest,
                "ollama_version": version,
                "options": v9.OPTIONS,
                "think": False,
                "prompt": prompt,
                "description": r["message"]["content"],
                "tokens_in": r.get("prompt_eval_count"),
                "tokens_out": r.get("eval_count"),
                "done_reason": r.get("done_reason"),
                "seconds": round(time.time() - s, 1),
                "timestamp": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            }
            (out / "record.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"  {tid}: {rec['tokens_in']} in, {rec['tokens_out']} out, {rec['seconds']} s, {rec['done_reason']}")
    if not dry:
        L = ["# Validation 011: the 15 real tables (describe-v4, qwen3.6:35b-a3b; inputs in canonical block order)", ""]
        for tid in IDS:
            rec = json.loads((HERE / "inputs" / tid / "record.json").read_text())
            md = re.sub(r"<!--.*?-->\s*", "", (b1.EXP02 / "tables" / f"{tid}.md").read_text(), flags=re.S).strip()
            L += [
                f"## {tid}",
                "",
                "### Original table",
                "",
                md,
                "",
                "### Description",
                "",
                rec["description"].strip(),
                "",
                "---",
                "",
            ]
        (HERE / "REVIEW.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main("--dry" in sys.argv)
