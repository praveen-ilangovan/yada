"""What YADA's existing unit builder does with raw table content: read-only, nothing stored.

For each candidate document, every table block's content as YADA's production parser and content reader return it is
offered to ``units.build_units`` as a body block, with YADA's configured budget (512) and counter
(``approximate_tokens``), exactly as ``run.py`` does. Records, per table: characters, units, unit sizes, how each cut
was made (blank line, line break, space, or inside a word), whether a cut falls inside an XML tag, whether only
whitespace is lost, and, with ``--ollama``, each unit's token count from Ollama (YADA's model, num_ctx and
``truncate: false``; embedding only, nothing stored).

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/audit/split_probe.py [--ollama]
"""

import argparse
import io
import json
import sys
import urllib.request
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CANDIDATES = {
    "md/document-004": ("markdown/files/document-004.md", "md"),
    "md/document-005": ("markdown/files/document-005.md", "md"),
    "docx/document-003": ("docx/files/document-003.docx", "docx"),
    "docx/document-004": ("docx/files/document-004.docx", "docx"),
    "docx/document-006": ("docx/files/document-006.docx", "docx"),
}


def tables(path: Path, file_type: str):
    """(block, raw content, heading before it) for every table block, as YADA parses and reads it."""
    from yada.content import create_content_reader
    from yada.models import Block, BlockType, FileType
    from yada.parsers import create_parser

    ft = FileType(file_type)
    data = path.read_bytes()
    parsed = create_parser(ft).parse(io.BytesIO(data))
    flat = []

    def walk(blocks):
        for b in blocks:
            flat.append(b)
            walk(b.children)

    walk(parsed.blocks)
    blocks = [
        Block(document_id="probedocument00000001", type=b.type, position=i, source_location=b.source_location)
        for i, b in enumerate(flat)
    ]
    wanted = [b for b in blocks if b.type in (BlockType.TABLE, BlockType.SECTION)]
    contents = {c.block_id: c for c in create_content_reader(ft).read(io.BytesIO(data), wanted)}
    heading = ""
    for block in blocks:
        content = contents.get(block.id)
        text = None
        if content is not None and content.data is not None:
            text = content.data.decode("utf-8") if isinstance(content.data, bytes) else content.data
        if block.type is BlockType.SECTION and text:
            heading = text.strip()[:80]
        if block.type is BlockType.TABLE and text is not None:
            yield block, text, heading


def cut_kind(raw: str, end: int, start: int) -> str:
    gap = raw[end:start]
    if "\n\n" in gap.replace(" ", ""):
        return "blank line"
    if "\n" in gap:
        return "line break"
    if gap:
        return "space"
    return "inside a word"


def inside_tag(raw: str, at: int) -> bool:
    return raw.rfind("<", 0, at) > raw.rfind(">", 0, at)


def ollama_tokens(text: str) -> int:
    from yada.settings import Settings

    settings = Settings(_env_file=None)
    body = {
        "model": settings.embedding_model,
        "input": [settings.embedding_document_instruction + text],
        "truncate": False,
        "options": {"num_ctx": settings.embedding_max_input_tokens},
    }
    url = str(settings.embedding_url or "http://localhost:11434").rstrip("/") + "/api/embed"
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.loads(response.read())["prompt_eval_count"]
    except urllib.error.HTTPError as error:  # over num_ctx: Ollama refuses (truncate: false)
        return -error.code


def main() -> None:
    from yada.models import BlockType
    from yada.settings import Settings
    from yada.units import approximate_tokens, build_units

    parser = argparse.ArgumentParser()
    parser.add_argument("--ollama", action="store_true")
    parser.add_argument("--max-units-measured", type=int, default=400)
    options = parser.parse_args()
    budget = Settings(_env_file=None).unit_token_budget
    report = {"budget": budget, "counter": "approximate_tokens", "documents": {}}
    for name, (relative, file_type) in CANDIDATES.items():
        rows = []
        for n, (block, raw, heading) in enumerate(tables(ROOT / "eval" / "corpus" / relative, file_type), 1):
            built = build_units([(block.model_copy(update={"type": BlockType.BODY}), raw)], budget, approximate_tokens)
            spans = [u.spans[0] for u in built]
            cuts = [cut_kind(raw, a.end, b.start) for a, b in pairwise(spans)]
            row = {
                "table": n,
                "heading_before": heading,
                "chars": len(raw),
                "tokens_counter": approximate_tokens(raw),
                "units": len(built),
                "unit_chars": [len(u.text) for u in built],
                "cuts": {k: cuts.count(k) for k in sorted(set(cuts))},
                "cuts_inside_xml_tag": sum(inside_tag(raw, s.start) for s in spans[1:]) if file_type == "docx" else 0,
                "only_whitespace_lost": all(not raw[a.end : b.start].strip() for a, b in pairwise(spans)),
                "first_chars": raw[:70].replace("\n", " "),
            }
            if options.ollama and len(built) <= options.max_units_measured:
                counts = [ollama_tokens(u.text) for u in built]
                row["tokens_ollama_max"] = max(counts)
                row["tokens_ollama_min"] = min(counts)
                row["units_over_num_ctx"] = sum(1 for c in counts if c < 0)
            rows.append(row)
            print(f"{name} T{n}: {len(raw)} chars -> {len(built)} unit(s) {row['cuts']}", flush=True)
        report["documents"][name] = rows
    (HERE / "split_probe.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    sys.exit(main())
