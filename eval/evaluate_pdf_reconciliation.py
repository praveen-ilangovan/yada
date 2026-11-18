"""Evaluate PDF reconciliation (MERGE / SPLIT / KEEP tagging and composites) over the PDF corpus.

For every PDF in ``eval/corpus/pdf`` and, when present, ``eval/corpus/pdf-local``: extracts the
source with ``PdfSourceExtractor``, detects regions with PP-DocLayoutV3, reconciles, and then

1. checks reconciliation's guarantees (``reconciliation_failures``);
2. compares the tagged and final blocks, field by field, with the approved research output
   (``yada_research/scratch/native-mupdf/out_nm11/<doc>/layout``), when that repository is
   available;
3. checks the result against ``eval/baselines/pdf-reconciliation.json`` (exit status 1 on any
   difference; ``--update`` records it after a deliberate change);
4. writes ``eval/reports/pdf-reconciliation.md``.

``--research-regions`` uses the research's stored PP-DocLayoutV3 predictions instead of running
the model: a quick check of the reconciliation rules alone (seconds instead of about 20 minutes).

    uv run --extra layout python eval/evaluate_pdf_reconciliation.py [--update]
    uv run python eval/evaluate_pdf_reconciliation.py --research-regions
"""

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from yada.providers.parsers.pdf import PdfSource, PdfSourceExtractor
from yada.providers.parsers.pdf.layout import LayoutModelInfo, LayoutPage, LayoutRegion, PdfLayout
from yada.providers.parsers.pdf.reconciliation import (
    CompositeBlock,
    Flag,
    ReconciledLayout,
    SourcePart,
    TaggedBlock,
    reconcile,
    reconciliation_failures,
    region_id,
)

EVAL = Path(__file__).resolve().parent
CORPORA = [EVAL / "corpus" / "pdf", EVAL / "corpus" / "pdf-local"]
BASELINE = EVAL / "baselines" / "pdf-reconciliation.json"
REPORT = EVAL / "reports" / "pdf-reconciliation.md"
RESEARCH = Path.home() / "playground/yada_research/scratch"
APPROVED = RESEARCH / "native-mupdf/out_nm11"
# where the research kept each document's page index (pages_index.json), relative to RESEARCH
PREDICTIONS = {"ia-drawings1861": "paddleocr/out_pp17/root"}
EXAMPLES = 5


def corpus() -> list[tuple[str, str, Path]]:
    """``(baseline key, research document name, path)`` for every PDF in the corpus manifests."""
    documents = []
    for directory in CORPORA:
        manifest = directory / "manifest.json"
        if manifest.exists():
            for entry in json.loads(manifest.read_text()):
                name = entry.get("research_filename", entry["filename"]).removesuffix(".pdf")
                documents.append(
                    (f"{directory.name}/{entry['filename']}", name, directory / "files" / entry["filename"])
                )
    return documents


# ---- the research's JSON shape, for a field-by-field comparison ----


def _region(region: LayoutRegion) -> dict[str, Any]:
    return {
        "id": region_id(region),
        "label": region.label,
        "score": round(region.score, 4),
        "bbox": [round(v, 2) for v in region.bbox],
        "model_order": region.order,
    }


def _flag(flag: Flag) -> dict[str, Any]:
    return {"kind": flag.kind, **flag.details}


def _source(part: SourcePart) -> dict[str, Any]:
    record: dict[str, Any] = {
        "block": part.block,
        "page": part.page + 1,
        "native_block": part.page_block,
        "lines": part.lines,
        "source_offsets": part.source_offsets,
        "reading_order": part.reading_order,
        "bbox": part.bbox,
        "offsets": part.offsets,
    }
    if part.tagged_block is not None:
        record |= {"tagged_block": part.tagged_block, "member_offsets": part.member_offsets}
    return record


