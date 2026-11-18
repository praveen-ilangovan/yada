"""Evaluate PDF section discovery and hierarchy (E+) over the PDF corpus.

For every PDF in ``eval/corpus/pdf`` and, when present, ``eval/corpus/pdf-local``: extracts the
source, detects regions with PP-DocLayoutV3, reconciles, discovers sections, and then

1. checks the hierarchy's guarantees (``hierarchy_failures``);
2. compares the hierarchy, outline recovery and title-block accounting, field by field, with
   the approved E+ output (``yada_research/scratch/typography-enrichment/out/layout_first/Eplus``),
   which exists for ACL, NIST, the Privacy Act and the Acts;
3. checks the result against ``eval/baselines/pdf-sections.json`` (exit status 1 on any
   difference; ``--update`` records it after a deliberate change);
4. writes ``eval/reports/pdf-sections.md`` and a section tree per document in
   ``eval/reports/pdf-sections/``.

``--research-regions`` uses the research's stored region predictions instead of running the
model (seconds instead of about 20 minutes).

    uv run --extra layout python eval/evaluate_pdf_sections.py [--update]
    uv run python eval/evaluate_pdf_sections.py --research-regions
"""

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from evaluate_pdf_reconciliation import RESEARCH, corpus, model_detector, research_layout

from yada.providers.parsers.pdf import PdfSourceExtractor
from yada.providers.parsers.pdf.reconciliation import reconcile
from yada.providers.parsers.pdf.sections import PdfSections, Section, discover_sections, hierarchy_failures

EVAL = Path(__file__).resolve().parent
BASELINE = EVAL / "baselines" / "pdf-sections.json"
REPORT = EVAL / "reports" / "pdf-sections.md"
TREES = EVAL / "reports" / "pdf-sections"
APPROVED = RESEARCH / "typography-enrichment/out/layout_first/Eplus"
EXAMPLES = 5


# ---- the research's JSON shape, for a field-by-field comparison ----


def _section(s: Section) -> dict[str, Any]:
    h = s.heading
    return {
        "structural_id": s.structural_id,
        "section_id": h.section_id,
        "parent": s.parent or "root",
        "depth": s.depth,
        "size": h.size,
        "text": h.text,
        "normalised_text": h.normalised_text,
        "order": s.order,
        "page": h.page,
        "page_label": h.page_label,
        "block": h.block,
        "start": h.start,
        "end": h.end,
        "pass": "p1" if h.whole_block else "p2b",
        "section_source": s.source,
        "family": h.family,
        "bookmarks": [
            {"bookmark_id": m.bookmark, "title": m.title, "level": m.level, "page": m.page} for m in s.outline
        ],
        "children": s.children,
        "source": {"bbox": h.units[0].bbox, "rule": h.rule, "unit_id": h.unit_id, "sentence_detection": None},
    }


def research_shape(result: PdfSections) -> dict[str, Any]:
    entries = []
    for d in result.recovery:
        entry: dict[str, Any] = {"bookmark": d.bookmark, "title": d.title, "page": d.page + 1, "status": d.status}
        if d.status != "already_a_title_block":
            entry |= {
                "level": d.level,
                "text_occurrences": [
                    {"page": o.page + 1, "block": o.block, "final_block": o.final_block, "size": o.size}
                    for o in d.text_occurrences
                ],
                "occurrences_in_other_types": d.other_types,
            }
        entries.append(entry)
    accounting = Counter(
        title_blocks=result.title_blocks,
        title_blocks_without_text=result.title_blocks_without_text,
        candidates=sum(1 for s in result.sections if s.heading.rule == "layout_title"),
    )

    def split(t: Any) -> dict[str, Any]:
        return {
            "block": t.final_block,
            "page": t.page + 1,
            "source_blocks": t.source_blocks,
            "source_sizes": t.source_sizes,
            "parts": t.parts,
            "text": t.text,
        }

    shaped = {
        "sections": [_section(s) for s in result.sections],
        "recovery": {
            "outline_entries": len(result.recovery),
            "entries": entries,
            "summary": dict(Counter(d.status for d in result.recovery)),
        },
        "direct": {
            "accounting": {k: v for k, v in accounting.items() if v},
            "mixed_size": [],
            "eplus": {
                "split_at_source_boundary": [split(t) for t in result.splits],
                "multi_source_kept_together": [split(t) for t in result.kept_together],
                "max_size_assigned": [
                    {"block": m.final_block, "page": m.page + 1, "sizes": m.sizes, "size": m.size, "text": m.text}
                    for m in result.mixed_sizes
                ],
            },
            "recovered": sum(1 for s in result.sections if s.heading.rule == "outline_recovery"),
        },
    }
    normalised: dict[str, Any] = json.loads(json.dumps(shaped, ensure_ascii=False))
    return normalised


