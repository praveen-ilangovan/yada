"""Validation 006: one description per real table of Experiment 02 (table retrieval), prompt describe-v4, local Qwen.

Reads Experiment 02 and the corpus read-only. Input per table: HTML where a faithful one is available (the six DOCX
tables, converted here from the source XML with gridSpan as colspan and vMerge as rowspan), otherwise the reviewed
Markdown table (the PDF transcriptions, whose header levels were flattened, and the verbatim Markdown table), with its
caption; the context file without its heading and licence notes. Writes <ID>/input.json, prompt.txt, r0.json.

Usage (from the repository root): uv run python eval/experiments/table-descriptor-a1/runs/validation-006/run.py
"""

import datetime as dt
import html
import json
import re
import sys
import time
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
A1 = HERE.parents[1]
X2 = A1.parent / "table-retrieval"
sys.path.insert(0, str(A1))
sys.path.insert(0, str(X2 / "tools"))
from common import sha256  # noqa: E402
from describe import ollama  # noqa: E402
from docx_tables import CORPUS, SELECTED, W, text_of  # noqa: E402

IDS = ["BT1", "BT2", "BT3", "BT6", "BT8", "WF1", "WF2", "WA1", "CB2", "CB3", "CB5", "CB8", "PGS", "PRP", "MDS"]
MODEL, URL = "qwen3.6:35b-a3b", "http://localhost:11434"
OPTIONS = {"temperature": 0.0, "seed": 0, "num_ctx": 131072, "num_predict": 8192}
PROMPT = "describe-v4"


def docx_html(doc: str, index: int) -> str:
    with zipfile.ZipFile(CORPUS / f"{doc}.docx") as z:
        body = ET.fromstring(z.read("word/document.xml")).find(f"{W}body")
    table = [t for t in body if t.tag == W + "tbl"][index]
    grid = []  # per row: list of [text, colspan, rowspan, start_col, is_continuation, is_header]
    for tr in table.findall(f"{W}tr"):
        trpr = tr.find(f"{W}trPr")
        header = trpr is not None and trpr.find(f"{W}tblHeader") is not None
        col, row = 0, []
        for tc in tr.findall(f"{W}tc"):
            pr = tc.find(f"{W}tcPr")
            span = pr.find(f"{W}gridSpan") if pr is not None else None
            vm = pr.find(f"{W}vMerge") if pr is not None else None
            n = int(span.get(W + "val")) if span is not None else 1
            cont = vm is not None and vm.get(W + "val") != "restart"
            text = " ".join(t for t in (text_of(p) for p in tc.findall(f"{W}p")) if t)
            row.append([text, n, 1, col, cont, header])
            col += n
        grid.append(row)
    for r, row in enumerate(grid):  # count vertical merges into the restart cell above
        for cell in row:
            if cell[4]:
                for above in range(r - 1, -1, -1):
                    hit = [c for c in grid[above] if c[3] == cell[3] and not c[4]]
                    if hit:
                        hit[0][2] += 1
                        break
    out = ["<table>"]
    for row in grid:
        cells = []
        for text, n, rs, _, cont, header in row:
            if cont:
                continue
            tag = "th" if header else "td"
            attrs = (f' colspan="{n}"' if n > 1 else "") + (f' rowspan="{rs}"' if rs > 1 else "")
            cells.append(f"<{tag}{attrs}>{html.escape(text)}</{tag}>")
        out.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join([*out, "</table>"])


def context(tid: str) -> str:
    text = (X2 / "context" / f"{tid}.md").read_text(encoding="utf-8")
    text = re.sub(r"^# Context for \w+\n+", "", text)
    return re.sub(r";? ?\(?licence [A-Za-z0-9.\-]+\)?", "", text).strip()


def table_input(tid: str) -> tuple[str, str]:
    md = (X2 / "tables" / f"{tid}.md").read_text(encoding="utf-8")
    md = re.sub(r"<!--.*?-->\s*", "", md, flags=re.S).strip()
    if tid in SELECTED:
        doc, index = SELECTED[tid]
        caption = md.split("\n", 1)[0].strip("* ") if md.startswith("**") and tid not in ("PGS", "PRP") else ""
        return "HTML", ((caption + "\n\n") if caption else "") + docx_html(doc, index)
    return "Markdown", md


def main() -> None:
    template = (A1 / "prompts" / f"{PROMPT}.md").read_text(encoding="utf-8")
    digest = {m["name"]: m["digest"] for m in ollama(URL, "/api/tags", None, 30)["models"]}[MODEL]
    version = ollama(URL, "/api/version", None, 30)["version"]
    for tid in IDS:
        out = HERE / tid
        if (out / "r0.json").exists():
            continue
        out.mkdir(exist_ok=True)
        fmt, table = table_input(tid)
        ctx = context(tid)
        prompt = template.replace("{{CONTEXT}}", "CONTEXT (from the document)\n" + ctx).replace(
            "{{TABLE}}", f"TABLE ({fmt})\n{table}"
        )
        (out / "prompt.txt").write_text(prompt, encoding="utf-8")
        payload = {
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "think": False,
            "options": OPTIONS,
        }
        started = time.time()
        result = ollama(URL, "/api/chat", payload, 3600)
        content = result.get("message", {}).get("content", "")
        record = {
            "id": tid,
            "representation": fmt,
            "prompt_version": PROMPT,
            "prompt_sha256": sha256(prompt),
            "model": MODEL,
            "model_digest": digest,
            "ollama_version": version,
            "options": OPTIONS,
            "think": False,
            "prompt": prompt,
            "description": content,
            "tokens_in": result.get("prompt_eval_count"),
            "tokens_out": result.get("eval_count"),
            "done_reason": result.get("done_reason"),
            "seconds": round(time.time() - started, 1),
            "load_seconds": round((result.get("load_duration") or 0) / 1e9, 1),
            "timestamp": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        }
        (out / "r0.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(tid, fmt, record["tokens_in"], record["tokens_out"], record["seconds"], record["done_reason"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--dry"]:
        for tid in IDS:
            fmt, table = table_input(tid)
            print(f"===== {tid} ({fmt})\n{context(tid)[:200]}\n---\n{table[:700]}\n")
    else:
        main()
