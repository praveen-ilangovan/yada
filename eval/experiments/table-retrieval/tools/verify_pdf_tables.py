"""Checks the hand transcriptions of PDF tables against the PDFs' text layer: every number written in a transcription
must occur in the table's region of the page, as many times as it is written. Read-only.

Usage: ``uv run python tools/verify_pdf_tables.py`` from the experiment folder. Exits 1 on any mismatch.
"""

import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent.parent
PDF = HERE.parents[1] / "corpus" / "pdf" / "files"

# id: (document, [(page from 1, clip x0, y0, x1, y1), ...]) covering the table body and its notes
REGIONS = {
    "BT1": ("document-001", [(6, 60, 60, 540, 230)]),
    "BT2": ("document-001", [(7, 60, 60, 300, 290)]),
    "BT3": ("document-001", [(7, 60, 285, 300, 475)]),
    "BT6": ("document-001", [(9, 60, 560, 300, 765)]),
    "BT8": ("document-001", [(16, 300, 150, 540, 320)]),
    "WF1": ("document-006", [(34, 70, 230, 520, 330)]),
    "WF2": ("document-006", [(34, 70, 440, 520, 612), (35, 60, 0, 540, 842)]),
    "WA1": ("document-006", [(52, 65, 510, 530, 800), (53, 65, 55, 530, 120)]),
}
NUMBER = re.compile(r"£?\d[\d,]*(?:\.\d+)?k?%?")


def numbers(text: str) -> Counter[str]:
    return Counter(n.rstrip(",") for n in NUMBER.findall(text.replace("−", "-")))  # noqa: RUF001


def main() -> int:
    failed = 0
    for tid, (doc, regions) in REGIONS.items():
        md = (HERE / "tables" / f"{tid}.md").read_text(encoding="utf-8")
        body = "\n".join(line for line in md.splitlines() if not line.startswith("<!--"))
        with pymupdf.open(PDF / f"{doc}.pdf") as pdf:
            layer = "\n".join(pdf[p - 1].get_text(clip=pymupdf.Rect(x0, y0, x1, y1)) for p, x0, y0, x1, y1 in regions)
        written, printed = numbers(body), numbers(layer)
        missing = written - printed
        status = "ok" if not missing else f"MISSING {dict(missing)}"
        failed += bool(missing)
        print(
            f"{tid}: {sum(written.values())} numbers written, all in the text layer"
            if not missing
            else f"{tid}: {status}"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
