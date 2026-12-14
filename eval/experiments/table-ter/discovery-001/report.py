"""Scores discovery 001's run and writes results.json and RESULTS.md (standard library; nothing is re-run).

Discoverability only, never answer correctness.

- **Direct semantic search** (per question and configuration): the expected table's rank among the three, its
  score, the best other table's score, the margin (expected minus best other; negative when it is not first),
  first place, reciprocal rank. Negative controls: the top table and its score, compared with the lowest score any
  expected table reached in the same configuration.
- **Analyser discovery** (from each exported session): every search call (tool, query or arguments, and the tables
  its results listed, in order), the number of searches, where the expected table first appeared in the first
  search's results, the tables the analyser read, the tables its answer identifies, and whether the expected table
  was discovered. A table is *identified* when the answer cites one of its passages (a verified source) or names the
  document itself ("[D1]" or "table-1.md"): some answers name the document without citing a passage, and their
  citation check then reads "unverifiable". Both are kept apart (``tables_cited``, ``tables_named``).
  Negative controls: any identified table is a false discovery.

Questions affected by excluded source information (DECISIONS.md) carry their flag, so their failures are not read as
failures of D or E.

Usage (from this folder): python3 report.py [run-id]
"""

import json
import re
import statistics
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CONFIGS = ("D", "E")
TABLE_OF_FILE = {"table-1": "PGS", "table-2": "T03", "table-3": "T05"}
SOURCE_LIMITATION = {
    "H1": "caption excluded (topic)",
    "H5": "caption excluded (topic)",
    "H6": "footnote excluded (meaning of [p])",
    "H2": "caption excluded (what is counted), partly",
    "H3": "caption excluded (what is counted), partly",
    "H4": "caption excluded (what is counted), partly",
    "S1": "surrounding prose excluded by design (topic)",
}
SEARCH_TOOLS = ("search",)
READ_TOOLS = ("read_document", "read_section", "read_page")
RESULT_LINE = re.compile(r"^\[S\d+\] \[D\d+\] (table-\d)\.md(?: · score ([0-9.]+))?", re.M)


def tables_in(text: str) -> list[str]:
    seen: list[str] = []
    for match in RESULT_LINE.finditer(text or ""):
        table = TABLE_OF_FILE[match.group(1)]
        if table not in seen:
            seen.append(table)
    return seen


def semantic_scores(ranking: list[dict], expected: str | None) -> dict[str, Any]:
    order = [m["table"] for m in ranking]
    scores = {m["table"]: round(m["score"], 4) for m in ranking}
    if expected is None:
        return {"order": order, "scores": scores, "top": order[0], "top_score": scores[order[0]]}
    best_other = max(s for t, s in scores.items() if t != expected)
    rank = order.index(expected) + 1
    return {
        "order": order,
        "scores": scores,
        "rank": rank,
        "expected_score": scores[expected],
        "best_other_score": best_other,
        "margin": round(scores[expected] - best_other, 4),
        "first": rank == 1,
        "reciprocal_rank": 1 / rank,
    }


