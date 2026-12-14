"""Stratified spot-check of evidence labels before freezing: prints, for each sampled item, its label and the text of
the unit (or block) the label rests on, around the match, so a reader can confirm or reject it.

Strata: Corpus A by format (PDF, DOCX, Markdown) and Corpus B by format, a fixed-seed sample of items in each; every
item whose value occurs more than once in its block; every item labelled split across units, outside the block or
absent; and a sample of questions with several evidence items. Writes ``spotcheck.txt``.

Usage: python3 eval/experiments/table-raw-baseline/expansion/spotcheck.py
"""

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from label import load_cached, norm  # noqa: E402

FORMAT = {"bert": "pdf", "wellbeing": "pdf", "privacy": "docx", "concrete": "docx", "nodefs": "md", "github": "md"}


def context(item: dict) -> str:
    data = load_cached(item["doc"])
    value = norm(item["value"], data["format"])
    if item.get("unit"):
        t, k = item["unit"]
        hay = data["tables"][t]["units"][k]["n"]
        where = f"{t} unit {k + 1}/{len(data['tables'][t]['units'])}"
    else:
        blocks = [b for b in data["blocks"] if value in b["n_text"]]
        if not blocks:
            return "  (no block holds it)"
        hay, where = blocks[0]["n_text"], f"block {blocks[0]['index']} ({blocks[0]['type']})"
    i = hay.find(value)
    return (
        f"  in {where}: …{hay[max(0, i - 70) : i]}[[{hay[i : i + len(value)]}]]"
        f"{hay[i + len(value) : i + len(value) + 70]}…"
    )


def main() -> None:
    rng = random.Random(20261214)
    L = json.loads((HERE / "labels.json").read_text())
    A = {q["id"]: q for q in json.loads((HERE / "questions" / "corpusA.json").read_text())["questions"]}
    B = {q["id"]: q for q in json.loads((HERE / "questions" / "corpusB.json").read_text())["questions"]}
    items = []
    for qid, lab in L["corpusA"].items():
        for it in lab.get("items", []):
            items.append(("A", FORMAT[it["doc"]], qid, it))
    for qid, by in L["corpusB"].items():
        for fmt, lab in by.items():
            for it in lab.get("items", []):
                items.append(("B", fmt, qid, it))
    picked, seen = [], set()

    def take(reason, entry):
        key = (entry[0], entry[1], entry[2], entry[3]["value"])
        if key not in seen:
            seen.add(key)
            picked.append((reason, entry))

    for corpus in ("A", "B"):
        for fmt in ("pdf", "docx", "md"):
            pool = [e for e in items if e[0] == corpus and e[1] == fmt and e[3]["where"] == "table"]
            for e in rng.sample(pool, min(6, len(pool))):
                take(f"random {corpus}/{fmt}", e)
    for e in items:
        if e[3].get("occurrences_in_block", 0) > 1:
            take("value occurs more than once", e)
        if e[3]["extraction"] != "present":
            take("not plainly present", e)
    multi = [q for q in list(A) + list(B) if len((A.get(q) or B.get(q))["evidence"]) > 2]
    for q in rng.sample(multi, min(6, len(multi))):
        for e in items:
            if e[2] == q and e[1] in ("pdf", "docx", "md") and (e[0] == "A" or e[1] == "docx"):
                take(f"multi-evidence question {q}", e)
    lines = []
    for reason, (corpus, fmt, qid, it) in picked:
        lines += [
            f"[{reason}] {corpus} {fmt} {qid} where={it['where']} value={it['value']!r} ids={it.get('missing_ids')}",
            f"  label: {it['extraction']} / {it['colocation']} (occurrences {it.get('occurrences_in_block')})",
            context(it),
            "",
        ]
    (HERE / "spotcheck.txt").write_text("\n".join(lines) + "\n")
    print(len(picked), "items")


if __name__ == "__main__":
    main()