def compare_with_research(ours: dict[str, Any], name: str) -> tuple[bool, list[str]] | None:
    """``(identical, first differences)``, or None when there is no approved E+ output."""
    directory = APPROVED / name
    if not directory.exists():
        return None
    hierarchy = json.loads((directory / f"t1/{name}-MuPDF-Merged-All.hierarchy.json").read_text())
    recovery = json.loads((directory / "recovery.json").read_text())
    direct = json.loads((directory / "direct.json").read_text())
    theirs = {
        "sections": hierarchy["sections"],
        "recovery": {k: recovery[k] for k in ("outline_entries", "entries", "summary")},
        "direct": {k: direct[k] for k in ("accounting", "mixed_size", "eplus", "recovered")},
    }
    differences: list[str] = []
    for key, expected in theirs.items():
        actual = ours[key]
        if actual == expected:
            continue
        if key == "sections":
            if len(actual) != len(expected):
                differences.append(f"sections: {len(actual)}, research {len(expected)}")
            for a, e in zip(actual, expected, strict=False):
                if a != e:
                    fields = sorted(k for k in set(a) | set(e) if a.get(k) != e.get(k))
                    differences.append(f"section {e['structural_id']} ({e['section_id']}): {fields}")
                    if len(differences) >= EXAMPLES:
                        break
        else:
            parts = sorted(k for k in set(actual) | set(expected) if actual.get(k) != expected.get(k))
            differences.append(f"{key} differs: {parts}")
    return not differences, differences[:EXAMPLES]


# ---- measurements and report ----


def measure(result: PdfSections) -> dict[str, Any]:
    sections = result.sections
    sources = Counter(s.source for s in sections)
    return {
        "sections": len(sections),
        "top_level": sum(1 for s in sections if s.parent is None),
        "max_depth": max((s.depth for s in sections), default=0),
        "by_source": dict(sorted(sources.items())),
        "title_blocks": result.title_blocks,
        "outline_entries": len(result.recovery),
        "recovery": dict(sorted(Counter(d.status for d in result.recovery).items())),
        "rule1_splits": len(result.splits),
        "kept_together": len(result.kept_together),
        "mixed_sizes": len(result.mixed_sizes),
        "sizes": len({s.heading.size for s in sections}),
    }


