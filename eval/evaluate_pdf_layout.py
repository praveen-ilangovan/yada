"""Evaluate PDF layout detection (PP-DocLayoutV3) over the PDF corpus.

For every PDF in ``eval/corpus/pdf`` and, when present, ``eval/corpus/pdf-local``, runs
``PdfLayoutDetector`` with ``PPDocLayoutV3`` once, then:

1. compares every page's regions with the ``yada_research`` artefacts (PaddleX ``vl`` runs
   under ``scratch/paddleocr``), when that repository is available;
2. checks the result against ``eval/baselines/pdf-layout.json`` (exit status 1 on any
   difference; ``--update`` records it after a deliberate change);
3. writes ``eval/reports/pdf-layout-inspection.md`` and a region listing per document in
   ``eval/reports/pdf-layout/``.

The report also measures how PyMuPDF's source text falls inside or outside the regions. That
association is computed here for inspection only; the layout output itself never uses text.

Needs the ``layout`` extra and the model weights:
    uv run --extra layout python eval/evaluate_pdf_layout.py [--update]
"""

import argparse
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from yada.providers.parsers.pdf import PdfSource, PdfSourceExtractor
from yada.providers.parsers.pdf.layout import LayoutRegion, PdfLayout, PdfLayoutDetector, PPDocLayoutV3, model_directory
from yada.settings import Settings

EVAL = Path(__file__).resolve().parent
CORPORA = [EVAL / "corpus" / "pdf", EVAL / "corpus" / "pdf-local"]
BASELINE = EVAL / "baselines" / "pdf-layout.json"
REPORTS = EVAL / "reports"
LISTINGS = REPORTS / "pdf-layout"
RESEARCH = Path.home() / "playground/yada_research/scratch/paddleocr"
LOW_SCORE = 0.5
EXAMPLES = 3


def corpus() -> list[tuple[str, str, str, Path]]:
    """``(baseline key, research file name, title, path)`` for every PDF in the corpus manifests."""
    documents = []
    for directory in CORPORA:
        manifest = directory / "manifest.json"
        if manifest.exists():
            for entry in json.loads(manifest.read_text()):
                research_name = entry.get("research_filename", entry["filename"])
                path = directory / "files" / entry["filename"]
                documents.append((f"{directory.name}/{entry['filename']}", research_name, entry["title"], path))
    return documents


def research_pages() -> dict[str, dict[int, Path]]:
    """Research region files by source file name and 1-based page, from 2x ``vl`` runs."""
    pages: dict[str, dict[int, Path]] = defaultdict(dict)
    if not RESEARCH.exists():
        return pages
    for manifest_path in sorted(RESEARCH.glob("**/manifest.json")):
        run = manifest_path.parent
        if not (run / "vl").is_dir() or not (run / "vl.meta.json").exists():
            continue
        manifest = json.loads(manifest_path.read_text())
        settings = json.loads((run / "vl.meta.json").read_text())["settings"]
        if manifest.get("zoom") != 2.0 or settings["threshold"] != 0.3 or settings["layout_nms"] is not True:
            continue
        for page in manifest["pages"]:
            result = run / "vl" / f"p{page['page']:04d}.json"
            if result.exists():
                pages[manifest["source"]].setdefault(page["page"], result)
    return pages


def compare_with_research(layout: PdfLayout, files: dict[int, Path]) -> tuple[int, int, list[str]]:
    """``(pages compared, pages identical, first differences)``; boxes compared as whole pixels."""
    compared = identical = 0
    notes: list[str] = []
    for page in layout.pages:
        path = files.get(page.number + 1)
        if path is None:
            continue
        compared += 1
        theirs = [
            (box["cls_id"], box["label"], round(box["score"], 5), [round(v) for v in box["coordinate"]], box["order"])
            for box in json.loads(path.read_text())["boxes"]
        ]
        ours = [
            (r.class_id, r.label, round(r.score, 5), [round(v) for v in r.image_bbox], r.order) for r in page.regions
        ]
        if ours == theirs:
            identical += 1
        elif len(notes) < EXAMPLES:
            notes.append(f"p.{page.number + 1}: {len(ours)} regions vs research {len(theirs)}")
    return compared, identical, notes


def summary(layout: PdfLayout) -> dict[str, Any]:
    regions = [region for page in layout.pages for region in page.regions]
    content = [
        [r.page, r.index, r.class_id, r.label, round(r.score, 4), r.order, [round(v, 1) for v in r.image_bbox]]
        for r in regions
    ]
    return {
        "sha256": layout.sha256,
        "model": f"{layout.model.name}@{layout.model.revision}",
        "runtime": layout.model.runtime,
        "pages": len(layout.pages),
        "regions": len(regions),
        "labels": dict(sorted(Counter(r.label for r in regions).items())),
        "fingerprint": hashlib.sha256(json.dumps(content, separators=(",", ":")).encode()).hexdigest(),
    }


