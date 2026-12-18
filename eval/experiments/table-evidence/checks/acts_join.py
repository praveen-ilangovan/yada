"""D2.5: do the Privacy Act 1988 and the Acts Interpretation Act 1901 share amending legislation? (read-only check)

Reads the two compilations' DOCX files directly (not through YADA), extracts each Act's legislation-history tables
(Act, number and year, assent) and its amendment-history table (provision affected, how affected), and joins the
amending Acts by number and year. Prints the shared Acts, whether their names and assent dates agree across the two
documents, and how many amendment-history rows cite each Act in each document.

    python3 eval/experiments/table-evidence/checks/acts_join.py
"""

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[4]
AIA = ROOT / "eval/corpus/docx/files/document-003.docx"  # Acts Interpretation Act 1901, Compilation No. 38
PA = ROOT / "eval/corpus/docx/files/document-004.docx"  # Privacy Act 1988, Compilation No. 104
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
ACT_NUMBER = re.compile(r"No\.? ?(\d+), (\d{4})")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def cell_text(tc: ET.Element) -> str:
    return norm(" ".join("".join(t.text or "" for t in p.iter(W + "t")) for p in tc.iter(W + "p")))


def tables(path: Path) -> list[list[list[str]]]:
    root = ET.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
    return [
        [[cell_text(tc) for tc in tr.findall(W + "tc")] for tr in tbl.findall(W + "tr")] for tbl in root.iter(W + "tbl")
    ]


def history(path: Path) -> dict[str, tuple[str, str]]:
    """Every legislation-history table ('Act...', 'Number and year', 'Assent'): number and year -> (name, assent)."""
    acts = {}
    for table in tables(path):
        if len(table[0]) >= 3 and table[0][1] == "Number and year":
            for row in table[1:]:
                if re.fullmatch(r"\d+, \d{4}", row[1]):
                    acts[row[1]] = (row[0], row[2])
    return acts


def amendments(path: Path) -> dict[str, int]:
    """The amendment-history table ('Provision affected', 'How affected'): number and year -> rows citing it."""
    counts: dict[str, int] = {}
    for table in tables(path):
        if table[0][:2] == ["Provision affected", "How affected"]:
            for row in table[1:]:
                for act in {f"{m[0]}, {m[1]}" for m in ACT_NUMBER.findall(" ".join(row[1:]))}:
                    counts[act] = counts.get(act, 0) + 1
    return counts


def main() -> None:
    aia, pa = history(AIA), history(PA)
    aia_rows, pa_rows = amendments(AIA), amendments(PA)
    shared = sorted(set(aia) & set(pa), key=lambda k: (int(k.split(", ")[1]), int(k.split(", ")[0])))
    print(f"legislation history: AIA {len(aia)} Acts, Privacy Act {len(pa)} Acts; shared {len(shared)}")
    print("number and year | name | assent | names and assent agree | AIA rows citing | PA rows citing")
    for k in shared:
        agree = aia[k] == pa[k]
        print(f"{k} | {aia[k][0]} | {aia[k][1]} | {agree} | {aia_rows.get(k, 0)} | {pa_rows.get(k, 0)}")


if __name__ == "__main__":
    main()
