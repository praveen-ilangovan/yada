"""Evaluate the PDF document trees in YADA's canonical block types over the PDF corpus.

For every PDF in ``eval/corpus/pdf`` and, when present, ``eval/corpus/pdf-local``: extracts the
source, detects regions with PP-DocLayoutV3, reconciles, discovers E+ sections, builds the
canonical tree, and then

1. checks that reconciliation and E+ are unchanged: their fingerprints equal the ones recorded
   in ``eval/baselines/pdf-reconciliation.json`` and ``pdf-sections.json``;
2. checks the tree's guarantees (``tree_failures``) and E+'s (``hierarchy_failures``);
3. checks the result against ``eval/baselines/pdf-documents.json`` (exit status 1 on any
   difference; ``--update`` records it after a deliberate change);
4. writes ``eval/reports/pdf-documents.md`` (with every recovered-heading split and visual
   placement) and the tree of each document in ``eval/reports/pdf-documents/``.

``--research-regions`` uses the research's stored region predictions instead of running the
model (seconds instead of about 20 minutes).

    uv run --extra layout python eval/evaluate_pdf_documents.py [--update]
    uv run python eval/evaluate_pdf_documents.py --research-regions
"""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import evaluate_pdf_reconciliation as reconciliation_eval
import evaluate_pdf_sections as sections_eval
from evaluate_pdf_reconciliation import corpus, model_detector, research_layout

from yada.models import BlockType
from yada.providers.parsers.pdf import PdfSource, PdfSourceExtractor
from yada.providers.parsers.pdf.canonical import (
    CanonicalNode,
    PdfDocumentTree,
    build_document_tree,
    to_parsed_blocks,
    tree_failures,
    walk,
)
from yada.providers.parsers.pdf.reconciliation import JOINER, reconcile
from yada.providers.parsers.pdf.sections import discover_sections, hierarchy_failures

EVAL = Path(__file__).resolve().parent
BASELINE = EVAL / "baselines" / "pdf-documents.json"
REPORT = EVAL / "reports" / "pdf-documents.md"
TREES = EVAL / "reports" / "pdf-documents"
EXAMPLES = 5


def text(source: PdfSource, node: CanonicalNode) -> str:
    return JOINER.join(source.blocks[p.block].text[p.start : p.end] for p in node.parts)


