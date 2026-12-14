"""Raw-table baseline: discoverability across Base, Raw (run-001) and Descriptor (descriptor-001). Generated output:
``runs/bert/descriptor-001/comparison.json`` and ``COMPARISON.md`` (do not edit).

Discoverability only; answer correctness, interpretation and sufficiency are deferred by decision.

Retrieval, per question and condition (ranks over every unit of the condition's library, 1-based):
- gold table: the best-ranked unit of a gold table (Raw: its raw-content unit; Descriptor: any of its description
  units), its score, and its margin over the best unit not of a gold table;
- prose holder: the best text FEU holding the answer in prose (``report.PROSE_MARKERS``), for questions with one;
- answer-holding unit: the better of the two.
Complementarity is an analysis of overlapping failures (the better of Raw's and Descriptor's ranks per question), not
a condition: no library holds both.

Analyser, per session: the first tool call whose result held the gold table's raw content (``RAW_MARKERS``: a data
string unique to each table's parsed text) and, in Descriptor, the first that held a description unit of a gold table
(its first 60 characters); the tool and search method; whether the raw table was shown after the description.

Usage (from the repository root): uv run python eval/experiments/table-raw-baseline/compare.py
"""

import json
import sqlite3
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from report import PROSE_MARKERS  # noqa: E402

RUN001 = HERE / "runs" / "bert" / "run-001"
DESC = HERE / "runs" / "bert" / "descriptor-001"
CONDITIONS = ("base", "raw", "descriptor")
METHODS = ("semantic", "lexical_any", "lexical_all")
RAW_MARKERS = {
    "T1": "BiLSTM+ELMo+Attn 76.4/76.1",
    "T2": "#1 Ensemble - nlnet",
    "T3": "#1 Single - MIR-MRC",
    "T4": "ESIM+GloVe 51.9 52.7",
    "T5": "LTR & No NSP 82.1",
    "T6": "3 768 12 5.84",
    "T7": "Weighted Sum Last Four Hidden 95.9",
    "T8": "80% 10% 10% 84.2",
}


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def library(condition: str) -> Path:
    return (DESC if condition == "descriptor" else RUN001) / "libraries" / condition


def units(condition: str) -> dict[str, str]:
    connection = sqlite3.connect(library(condition) / "yada.db")
    rows = dict(connection.execute("SELECT id, text FROM units").fetchall())
    connection.close()
    return rows


def labels(condition: str) -> dict[str, str]:
    if condition == "base":
        return {}
    run = (
        load(DESC / "run.json")["library"]
        if condition == "descriptor"
        else load(RUN001 / "run.json")["libraries"]["raw"]
    )
    return {p["unit_id"]: f"T{t['table']}" for t in run["tables"] for p in t["units"]}


def rank(ranking: list, label: dict[str, str], q: dict[str, Any], holders: set[str]) -> dict[str, Any]:
    gold = set(q["gold"])
    out: dict[str, Any] = {"gold_rank": None, "gold_score": None, "margin": None, "prose_rank": None, "top": None}
    best_other = None
    for i, (unit, score) in enumerate(ranking, 1):
        name = label.get(unit, "text")
        if i == 1:
            out["top"], out["top_score"] = name, score
        if name in gold:
            if out["gold_rank"] is None:
                out["gold_rank"], out["gold_score"] = i, score
        elif best_other is None:
            best_other = score
        if unit in holders and out["prose_rank"] is None:
            out["prose_rank"] = i
    if out["gold_score"] is not None and best_other is not None:
        out["margin"] = round(out["gold_score"] - best_other, 4)
    found = [x for x in (out["gold_rank"], out["prose_rank"]) if x]
    out["answer_rank"] = min(found) if found else None
    return out


def first_encounters(folder: Path, q: dict[str, Any], desc_markers: dict[str, list[str]]) -> dict[str, Any]:
    s = load(folder / "session.json")
    calls = s.get("tool_calls") or []
    raw_seen = desc_seen = None
    for i, call in enumerate(calls, 1):
        result = call.get("result") or ""
        how = {"call": i, "tool": call["name"], "method": call["arguments"].get("method")}
        if raw_seen is None and any(RAW_MARKERS[t] in result for t in q["gold"]):
            raw_seen = how
        if desc_seen is None and any(m in result for t in q["gold"] for m in desc_markers.get(t, [])):
            desc_seen = how
    return {
        "calls": len(calls),
        "searches": sum(1 for c in calls if c["name"] == "search_collection"),
        "tools": dict(Counter(c["name"] for c in calls)),
        "raw_table_first": raw_seen,
        "description_first": desc_seen,
        "outcome": s.get("outcome"),
        "validation": s.get("validation"),
        "tokens_in": (s.get("tokens") or {}).get("model", {}).get("input"),
    }


