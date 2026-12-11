"""Validation 009: the 15 real tables with inputs YADA can assemble during ingestion (approach of validation 007/008).

For each source document, YADA's production parser and content reader are run read-only (nothing stored). Per table:
- the table block: chosen as the table block whose text contains most of the reference table's cells (selection only;
  nothing of the reference enters the input);
- representation: PDF, the block's regions (its ``source_location``) rendered from the PDF at 150 dpi; DOCX, the block's
  ``w:tbl`` XML converted to HTML (gridSpan as colspan, vMerge as rowspan, tblHeader rows as th); Markdown, the block
  content as YADA returns it;
- context: document file name and type; title, author and subject from the document's own metadata where present;
  the chain of section headings above the table; the text of every body block of the table's section before and
  after it, up to the next heading of the same or higher level.
Prompt describe-v4; qwen3.6:35b-a3b; temperature 0, seed 0, num_ctx 131072, num_predict 8192, thinking off.

Usage (from the repository root): uv run python eval/experiments/table-descriptor-a1/runs/validation-009/run.py [--dry]
"""

import base64
import datetime as dt
import html
import io
import json
import os
import re
import sys
import time
from pathlib import Path
from xml.etree import ElementTree as ET

for k in [k for k in os.environ if k.startswith("YADA_")]:
    del os.environ[k]
HERE = Path(__file__).resolve().parent
A1 = HERE.parents[1]
sys.path.insert(0, str(A1))
sys.path.insert(0, str(A1.parent / "table-access-b1"))
import b1  # noqa: E402
import pymupdf  # noqa: E402
from common import sha256  # noqa: E402
from describe import ollama  # noqa: E402

URL, MODEL = "http://localhost:11434", "qwen3.6:35b-a3b"
OPTIONS = {"temperature": 0.0, "seed": 0, "num_ctx": 131072, "num_predict": 8192}
DPI = 150
W = b1.W
META_KEYS = (("title", ("title",)), ("author", ("author", "creator")), ("subject", ("subject",)))


def parse(path: Path, fmt: str) -> tuple[list[dict], dict]:
    from yada.content import create_content_reader
    from yada.models import Block, BlockType, FileType
    from yada.parsers import create_parser

    ft = FileType(fmt)
    data = path.read_bytes()
    parsed = create_parser(ft).parse(io.BytesIO(data))
    flat = []

    def walk(bs, depth):
        for b in bs:
            flat.append((depth, b))
            walk(b.children, depth + 1)

    walk(parsed.blocks, 0)
    blocks = [
        Block(document_id="validation009document1", type=b.type, position=i, source_location=b.source_location)
        for i, (_, b) in enumerate(flat)
    ]
    readable = [b for b in blocks if b.type in (BlockType.SECTION, BlockType.BODY, BlockType.TABLE)]
    contents = {c.block_id: c for c in create_content_reader(ft).read(io.BytesIO(data), readable)}
    out = []
    for (depth, pb), blk in zip(flat, blocks, strict=True):
        c = contents.get(blk.id)
        text = (
            (c.data.decode("utf-8", "replace") if isinstance(c.data, bytes) else c.data)
            if c is not None and c.data is not None
            else ""
        )
        out.append(
            {"index": len(out), "type": pb.type.value, "depth": depth, "loc": pb.source_location, "content": text}
        )
    return out, parsed.metadata or {}


def text_of(block: dict, fmt: str) -> str:
    return b1.plain(block, fmt).strip()


def pick(blocks: list[dict], fmt: str, tid: str) -> dict:
    cells = [b1.norm(c) for r in b1.md_cells((b1.EXP02 / "tables" / f"{tid}.md").read_text()) for c in r if c.strip()]
    best, score = None, -1.0
    for b in blocks:
        if b["type"] != "table":
            continue
        hay = b1.norm(re.sub(r"<[^>]+>", " ", html.unescape(b["content"])) if fmt == "docx" else b["content"])
        s = sum(c in hay for c in cells) / len(cells)
        if s > score:
            best, score = b, s
    best["match"] = round(score, 3)
    return best


def docx_html(xml: str) -> str:
    prefixes = sorted(
        set(re.findall(r"</?([A-Za-z][\w.-]*):", xml)) | set(re.findall(r"\s([A-Za-z][\w.-]*):[\w.-]+=", xml))
    )
    declared = " ".join(
        f'xmlns:{p}="{W[1:-1] if p == "w" else "urn:v9:" + p}"' for p in prefixes if p not in ("xml", "xmlns")
    )
    root = ET.fromstring(f"<v9root {declared}>{xml}</v9root>")
    tbl = root.find(f".//{W}tbl")
    grid = []
    for tr in tbl.findall(f"{W}tr"):
        header = tr.find(f"{W}trPr/{W}tblHeader") is not None
        col, row = 0, []
        for tc in tr.findall(f"{W}tc"):
            span = tc.find(f"{W}tcPr/{W}gridSpan")
            vm = tc.find(f"{W}tcPr/{W}vMerge")
            n = int(span.get(W + "val")) if span is not None else 1
            cont = vm is not None and vm.get(W + "val") != "restart"
            text = " ".join(
                t
                for t in (
                    re.sub(r"\s+", " ", "".join(x.text or "" for x in p.iter(W + "t"))).strip()
                    for p in tc.findall(f"{W}p")
                )
                if t
            )
            row.append([text, n, 1, col, cont, header])
            col += n
        grid.append(row)
    for r, row in enumerate(grid):
        for cell in row:
            if cell[4]:
                for above in range(r - 1, -1, -1):
                    hit = [c for c in grid[above] if c[3] == cell[3] and not c[4]]
                    if hit:
                        hit[0][2] += 1
                        break
    lines = ["<table>"]
    for row in grid:
        cells = []
        for text, n, rs, _, cont, header in row:
            if cont:
                continue
            tag = "th" if header else "td"
            attrs = (f' colspan="{n}"' if n > 1 else "") + (f' rowspan="{rs}"' if rs > 1 else "")
            cells.append(f"<{tag}{attrs}>{html.escape(text)}</{tag}>")
        lines.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join([*lines, "</table>"])