def analyser(folder: Path, expected: str | None) -> dict[str, Any]:
    session = json.loads((folder / "session.json").read_text())
    process = json.loads((folder / "process.json").read_text())
    searches, read = [], []
    for call in session["tool_calls"]:
        name = call["name"]
        if any(t in name for t in SEARCH_TOOLS):
            args = call["arguments"]
            searches.append(
                {
                    "tool": name,
                    "query": args.get("query") or args.get("text") or args.get("terms"),
                    "method": args.get("method") or args.get("mode"),
                    "tables_returned": tables_in(call["result"] or ""),
                    "failed": call["failed"],
                }
            )
        elif name in READ_TOOLS:
            for table in tables_in(call["result"] or "") or [
                TABLE_OF_FILE.get(m) for m in re.findall(r"(table-\d)\.md", call["result"] or "")[:1]
            ]:
                if table and table not in read:
                    read.append(table)
    keys = {}
    for call in session["tool_calls"]:
        keys |= {k: TABLE_OF_FILE[f] for k, f in re.findall(r"\[(D\d+)\] (table-\d)\.md", call["result"] or "")}
    answer = session["answer"] or ""
    named = [
        t
        for t in ("PGS", "T03", "T05")
        if any(keys.get(k) == t for k in re.findall(r"\b(D\d+)\b", answer))
        or f"{next(f for f, x in TABLE_OF_FILE.items() if x == t)}.md" in answer
    ]
    cited: list[str] = []
    for source in session["sources"]:
        label = (source.get("label") or "").removesuffix(".md")
        table = TABLE_OF_FILE.get(label)
        if table and table not in cited:
            cited.append(table)
    first = searches[0]["tables_returned"] if searches else []
    record: dict[str, Any] = {
        "outcome": session["outcome"],
        "validation": session["validation"],
        "processes": len(process),
        "seconds": round(sum(p["seconds"] for p in process), 1),
        "model_calls": session["model_calls"],
        "tool_calls": [c["name"] for c in session["tool_calls"]],
        "searches": searches,
        "search_count": len(searches),
        "tables_read": read,
        "tables_cited": cited,
        "tables_named": named,
        "tables_identified": [t for t in ("PGS", "T03", "T05") if t in cited or t in named],
    }
    if expected is None:
        record["false_discovery"] = bool(record["tables_identified"])
    else:
        record["first_search_rank"] = first.index(expected) + 1 if expected in first else None
        record["surfaced_by_search"] = any(expected in s["tables_returned"] for s in searches)
        record["discovered"] = expected in record["tables_identified"]
        record["discovered_with_cited_passage"] = expected in cited
        record["other_tables_cited"] = [t for t in record["tables_identified"] if t != expected]
    return record


def mean(values: list[float]) -> float | None:
    return round(statistics.fmean(values), 4) if values else None