def main() -> None:
    qs = load(HERE / "questions.json")["questions"]
    retrieval = {**load(RUN001 / "retrieval.json"), **load(DESC / "retrieval.json")}
    desc_texts = units("descriptor")
    desc_label = labels("descriptor")
    desc_markers: dict[str, list[str]] = {}
    for unit, table in desc_label.items():
        desc_markers.setdefault(table, []).append(" ".join(desc_texts[unit].split())[:60])
    holders = {}
    for c in CONDITIONS:
        texts, lab = units(c), labels(c)
        holders[c] = {
            qid: {u for u, t in texts.items() if u not in lab and all(m in t for m in ms)}
            for qid, ms in PROSE_MARKERS.items()
        }
    result: dict[str, Any] = {"questions": {}}
    for q in qs:
        entry: dict[str, Any] = {"text": q["text"], "gold": q["gold"], "need": q["need"], "prose": q["prose"]}
        for c in CONDITIONS:
            lab = labels(c)
            entry[c] = {m: rank(retrieval[c][q["id"]][m], lab, q, holders[c].get(q["id"], set())) for m in METHODS}
            folder = (DESC if c == "descriptor" else RUN001) / "analyser" / c / q["id"]
            entry[c]["analyser"] = first_encounters(folder, q, desc_markers if c == "descriptor" else {})
        result["questions"][q["id"]] = entry
    (DESC / "comparison.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    (DESC / "COMPARISON.md").write_text(render(qs, result), encoding="utf-8")
    print(f"wrote {DESC / 'COMPARISON.md'}")


def fmt(v: Any) -> str:
    if v is None:
        return "–"  # noqa: RUF001 (intended Unicode)
    return f"{v:.3f}" if isinstance(v, float) else str(v)


def render(qs: list[dict[str, Any]], result: dict[str, Any]) -> str:
    R = result["questions"]
    gq = [q for q in qs if q["gold"]]
    L = ["# Raw-table baseline: discoverability in Base, Raw and Descriptor (generated by compare.py)", ""]
    L += ["Ranks are over every unit of the condition's library; – means not retrieved or not applicable.", ""]  # noqa: RUF001 (intended Unicode)
    for m in METHODS:
        L += [f"## {m}: {len(gq)} questions with a gold table", ""]
        L += [
            "| Condition | Gold table at 1 | in top 5 | MRR | median rank | mean score | mean margin | "
            "Answer-holding unit at 1 | in top 5 |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for c in CONDITIONS:
            rk = [R[q["id"]][c][m]["gold_rank"] for q in gq]
            sc = [R[q["id"]][c][m]["gold_score"] for q in gq if R[q["id"]][c][m]["gold_score"] is not None]
            mg = [R[q["id"]][c][m]["margin"] for q in gq if R[q["id"]][c][m]["margin"] is not None]
            ar = [R[q["id"]][c][m]["answer_rank"] for q in gq]
            found = [x for x in rk if x]
            L.append(
                f"| {c} | {sum(1 for x in rk if x == 1)} | {sum(1 for x in rk if x and x <= 5)} | "
                f"{statistics.fmean(1 / x if x else 0 for x in rk):.3f} | "
                f"{fmt(statistics.median(found) if found else None)} | "
                f"{fmt(statistics.fmean(sc) if sc else None)} | {fmt(statistics.fmean(mg) if mg else None)} | "
                f"{sum(1 for x in ar if x == 1)} | {sum(1 for x in ar if x and x <= 5)} |"
            )
        both = [
            min(
                [x for x in (R[q["id"]]["raw"][m]["gold_rank"], R[q["id"]]["descriptor"][m]["gold_rank"]) if x]
                or [None]
            )
            if (R[q["id"]]["raw"][m]["gold_rank"] or R[q["id"]]["descriptor"][m]["gold_rank"])
            else None
            for q in gq
        ]
        L += [
            "",
            f"Better of Raw and Descriptor per question (overlap analysis, not a condition): at 1 "
            f"{sum(1 for x in both if x == 1)}, in top 5 {sum(1 for x in both if x and x <= 5)}.",
            "",
        ]

    L += [
        "## Semantic, by question type",
        "",
        "| Group | n | Raw at 1 | Descriptor at 1 | Raw top 5 | Descriptor top 5 | Raw MRR | Descriptor MRR |",
        "|---|---|---|---|---|---|---|---|",
    ]
    groups = [("need", v) for v in sorted({q["need"] for q in gq})] + [
        ("prose", v) for v in sorted({q["prose"] for q in gq})
    ]
    for key, value in groups:
        sub = [q for q in gq if q[key] == value]
        r = [R[q["id"]]["raw"]["semantic"]["gold_rank"] for q in sub]
        d = [R[q["id"]]["descriptor"]["semantic"]["gold_rank"] for q in sub]
        L.append(
            f"| {key}={value} | {len(sub)} | {sum(1 for x in r if x == 1)} | {sum(1 for x in d if x == 1)} | "
            f"{sum(1 for x in r if x and x <= 5)} | {sum(1 for x in d if x and x <= 5)} | "
            f"{statistics.fmean(1 / x if x else 0 for x in r):.2f} | "
            f"{statistics.fmean(1 / x if x else 0 for x in d):.2f} |"
        )

    L += [
        "",
        "## Per question, semantic",
        "",
        "| Q | Need | Prose | Gold | Base answer rank | Raw rank | score | margin | "
        "Desc rank | score | margin | Raw top | Desc top |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for q in qs:
        e = R[q["id"]]
        b, r, d = e["base"]["semantic"], e["raw"]["semantic"], e["descriptor"]["semantic"]
        L.append(
            f"| {q['id']} | {q['need']} | {q['prose']} | {','.join(q['gold']) or '–'} | {fmt(b['answer_rank'])} | "  # noqa: RUF001 (intended Unicode)
            f"{fmt(r['gold_rank'])} | {fmt(r['gold_score'])} | {fmt(r['margin'])} | {fmt(d['gold_rank'])} | "
            f"{fmt(d['gold_score'])} | {fmt(d['margin'])} | {r['top']} ({fmt(r['top_score'])}) | "
            f"{d['top']} ({fmt(d['top_score'])}) |"
        )

    L += ["", "## Raw against Descriptor, semantic", ""]
    raw_only = [
        q["id"]
        for q in gq
        if R[q["id"]]["raw"]["semantic"]["gold_rank"] == 1
        and (R[q["id"]]["descriptor"]["semantic"]["gold_rank"] or 99) > 1
    ]
    desc_only = [
        q["id"]
        for q in gq
        if R[q["id"]]["descriptor"]["semantic"]["gold_rank"] == 1
        and (R[q["id"]]["raw"]["semantic"]["gold_rank"] or 99) > 1
    ]
    both1 = [
        q["id"]
        for q in gq
        if R[q["id"]]["raw"]["semantic"]["gold_rank"] == 1 and R[q["id"]]["descriptor"]["semantic"]["gold_rank"] == 1
    ]
    neither = [q["id"] for q in gq if q["id"] not in raw_only + desc_only + both1]
    L += [
        f"- First in both: {len(both1)} ({', '.join(both1)})",
        f"- First in Raw only: {len(raw_only)} ({', '.join(raw_only)})",
        f"- First in Descriptor only: {len(desc_only)} ({', '.join(desc_only)})",
        f"- First in neither: {len(neither)} ({', '.join(neither)})",
        "",
    ]

    L += [
        "## Analyser: first encounter with the gold table",
        "",
        "Raw table: first call whose result held the gold table's parsed content. Description: first call whose result "
        "held one of its description units (Descriptor only).",
        "",
        "| Condition | Sessions | Raw table shown | median first call | via search | via reading | Description shown | "
        "median first call | Raw table shown after description | mean calls |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in CONDITIONS:
        A = [R[q["id"]][c]["analyser"] for q in gq]
        raw = [a["raw_table_first"] for a in A if a["raw_table_first"]]
        des = [a["description_first"] for a in A if a["description_first"]]
        after = sum(
            1
            for a in A
            if a["description_first"]
            and a["raw_table_first"]
            and a["raw_table_first"]["call"] > a["description_first"]["call"]
        )
        same = sum(
            1
            for a in A
            if a["description_first"]
            and a["raw_table_first"]
            and a["raw_table_first"]["call"] == a["description_first"]["call"]
        )
        L.append(
            f"| {c} | {len(A)} | {len(raw)} | {fmt(statistics.median([x['call'] for x in raw]) if raw else None)} | "
            f"{sum(1 for x in raw if x['tool'] == 'search_collection')} | "
            f"{sum(1 for x in raw if x['tool'] != 'search_collection')} | "
            f"{len(des) if c == 'descriptor' else '–'} | "  # noqa: RUF001 (intended Unicode)
            f"{fmt(statistics.median([x['call'] for x in des]) if des else None)} | "
            f"{(str(after) + (' (+' + str(same) + ' same call)' if same else '')) if c == 'descriptor' else '–'} | "  # noqa: RUF001 (intended Unicode)
            f"{statistics.fmean(a['calls'] for a in A):.1f} |"
        )
    L += [
        "",
        "| Q | Base: raw table first | Raw: raw table first | Descriptor: description first | Descriptor: raw table "
        "first |",
        "|---|---|---|---|---|",
    ]

    def show(x: dict[str, Any] | None) -> str:
        return f"{x['call']} {x['tool']}{'/' + x['method'] if x.get('method') else ''}" if x else "no"

    for q in gq:
        e = R[q["id"]]
        L.append(
            f"| {q['id']} | {show(e['base']['analyser']['raw_table_first'])} | "
            f"{show(e['raw']['analyser']['raw_table_first'])} | "
            f"{show(e['descriptor']['analyser']['description_first'])} | "
            f"{show(e['descriptor']['analyser']['raw_table_first'])} |"
        )
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