def _tagged(t: TaggedBlock) -> dict[str, Any]:
    return {
        "id": t.id,
        "position": t.position,
        "type": t.type,
        "text": t.text,
        "page": t.page + 1,
        "bbox": t.bbox,
        "region": _region(t.region) if t.region else None,
        "reading_order": t.reading_order,
        "sources": [_source(s) for s in t.sources],
        "ambiguity": [_flag(f) for f in t.flags],
    }


def _composite(c: CompositeBlock) -> dict[str, Any]:
    return {
        "id": c.id,
        "position": c.position,
        "type": c.type,
        "text": c.text,
        "page": c.page + 1,
        "bbox": c.bbox,
        "region": None,
        "reading_order": c.reading_order,
        "sources": [_source(s) for s in c.sources],
        "ambiguity": [_flag(f) for f in c.flags],
        "members": [
            {
                "tagged_block": m.tagged_block,
                "type": m.type,
                "region": m.region,
                "role": m.role,
                "reading_order": m.reading_order,
                "text_offsets": m.text_offsets,
                "ambiguity": [_flag(f) for f in m.flags],
            }
            for m in c.members
        ],
        "metadata": {
            "layout_regions": [
                {**_region(r.region), "role": r.role, "tagged_blocks": r.tagged_blocks} for r in c.regions
            ],
            "caption": c.caption,
            "caption_region": c.caption_region,
            "caption_tagged_blocks": c.caption_tagged_blocks,
            "caption_decision": c.caption_decision,
            "visual_description": None,
            "crop": {"pdf_page_1based": c.page + 1, "bbox_pt": c.bbox},
            "links": c.links,
        },
    }


def research_shape(result: ReconciledLayout) -> dict[str, Any]:
    """The parts of the research's tagged and final JSON that reconciliation produces."""
    tagged = {
        "splits": [
            {
                "block": s.block,
                "fragments": [
                    {"lines": f.lines, "region": f.region, "offsets": f.offsets}
                    | ({"separator_after": f.separator_after} if f.separator_after is not None else {})
                    for f in s.fragments
                ],
            }
            for s in result.tagged.splits
        ],
        "unmatched_regions": [{**_region(r), "page": r.page + 1} for r in result.tagged.unmatched_regions],
        "tagged_blocks": [_tagged(t) for t in result.tagged.blocks],
    }
    final = {
        "caption_conventions": result.caption_conventions,
        "caption_decisions": list(result.caption_decisions),
        "unresolved": result.unresolved,
        "blocks": [_composite(b) if isinstance(b, CompositeBlock) else _tagged(b) for b in result.blocks],
    }
    shaped: dict[str, Any] = json.loads(json.dumps({"tagged": tagged, "final": final}, ensure_ascii=False))
    return shaped


def compare_with_research(ours: dict[str, Any], name: str) -> tuple[bool, list[str]] | None:
    """``(identical, first differences)``, or None when the approved output is not available."""
    directory = APPROVED / name / "layout"
    if not directory.exists():
        return None
    tagged = json.loads((directory / f"{name}-tagged-blocks.json").read_text())
    final = json.loads((directory / f"{name}-final-blocks.json").read_text())
    unresolved = {k: v for k, v in final["unresolved"].items() if k != "notes"}  # notes: hand-written, ACL only
    theirs = {
        "tagged": {k: tagged[k] for k in ("splits", "unmatched_regions", "tagged_blocks")},
        "final": {
            "caption_conventions": final["caption_conventions"],
            "caption_decisions": final["caption_decisions"],
            "unresolved": unresolved,
            "blocks": final["blocks"],
        },
    }
    differences: list[str] = []
    for stage in ("tagged", "final"):
        for key, expected in theirs[stage].items():
            actual = ours[stage][key]
            if actual == expected:
                continue
            if isinstance(expected, list) and isinstance(actual, list):
                if len(actual) != len(expected):
                    differences.append(f"{stage}.{key}: {len(actual)} items, research {len(expected)}")
                for i, (a, e) in enumerate(zip(actual, expected, strict=False)):
                    if a != e:
                        fields = (
                            sorted(k for k in set(a) | set(e) if a.get(k) != e.get(k)) if isinstance(a, dict) else []
                        )
                        differences.append(
                            f"{stage}.{key}[{i}] ({e.get('id', i) if isinstance(e, dict) else i}): {fields}"
                        )
                        if len(differences) >= EXAMPLES:
                            break
            else:
                differences.append(f"{stage}.{key} differs")
    return not differences, differences[:EXAMPLES]


