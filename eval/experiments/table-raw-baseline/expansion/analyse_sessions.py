"""Cross-document Raw baseline, end-to-end: mechanical facts of every analyser session, the blind judging packets, and
(once verdicts exist) the joined results. Generated outputs; do not edit them.

Steps:
- ``facts``: reads ``runs/<run>/analyser/<library>/<condition>/<question>/session.json`` and ``process.json`` and writes
  ``runs/<run>/sessions.json``, per session:
  - outcome, state, processes (a resume follows a pause or an interruption), exit codes, wall-clock seconds;
  - steps (model calls), tokens (input, cached, output), tool calls by name, failed calls, the tool path in order, and
    every search (method, query);
  - **evidence shown**: for each frozen evidence item, whether its value (``label.norm``, the labeller's matching)
    occurs in any tool result the model received, at which call first, and the **path** that showed it, from the
    event's own record of what it retrieved and showed: ``table unit`` (a search returned a Raw table unit holding it),
    ``table block`` (a read showed the canonical table block), ``text unit`` (a search returned a text FEU holding it:
    caption, note or prose), ``text read`` (a read showed it outside the table block), or ``other``;
  - **citations**: answer validation, the sources cited, whether any cited source is (a unit or block of) the gold
    table, and whether every evidence value shown in the answer occurs in a cited source's shown text (mechanical
    support, lower bound: values the answer reformats are not matched);
  - the direct-retrieval outcome for the same question and library (``results.json``), for the comparison.
- ``packets``: blind judging packets ``runs/<run>/judging/packet-NN.json`` (answers grouped by question, condition and
  library hidden behind random ids, order shuffled with a fixed seed) and the private ``judging/key.json``.
- ``join``: reads ``judging/verdicts-NN.json`` and writes ``runs/<run>/sessions.json`` with each verdict attached.

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/expansion/analyse_sessions.py facts|packets|join [run-id]
"""

import json
import random
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analyse_expansion import FORMAT, Library, load  # noqa: E402
from label import norm  # noqa: E402

LIBRARIES = ("A", "B-md", "B-docx", "B-pdf")
CONDITIONS = ("base", "raw")
SEARCH_TOOLS = {"search_collection"}
KEY = re.compile(r"(?:^|\n)\[([A-Z]+\d+)\] ")


def questions(name: str) -> list[dict]:
    return load(HERE / "questions" / ("corpusA.json" if name == "A" else "corpusB.json"))["questions"]


def fmt_of(name: str, q: dict) -> str:
    if name != "A":
        return name.split("-")[1]
    return FORMAT.get(q["gold"][0].split(":")[0] if q["gold"] else q["id"], "pdf")


def labels_of(labels: dict, name: str, q: dict, fmt: str) -> dict:
    return labels["corpusA"][q["id"]] if name == "A" else labels["corpusB"][q["id"]][fmt]


def table_blocks(out: Path, name: str, state: dict) -> dict[str, dict[str, str]]:
    """Per condition: table block ID -> table id (``doc:Tn``); Base's matched to Raw's by document and location."""
    raw = state["libraries"][name]["raw"]["documents"]
    by_raw = {t["block_id"]: f"{key}:T{t['table']}" for key, d in raw.items() for t in d["tables"]}

    def located(condition: str) -> dict[tuple, str]:
        docs = {d["document_id"]: key for key, d in state["libraries"][name][condition]["documents"].items()}
        connection = sqlite3.connect(out / name / condition / "yada.db")
        rows = connection.execute("SELECT id, document_id, source_location FROM blocks WHERE type = 'table'").fetchall()
        connection.close()
        return {(docs[d], loc): i for i, d, loc in rows}

    raw_loc, base_loc = located("raw"), located("base")
    base = {base_loc[k]: by_raw[i] for k, i in raw_loc.items() if i in by_raw and k in base_loc}
    if len(base) != len(by_raw):
        sys.exit(f"{name}: Base and Raw table blocks do not match by location")
    return {"raw": by_raw, "base": base}


def segments(content: str) -> dict[str, str]:
    """A tool result's passages by their key ([S3] ...), as shown to the model."""
    out, marks = {}, list(KEY.finditer(content or ""))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(content)
        out.setdefault(m.group(1), content[m.start() : end].strip())
    return out


def gold_tables_of(q: dict, lib: Library) -> set[str]:
    return {t for g in q["gold"] for t in lib.tables(g)}


