"""Table representation regression: YADA's Docling adapter against the evaluated table HTML, byte for byte.

Run before adopting any Docling upgrade (``TABLE-DISCOVERABILITY.md`` §1.5). Converts the 14 research DOCX documents
with ``yada.providers.tables.docling.convert_docx`` in YADA's own environment and compares every table's HTML with
``out/<doc>/T<n>.html`` (the representation evaluated in ``docling-exports-001``). Exits non-zero on any difference.

Usage (from the repository root): uv run python eval/experiments/docling-docx/regression.py
"""

import sys
from pathlib import Path

from yada.providers.tables.docling import convert_docx, converter_version

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATASET = ROOT / "eval/experiments/table-semantics/dataset/documents/docx"
DOCS = {
    "privacy": ROOT / "eval/corpus/docx/files/document-004.docx",
    "concrete": ROOT / "eval/corpus/docx/files/document-006.docx",
    **{p.stem[:3] + "-docx": p for p in sorted(DATASET.glob("*.docx"))},
}


def main() -> int:
    differ, total = [], 0
    for name, path in DOCS.items():
        tables = convert_docx(path)
        expected = sorted((HERE / "out" / name).glob("T*.html"), key=lambda p: int(p.stem[1:]))
        if len(tables) != len(expected):
            differ.append(f"{name}: {len(tables)} tables, expected {len(expected)}")
            continue
        for n, (table, reference) in enumerate(zip(tables, expected, strict=True), 1):
            total += 1
            if (table.html + "\n").encode() != reference.read_bytes():
                differ.append(f"{name} T{n}")
    print(f"{converter_version()}: {total - len(differ)} of {total} tables byte-identical")
    for item in differ:
        print("  differs:", item)
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