# ---- layouts ----


def research_layout(name: str, source: PdfSource) -> PdfLayout:
    """The research's stored PP-DocLayoutV3 predictions for the document, as a ``PdfLayout``."""
    root = RESEARCH / PREDICTIONS.get(name, ".")
    index = json.loads((root / "paddleocr/out_pp2" / name / "pages_index.json").read_text())["pages"]
    pages = []
    for page in source.pages:
        entry = index[str(page.number + 1)]
        if entry["source_sha256"] != source.sha256:
            raise ValueError(f"{name}: the research predictions were made on a different PDF")
        zoom = entry["zoom"]
        boxes = json.loads((RESEARCH / entry["file"]).read_text())["boxes"]  # the staging root's links are stale
        regions = tuple(
            LayoutRegion(
                page=page.number,
                index=i,
                label=box["label"],
                class_id=box["cls_id"],
                score=box["score"],
                order=box.get("order"),
                bbox=tuple(float(v) / zoom for v in box["coordinate"]),  # type: ignore[arg-type]
                image_bbox=tuple(float(v) for v in box["coordinate"]),  # type: ignore[arg-type]
            )
            for i, box in enumerate(boxes)
        )
        pages.append(LayoutPage(page.number, page.width, page.height, page.rotation, 0, 0, regions))
    model = LayoutModelInfo("research predictions", "out_pp2", {}, {})
    return PdfLayout(source.sha256, model, 2.0, "research", tuple(pages))


def model_detector() -> Any:
    from yada.providers.parsers.pdf.layout import PdfLayoutDetector, PPDocLayoutV3, model_directory
    from yada.settings import Settings

    return PdfLayoutDetector(PPDocLayoutV3(model_directory(Settings())))


# ---- measurements ----


