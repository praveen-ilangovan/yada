"""Prepare A1's inputs: table bodies, context and structure blocks, 150 dpi page images, deterministic baselines.

Writes ``inputs/<T>/`` (one folder per table; the whole ``inputs/`` folder is rebuilt, so run ``fidelity.py`` after
it) and ``inputs/<T>/manifest.json``: every arm as an ordered list of parts, each with its file, provenance, SHA-256
and token estimate. Deterministic; no model is called. Experiment 01's files are
read, never written.

Usage (from the repository root): ``uv run python eval/experiments/table-descriptor-a1/prepare.py``
"""

from __future__ import annotations

import math
import shutil
from pathlib import Path

import pymupdf
from common import DPI, EXP01, INPUTS, TABLES, dump, est_tokens, exp01_modules, load, sha256, tables

REPS = EXP01 / "dataset" / "representations"

# Arm -> (Experiment 01 representation file, provenance, label shown to the descriptor).
BODIES = {
    "I1": ("yada_pdf.txt", "observed: YADA's PDF extraction today", "TABLE (text extracted from the PDF)"),
    "I2": ("yada_md.md", "observed: YADA's Markdown extraction today", "TABLE (Markdown)"),
    "I3": ("html.bare.html", "ground truth (control): lossless HTML grid", "TABLE (HTML)"),
    "I4": ("cell_json.bare.txt", "ground truth (control): cell-level JSON", "TABLE (JSON, one entry per cell)"),
    "I5": ("yada_docx.xml", "observed: YADA's DOCX extraction today", "TABLE (Word document XML)"),
}
IMAGE_LABEL = "TABLE: shown in the attached page image(s), in page order"
STRUCTURE_LABEL = "STRUCTURE OF THE TABLE (determined separately from the document; supplied facts)"
ARMS = {
    "I1": ["context", "I1"],
    "I2": ["context", "I2"],
    "I3": ["context", "I3"],
    "I4": ["context", "I4"],
    "I5": ["context", "I5"],
    "I6": ["context", "image"],
    "I7": ["context", "image", "I1:also"],
    "I8": ["context", "image", "structure"],
    "I9": ["context", "I1", "structure"],
}


def context_block(t) -> str:
    _, _, rep = exp01_modules()
    return rep.context_block(t) + "\n\n" + rep.caption_block(t)


def structure_block(t) -> str:
    """Ground-truth structural facts only: counts, header rows and paths, row roles, merged cells. No units or roles."""
    hgrid, bgrid = t.header_grid(), t.body_grid()
    paths = t.header_paths()
    lines = [
        f"Body rows: {len(t.body_rows)}",
        f"Columns: {t.n_cols}",
        f"Header rows: {len(t.header_rows)} (column headers across the top)",
        f"Row-label columns: {t.stub_count} (the first {'column' if t.stub_count == 1 else f'{t.stub_count} columns'})",
        "Column header paths (top level first):",
    ]
    lines += [f"  {i + 1}. {' > '.join(p) if p else '(blank)'}" for i, p in enumerate(paths)]
    spans = [
        (c, r, k)
        for r, row in enumerate(hgrid)
        for k, (c, anchor, _, _) in enumerate(row)
        if anchor and c.colspan * c.rowspan > 1
    ]
    if spans:
        lines.append("Header cells spanning several positions:")
        for c, row_index, k in spans:
            lines.append(
                f'  "{c.text}": header row {row_index + 1}, spans {c.colspan} column(s) and {c.rowspan} header '
                f"row(s), from column {k + 1}"
            )
    roles = [(row.role, row.cells[0].text) for row in t.body_rows if row.role != "body"]
    lines.append(
        "Group, subtotal and total rows: "
        + ("; ".join(f'{role} row "{text}"' for role, text in roles) if roles else "none")
    )
    merged = []
    for r, row in enumerate(bgrid):
        for k, (c, anchor, _, _) in enumerate(row):
            if anchor and c.colspan * c.rowspan > 1:
                rows = [t.row_paths()[i][-1] if t.row_paths()[i] else f"row {i + 1}" for i in range(r, r + c.rowspan)]
                cols = [" > ".join(paths[j]) for j in range(k, k + c.colspan)]
                merged.append(f'  "{c.display}": covers rows {", ".join(rows)} in column(s) {"; ".join(cols)}')
    lines.append("Merged body cells:" if merged else "Merged body cells: none")
    lines += merged
    return "\n".join(lines)