def inside(point: tuple[float, float], region: LayoutRegion) -> bool:
    x, y = point
    x0, y0, x1, y1 = region.bbox
    return x0 <= x <= x1 and y0 <= y <= y1


def iou(a: LayoutRegion, b: LayoutRegion) -> float:
    x0, y0 = max(a.bbox[0], b.bbox[0]), max(a.bbox[1], b.bbox[1])
    x1, y1 = min(a.bbox[2], b.bbox[2]), min(a.bbox[3], b.bbox[3])
    overlap = max(0.0, x1 - x0) * max(0.0, y1 - y0)

    def area(r: LayoutRegion) -> float:
        return (r.bbox[2] - r.bbox[0]) * (r.bbox[3] - r.bbox[1])

    union = area(a) + area(b) - overlap
    return overlap / union if union else 0.0


def excerpt(text: str, width: int = 60) -> str:
    text = " ".join(text.split()).replace("`", "'").replace("|", "\\|")
    return f"“{text[:width]}{'…' if len(text) > width else ''}”" if text else ""


def inspect(name: str, title: str, layout: PdfLayout, source: PdfSource, observations: dict[str, Any]) -> None:
    """Collect report observations, and write the document's region listing."""
    spans_by_page: dict[int, list[tuple[tuple[float, float], str, int]]] = defaultdict(list)
    for block in source.blocks:
        for line in block.lines:
            for span in line.spans:
                x0, y0, x1, y1 = span.bbox
                spans_by_page[block.page].append((((x0 + x1) / 2, (y0 + y1) / 2), span.text, span.chars))
    outside = total = 0
    listing = [f"# {name}: layout regions", "", f"*{title}*.", "",
               "Each line: `#index (reading order) label score [x0, y0, x1, y1]` in PDF points, then the source text",
               "whose span centres lie in the region (for inspection only).", ""]  # fmt: skip
    for page in layout.pages:
        spans = spans_by_page[page.number]
        for centre, _, chars in spans:
            total += chars
            if not any(inside(centre, region) for region in page.regions):
                outside += chars
        if not page.regions:
            observations["empty_pages"][name].append(page.number + 1)
        listing += [f"## Page {page.number + 1}", "", f"{len(page.regions)} region(s).", ""]
        if page.regions:
            listing.append("```text")
        for region in page.regions:
            text = " ".join(t.strip() for centre, t, _ in spans if inside(centre, region))
            box = ", ".join(f"{v:.0f}" for v in region.bbox)
            order = "-" if region.order is None else str(region.order)
            listing.append(
                f"#{region.index:<3} ({order:>3}) {region.label:<18} {region.score:.2f} [{box}] {excerpt(text)}"
            )
            observations["labels"][region.label][name] += 1
            if region.score < LOW_SCORE:
                observations["low"][name].append((page.number + 1, region))
            if not text.strip():
                observations["no_text"][region.label] += 1
        for i, a in enumerate(page.regions):
            for b in page.regions[i + 1 :]:
                if iou(a, b) >= 0.5:
                    observations["overlaps"][name].append((page.number + 1, a, b))
        if page.regions:
            listing += ["```", ""]
    observations["outside"][name] = (outside, total)
    (LISTINGS / f"{name}.md").write_text("\n".join(listing) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--update", action="store_true", help="rewrite the baseline from this run")
    arguments = parser.parse_args()

    baseline = json.loads(BASELINE.read_text()) if BASELINE.exists() else {}
    research = research_pages()
    started = time.perf_counter()
    model = PPDocLayoutV3(model_directory(Settings()))
    load_seconds = time.perf_counter() - started
    detector = PdfLayoutDetector(model)
    LISTINGS.mkdir(parents=True, exist_ok=True)

    observations: dict[str, Any] = {
        "labels": defaultdict(Counter), "low": defaultdict(list), "overlaps": defaultdict(list),
        "empty_pages": defaultdict(list), "no_text": Counter(), "outside": {},
    }  # fmt: skip
    recorded: dict[str, Any] = {}
    rows: list[str] = []
    failed = 0
    for key, research_name, title, path in corpus():
        name = research_name.removesuffix(".pdf")
        if not path.exists():
            print(f"skipped  {key} (not available locally)")
            if key in baseline:
                recorded[key] = baseline[key]
            continue
        started = time.perf_counter()
        with path.open("rb") as file:
            layout = detector.detect(file)
        seconds = time.perf_counter() - started
        with path.open("rb") as file:
            source = PdfSourceExtractor().extract(file)
        actual = summary(layout)
        recorded[key] = actual
        compared, identical, notes = compare_with_research(layout, research.get(research_name, {}))
        expected = baseline.get(key)
        status = "recorded" if arguments.update else "ok" if expected == actual else "FAILED"
        failed += status == "FAILED"
        print(f"{status:8} {key} ({actual['regions']:,} regions, {seconds / max(1, len(layout.pages)):.2f} s/page, "
              f"research {identical}/{compared} pages identical)")  # fmt: skip
        if status == "FAILED":
            print("         " + ("not in the baseline" if expected is None else "differs from the baseline"))
        inspect(name, title, layout, source, observations)
        regions = actual["regions"]
        low = len(observations["low"][name])
        research_cell = f"{identical}/{compared}" if compared else "n/a"
        if notes:
            research_cell += " (" + "; ".join(notes) + ")"
        rows.append(
            f"| {name}{' (local)' if 'pdf-local' in key else ''} | {len(layout.pages)} | {regions:,} | "
            f"{regions / max(1, len(layout.pages)):.1f} | {low} | {len(observations['empty_pages'][name])} | "
            f"{seconds / max(1, len(layout.pages)):.2f} | {research_cell} | {status} |"
        )

    write_report(rows, observations, model.info.runtime, load_seconds)
    if arguments.update:
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps(recorded, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {BASELINE}")
        return 0
    print(f"{failed} documents differ from the baseline" if failed else "all documents match the baseline")
    return 1 if failed else 0


def write_report(rows: list[str], observations: dict[str, Any], runtime: dict[str, str], load_seconds: float) -> None:
    documents = [row.split("|")[1].strip().removesuffix(" (local)") for row in rows]
    labels = sorted(observations["labels"], key=lambda label: -sum(observations["labels"][label].values()))
    report = [
        "# PDF layout detection: corpus evaluation",
        "",
        "Generated by `eval/evaluate_pdf_layout.py`: PP-DocLayoutV3 at revision `241f8bdf`, the frozen settings,",
        f"pages rendered at 2x. Runtime: {', '.join(f'{k} {v}' for k, v in runtime.items())}, CPU; "
        f"model loaded in {load_seconds:.1f} s.",
        "Region listings per document are in [`pdf-layout/`](pdf-layout/).",
        "",
        "## Summary",
        "",
        "| Document | Pages | Regions | Per page | Score < 0.5 | Pages without regions | s/page | Research "
        "| Baseline |",
        "|---|---:|---:|---:|---:|---:|---:|---|---|",
        *rows,
        "",
        "*Research* counts pages whose regions are identical to the `yada_research` PaddleX output (class, label,",
        "score to 5 decimals, box in whole pixels, reading order).",
        "",
        "## Labels",
        "",
        "| Label | " + " | ".join(documents) + " | Total | Without source text |",
        "|---|" + "---:|" * (len(documents) + 2),
    ]
    for label in labels:
        counts = observations["labels"][label]
        report.append(
            f"| {label} | " + " | ".join(str(counts.get(d, 0)) for d in documents)
            + f" | {sum(counts.values()):,} | {observations['no_text'][label]:,} |"
        )  # fmt: skip
    report += [
        "",
        "*Without source text*: regions containing no PyMuPDF span centre (pictures, charts, or text painted",
        "in images).",
        "",
        "## Observations",
        "",
        "### Source text outside every region",
        "",
        "Characters of PyMuPDF spans whose centre lies in no region. Later stages must still keep this text.",
        "",
    ]
    for name, (outside, total) in observations["outside"].items():
        report.append(f"- **{name}**: {outside:,} of {total:,} characters ({outside / max(1, total):.1%})")
    for title, key, describe in (
        ("Low-confidence regions (score < 0.5)", "low", lambda p, r: f"p.{p} #{r.index} {r.label} {r.score:.2f}"),
        (
            "Strongly overlapping regions (IoU ≥ 0.5)",
            "overlaps",
            lambda p, a, b: f"p.{p} #{a.index} {a.label} / #{b.index} {b.label}",
        ),
    ):
        total = sum(len(items) for items in observations[key].values())
        report += ["", f"### {title}: {total:,}", ""]
        for name, items in observations[key].items():
            if items:
                shown = "; ".join(describe(*item) for item in items[:EXAMPLES])
                report.append(f"- **{name}**: {len(items):,} (e.g. {shown})")
    empty = {name: pages for name, pages in observations["empty_pages"].items() if pages}
    report += ["", f"### Pages without regions: {sum(len(p) for p in empty.values())}", ""]
    report += [f"- **{name}**: pages {', '.join(map(str, pages[:20]))}" for name, pages in empty.items()]
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "pdf-layout-inspection.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"wrote {REPORTS / 'pdf-layout-inspection.md'}")


if __name__ == "__main__":
    sys.exit(main())
