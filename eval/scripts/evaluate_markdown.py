"""Evaluate MarkdownParser against the real-world corpus in eval/corpus/markdown.

Usage (from the repository root):

    make eval-markdown                      # verify, evaluate, compare with the baseline
    uv --directory apps/backend run python ../../eval/scripts/evaluate_markdown.py --update-baseline

For every manifest entry this script verifies the stored file (exists, SHA-256),
parses it with the production MarkdownParser (default configuration), validates
the canonical hierarchy, compares headings with a whole-document markdown-it-py
reference parse, and compares a structural fingerprint with the committed
baseline. It exits non-zero on any failure or difference. The baseline is only
written with an explicit ``--update-baseline``, after all other checks pass.

The reference parse is not a fully independent oracle: it uses markdown-it-py's
CommonMark preset directly on the whole document, but shares YADA's
front-matter convention (``_front_matter_end``) and visible-title rendering
(``_visible_text``). Agreement shows that windowing and two-pass processing
change nothing; it does not prove the extracted structure is what authors meant.

This is an evaluation tool for a small, fixed corpus, so it collects records in
memory; that does not change the parser's incremental contract.
"""

import argparse
import hashlib
import io
import json
import sys
import time
from pathlib import Path
from typing import Any

from markdown_it import MarkdownIt

from yada.domain import Diagnostic, LocalFileSource, SectionRecord
from yada.features.parser.formats.markdown import MarkdownParser
from yada.features.parser.formats.markdown.parser import _front_matter_end, _visible_text

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "eval/corpus/markdown"
BASELINE = ROOT / "eval/reports/markdown-m1-baseline.json"

_BLOCK = MarkdownIt("commonmark").disable("inline")
_INLINE = MarkdownIt("commonmark")

Heading = tuple[int, str, int, int]  # level, title, start line, end line


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reference_headings(path: Path) -> list[Heading]:
    """Whole-document markdown-it-py parse (shares YADA's front-matter and title helpers)."""
    lines = list(io.StringIO(path.read_bytes().decode("utf-8-sig"), newline=""))
    front_matter_end = _front_matter_end(iter(lines))
    env: dict[str, Any] = {}
    tokens = _BLOCK.parse("".join(lines[front_matter_end:]), env)
    return [
        (
            int(t.tag[1:]),
            _visible_text(_INLINE.parseInline(tokens[i + 1].content, env)[0].children or []),
            front_matter_end + t.map[0] + 1,
            front_matter_end + t.map[1],
        )
        for i, t in enumerate(tokens)
        if t.type == "heading_open" and t.level == 0
    ]


def hierarchy_problems(sections: list[SectionRecord]) -> list[str]:
    """Stream-level invariants of the canonical output."""
    problems = []
    depth_of: dict[str, int] = {}
    for expected_order, s in enumerate(sections):
        if s.id in depth_of:
            problems.append(f"duplicate id {s.id}")
        if s.order != expected_order:
            problems.append(f"{s.id}: order {s.order}, expected {expected_order}")
        if s.parent_id is None:
            expected_depth = 1
        elif s.parent_id not in depth_of:
            problems.append(f"{s.id}: parent {s.parent_id} missing or not emitted before its child")
            expected_depth = None
        else:
            expected_depth = depth_of[s.parent_id] + 1
        if expected_depth is not None and s.depth != expected_depth:
            problems.append(f"{s.id}: depth {s.depth}, expected {expected_depth} from parent")
        depth_of[s.id] = s.depth
    return problems