def session_facts(folder: Path, q: dict, lab: dict, lib: Library, blocks: dict[str, str], fmt: str) -> dict:
    if not (folder / "session.json").exists():
        return {"missing": True}
    s = load(folder / "session.json")
    processes = load(folder / "process.json")
    finished = {e["call_id"]: e for e in s["events"] if e["type"] == "tool_finished"}
    started = [e["call"] for e in s["events"] if e["type"] == "tool_started"]
    gold = gold_tables_of(q, lib)
    shown_text: dict[str, str] = {}
    calls = []
    for call in started:
        e = finished.get(call["id"], {})
        content = e.get("content") or ""
        shown_text.update({k: v for k, v in segments(content).items() if k not in shown_text})
        calls.append(
            {
                "name": call["name"],
                "arguments": call["arguments"],
                "failed": e.get("failed"),
                "n": norm(content, fmt),
                "units": [u for r in e.get("retrieved") or [] for u in r["unit_ids"]],
                "blocks": [b for n in e.get("notes") or [] if n.get("type") == "shown" for b in n["block_ids"]],
            }
        )
    items = []
    for it in lab.get("items", []):
        v = norm(it["value"], fmt)
        first = next((i for i, c in enumerate(calls) if v and v in c["n"]), None)
        path = None
        if first is not None:
            c = calls[first]
            holding = [u for u in c["units"] if u in lib.unit and v in lib.unit[u]["n"]]
            if any(lib.unit[u]["table"] for u in holding):
                path = "table unit"
            elif any(b in blocks for b in c["blocks"]) and c["name"] not in SEARCH_TOOLS:
                path = "table block"
            elif holding:
                path = "text unit"
            elif c["name"] not in SEARCH_TOOLS:
                path = "text read"
            else:
                path = "other"
        items.append(
            {
                "value": it["value"],
                "where": it["where"],
                "shown": first is not None,
                "first_call": None if first is None else first + 1,
                "first_tool": None if first is None else calls[first]["name"],
                "path": path,
            }
        )
    sources = s.get("sources") or []
    gold_units = {u for t in gold for u in lib.units_of_table.get(t, [])}
    cited_gold = any(
        (src.get("unit_id") in gold_units) or any(blocks.get(b) in gold for b in src.get("block_ids") or [])
        for src in sources
    )
    answer = s.get("answer") or ""
    cited_n = norm(" ".join(shown_text.get(src["key"], "") for src in sources), fmt)
    stated = [i for i in lab.get("items", []) if norm(i["value"], fmt) and norm(i["value"], fmt) in norm(answer, fmt)]
    tokens = (s.get("tokens") or {}).get("model") or {}
    curator = (s.get("tokens") or {}).get("curator") or {}
    return {
        "outcome": s.get("outcome"),
        "state": s.get("state"),
        "resumes": len(processes) - 1,
        "processes": len(processes),
        "exit_codes": [p["exit_code"] for p in processes],
        "seconds": round(sum(p["seconds"] for p in processes), 1),
        "steps": s.get("model_calls"),
        "tokens_in": tokens.get("input"),
        "tokens_cached": tokens.get("cached"),
        "tokens_out": tokens.get("output"),
        "curated": bool(curator.get("input")),
        "curator_tokens_in": curator.get("input"),
        "curator_tokens_out": curator.get("output"),
        "tool_calls": len(calls),
        "tools": dict(Counter(c["name"] for c in calls)),
        "path": [c["name"] for c in calls],
        "failed_calls": sum(1 for c in calls if c["failed"]),
        "searches": [
            {"method": c["arguments"].get("method"), "query": c["arguments"].get("query")}
            for c in calls
            if c["name"] in SEARCH_TOOLS
        ],
        "items": items,
        "all_evidence_shown": bool(items) and all(i["shown"] for i in items),
        "gold_table_shown": any(
            any(lib.unit.get(u, {}).get("table") in gold for u in c["units"])
            or any(blocks.get(b) in gold for b in c["blocks"])
            for c in calls
        ),
        "validation": s.get("validation"),
        "warnings": s.get("warnings"),
        "cited": len(sources),
        "cited_gold_table": cited_gold,
        "values_in_answer": len(stated),
        "values_in_answer_cited": sum(1 for i in stated if norm(i["value"], fmt) in cited_n),
        "answer": answer,
        "cited_passages": [{"key": src["key"], "text": shown_text.get(src["key"], "")} for src in sources],
    }