def main(run_id: str) -> None:
    out = HERE / "runs" / run_id
    run = json.loads((out / "run.json").read_text())
    semantic = json.loads((out / "semantic.json").read_text())
    qdoc = json.loads((HERE / "questions.json").read_text())
    qs = [*qdoc["questions"], *[{**n, "negative": True} for n in qdoc["optional_negative_controls"]]]
    judged = out / "judgements.json"
    verdicts = json.loads(judged.read_text())["judgements"] if judged.exists() else {}
    results: dict[str, Any] = {"run": run_id, "questions": {}}
    first_pass = out / "semantic.first-pass.json"
    if first_pass.exists():
        a = json.loads(first_pass.read_text())
        results["semantic_repeat"] = {
            "max_abs_score_difference": round(
                max(
                    abs(x["score"] - y["score"])
                    for c in a
                    for q in a[c]
                    for x, y in zip(a[c][q], semantic[c][q], strict=True)
                ),
                4,
            ),
            "same_order": all(
                [x["table"] for x in a[c][q]] == [y["table"] for y in semantic[c][q]] for c in a for q in a[c]
            ),
        }
    for q in qs:
        expected = q["table"]
        entry: dict[str, Any] = {
            "table": expected,
            "intention": q["intention"],
            "negative": q.get("negative", False),
            "source_limitation": SOURCE_LIMITATION.get(q["id"]),
        }
        for c in CONFIGS:
            entry[c] = {"semantic": semantic_scores(semantic[c][q["id"]], expected)}
            folder = out / "analyser" / c / q["id"]
            if (folder / "session.json").exists():
                entry[c]["analyser"] = analyser(folder, expected)
                if q["id"] in verdicts.get(c, {}):
                    entry[c]["analyser"]["verdict"] = verdicts[c][q["id"]]
        results["questions"][q["id"]] = entry

    def aggregate(ids: list[str]) -> dict[str, Any]:
        agg: dict[str, Any] = {}
        for c in CONFIGS:
            sem = [results["questions"][i][c]["semantic"] for i in ids]
            ana = [results["questions"][i][c].get("analyser") for i in ids]
            ana = [a for a in ana if a]
            agg[c] = {
                "questions": len(ids),
                "first_place": sum(s["first"] for s in sem),
                "mrr": mean([s["reciprocal_rank"] for s in sem]),
                "mean_expected_score": mean([s["expected_score"] for s in sem]),
                "mean_margin": mean([s["margin"] for s in sem]),
                "min_margin": min(s["margin"] for s in sem),
                "analysed": len(ana),
                "verdict_found": sum(a.get("verdict", {}).get("verdict") == "found" for a in ana),
                "verdict_found_unconfirmed": sum(
                    a.get("verdict", {}).get("verdict") == "found, relevance unconfirmed" for a in ana
                ),
                "discovered": sum(a["discovered"] for a in ana),
                "discovered_with_cited_passage": sum(a["discovered_with_cited_passage"] for a in ana),
                "surfaced_by_search": sum(a["surfaced_by_search"] for a in ana),
                "mean_searches": mean([a["search_count"] for a in ana]),
                "other_tables_cited": sum(bool(a["other_tables_cited"]) for a in ana),
            }
        return agg

    positives = [i for i, e in results["questions"].items() if not e["negative"]]
    results["per_configuration"] = aggregate(positives)
    results["per_table"] = {
        t: aggregate([i for i in positives if results["questions"][i]["table"] == t]) for t in ("PGS", "T03", "T05")
    }
    results["unaffected_by_source_limitations"] = aggregate(
        [i for i in positives if not results["questions"][i]["source_limitation"]]
    )
    results["lowest_expected_score"] = {
        c: min(results["questions"][i][c]["semantic"]["expected_score"] for i in positives) for c in CONFIGS
    }
    (out / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    write_markdown(out, run, results, {q["id"]: q for q in qs})
    print(json.dumps(results["per_configuration"], indent=1))


def write_markdown(out: Path, run: dict, r: dict, qs: dict) -> None:
    L: list[str] = []
    a = L.append

    def ana_cell(x: dict | None, negative: bool) -> str:
        if not x:
            return "—"
        verdict = x.get("verdict", {}).get("verdict")
        note = x.get("verdict", {}).get("note")
        if negative:
            return f"**{verdict or '?'}**; {x['search_count']} search(es)" + (f". {note}" if note else "")
        found = (
            ("**found**" if x["discovered_with_cited_passage"] else "**found** (named, no cited passage)")
            if x["discovered"]
            else "**not found**"
        )
        extra = f"; also cited {', '.join(x['other_tables_cited'])}" if x["other_tables_cited"] else ""
        first = x["first_search_rank"] if x["first_search_rank"] is not None else "-"
        if verdict:
            return f"**{verdict}**; {x['search_count']} search(es), first-search rank {first}" + (
                f". {note}" if note else ""
            )
        return f"{found}; {x['search_count']} search(es), first-search rank {first}{extra}"

    a(f"# Discovery 001 results ({r['run']}): whole-table D vs whole-table E")
    a("")
    a("Generated by `report.py` from the run's stored outputs. Discoverability only; answers were not scored.")
    a("Analyser verdicts are Mike's reading of each answer (`judgements.json`, with the quote it rests on).")
    if "semantic_repeat" in r:
        rep = r["semantic_repeat"]
        a(
            "Semantic search was run twice on the same libraries: the order was "
            f"{'identical' if rep['same_order'] else 'different'}, scores moved by at most "
            f"{rep['max_abs_score_difference']} (query embeddings are not bit-stable in Ollama), "
            "so score or margin differences below about 0.005 are noise."
        )
    a("")
    a("## Per configuration (16 approved questions)")
    a("")
    a(
        "| Configuration | First place | MRR | Mean expected score | Mean margin | Smallest margin "
        "| Analyser verdict: found | found, unconfirmed | Surfaced by a search | Mean searches "
        "| Cited a passage of it |"
    )
    a("|---|---|---|---|---|---|---|---|---|---|---|")
    for c, v in r["per_configuration"].items():
        a(
            f"| {c} | {v['first_place']}/{v['questions']} | {v['mrr']:.3f} | {v['mean_expected_score']:.3f} "
            f"| {v['mean_margin']:.3f} | {v['min_margin']:.3f} | {v['verdict_found']}/{v['analysed']} "
            f"| {v['verdict_found_unconfirmed']} | {v['surfaced_by_search']}/{v['analysed']} "
            f"| {v['mean_searches']:.2f} | {v['discovered_with_cited_passage']}/{v['analysed']} |"
        )
    a("")
    a("## Per table")
    a("")
    a(
        "| Table | Config | First place | Mean expected score | Mean margin | Smallest margin "
        "| Analyser verdict: found |"
    )
    a("|---|---|---|---|---|---|---|")
    for t, agg in r["per_table"].items():
        for c, v in agg.items():
            a(
                f"| {t} | {c} | {v['first_place']}/{v['questions']} | {v['mean_expected_score']:.3f} "
                f"| {v['mean_margin']:.3f} | {v['min_margin']:.3f} | {v['verdict_found']}/{v['analysed']} |"
            )
    a("")
    a("## Per question")
    a("")
    a(
        "Scores are cosine similarities from YADA's semantic search; margin = expected table's score minus the best "
        "other table's. Δ = E's margin minus D's. ⚑ marks questions affected by excluded source information "
        "(DECISIONS.md): their results are source limitations, not representation failures."
    )
    a("")
    a("| Q | Intention | Table | D score / margin | E score / margin | Δ margin | Analyser D | Analyser E |")
    a("|---|---|---|---|---|---|---|---|")
    for i, e in r["questions"].items():
        if e["negative"]:
            continue
        d, x = e["D"]["semantic"], e["E"]["semantic"]
        flag = f" ⚑ {e['source_limitation']}" if e["source_limitation"] else ""
        a(
            f"| {i}{flag} | {e['intention']} | {e['table']} | {d['expected_score']:.3f} / {d['margin']:.3f} "
            f"| {x['expected_score']:.3f} / {x['margin']:.3f} | {x['margin'] - d['margin']:+.3f} "
            f"| {ana_cell(e['D'].get('analyser'), False)} | {ana_cell(e['E'].get('analyser'), False)} |"
        )
    a("")
    a("## Negative controls (reported separately)")
    a("")
    a(
        f"Lowest score any expected table reached: D {r['lowest_expected_score']['D']:.3f}, "
        f"E {r['lowest_expected_score']['E']:.3f}."
    )
    a("")
    a("| Q | Question | D: top table (score) | E: top table (score) | Analyser D | Analyser E |")
    a("|---|---|---|---|---|---|")
    for i, e in r["questions"].items():
        if not e["negative"]:
            continue
        d, x = e["D"]["semantic"], e["E"]["semantic"]
        a(
            f"| {i} | {qs[i]['text']} | {d['top']} ({d['top_score']:.3f}) | {x['top']} ({x['top_score']:.3f}) "
            f"| {ana_cell(e['D'].get('analyser'), True)} | {ana_cell(e['E'].get('analyser'), True)} |"
        )
    a("")
    a("## Analyser searches, as formulated")
    a("")
    for i, e in r["questions"].items():
        a(f"**{i}** ({e['table'] or 'none'}): {qs[i]['text']}")
        a("")
        for c in CONFIGS:
            x = e[c].get("analyser")
            if not x:
                continue
            a(f"- {c}: tools {' → '.join(x['tool_calls'])}")
            for s in x["searches"]:
                a(f"  - {s['tool']} ({s['method']}): “{s['query']}” → {', '.join(s['tables_returned']) or 'nothing'}")
            a(
                f"  - read: {', '.join(x['tables_read']) or 'none'}; cited: {', '.join(x['tables_cited']) or 'none'}; "
                f"named: {', '.join(x['tables_named']) or 'none'}; outcome {x['outcome']}, citations {x['validation']}"
            )
        a("")
    (out / "RESULTS.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "run-001")
