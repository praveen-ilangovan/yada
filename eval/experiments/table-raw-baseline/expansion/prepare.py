"""Snapshot of each selected document as YADA parses it, for question preparation and evidence labelling.

Read-only: YADA's production parsers and content readers (as ``../audit/expansion/profile.py``), and YADA's unit
builder applied to each table block exactly as ``../run.py`` does (configured budget, ``approximate_tokens``). Nothing
is stored in any library, embedded or searched.

Writes ``work/<doc>.json``: every block in reading order with its type, section path and text (projected text for
sections and body blocks; raw content for tables), and for each table its id (``<doc>:T<n>``), raw units (text and
offsets), and for DOCX a readable cell-text rendering used only for reading (never embedded).

Usage (from the repository root): uv run python eval/experiments/table-raw-baseline/expansion/prepare.py [doc ...]
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "audit" / "expansion"))
from profile import CANDIDATES, blocks_of  # noqa: E402

DOCS = {
    "bert": "pdf/document-001 (BERT)",
    "wellbeing": "pdf/document-006 (wellbeing guidance)",
    "privacy": "docx/document-004 (Privacy Act)",
    "concrete": "docx/document-006 (concrete appendices)",
    "nodefs": "md/document-004 (Node.js fs)",
    "github": "md/document-005 (GitHub writing)",
}
for key in CANDIDATES:
    if key.startswith("exp01/"):
        _, fmt, stem = key.split("/")
        DOCS[f"{stem[:3]}-{fmt}"] = key


def docx_cells(xml: str) -> str:
    """Rows as lines, cells separated by ' | ', cell paragraphs by ' / ': for reading only."""
    rows = []
    for row in re.findall(r"<w:tr[ >].*?</w:tr>", xml, flags=re.S):
        cells = []
        for cell in re.findall(r"<w:tc>.*?</w:tc>|<w:tc .*?</w:tc>", row, flags=re.S):
            paras = [
                "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", p))
                for p in re.findall(r"<w:p[ >].*?</w:p>", cell, flags=re.S)
            ]
            cells.append(" / ".join(p for p in paras if p.strip()))
        rows.append(" | ".join(cells))
    return "\n".join(rows)


def main() -> None:
    from yada.models import BlockType
    from yada.settings import Settings
    from yada.units import approximate_tokens, build_units

    budget = Settings(_env_file=None).unit_token_budget
    (HERE / "work").mkdir(exist_ok=True)
    for doc in sys.argv[1:] or list(DOCS):
        path, fmt = CANDIDATES[DOCS[doc]]
        blocks = blocks_of(path, fmt)
        out, n = [], 0
        for i, b in enumerate(blocks):
            entry = {
                "index": i,
                "type": b["type"],
                "section": [blocks[p]["text"].strip()[:120] for p in b["parents"]],
                "pages": b["pages"],
                "text": b["text"],
            }
            if b["type"] == "table" and b["raw"] is not None:
                n += 1
                units = build_units(
                    [(b["model"].model_copy(update={"type": BlockType.BODY}), b["raw"])], budget, approximate_tokens
                )
                entry["table_id"] = f"{doc}:T{n}"
                entry["units"] = [{"start": u.spans[0].start, "end": u.spans[0].end, "text": u.text} for u in units]
                if fmt == "docx":
                    entry["cells"] = docx_cells(b["raw"])
            out.append(entry)
        (HERE / "work" / f"{doc}.json").write_text(
            json.dumps(
                {"doc": doc, "source": DOCS[doc], "format": fmt, "file": str(path), "blocks": out}, ensure_ascii=False
            )
            + "\n"
        )
        print(f"{doc}: {len(out)} blocks, {n} tables", flush=True)


if __name__ == "__main__":
    main()