def baselines(t) -> dict[str, str]:
    """B1-B4: deterministic texts, no model. B4 follows Docling's default 'row header, column header = value' form."""
    exp01_modules()
    from render_markdown import notes_lines

    cap = t.caption or "(no caption)"
    paths = t.header_paths()
    headers = "Columns: " + "; ".join(" > ".join(p) for p in paths)
    notes = "\n".join(notes_lines(t))
    lines = []
    stubs = t.stub_count
    for row in t.body_grid():
        label = ", ".join(c.display for c, _, _, _ in row[:stubs] if c.display)
        for k in range(stubs, t.n_cols):
            cell = row[k][0]
            if cell.display:
                lines.append(f"{label}, {' > '.join(paths[k])} = {cell.display}")
    return {
        "B1": cap,
        "B2": f"{cap}\n{headers}",
        "B3": f"{cap}\n{headers}\n{notes}".rstrip(),
        "B4": f"{cap}\n" + "\n".join(lines) + (f"\n{notes}" if notes else ""),
    }


def main() -> None:
    ts = tables()
    dataset = {d["id"]: d for d in load(EXP01 / "dataset" / "dataset.json")["tables"]}
    if INPUTS.exists():
        shutil.rmtree(INPUTS)
    for short, t in ts.items():
        out = INPUTS / short
        out.mkdir(parents=True)
        files: dict[str, dict] = {}

        def put(
            name: str, text: str, provenance: str, label: str | None = None, out: Path = out, files: dict = files
        ) -> None:
            (out / name).write_text(text, encoding="utf-8")
            files[name] = {
                "provenance": provenance,
                "sha256": sha256(text),
                "chars": len(text),
                "est_tokens": est_tokens(text),
            }
            if label:
                files[name]["label"] = label

        put(
            "context.txt",
            context_block(t),
            "ground truth: heading, caption or 'no caption', notes, paragraphs (identical in every arm)",
        )
        put(
            "structure.txt",
            structure_block(t),
            "ground truth: structural facts only (counts, header rows and paths, row roles, merged cells)",
            STRUCTURE_LABEL,
        )
        for arm, (src, prov, label) in BODIES.items():
            raw = (REPS / TABLES[short] / src).read_bytes()
            put(
                f"{arm}.body{src[src.index('.') :]}",
                raw.decode("utf-8"),
                f"{prov}; copied from Experiment 01 {src} (sha256 {sha256(raw)[:12]})",
                label,
            )

        pdf_path = EXP01 / "dataset" / "documents" / "pdf" / f"{TABLES[short]}.pdf"
        pages = dataset[TABLES[short]]["pdf_table_pages"]
        doc = pymupdf.open(pdf_path)
        images, page_text = [], []
        for p in pages:
            pix = doc[p - 1].get_pixmap(dpi=DPI)
            name = f"page{p}.png"
            pix.save(out / name)
            data = (out / name).read_bytes()
            # Estimate only: Qwen-style vision encoders use 28x28-pixel patches; Ollama may resize.
            # Real counts at run time.
            files[name] = {
                "provenance": f"observed (rendered document): PDF page {p} at {DPI} dpi with PyMuPDF "
                f"{pymupdf.__version__}",
                "sha256": sha256(data),
                "pixels": [pix.width, pix.height],
                "est_tokens": math.ceil(pix.width / 28) * math.ceil(pix.height / 28),
            }
            images.append(name)
            page_text.append(f"--- page {p} ---\n" + doc[p - 1].get_text())
        put(
            "pages.text.txt",
            "\n".join(page_text),
            "judge aid only, never shown to the descriptor: the PDF text layer of the rendered pages (what the image "
            "shows, not what the model could read)",
        )

        for b, text in baselines(t).items():
            put(f"{b}.txt", text, "deterministic baseline (no model)")

        arms = {}
        for arm, parts in ARMS.items():
            seq = []
            for part in parts:
                if part == "context":
                    seq.append({"kind": "context", "file": "context.txt"})
                elif part == "image":
                    seq.append({"kind": "images", "files": images, "label": IMAGE_LABEL})
                elif part == "structure":
                    seq.append({"kind": "structure", "file": "structure.txt", "label": STRUCTURE_LABEL})
                else:
                    a = part.split(":")[0]
                    name = next(n for n in files if n.startswith(f"{a}.body"))
                    label = (
                        files[name]["label"]
                        if not part.endswith(":also")
                        else "TEXT EXTRACTED FROM THE SAME TABLE'S PDF"
                    )
                    seq.append({"kind": "body", "file": name, "label": label})
            est = sum(
                sum(files[f]["est_tokens"] for f in s["files"]) if "files" in s else files[s["file"]]["est_tokens"]
                for s in seq
            )
            arms[arm] = {"parts": seq, "est_tokens": est}
        dump(
            out / "manifest.json",
            {
                "table": TABLES[short],
                "short": short,
                "dpi": DPI,
                "pdf_pages": pages,
                "files": files,
                "arms": arms,
                "baselines": [f"{b}.txt" for b in ("B1", "B2", "B3", "B4")],
            },
        )
        print(short, {a: v["est_tokens"] for a, v in arms.items()})


if __name__ == "__main__":
    main()
