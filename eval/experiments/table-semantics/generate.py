"""Generate the Experiment 01 dataset: every table as Markdown, DOCX and PDF, its inventory and its representations.

Usage (from the repository root):

    uv run python eval/experiments/table-semantics/generate.py [--seed N] [--out DIR] [--no-yada] [--dpi 110]

Deterministic: the same seed gives byte-identical files (``dataset/SHA256SUMS`` lists them). ``--no-yada`` skips
YADA's own parsers (e.g. when the PDF layout model is not installed); the ``yada_*`` representations are then absent.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pymupdf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import catalogue  # noqa: E402
import inventory  # noqa: E402
import render_docx  # noqa: E402
import render_markdown  # noqa: E402
import render_pdf  # noqa: E402
import representations  # noqa: E402
from model import Table  # noqa: E402


def dump(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=False) + "\n", encoding="utf-8")


def table_json(table: Table) -> dict[str, Any]:
    """The logical table itself (the source of truth), for reference and for re-deriving anything."""

    def rows(rs: list[Any]) -> list[Any]:
        return [
            {
                "role": r.role,
                "cells": [
                    {
                        k: v
                        for k, v in {
                            "text": c.text,
                            "kind": c.kind,
                            "value": c.value,
                            "colspan": c.colspan if c.colspan > 1 else None,
                            "rowspan": c.rowspan if c.rowspan > 1 else None,
                            "notes": c.notes or None,
                        }.items()
                        if v is not None
                    }
                    for c in r.cells
                ],
            }
            for r in rs
        ]

    return {"id": table.id, "header_rows": rows(table.header_rows), "body_rows": rows(table.body_rows)}


def verify_claims(tables: list[Table]) -> None:
    """Check the pattern claims that facts state in words (trends that are true by construction, verified here)."""
    by = {t.id: t for t in tables}
    t3 = by["t03_hierarchical_quarters"]
    for row in t3.body_rows:
        v = [c.value for c in row.cells[1:9]]
        for y in (v[:4], v[4:]):
            assert y[3] == max(y) and y[0] == min(y), f"t03 seasonal claim fails: {y}"
    t7 = by["t07_wide_monthly_pm25"]
    for row in t7.body_rows:
        m = [c.value for c in row.cells[2:14]]
        winter = [x for x in (m[0], m[1], m[11]) if x is not None]
        summer = [x for x in (m[5], m[6], m[7]) if x is not None]
        assert min(winter) > max(summer), f"t07 seasonal claim fails: {m}"
    t10 = by["t10_survey_three_level_header"]
    q1 = [r.cells[-6].value for r in t10.body_rows[:-1]]
    q2 = [r.cells[-3].value for r in t10.body_rows[:-1]]
    assert q1[0] < q1[2] < q1[4] and q1[1] < q1[3] < q1[5], f"t10 Q1 age gradient fails: {q1}"
    assert q2[0] > q2[2] > q2[4] and q2[1] > q2[3] > q2[5], f"t10 Q2 age gradient fails: {q2}"
    t12 = by["t12_sparse_compatibility_matrix"]
    full = [r.cells[0].text for r in t12.body_rows if all(c.text for c in r.cells[1:])]
    assert full == ["CM-C"] and all(c.text == "Yes" for c in t12.body_rows[2].cells[1:]), f"t12 CM-C claim: {full}"
    t11 = by["t11_energy_time_series"]
    for name in ("Wind", "Solar"):
        row = next(r for r in t11.body_rows if r.cells[0].text == name)
        assert row.cells[-1].value > row.cells[1].value  # type: ignore[operator]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=catalogue.MASTER_SEED)
    ap.add_argument("--out", type=Path, default=HERE / "dataset")
    ap.add_argument("--no-yada", action="store_true", help="skip YADA's parsers (no yada_* representations)")
    ap.add_argument("--dpi", type=int, default=110, help="resolution of the page images")
    args = ap.parse_args()

    tables = catalogue.build_all(args.seed)
    verify_claims(tables)
    out: Path = args.out
    if out.exists():
        shutil.rmtree(out)
    for sub in ("documents/md", "documents/docx", "documents/pdf", "tables", "inventories", "representations"):
        (out / sub).mkdir(parents=True)
    extract = None
    if not args.no_yada:
        from yada_current import extract as _extract

        from yada.models import FileType

        extract = _extract

    summary = []
    for t in tables:
        print(f"{t.id} ...", flush=True)
        md = render_markdown.render(t).encode("utf-8")
        docx = render_docx.render(t)
        pdf, layout = render_pdf.render(t)
        (out / "documents/md" / f"{t.id}.md").write_bytes(md)
        (out / "documents/docx" / f"{t.id}.docx").write_bytes(docx)
        (out / "documents/pdf" / f"{t.id}.pdf").write_bytes(pdf)
        dump(out / "tables" / f"{t.id}.json", table_json(t))
        inv = inventory.build(t)
        dump(out / "inventories" / f"{t.id}.json", inv)

        yada: dict[str, Any] = {}
        rep_dir = out / "representations" / t.id
        rep_dir.mkdir()
        if extract is not None:
            for fmt, data, ft in (("md", md, FileType.MD), ("docx", docx, FileType.DOCX), ("pdf", pdf, FileType.PDF)):
                try:
                    yada[fmt] = extract(data, ft)
                except Exception as error:  # e.g. the PDF layout model is missing
                    print(f"  YADA {fmt} extraction unavailable: {error}", file=sys.stderr)
                    yada[fmt] = None
            dump(
                rep_dir / "yada_blocks.json",
                {
                    fmt: (None if v is None else {"provenance": v["provenance"], "blocks": v["blocks"]})
                    for fmt, v in yada.items()
                },
            )
        reps = representations.build(t, yada)
        manifest = []
        for rep in reps:
            name = f"{rep['id']}.{rep['ext']}"
            (rep_dir / name).write_text(rep["content"], encoding="utf-8")
            entry = {k: v for k, v in rep.items() if k not in ("content", "ext") and v is not None}
            entry["file"] = name
            entry["chars"] = len(rep["content"])
            entry["est_tokens"] = round(len(rep["content"]) / 4)
            manifest.append(entry)
        doc = pymupdf.open(stream=pdf, filetype="pdf")
        images = []
        for p in layout["table_pages"]:
            name = f"page_image.p{p + 1}.png"
            doc[p].get_pixmap(dpi=args.dpi).save(rep_dir / name)
            images.append(name)
        doc.close()
        manifest.append(
            {
                "id": "page_image",
                "files": images,
                "carries": representations.carries(
                    cells="yes",
                    column_headers="yes",
                    header_hierarchy="yes",
                    spans="yes",
                    row_structure="yes",
                    caption="partial",
                    footnotes="partial",
                    context="partial",
                    all_rows="yes",
                ),
                "note": f"PDF page(s) the table is on, rendered at {args.dpi} dpi, for vision models; caption, notes "
                "and context only as far as they are on those pages.",
            }
        )
        dump(rep_dir / "manifest.json", manifest)
        row = t.summary()
        row["pdf_pages"] = layout["page_count"]
        row["pdf_table_pages"] = [p + 1 for p in layout["table_pages"]]
        if extract is not None:
            row["yada_table_blocks"] = {f: (None if v is None else len(v["tables"])) for f, v in yada.items()}
        summary.append(row)
    dump(out / "dataset.json", {"seed": args.seed, "tables": summary})
    sums = []
    for path in sorted(p for p in out.rglob("*") if p.is_file() and p.name != "SHA256SUMS"):
        sums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(out)}")
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print(f"wrote {len(sums)} files to {out}")


if __name__ == "__main__":
    main()