def context(blocks: list[dict], t: dict, fmt: str, path: Path, meta: dict) -> str:
    i = t["index"]
    chain, depth = [], t["depth"]
    for b in reversed(blocks[:i]):
        if b["type"] == "section" and b["depth"] < depth:
            chain.insert(0, b)
            depth = b["depth"]
    start = chain[-1]["index"] if chain else -1
    stop_depth = chain[-1]["depth"] if chain else -1
    end = next(
        (b["index"] for b in blocks[i + 1 :] if b["type"] == "section" and b["depth"] <= stop_depth), len(blocks)
    )
    before = [text_of(b, fmt) for b in blocks[start + 1 : i] if b["type"] == "body"]
    after = [text_of(b, fmt) for b in blocks[i + 1 : end] if b["type"] == "body"]
    lines = ["CONTEXT (from the document)", f"Document: {path.name} ({fmt.upper() if fmt != 'md' else 'Markdown'})"]
    for label, keys in META_KEYS:
        v = next((meta[k] for k in keys if isinstance(meta.get(k), str) and meta[k].strip()), None)
        if v:
            lines.append(f"{label.capitalize()}: {v.strip()}")
    if chain:
        lines.append("Section: " + " > ".join(text_of(b, fmt) for b in chain))
    lines += ["", "Text of the section before the table:"] + ([f"> {x}" for x in before if x] or ["(none)"])
    lines += ["", "Text of the section after the table:"] + ([f"> {x}" for x in after if x] or ["(none)"])
    return "\n".join(lines)


def main(dry: bool) -> None:
    template = (A1 / "prompts" / "describe-v4.md").read_text(encoding="utf-8")
    if not dry:
        digest = {m["name"]: m["digest"] for m in ollama(URL, "/api/tags", None, 30)["models"]}[MODEL]
        version = ollama(URL, "/api/version", None, 30)["version"]
    for _name, (fmt, path, ids) in b1.EXP02_SOURCES.items():
        blocks, meta = parse(path, fmt)
        for tid in ids:
            out = HERE / tid
            out.mkdir(exist_ok=True)
            t = pick(blocks, fmt, tid)
            ctx = context(blocks, t, fmt, path, meta)
            images = []
            if fmt == "pdf":
                doc = pymupdf.open(path)
                for k, (page, x0, y0, x1, y1) in enumerate(t["loc"]["regions"]):
                    png = doc[page].get_pixmap(dpi=DPI, clip=pymupdf.Rect(x0, y0, x1, y1)).tobytes("png")
                    (out / f"table-{k + 1}.png").write_bytes(png)
                    images.append(png)
                label = (
                    "TABLE: shown in the attached image (the table region of the PDF page)"
                    if len(images) == 1
                    else f"TABLE: shown in the {len(images)} attached images (the table's regions of the PDF, in order)"
                )
                table = label
            elif fmt == "docx":
                table = "TABLE (HTML)\n" + docx_html(t["content"])
            else:
                table = "TABLE (Markdown)\n" + t["content"]
            prompt = template.replace("{{CONTEXT}}", ctx).replace("{{TABLE}}", table)
            (out / "prompt.txt").write_text(prompt, encoding="utf-8")
            info = {
                "id": tid,
                "document": path.name,
                "format": fmt,
                "table_block": t["index"],
                "table_block_pages": [t["loc"].get("start_page"), t["loc"].get("end_page")],
                "regions": t["loc"].get("regions"),
                "reference_cells_found_in_block": t["match"],
            }
            print(json.dumps(info))
            if dry or (out / "r0.json").exists():
                continue
            msg = {"role": "user", "content": prompt}
            if images:
                msg["images"] = [base64.b64encode(p).decode() for p in images]
            started = time.time()
            r = ollama(
                URL,
                "/api/chat",
                {"model": MODEL, "messages": [msg], "stream": False, "think": False, "options": OPTIONS},
                3600,
            )
            rec = {
                **info,
                "prompt_version": "describe-v4",
                "prompt_sha256": sha256(prompt),
                "images": [sha256(p) for p in images],
                "model": MODEL,
                "model_digest": digest,
                "ollama_version": version,
                "options": OPTIONS,
                "think": False,
                "prompt": prompt,
                "description": r["message"]["content"],
                "tokens_in": r.get("prompt_eval_count"),
                "tokens_out": r.get("eval_count"),
                "done_reason": r.get("done_reason"),
                "seconds": round(time.time() - started, 1),
                "timestamp": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            }
            (out / "r0.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"  {tid}: {rec['tokens_in']} in, {rec['tokens_out']} out, {rec['seconds']} s, {rec['done_reason']}")


if __name__ == "__main__":
    main("--dry" in sys.argv)
