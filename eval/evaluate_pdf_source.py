"""Evaluate PDF source extraction against its verified baseline (a corpus regression check).

For every PDF in ``eval/corpus/pdf`` and, when present, the local-only ``eval/corpus/pdf-local``,
extracts with ``PdfSourceExtractor`` and compares with ``eval/baselines/pdf-source.json``: the
corpus file's SHA-256, the PyMuPDF version, counts, and a fingerprint of the whole extraction
(pages, blocks, lines, spans, outline and catalogue; coordinates rounded to 0.01 pt).

The baseline was recorded on 2026-11-18, when the extraction matched the ``yada_research``
artefacts exactly on all eight PDFs. A local-only PDF that is absent is reported as skipped.

Usage:
    uv run python eval/evaluate_pdf_source.py            # exit status 1 on any difference
    uv run python eval/evaluate_pdf_source.py --update   # after reviewing a deliberate change
"""

import argparse
import hashlib
import json
import sys
import time
from dataclasses import astuple
from pathlib import Path
from typing import Any

from yada.providers.parsers.pdf import PdfSource, PdfSourceExtractor

EVAL = Path(__file__).resolve().parent
BASELINE = EVAL / "baselines" / "pdf-source.json"
CORPORA = [EVAL / "corpus" / "pdf", EVAL / "corpus" / "pdf-local"]


def corpus() -> list[tuple[str, Path]]:
    """``(baseline key, path)`` for every PDF in the corpus manifests."""
    documents = []
    for directory in CORPORA:
        manifest = directory / "manifest.json"
        if manifest.exists():
            for entry in json.loads(manifest.read_text()):
                documents.append((f"{directory.name}/{entry['filename']}", directory / "files" / entry["filename"]))
    return documents


def summary(source: PdfSource) -> dict[str, Any]:
    """Counts and a fingerprint of everything the extraction returns."""

    def r(values: tuple[float, ...]) -> list[float]:
        return [round(value, 2) for value in values]

    content = {
        "pages": [[p.number, p.label, round(p.width, 2), round(p.height, 2), p.rotation, p.text_blocks, p.image_blocks]
                  for p in source.pages],
        "blocks": [
            [b.block, b.page, b.page_label, b.page_block, r(b.bbox),
             [[line.text, r(line.bbox), r(line.direction), line.writing_mode,
               [[s.text, s.font, round(s.size, 2), s.flags, s.char_flags, s.colour, r(s.bbox), r(s.origin), s.chars]
                for s in line.spans]]
              for line in b.lines]]
            for b in source.blocks
        ],
        "outline": None if source.outline is None
        else [[o.level, o.title, o.page, o.page_label, r(o.point) if o.point else None] for o in source.outline],
        "catalogue": [[c.id, c.family, c.chars, c.spans, c.pages, list(astuple(c.style))] for c in source.catalogue],
    }  # fmt: skip
    encoded = json.dumps(content, ensure_ascii=False, separators=(",", ":")).encode()
    return {
        "sha256": source.sha256,
        "pymupdf": source.pymupdf_version,
        "pages": len(source.pages),
        "blocks": len(source.blocks),
        "styles": len(source.catalogue),
        "outline": None if source.outline is None else len(source.outline),
        "fingerprint": hashlib.sha256(encoded).hexdigest(),
    }


def extract(path: Path) -> PdfSource:
    with path.open("rb") as file:
        return PdfSourceExtractor().extract(file)


def differences(actual: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    if actual["sha256"] != expected["sha256"]:
        return ["the corpus file changed (SHA-256 differs)"]
    if actual["pymupdf"] != expected["pymupdf"]:
        return [
            f"PyMuPDF changed ({expected['pymupdf']} -> {actual['pymupdf']}): re-verify the extraction, then update"
        ]
    return [f"{key}: {expected.get(key)!r} -> {value!r}" for key, value in actual.items() if expected.get(key) != value]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--update", action="store_true", help="rewrite the baseline from the current extraction")
    arguments = parser.parse_args()

    baseline = json.loads(BASELINE.read_text()) if BASELINE.exists() else {}
    recorded: dict[str, Any] = {}
    failed = 0
    for key, path in corpus():
        if not path.exists():
            print(f"skipped  {key} (not available locally)")
            if key in baseline:
                recorded[key] = baseline[key]
            continue
        started = time.perf_counter()
        actual = summary(extract(path))
        elapsed = time.perf_counter() - started
        recorded[key] = actual
        if arguments.update:
            print(f"recorded {key} ({actual['blocks']:,} blocks, {elapsed:.1f} s)")
            continue
        problems = ["not in the baseline"] if key not in baseline else differences(actual, baseline[key])
        failed += bool(problems)
        print(f"{'FAILED' if problems else 'ok':8} {key} ({actual['blocks']:,} blocks, {elapsed:.1f} s)")
        for problem in problems:
            print(f"         {problem}")
    if arguments.update:
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps(recorded, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {BASELINE}")
        return 0
    print(
        f"{failed} of {len(recorded)} documents differ from the baseline"
        if failed
        else "all documents match the baseline"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