def fingerprint(sections: list[SectionRecord]) -> str:
    """SHA-256 of the canonical section data, serialised deterministically."""
    rows = [
        [s.id, s.parent_id, s.order, s.level, s.depth, s.title, s.span.start_line, s.span.end_line]
        for s in sections
    ]
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def evaluate(entry: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Return (baseline record, problems) for one manifest entry."""
    path = CORPUS / "files" / entry["filename"]
    if not path.is_file():
        return {"id": entry["id"]}, [f"{entry['id']}: file {entry['filename']} is missing"]
    actual_hash = sha256(path)
    if actual_hash != entry["sha256"]:
        return {"id": entry["id"]}, [f"{entry['id']}: SHA-256 {actual_hash} does not match the manifest"]

    source = LocalFileSource.from_path(path, "text/markdown")
    started = time.perf_counter()
    try:
        records = list(MarkdownParser().parse(source))
    except Exception as exc:  # an evaluation tool reports every failure as a finding
        return {"id": entry["id"]}, [f"{entry['id']}: parse failed: {type(exc).__name__}: {exc}"]
    elapsed_ms = (time.perf_counter() - started) * 1000

    sections = [r for r in records if isinstance(r, SectionRecord)]
    diagnostics = [r for r in records if isinstance(r, Diagnostic)]
    problems = [f"{entry['id']}: {p}" for p in hierarchy_problems(sections)]

    extracted = [(s.level, s.title, s.span.start_line, s.span.end_line) for s in sections]
    reference = reference_headings(path)
    if extracted != reference:
        first = next((i for i, (a, b) in enumerate(zip(extracted, reference)) if a != b), min(len(extracted), len(reference)))
        problems.append(
            f"{entry['id']}: differs from reference parse ({len(extracted)} vs {len(reference)} headings; "
            f"first difference at index {first}: "
            f"{extracted[first] if first < len(extracted) else None} vs {reference[first] if first < len(reference) else None})"
        )

    result = {
        "id": entry["id"],
        "sha256": actual_hash,
        "sections": len(sections),
        "max_depth": max((s.depth for s in sections), default=0),
        "diagnostics": len(diagnostics),
        "fingerprint": fingerprint(sections),
    }
    print(
        f"  {entry['id']}  {entry['filename']:<16} {path.stat().st_size:>8,} B  "
        f"sections={len(sections):<4} depth={result['max_depth']}  diagnostics={len(diagnostics)}  "
        f"reference={'ok' if extracted == reference else 'DIFFERS'}  {elapsed_ms:7.1f} ms"
    )
    return result, problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--update-baseline", action="store_true", help="write the baseline after all checks pass")
    args = parser.parse_args()

    manifest = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
    problems: list[str] = []
    listed = {e["filename"] for e in manifest}
    present = {p.name for p in (CORPUS / "files").iterdir() if p.is_file()}
    problems += [f"file {name} has no manifest entry" for name in sorted(present - listed)]
    for entry in manifest:
        for field in ("source_url", "revision", "license"):
            if not entry.get(field):
                problems.append(f"{entry['id']}: manifest field {field!r} is missing")

    print(f"Markdown evaluation: {len(manifest)} corpus documents (MarkdownParser, default configuration)")
    results = []
    for entry in manifest:
        result, entry_problems = evaluate(entry)
        results.append(result)
        problems += entry_problems

    print(
        f"  totals: {sum(r.get('sections', 0) for r in results)} sections, "
        f"{sum(r.get('diagnostics', 0) for r in results)} diagnostics, "
        f"{sum('fingerprint' not in r for r in results)} documents not evaluated"
    )
    baseline = {"parser": "MarkdownParser (default configuration)", "documents": results}

    if problems:
        print("\nFAILED: corpus, parse, hierarchy or reference checks:", *problems, sep="\n  ")
        return 1
    if args.update_baseline:
        BASELINE.write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nBaseline written to {BASELINE.relative_to(ROOT)}; review the diff before committing.")
        return 0
    if not BASELINE.exists():
        print(f"\nFAILED: no baseline at {BASELINE.relative_to(ROOT)}; create one with --update-baseline")
        return 1

    expected = {d["id"]: d for d in json.loads(BASELINE.read_text(encoding="utf-8"))["documents"]}
    actual = {d["id"]: d for d in results}
    differences = []
    for doc_id in sorted(expected.keys() | actual.keys()):
        before, after = expected.get(doc_id), actual.get(doc_id)
        if before != after:
            changed = sorted(k for k in (before or {}).keys() | (after or {}).keys() if (before or {}).get(k) != (after or {}).get(k))
            differences.append(f"{doc_id}: " + ", ".join(f"{k} {(before or {}).get(k)!r} -> {(after or {}).get(k)!r}" for k in changed))
    if differences:
        print("\nFAILED: structural differences from the baseline (review before updating it):", *differences, sep="\n  ")
        return 1
    print("\nOK: corpus verified, hierarchy valid, reference parse agrees, baseline matches.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
