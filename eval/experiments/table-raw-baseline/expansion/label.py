"""Evidence labels for every question (frozen before embedding): extraction, co-location and spread, per format.

Read-only, over ``work/<doc>.json`` (YADA's parse and YADA's unit builder, from ``prepare.py``). For each required
evidence item of each question (``questions/corpusA.json``, ``corpusB.json``):
- **extraction**: ``present`` if the item's text is in a unit of the gold table (``where: table``), in the caption's
  block or the table block (``caption``), or in a body block (``prose``); ``present, split across units`` if it is in
  the canonical block but no single unit holds all of it; ``absent`` otherwise, with where else it occurs if anywhere
  (another block of the document, or nowhere in YADA's extraction);
- **co-location**: ``with identifiers`` if one unit holds the item and all its identifiers; ``separated`` if not;
  ``n/a`` when absent or not a table item;
- **spread** (per question): how many distinct units the question's table items occupy (best unit per item).
Matching ignores case, whitespace, markup (DOCX/Markdown tags, Markdown escapes and code ticks), typographic quotes,
dashes and ligatures. Corpus B items are labelled once per format (md, docx, pdf). Writes ``labels.json``.

Usage (from the repository root): python3 eval/experiments/table-raw-baseline/expansion/label.py
"""

import html
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRANS = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "‐": "-", "\xa0": " ", "\xad": ""})  # noqa: RUF001 (intended Unicode)


def strip_markup(text: str, fmt: str) -> str:
    if fmt in ("docx", "md"):
        if fmt == "docx":  # a unit may start or end inside a tag
            first_lt, first_gt = text.find("<"), text.find(">")
            if first_gt != -1 and (first_lt == -1 or first_gt < first_lt):
                text = text[first_gt + 1 :]
            last_lt, last_gt = text.rfind("<"), text.rfind(">")
            if last_lt > last_gt:
                text = text[:last_lt]
        text = re.sub(r"<[^>]*>", "", text)
        text = html.unescape(text)
        if fmt == "md":
            text = text.replace("\\", "").replace("`", "")
    return text


def norm(text: str, fmt: str = "pdf") -> str:
    text = strip_markup(text, fmt).translate(TRANS).replace("ﬁ", "fi").replace("ﬂ", "fl")
    # Markdown cell pipes and note-marker brackets carry no content: "WQ-07 [a]" (MD), "WQ-07a" (DOCX run), "WQ-07 a"
    # (PDF) must match alike; Markdown emphasis asterisks likewise.
    return re.sub(r"[\s|\[\]*]+", "", text).lower()


def load(doc: str) -> dict:
    data = json.loads((HERE / "work" / f"{doc}.json").read_text())
    fmt = data["format"]
    for b in data["blocks"]:
        b["n_text"] = norm(b["text"], fmt)
        for u in b.get("units", []):
            u["n"] = norm(u["text"], fmt)
    data["tables"] = {b["table_id"]: b for b in data["blocks"] if b.get("table_id")}
    return data


def resolve(table: str | None, fmt: str | None) -> tuple[str, list[str]]:
    """(document, [table ids]) for a table id; Corpus B ids (t03) resolve to every table block of that format's doc."""
    if table is None:
        return None, []
    if re.fullmatch(r"t\d\d", table):
        doc = f"{table}-{fmt}"
        return doc, list(load_cached(doc)["tables"])
    return table.split(":")[0], [table]


_CACHE: dict[str, dict] = {}


def load_cached(doc: str) -> dict:
    if doc not in _CACHE:
        _CACHE[doc] = load(doc)
    return _CACHE[doc]