def measure(source: PdfSource, result: ReconciledLayout) -> dict[str, Any]:
    tagged = result.tagged.blocks
    flags = Counter(f.kind for t in tagged for f in t.flags)
    composites = [b for b in result.blocks if isinstance(b, CompositeBlock)]
    return {
        "source_blocks": len(source.blocks),
        "tagged_blocks": len(tagged),
        "final_blocks": len(result.blocks),
        "splits": len(result.tagged.splits),
        "kept_ambiguous": flags["unsplittable_multi_region"],
        "noncontiguous": flags["region_noncontiguous"],
        "unclassified": flags["unclassified"],
        "textless": flags["no_extractable_text"],
        "unmatched_regions": len(result.tagged.unmatched_regions),
        "composites": dict(sorted(Counter(c.type for c in composites).items())),
        "captions_linked": sum(1 for c in composites if c.caption_region),
        "unresolved_captions": len(result.unresolved["unresolved_captions"]),
        "refused_links": len(result.unresolved["refused_links"]),
        "single_block_bodies": len(result.unresolved["single_block_bodies_without_caption"]),
        "final_types": dict(sorted(Counter(b.type for b in result.blocks).items(), key=lambda kv: (-kv[1], kv[0]))),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--update", action="store_true", help="rewrite the baseline from this run")
    parser.add_argument("--research-regions", action="store_true", help="use the research's stored predictions")
    arguments = parser.parse_args()
    if arguments.update and arguments.research_regions:
        parser.error("record the baseline from a run of the model, not from --research-regions")

    baseline = json.loads(BASELINE.read_text()) if BASELINE.exists() else {}
    detector = None if arguments.research_regions else model_detector()
    recorded: dict[str, Any] = {}
    rows: list[str] = []
    notes: list[str] = []
    failed = 0
    for key, name, path in corpus():
        if not path.exists():
            print(f"skipped  {key} (not available locally)")
            if key in baseline:
                recorded[key] = baseline[key]
            continue
        with path.open("rb") as file:
            source = PdfSourceExtractor().extract(file)
        started = time.perf_counter()
        if detector is None:
            layout = research_layout(name, source)
        else:
            with path.open("rb") as file:
                layout = detector.detect(file)
        detected = time.perf_counter()
        result = reconcile(source, layout)
        seconds = time.perf_counter() - detected
        failures = reconciliation_failures(source, result)
        shaped = research_shape(result)
        measured = measure(source, result)
        fingerprint = hashlib.sha256(json.dumps(shaped, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        actual = {"sha256": source.sha256, **measured, "failures": len(failures), "fingerprint": fingerprint}
        recorded[key] = actual
        research = compare_with_research(shaped, name)
        expected = baseline.get(key)
        ok = expected == actual and not failures and (research is None or research[0])
        status = "recorded" if arguments.update else "ok" if ok else "FAILED"
        failed += status == "FAILED"
        research_cell = "n/a" if research is None else "identical" if research[0] else "DIFFERS"
        print(
            f"{status:8} {key} {name}: {measured['source_blocks']:,} → {measured['tagged_blocks']:,} → "
            f"{measured['final_blocks']:,} blocks, {len(failures)} failures, research {research_cell}, "
            f"reconciled in {seconds:.2f} s (layout {detected - started:.0f} s)"
        )
        if expected is not None and expected != actual and not arguments.update:
            changed = sorted(k for k in set(expected) | set(actual) if expected.get(k) != actual.get(k))
            print(f"         differs from the baseline: {', '.join(changed)}")
        elif expected is None and not arguments.update:
            print("         not in the baseline")
        for line in failures[:EXAMPLES] + (research[1] if research else []):
            print(f"         {line}")
            notes.append(f"- **{name}**: {line}")
        m = measured
        composites = ", ".join(f"{n} {t}" for t, n in m["composites"].items()) or "none"
        rows.append(
            f"| {name}{' (local)' if 'pdf-local' in key else ''} | {m['source_blocks']:,} → {m['tagged_blocks']:,} → "
            f"{m['final_blocks']:,} | {m['splits']:,} | {m['kept_ambiguous']} | {m['noncontiguous']} | "
            f"{m['unclassified']} | {m['textless']} | {composites} | {m['captions_linked']} | "
            f"{m['unresolved_captions']} | {m['refused_links']} | {len(failures)} | {research_cell} | {status} |"
        )

    write_report(rows, notes, "research predictions" if arguments.research_regions else "PP-DocLayoutV3 (model run)")
    if arguments.update:
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps(recorded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {BASELINE}")
        return 0
    print(f"{failed} documents failed" if failed else "all documents match")
    return 1 if failed else 0


def write_report(rows: list[str], notes: list[str], regions: str) -> None:
    report = [
        "# PDF reconciliation: corpus evaluation",
        "",
        f"Generated by `eval/evaluate_pdf_reconciliation.py`. Regions: {regions}.",
        "",
        "| Document | Source → tagged → final blocks | Splits | Kept ambiguous | Non-contiguous | Unclassified "
        "| Text-less visual | Composites | Captions linked | Unresolved captions | Refused links | Failures "
        "| Research (out_nm11) | Baseline |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|",
        *rows,
        "",
        "*Research* compares the tagged blocks, splits, unmatched regions, final blocks, caption decisions and",
        "unresolved evidence field by field with `yada_research/scratch/native-mupdf/out_nm11/<doc>/layout`.",
        "*Failures* are broken reconciliation guarantees (`reconciliation_failures`).",
        "",
        "## Differences and failures",
        "",
        *(notes or ["None."]),
    ]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"wrote {REPORT}")


if __name__ == "__main__":
    sys.exit(main())
