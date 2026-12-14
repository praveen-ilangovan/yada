"""Section association of the eight BERT tables: read-only trace over the Raw library (run-001) and the saved records.

For each table block: its physical place in the PDF (page, region, column), its index in YADA's reading order (the
block tree walked depth-first by position, as ``DocumentService.walk`` does), its parent section and the section path
YADA stores on its unit, the section headings around it in reading order and on the page, every body block that
mentions it ("Table N") with that block's section and place, and the section context given to the descriptor model.
Writes ``trace.json``. Nothing is changed; no model is called.

Usage (from the repository root): uv run python eval/experiments/table-raw-baseline/audit/sections/trace.py
"""

import json
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASELINE = HERE.parents[1]
RUN = BASELINE / "runs" / "bert" / "run-001"
DB = RUN / "libraries" / "raw" / "yada.db"
V11 = BASELINE.parent / "table-descriptor-a1" / "runs" / "validation-011" / "inputs"
DESCRIPTOR = {
    1: V11 / "BT1",
    2: V11 / "BT2",
    3: V11 / "BT3",
    4: BASELINE / "descriptor" / "T4",
    5: BASELINE / "descriptor" / "T5",
    6: V11 / "BT6",
    7: BASELINE / "descriptor" / "T7",
    8: V11 / "BT8",
}


def main() -> None:
    sys.path.insert(0, str(BASELINE))
    import run

    from yada.ids import DocumentId
    from yada.models import BlockType
    from yada.projection import PROJECTED, create_text_projector
    from yada.services.document_service import create_document_service

    settings = run.settings_for(RUN / "libraries" / "raw")
    documents = create_document_service(settings)
    connection = sqlite3.connect(DB)
    (document_id,) = connection.execute("SELECT id FROM documents").fetchone()
    page_width = None
    flat = []
    projector = create_text_projector(documents.get_document(DocumentId(document_id)).file_type)
    for block, content in documents.walk_content(DocumentId(document_id), PROJECTED | {BlockType.TABLE}):
        loc = block.source_location or {}
        text = ""
        if content.data is not None:
            text = (
                projector.project(block, content)
                if block.type in PROJECTED
                else (content.data.decode() if isinstance(content.data, bytes) else content.data)
            )
        flat.append(
            {
                "index": len(flat),
                "id": block.id,
                "type": block.type.value,
                "parent": block.parent_id,
                "page": loc.get("start_page"),
                "end_page": loc.get("end_page"),
                "regions": loc.get("regions"),
                "text": text,
            }
        )
    by_id = {b["id"]: b for b in flat}
    xs = [r[3] for b in flat for r in (b["regions"] or [])]
    page_width = max(xs) if xs else None

    def column(region) -> str:
        _, x0, _, x1, _ = region
        if x1 - x0 > 0.6 * page_width:
            return "full width"
        return "left" if x0 < page_width / 2 - 20 else "right"

    def path(block_id: str) -> list[str]:
        out, b = [], by_id[block_id]
        while b["parent"] is not None:
            b = by_id[b["parent"]]
            if b["type"] == "section":
                out.insert(0, b["text"].strip())
        return out

    def place(b) -> str:
        r = (b["regions"] or [None])[0]
        return f"p.{b['page'] + 1} {column(r)} y={r[2]:.0f}-{r[4]:.0f}" if r else f"p.{(b['page'] or 0) + 1}"

    sections = [b for b in flat if b["type"] == "section"]
    tables = [b for b in flat if b["type"] == "table"]
    run001 = json.loads((RUN / "run.json").read_text())
    unit_sections = {t["block_id"]: t["section_ids"] for t in run001["libraries"]["raw"]["tables"]}
    out = {"page_width": page_width, "tables": {}}
    for n, t in enumerate(tables, 1):
        before = [s for s in sections if s["index"] < t["index"]]
        after = [s for s in sections if s["index"] > t["index"]]
        on_page = [s for s in sections if s["page"] == t["page"]]
        mention = re.compile(rf"\bTable\s*{n}\b")
        mentions = [
            {"index": b["index"], "place": place(b), "section": " > ".join(path(b["id"])[1:]), "text": b["text"][:200]}
            for b in flat
            if b["type"] == "body" and mention.search(b["text"])
        ]
        rec = json.loads((DESCRIPTOR[n] / "record.json").read_text())
        context = re.search(r"^Section: (.*)$", rec["prompt"], flags=re.M).group(1)
        out["tables"][f"T{n}"] = {
            "block_id": t["id"],
            "reading_order_index": t["index"],
            "of_blocks": len(flat),
            "place": place(t),
            "regions": t["regions"],
            "caption_inside_block": t["text"].strip().splitlines()[-1][:120],
            "parent": by_id[t["parent"]]["type"] + ": " + by_id[t["parent"]]["text"].strip() if t["parent"] else None,
            "section_path": path(t["id"])[1:],
            "unit_section_path": [by_id[s]["text"].strip() for s in unit_sections[t["id"]]][1:],
            "previous_heading_in_order": {
                "text": before[-1]["text"].strip(),
                "index": before[-1]["index"],
                "place": place(before[-1]),
            }
            if before
            else None,
            "next_heading_in_order": {
                "text": after[0]["text"].strip(),
                "index": after[0]["index"],
                "place": place(after[0]),
            }
            if after
            else None,
            "headings_on_page": [{"text": s["text"].strip(), "index": s["index"], "place": place(s)} for s in on_page],
            "neighbours_in_order": [
                {"index": b["index"], "type": b["type"], "place": place(b), "text": b["text"].strip()[:90]}
                for b in flat[max(0, t["index"] - 3) : t["index"] + 4]
                if b["index"] != t["index"]
            ],
            "mentioned_by": mentions,
            "descriptor_context_section": context,
        }
    (HERE / "trace.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for k, v in out["tables"].items():
        print(
            f"{k}: {v['place']} | order {v['reading_order_index']} | YADA: {' > '.join(v['section_path'])} | "
            f"mentioned in: {[m['section'] for m in v['mentioned_by']]}"
        )


if __name__ == "__main__":
    main()