def label_item(item: dict, fmt: str | None, prose_doc: str | None) -> dict:
    where = item["where"]
    doc, tables = resolve(item["table"], fmt)
    doc = doc or prose_doc
    data = load_cached(doc)
    value = norm(item["value"], data["format"])  # the same normalisation as the text it is searched in
    ids = [norm(i, data["format"]) for i in item["ids"]]
    out = {"value": item["value"], "where": where, "table": item["table"], "doc": doc}
    if where == "prose":
        hits = [b["index"] for b in data["blocks"] if b["type"] in ("body", "section") and value in b["n_text"]]
        out.update(extraction="present" if hits else "absent", colocation="n/a", blocks=hits[:5])
        return out
    units = [(t, k, u) for t in tables for k, u in enumerate(data["tables"][t]["units"])]
    holding = [(t, k) for t, k, u in units if value in u["n"]]
    in_block = [t for t in tables if value in data["tables"][t]["n_text"]]
    if where == "caption" and not holding and not in_block:
        idx = [data["tables"][t]["index"] for t in tables]
        near = [
            b["index"]
            for b in data["blocks"]
            if any(abs(b["index"] - i) <= 3 for i in idx) and b["type"] in ("body", "section") and value in b["n_text"]
        ]
        out.update(
            extraction="present, outside the table block (caption paragraph or heading)" if near else "absent",
            colocation="n/a",
            blocks=near,
        )
        return out
    out["occurrences_in_block"] = sum(data["tables"][t]["n_text"].count(value) for t in tables)
    if holding:
        together = [(t, k) for t, k, u in units if value in u["n"] and all(i in u["n"] for i in ids)]
        out.update(
            extraction="present",
            colocation="with identifiers" if together else "separated",
            unit=list(together[0] if together else holding[0]),
            missing_ids=[]
            if together
            else [
                item["ids"][j]
                for j, i in enumerate(ids)
                if not any(i in u["n"] for t, k, u in units if (t, k) == holding[0])
            ],
        )
    elif in_block:
        out.update(extraction="present, split across units", colocation="separated", unit=None)
    else:
        elsewhere = [b["index"] for b in data["blocks"] if value in b["n_text"]]
        out.update(
            extraction="absent",
            colocation="n/a",
            elsewhere=[
                {"index": i, "type": data["blocks"][i]["type"], "table_id": data["blocks"][i].get("table_id")}
                for i in elsewhere[:5]
            ],
        )
    return out


def summarise(items: list[dict]) -> dict:
    table_items = [i for i in items if i["where"] == "table"]
    ext = {i["extraction"] for i in items}
    units = {tuple(i["unit"]) for i in table_items if i.get("unit")}
    return {
        "extraction": "absent"
        if any(e == "absent" for e in ext)
        else "partial"
        if any(e != "present" for e in ext)
        else "present",
        "colocation": "n/a"
        if not table_items
        else "with identifiers"
        if all(i["colocation"] == "with identifiers" for i in table_items)
        else "separated",
        "spread": len(units) + sum(1 for i in table_items if i["extraction"] == "present, split across units"),
    }


def main() -> None:
    out = {"corpusA": {}, "corpusB": {}}
    for q in json.loads((HERE / "questions" / "corpusA.json").read_text())["questions"]:
        prose_doc = (
            (q["gold"] or q["near_miss"] or [q["id"].split("-")[0]])[0].split(":")[0]
            if (q["gold"] or q["near_miss"])
            else None
        )
        prose_doc = prose_doc or {"B": "bert", "D2": "privacy"}.get(q["id"].split("-")[0])
        items = [label_item(e, None, prose_doc) for e in q["evidence"]]
        out["corpusA"][q["id"]] = {"items": items, **(summarise(items) if items else {})}
    for q in json.loads((HERE / "questions" / "corpusB.json").read_text())["questions"]:
        out["corpusB"][q["id"]] = {}
        for fmt in ("md", "docx", "pdf"):
            prose_doc = f"{(q['gold'] or q['near_miss'])[0]}-{fmt}"
            items = [label_item(e, fmt, prose_doc) for e in q["evidence"]]
            out["corpusB"][q["id"]][fmt] = {"items": items, **(summarise(items) if items else {})}
    (HERE / "labels.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    from collections import Counter

    print("A", Counter((v.get("extraction"), v.get("colocation")) for v in out["corpusA"].values()))
    for fmt in ("md", "docx", "pdf"):
        print("B", fmt, Counter((v[fmt].get("extraction"), v[fmt].get("colocation")) for v in out["corpusB"].values()))


if __name__ == "__main__":
    main()