def tree(name: str, result: PdfSections) -> str:
    lines = [
        f"# {name}: E+ section hierarchy",
        "",
        "Structural id · (size) · heading · page · how it was found. Indentation is depth.",
        "",
        "```text",
    ]
    for s in result.sections:
        text = s.heading.text.replace("\n", " ")
        text = text if len(text) <= 90 else text[:87] + "..."
        lines.append(
            f"{'    ' * (s.depth - 1)}{s.structural_id}  ({s.heading.size}pt)  {text}  "
            f"[p{s.heading.page + 1}, {s.heading.section_id}, {s.source}]"
        )
    lines += ["```", ""]
    if result.recovery:
        lines += ["## Outline recovery", ""]
        for d in result.recovery:
            if d.status != "already_a_title_block":
                lines.append(f"- {d.bookmark} p{d.page + 1} `{d.status}`: {d.title}")
        lines.append("")
    for title, items in (
        ("Rule 1 splits", result.splits),
        ("Several source blocks kept together", result.kept_together),
    ):
        if items:
            lines += [f"## {title}", ""]
            lines += [f"- {t.final_block} p{t.page + 1} sizes {list(t.source_sizes)}: {t.text!r}" for t in items]
            lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--update", action="store_true", help="rewrite the baseline from this run")
    parser.add_argument("--research-regions", action="store_true", help="use the research's stored predictions")
    arguments = parser.parse_args()
    if arguments.update and arguments.research_regions:
        parser.error("record the baseline from a run of the model, not from --research-regions")

    baseline = json.loads(BASELINE.read_text()) if BASELINE.exists() else {}
    detector = None if arguments.research_regions else model_detector()
    TREES.mkdir(parents=True, exist_ok=True)
    recorded: dict[str, Any] = {}
    compared_rows: list[str] = []
    new_rows: list[str] = []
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
        started = time.perf_counter()
        result = discover_sections(source, reconcile(source, layout))
        seconds = time.perf_counter() - started
        failures = hierarchy_failures(result.sections)
        shaped = research_shape(result)
        measured = measure(result)
        fingerprint = hashlib.sha256(json.dumps(shaped, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        actual = {"sha256": source.sha256, **measured, "failures": len(failures), "fingerprint": fingerprint}
        recorded[key] = actual
        research = compare_with_research(shaped, name)
        expected = baseline.get(key)
        ok = expected == actual and not failures and (research is None or research[0])
        status = "recorded" if arguments.update else "ok" if ok else "FAILED"
        failed += status == "FAILED"
        research_cell = "no E+ output" if research is None else "identical" if research[0] else "DIFFERS"
        print(
            f"{status:8} {key} {name}: {measured['sections']:,} sections, {len(failures)} failures, "
            f"research {research_cell} (reconcile + sections {seconds:.2f} s)"
        )
        if expected is not None and expected != actual and not arguments.update:
            changed = sorted(k for k in set(expected) | set(actual) if expected.get(k) != actual.get(k))
            print(f"         differs from the baseline: {', '.join(changed)}")
        elif expected is None and not arguments.update:
            print("         not in the baseline")
        for line in failures[:EXAMPLES] + (research[1] if research else []):
            print(f"         {line}")
            notes.append(f"- **{name}**: {line}")
        (TREES / f"{name}.md").write_text(tree(name, result), encoding="utf-8")
        m = measured
        recovery = ", ".join(f"{k} {v}" for k, v in m["recovery"].items()) or "no outline"
        row = (
            f"| [{name}](pdf-sections/{name}.md){' (local)' if 'pdf-local' in key else ''} | {m['sections']:,} | "
            f"{m['top_level']} | {m['max_depth']} | {m['sizes']} | "
            f"{', '.join(f'{k} {v}' for k, v in m['by_source'].items())} | {m['title_blocks']:,} | "
            f"{m['outline_entries']} | {recovery} | {m['rule1_splits']} | {m['kept_together']} | "
            f"{m['mixed_sizes']} | {len(failures)} | {research_cell} | {status} |"
        )
        (new_rows if research is None else compared_rows).append(row)

    write_report(compared_rows, new_rows, notes, arguments.research_regions)
    if arguments.update:
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps(recorded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {BASELINE}")
        return 0
    print(f"{failed} documents failed" if failed else "all documents match")
    return 1 if failed else 0


def write_report(compared: list[str], new: list[str], notes: list[str], research_regions: bool) -> None:
    header = [
        "| Document | Sections | Top level | Max depth | Distinct sizes | Found by | Title blocks | Outline entries "
        "| Outline recovery | Rule 1 splits | Kept together | Mixed sizes | Failures | Research (E+) | Baseline |",
        "|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---:|---|---|",
    ]
    report = [
        "# PDF section discovery (E+): corpus evaluation",
        "",
        "Generated by `eval/evaluate_pdf_sections.py`. Regions: "
        + ("research predictions." if research_regions else "PP-DocLayoutV3 (model run)."),
        "Section trees per document are in [`pdf-sections/`](pdf-sections/).",
        "",
        "## Compared with the approved E+ output",
        "",
        *header,
        *compared,
        "",
        "*Research* compares every section (order, ids, parent, depth, size, text, offsets, family, outline",
        "matches), every outline recovery decision and the title-block accounting with",
        "`yada_research/scratch/typography-enrichment/out/layout_first/Eplus/<doc>`.",
        "",
        "## Without an approved E+ output",
        "",
        *header,
        *new,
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