def fingerprint(shaped: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(shaped, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def shape(source: PdfSource, tree: PdfDocumentTree) -> list[Any]:
    """The tree as plain data, for the fingerprint."""

    def node(n: CanonicalNode) -> dict[str, Any]:
        return {
            "type": n.type.value,
            "label": n.label,
            "final_block": n.final_block,
            "section": n.section.structural_id if n.section else None,
            "parts": [[p.block, p.start, p.end] for p in n.parts],
            "bbox": list(n.bbox),
            "children": [node(c) for c in n.children],
        }

    return [node(n) for n in tree.blocks]


def measure(tree: PdfDocumentTree) -> dict[str, Any]:
    nodes = list(walk(tree.blocks))
    types = Counter(n.type.value for n, _ in nodes)
    sections = [n for n, _ in nodes if n.section is not None]
    return {
        "nodes": len(nodes),
        "types": {t.value: types[t.value] for t in BlockType if types[t.value]},
        "top_level": len(tree.blocks),
        "top_level_content": sum(1 for n in tree.blocks if n.section is None),
        "max_depth": max((n.section.depth for n in sections if n.section), default=0),
        "empty_sections": sum(1 for n in sections if not n.children),
        "excluded_furniture": len(tree.excluded),
        "without_text": len(tree.without_text),
        "heading_splits": len(tree.heading_splits),
        "visuals": len(tree.visuals),
    }


def tree_report(name: str, source: PdfSource, tree: PdfDocumentTree) -> str:
    lines = [f"# {name}: canonical tree", "", "`type [final block] p<page> text` (pages 1-based)", ""]
    depth: dict[int, int] = {}
    for n, parent in walk(tree.blocks):
        depth[id(n)] = depth[id(parent)] + 1 if parent is not None else 0
        if n.section is not None:
            label = f"**{n.section.structural_id} {text(source, n)[:100]}**"
        else:
            label = repr(text(source, n)[:80]) if n.parts else f"(no text, {n.label} {n.bbox})"
        lines.append(f"{'  ' * depth[id(n)]}- {n.type.value} [{n.final_block}] p{n.page + 1} {label}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--update", action="store_true", help="rewrite the baseline from this run")
    parser.add_argument("--research-regions", action="store_true", help="use the research's stored predictions")
    arguments = parser.parse_args()
    if arguments.update and arguments.research_regions:
        parser.error("record the baseline from a run of the model, not from --research-regions")

    baseline = json.loads(BASELINE.read_text()) if BASELINE.exists() else {}
    upstream = {
        "reconciliation": json.loads(reconciliation_eval.BASELINE.read_text()),
        "sections": json.loads(sections_eval.BASELINE.read_text()),
    }
    detector = None if arguments.research_regions else model_detector()
    TREES.mkdir(parents=True, exist_ok=True)
    recorded: dict[str, Any] = {}
    rows: list[str] = []
    details: list[str] = []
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
        if detector is None:
            layout = research_layout(name, source)
        else:
            with path.open("rb") as file:
                layout = detector.detect(file)
        reconciled = reconcile(source, layout)
        sections = discover_sections(source, reconciled)
        tree = build_document_tree(source, reconciled, sections)
        to_parsed_blocks(tree)  # the conversion must not fail

        unchanged = {
            "reconciliation": fingerprint(reconciliation_eval.research_shape(reconciled))
            == upstream["reconciliation"].get(key, {}).get("fingerprint"),
            "sections": fingerprint(sections_eval.research_shape(sections))
            == upstream["sections"].get(key, {}).get("fingerprint"),
        }
        failures = hierarchy_failures(sections.sections) + tree_failures(source, reconciled, sections, tree)
        failures += [f"{stage} differs from its baseline" for stage, same in unchanged.items() if not same]
        measured = measure(tree)
        actual = {
            "sha256": source.sha256,
            **measured,
            "failures": len(failures),
            "fingerprint": fingerprint({"tree": shape(source, tree)}),
        }
        recorded[key] = actual
        expected = baseline.get(key)
        ok = expected == actual and not failures
        status = "recorded" if arguments.update else "ok" if ok else "FAILED"
        failed += status == "FAILED"
        types = ", ".join(f"{n} {t}" for t, n in measured["types"].items())
        print(
            f"{status:8} {key} {name}: {len(reconciled.blocks):,} final blocks → {measured['nodes']:,} nodes "
            f"({types}); {measured['excluded_furniture']:,} furniture left out; {len(failures)} failures"
        )
        if expected is not None and expected != actual and not arguments.update:
            changed = sorted(k for k in set(expected) | set(actual) if expected.get(k) != actual.get(k))
            print(f"         differs from the baseline: {', '.join(changed)}")
        elif expected is None and not arguments.update:
            print("         not in the baseline")
        for line in failures:
            print(f"         {line}")
            notes.append(f"- **{name}**: {line}")
        m = measured
        t = m["types"]
        rows.append(
            f"| {name}{' (local)' if 'pdf-local' in key else ''} | {len(reconciled.blocks):,} | {m['nodes']:,} | "
            f"{t.get('section', 0)} | {t.get('body', 0):,} | {t.get('table', 0)} | {t.get('image', 0)} | "
            f"{t.get('chart', 0)} | {t.get('contents', 0)} | {m['excluded_furniture']:,} | {m['top_level_content']} | "
            f"{m['empty_sections']} | {m['heading_splits']} | {m['visuals']} | {len(failures)} | "
            f"{'yes' if all(unchanged.values()) else 'NO'} | {status} |"
        )
        details.extend(_details(name, source, tree))
        (TREES / f"{name}.md").write_text(tree_report(name, source, tree), encoding="utf-8")

    write_report(rows, details, notes, arguments.research_regions)
    if arguments.update:
        BASELINE.write_text(json.dumps(recorded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {BASELINE}")
        return 0
    print(f"{failed} documents failed" if failed else "all documents match")
    return 1 if failed else 0


def _details(name: str, source: PdfSource, tree: PdfDocumentTree) -> list[str]:
    out = []
    for s in tree.heading_splits:
        headings = "; ".join(f"{i} {h!r}" for i, h in zip(s.sections, s.headings, strict=True))
        left = f"{s.pieces} body pieces left"
        out.append(f"| {name} | heading split | {s.final_block} p{s.page + 1} | {headings}; {left} |")
    for v in tree.visuals:
        where = (
            f"before {v.before}"
            if v.before
            else f"after page {v.after_page + 1}"
            if v.after_page is not None
            else "end of its page"
        )
        out.append(
            f"| {name} | {v.label} without text | {v.final_block} p{v.page + 1} {v.bbox} | "
            f"{where}, in {'section ' + v.section if v.section else 'the top level'} |"
        )
    return out


def write_report(rows: list[str], details: list[str], notes: list[str], research_regions: bool) -> None:
    regions = "research predictions" if research_regions else "PP-DocLayoutV3 (model run)"
    report = [
        "# PDF document trees: corpus evaluation",
        "",
        f"Regions: {regions}. Generated by `eval/evaluate_pdf_documents.py`.",
        "",
        "| Document | Final blocks | Nodes | Sections | Body | Tables | Images | Charts | Contents | "
        "Furniture left out | Top-level content | Empty sections | Heading splits | Visuals placed | Failures | "
        "Upstream unchanged | Status |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
        *rows,
        "",
        "## Recovered-heading splits and text-less visual blocks",
        "",
        "| Document | Kind | Block | Result |",
        "|---|---|---|---|",
        *details,
        "",
        "## Failures",
        "",
        *(notes or ["None."]),
    ]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
