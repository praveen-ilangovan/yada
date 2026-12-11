"""Converts selected DOCX tables of the evaluation corpus to Markdown, deterministically, with their context.

Reads the corpus read-only (the standard library's zipfile and ElementTree). For each selected table it writes:

- ``tables/<id>.md``: the table as a Markdown pipe table, preceded by its caption or label, with provenance;
- ``context/<id>.md``: the document text around it (the nearest heading before it, and the paragraphs just before
  and after), for the description author.

Merged cells: a horizontally merged cell (``w:gridSpan``) is written once and followed by empty cells for the columns
it spans; a vertically merged continuation (``w:vMerge`` without ``restart``) is written empty, as the document shows
it. Both are recorded in the provenance note. Usage: ``python tools/docx_tables.py`` from the experiment folder.
"""

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent.parent
CORPUS = HERE.parents[1] / "corpus" / "docx" / "files"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# id: (document, index of the top-level table in the body, caption source)
SELECTED = {
    "CB2": ("document-006", 3),
    "CB3": ("document-006", 4),
    "CB5": ("document-006", 6),
    "CB8": ("document-006", 9),
    "PGS": ("document-004", 0),
    "PRP": ("document-004", 2),
}
LICENCE = {"document-006": "CC-BY-4.0", "document-004": "CC-BY-4.0"}


def text_of(element: ET.Element) -> str:
    parts = []
    for node in element.iter():
        if node.tag == W + "t" and node.text:
            parts.append(node.text)
        elif node.tag in (W + "tab", W + "br", W + "cr"):
            parts.append(" ")
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def style_of(paragraph: ET.Element) -> str:
    style = paragraph.find(f"{W}pPr/{W}pStyle")
    return style.get(W + "val", "") if style is not None else ""


def is_heading(paragraph: ET.Element) -> bool:
    style = style_of(paragraph).lower()
    return style.startswith("heading") or style.startswith("acthead") or style == "title"


def cell_rows(table: ET.Element) -> tuple[list[list[str]], list[str]]:
    rows, notes = [], []
    for r, tr in enumerate(table.findall(f"{W}tr")):
        row = []
        for tc in tr.findall(f"{W}tc"):
            props = tc.find(f"{W}tcPr")
            span = props.find(f"{W}gridSpan") if props is not None else None
            vmerge = props.find(f"{W}vMerge") if props is not None else None
            value = " ".join(text_of(p) for p in tc.findall(f"{W}p")).strip()
            if vmerge is not None and vmerge.get(W + "val") != "restart":
                if value:
                    notes.append(f"row {r + 1}: a vertical-merge continuation cell holds text")
                value = ""
            row.append(value.replace("|", "\\|"))
            n = int(span.get(W + "val")) if span is not None else 1
            row.extend([""] * (n - 1))
            if n > 1:
                notes.append(f"row {r + 1}: a cell spans {n} columns")
        rows.append(row)
    return rows, notes


def markdown(rows: list[list[str]]) -> str:
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * width]
    out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(out)


def main() -> None:
    (HERE / "tables").mkdir(exist_ok=True)
    (HERE / "context").mkdir(exist_ok=True)
    docs: dict[str, ET.Element] = {}
    for tid, (doc, index) in SELECTED.items():
        if doc not in docs:
            with zipfile.ZipFile(CORPUS / f"{doc}.docx") as z:
                docs[doc] = ET.fromstring(z.read("word/document.xml"))
        body = docs[doc].find(f"{W}body")
        children = list(body)
        tables = [i for i, el in enumerate(children) if el.tag == W + "tbl"]
        at = tables[index]
        table = children[at]
        rows, notes = cell_rows(table)
        # text before: up to three non-empty paragraphs directly before the table (stopping at another table);
        # the nearest heading: the closest heading-styled paragraph anywhere before it
        before = []
        for el in reversed(children[:at]):
            if el.tag != W + "p":
                break
            t = text_of(el)
            if t and not is_heading(el):
                before.insert(0, t)
            if len(before) == 3 or (t and is_heading(el)):
                break
        heading = ""
        for h in range(at - 1, -1, -1):
            el = children[h]
            if el.tag == W + "p" and is_heading(el) and text_of(el):
                heading = f"{text_of(el)} (style {style_of(el)})"
                # an unstyled title paragraph right after the heading belongs to it (the appendices' titles)
                nxt = children[h + 1] if h + 1 < at else None
                titled = nxt is not None and nxt.tag == W + "p" and not style_of(nxt) and text_of(nxt)
                if titled and not re.match(r"(Table|Figure)\s", text_of(nxt)):
                    heading += f", titled: {text_of(nxt)}"
                break
        # text after: up to three paragraphs, stopping at another table or another table's caption
        after = []
        for el in children[at + 1 :]:
            if el.tag != W + "p":
                break
            t = text_of(el)
            if t and (re.match(r"Table\s+[A-Z]?-?\d", t) or is_heading(el)):
                break
            if t:
                after.append(t)
            if len(after) == 3:
                break
        caption = before[-1] if tid.startswith("CB") else rows[0][0]
        label_note = (
            "Caption: the paragraph immediately before the table."
            if tid.startswith("CB")
            else "Label: the table's own first row, a single cell spanning every column."
        )
        provenance = (
            f"<!-- source: eval/corpus/docx/files/{doc}.docx, top-level table {index} (0-based) of the body; "
            f"licence {LICENCE[doc]}; converted deterministically by tools/docx_tables.py. {label_note} "
            f"{'; '.join(sorted(set(notes))) or 'No merged cells.'} -->"
        )
        body_rows = rows if tid.startswith("CB") else rows[1:]
        (HERE / "tables" / f"{tid}.md").write_text(
            f"{provenance}\n\n**{caption}**\n\n{markdown(body_rows)}\n", encoding="utf-8"
        )
        ctx = [f"# Context for {tid}", "", f"Source: {doc}.docx (licence {LICENCE[doc]})", ""]
        ctx += [f"Nearest heading before the table: {heading or '(none found)'}", "", "Text before the table:"]
        ctx += [f"> {p}" for p in before] + ["", "Text after the table:"] + [f"> {p}" for p in after]
        (HERE / "context" / f"{tid}.md").write_text("\n".join(ctx) + "\n", encoding="utf-8")
        print(tid, len(rows), "rows;", len(markdown(body_rows)), "chars")


if __name__ == "__main__":
    main()