def facts(out: Path) -> dict:
    state = load(out / "run.json")
    labels = load(HERE / "labels.json")
    direct = load(out / "results.json")["results"]
    sessions: dict = {}
    for name in LIBRARIES:
        tb = table_blocks(out, name, state)
        for condition in CONDITIONS:
            lib = Library(out, name, condition, state)
            for q in questions(name):
                fmt = fmt_of(name, q)
                lab = labels_of(labels, name, q, fmt)
                rec = session_facts(out / "analyser" / name / condition / q["id"], q, lab, lib, tb[condition], fmt)
                d = direct[name][condition][q["id"]]
                rec["direct"] = {
                    "table_found_top5": d["combined"].get("table_found_top5"),
                    "table_found_top10": d["combined"].get("table_found_top10"),
                    "all_evidence_any_unit_top5": d["combined"].get("all_evidence_any_unit_top5"),
                    "all_evidence_any_unit_top10": d["combined"].get("all_evidence_any_unit_top10"),
                    "all_evidence_table_units_top5": d["combined"].get("all_evidence_table_units_top5"),
                    "semantic_gold_rank": d["semantic"].get("gold_rank"),
                }
                rec.update({"format": fmt, "need": q["need"], "origin": q["origin"].split("/")[0]})
                sessions.setdefault(name, {}).setdefault(condition, {})[q["id"]] = rec
    return sessions


def readable(text: str, limit: int) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text[:limit] + (" …[truncated]" if len(text) > limit else "")


def packets(out: Path) -> None:
    sessions = load(out / "sessions.json")
    rng = random.Random(20261214)
    groups, key = [], {}
    used = set()
    for corpus, names in (("A", ("A",)), ("B", ("B-md", "B-docx", "B-pdf"))):
        for q in questions(names[0]):
            entries = []
            for name in names:
                for condition in CONDITIONS:
                    rec = sessions[name][condition][q["id"]]
                    while True:
                        aid = f"X{rng.randrange(10**5):05d}"
                        if aid not in used:
                            used.add(aid)
                            break
                    key[aid] = {"library": name, "condition": condition, "question": q["id"]}
                    entries.append(
                        {
                            "answer_id": aid,
                            "format": rec["format"] if corpus == "B" else None,
                            "session_finished": rec.get("state") == "finished",
                            "answer": readable(rec.get("answer") or "(no answer: the session did not finish)", 6000),
                            "cited_passages": [
                                {"key": p["key"], "text": readable(p["text"], 1200)}
                                for p in rec.get("cited_passages", [])[:8]
                            ],
                        }
                    )
            rng.shuffle(entries)
            groups.append(
                {
                    "corpus": corpus,
                    "question_id": q["id"],
                    "question": q["text"],
                    "need": q["need"],
                    "expected": q["expected"],
                    "evidence": [{"value": e["value"], "where": e["where"]} for e in q["evidence"]],
                    "answers": entries,
                }
            )
    folder = out / "judging"
    folder.mkdir(exist_ok=True)
    a = [g for g in groups if g["corpus"] == "A"]
    b = [g for g in groups if g["corpus"] == "B"]
    chunks = [a[i : i + 22] for i in range(0, len(a), 22)] + [b[i : i + 9] for i in range(0, len(b), 9)]
    for n, chunk in enumerate(chunks, 1):
        (folder / f"packet-{n:02d}.json").write_text(
            json.dumps({"questions": chunk}, indent=1, ensure_ascii=False) + "\n"
        )
    (folder / "key.json").write_text(json.dumps(key, indent=1) + "\n")
    print(f"{len(chunks)} packets, {len(key)} answers")


def join(out: Path) -> None:
    sessions = load(out / "sessions.json")
    key = load(out / "judging" / "key.json")
    seen = set()
    for path in sorted((out / "judging").glob("verdicts-*.json")):
        for v in load(path)["verdicts"]:
            k = key[v["answer_id"]]
            sessions[k["library"]][k["condition"]][k["question"]]["judgement"] = v
            seen.add(v["answer_id"])
    missing = sorted(set(key) - seen)
    (out / "sessions.json").write_text(json.dumps(sessions, indent=1, ensure_ascii=False) + "\n")
    print(f"joined {len(seen)} verdicts; missing {len(missing)}: {missing[:10]}")


def main() -> None:
    step = sys.argv[1]
    out = HERE.parent / "runs" / (sys.argv[2] if len(sys.argv) > 2 else "expansion-001")
    if step == "facts":
        (out / "sessions.json").write_text(json.dumps(facts(out), indent=1, ensure_ascii=False) + "\n")
        print("wrote sessions.json")
    elif step == "packets":
        packets(out)
    elif step == "join":
        join(out)


if __name__ == "__main__":
    main()
