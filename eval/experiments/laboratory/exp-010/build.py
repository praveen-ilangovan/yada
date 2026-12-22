"""Experiment 010: build the four single-document collections and check their content is equivalent.

    uv run python eval/experiments/laboratory/exp-010/build.py

For document A1 (table-semantics ``t04_budget_groups_subtotals``, seed 20261210), writes one collection per format
under ``laboratory/collections/``, each holding only ``document.<ext>``:

| Collection | Source |
|---|---|
| ``exp010-a1-pdf`` | ``table-semantics/dataset/documents/pdf/…pdf``, copied byte for byte |
| ``exp010-a1-docx`` | ``…/docx/…docx``, copied byte for byte |
| ``exp010-a1-md`` | ``…/md/…md``, copied byte for byte |
| ``exp010-a1-xlsx`` | rendered by ``render_xlsx.py`` from the same logical table |

**Checks** (on the host, never in the laboratory):
- each copy's SHA-256 equals the dataset's ``SHA256SUMS``;
- every marker in ``MARKERS`` (prose, table values, the footnote, the closing sentence) is present in each format's
  text: Markdown as text, DOCX and XLSX from their XML, PDF through PyMuPDF's text layer. Numbers are matched by
  value, because XLSX stores ``28270`` where the others show ``28,270``.

Writes ``build.json`` (hashes, sizes, checks). The markers are only used here; they are not shown to the models.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pymupdf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DATASET = ROOT / "eval" / "experiments" / "table-semantics" / "dataset"
COLLECTIONS = ROOT / "laboratory" / "collections"
STEM = "t04_budget_groups_subtotals"
FORMATS = {"pdf": "pdf", "docx": "docx", "md": "md", "xlsx": "xlsx"}
TEXT_MARKERS = [
    "Revenue budget",
    "net of income from fees and charges",
    "each February",
    "Net revenue budget by department and programme",
    "Parks and Open Spaces",
    "Housing Support",
    "Temporary accommodation",
    "Mobile library",
    "suspended from October 2026",
    "covers six months",
    "planned separately in the capital programme",
]
NUMBER_MARKERS = [28270, 26320, 9750, 2480, 2080, 4170, -1950, -50.1, 27.2, -6.9]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_of(path: Path) -> str:
    if path.suffix == ".md":
        return path.read_text(encoding="utf-8")
    if path.suffix == ".pdf":
        with pymupdf.open(path) as doc:
            return "\n".join(page.get_text() for page in doc)
    with zipfile.ZipFile(path) as archive:
        if path.suffix == ".docx":
            root = ElementTree.fromstring(archive.read("word/document.xml"))
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            return "\n".join("".join(t.text or "" for t in p.iter(f"{ns}t")) for p in root.iter(f"{ns}p"))
        ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
        strings = [si.findtext(f"{ns}t") or "" for si in ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))]
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        values = []
        for cell in sheet.iter(f"{ns}c"):
            v = cell.findtext(f"{ns}v")
            if v is not None:
                values.append(strings[int(v)] if cell.get("t") == "s" else v)
        return "\n".join(values)


def numbers_in(text: str) -> set[float]:
    return {float(m.replace(",", "")) for m in re.findall(r"-?\d[\d,]*\.?\d*", text) if m.strip("-")}


def main() -> None:
    sums = dict(
        reversed(line.split(maxsplit=1)) for line in (DATASET / "SHA256SUMS").read_text().splitlines() if line.strip()
    )
    record: dict[str, object] = {"source": f"table-semantics {STEM}, seed 20261210", "collections": {}}
    all_ok = True
    for fmt, ext in FORMATS.items():
        folder = COLLECTIONS / f"exp010-a1-{fmt}"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"document.{ext}"
        if fmt == "xlsx":
            subprocess.run([sys.executable, str(HERE / "render_xlsx.py"), str(target)], check=True)
            expected = None
        else:
            source = DATASET / "documents" / fmt / f"{STEM}.{ext}"
            shutil.copyfile(source, target)
            expected = sums.get(f"documents/{fmt}/{STEM}.{ext}")
        text = text_of(target)
        nums = numbers_in(text)
        missing_text = [m for m in TEXT_MARKERS if m not in " ".join(text.split())]
        missing_numbers = [n for n in NUMBER_MARKERS if not any(abs(n - x) < 1e-9 for x in nums)]
        ok = (expected is None or sha256(target) == expected) and not missing_text and not missing_numbers
        all_ok &= ok
        record["collections"][f"exp010-a1-{fmt}"] = {  # type: ignore[index]
            "file": f"document.{ext}",
            "sha256": sha256(target),
            "bytes": target.stat().st_size,
            "sha256_matches_dataset": None if expected is None else sha256(target) == expected,
            "missing_text_markers": missing_text,
            "missing_number_markers": missing_numbers,
            "ok": ok,
        }
    record["all_ok"] = all_ok
    (HERE / "build.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(record, indent=1, ensure_ascii=False))
    assert all_ok


if __name__ == "__main__":
    main()
