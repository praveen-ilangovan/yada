"""Raw-table baseline: scores a run and writes ``results.json`` and ``RESULTS.md`` (generated; do not edit).

Retrieval (direct, no agent), for each question and condition:
- ``semantic``: rank (1-based, over every unit of the library) and score of the best unit of a gold table, its margin
  over the best unit that is not of a gold table, the best near-miss table's rank, and the rank of the best text FEU
  that holds the answer in prose (``PROSE_MARKERS``: a text FEU holds it when it contains every marker).
- ``lexical_all`` / ``lexical_any``: the same ranks in FTS5's relevance order (absent when the unit does not match).

Analyser, for each session: outcome, validation, tool calls by name, searches (method and query), whether each gold
table's content was shown to the model and by which tool first (a table counts as shown when its caption line,
``Table N:``, occurs in a tool result), cited sources that are table blocks, and the independent judgement if
``judgements.json`` exists.

Usage (from the repository root): uv run python eval/experiments/table-raw-baseline/report.py bert [run-id]
"""

import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent

# A text FEU holds the answer (or the part of it prose gives) when it contains every marker. Only questions whose
# answer prose states, in full or in part (labels T+P, part, P), have markers; each must match at least one FEU.
PROSE_MARKERS = {
    "R03": ["SQuAD v2.0 Test F1 to 83.1"],
    "R05": ["even for MRPC"],
    "R06": ["4.5% and 7.0%"],
    "R07": ["problematic when applying"],
    "R08": ["surprisingly robust to different masking"],
    "R09": ["larger models lead to a strict"],
    "R10": ["MASK means that we replace"],
    "R11": ["+5.1 F1 improvement"],
    "R13": ["human annotations of their sentiment"],
    "N03": ["top four hidden"],
    "N05": ["removing NSP hurts performance"],
    "N06": ["obtains a score of 80.5"],
    "N10": ["we only lose 0.1-0.4 F1"],
    "P01": ["learning rate of 2e-5 and a batch size of 16"],
    "P02": ["We use a batch size of 32"],
}
METHODS = ("semantic", "lexical_all", "lexical_any")


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def table_of(run: dict[str, Any]) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """Raw library: unit ID -> table (T1...), block ID -> table, table -> caption line marker."""
    units, blocks = {}, {}
    for record in run["libraries"]["raw"]["tables"]:
        name = f"T{record['table']}"
        blocks[record["block_id"]] = name
        for piece in record["units"]:
            units[piece["unit_id"]] = name
    captions = {f"T{n}": f"Table {n}:" for n in range(1, len(blocks) + 1)}
    return units, blocks, captions


def base_blocks(out: Path, raw_blocks: dict[str, str]) -> dict[str, str]:
    """Base library's table block IDs -> table, matched to Raw's by source location (IDs differ per library)."""
    import sqlite3

    def tables(condition: str) -> list[tuple[str, str]]:
        connection = sqlite3.connect(out / "libraries" / condition / "yada.db")
        rows = connection.execute("SELECT id, source_location FROM blocks WHERE type = 'table'").fetchall()
        connection.close()
        return rows

    by_location = {loc: raw_blocks[i] for i, loc in tables("raw")}
    mapped = {i: by_location[loc] for i, loc in tables("base")}
    if sorted(mapped.values()) != sorted(raw_blocks.values()):
        sys.exit("Base and Raw table blocks do not match by source location")
    return mapped


def text_units(library: Path) -> dict[str, str]:
    import sqlite3

    connection = sqlite3.connect(library / "yada.db")
    rows = dict(connection.execute("SELECT id, text FROM units").fetchall())
    connection.close()
    return rows


def ranks(ranking: list[list[Any]], label: dict[str, str], q: dict[str, Any], holders: set[str]) -> dict[str, Any]:
    gold, near = set(q["gold"]), set(q["near_miss"])
    out: dict[str, Any] = {"top": None, "gold_rank": None, "gold_score": None, "margin": None, "near_miss_rank": None}
    out["prose_rank"] = None if holders else "n/a"
    best_other = None
    for i, (unit, score) in enumerate(ranking, 1):
        name = label.get(unit, "text")
        if i == 1:
            out["top"], out["top_score"] = name, score
        if name in gold and out["gold_rank"] is None:
            out["gold_rank"], out["gold_score"], out["gold_table"] = i, score, name
        elif name not in gold and best_other is None:
            best_other = score
        if name in near and out["near_miss_rank"] is None:
            out["near_miss_rank"] = i
        if unit in holders and out["prose_rank"] is None:
            out["prose_rank"] = i
    if out["gold_score"] is not None and best_other is not None:
        out["margin"] = round(out["gold_score"] - best_other, 4)
    out["matched"] = len(ranking)
    return out


def session_facts(folder: Path, q: dict[str, Any], blocks: dict[str, str], captions: dict[str, str]) -> dict[str, Any]:
    if not (folder / "session.json").exists():
        return {"missing": True}
    s = load(folder / "session.json")
    calls = s.get("tool_calls") or []
    shown_first: dict[str, Any] = {}
    for i, call in enumerate(calls, 1):
        for table, caption in captions.items():
            if table not in shown_first and caption in (call.get("result") or ""):
                shown_first[table] = {"call": i, "tool": call["name"], "method": call["arguments"].get("method")}
    cited_tables = sorted(
        {blocks[b] for src in s.get("sources") or [] for b in src.get("block_ids") or [] if b in blocks}
    )
    searches = [
        {"method": c["arguments"].get("method"), "query": c["arguments"].get("query")}
        for c in calls
        if c["name"] == "search_collection"
    ]
    return {
        "outcome": s.get("outcome"),
        "validation": s.get("validation"),
        "tool_calls": len(calls),
        "tools": dict(Counter(c["name"] for c in calls)),
        "failed_calls": sum(1 for c in calls if c.get("failed")),
        "searches": searches,
        "model_calls": s.get("model_calls"),
        "tokens_in": (s.get("tokens") or {}).get("model", {}).get("input"),
        "gold_shown": {t: shown_first.get(t) for t in q["gold"]},
        "tables_shown": sorted(shown_first),
        "cited_tables": cited_tables,
        "cited_text": sum(
            1 for src in s.get("sources") or [] if not any(b in blocks for b in src.get("block_ids") or [])
        ),
        "answer": s.get("answer") or "",
    }


def fmt(v: Any) -> str:
    if v is None:
        return "–"  # noqa: RUF001 (intended Unicode)
    return f"{v:.3f}" if isinstance(v, float) else str(v)


def main() -> None:
    doc = sys.argv[1]
    run_id = sys.argv[2] if len(sys.argv) > 2 else "run-001"
    out = HERE / "runs" / doc / run_id
    run = load(out / "run.json")
    qs = load(HERE / "questions.json")["questions"]
    retrieval = load(out / "retrieval.json")
    judgements = load(out / "judgements.json")["judgements"] if (out / "judgements.json").exists() else {}
    unit_table, block_table, captions = table_of(run)
    blocks_by_condition = {"raw": block_table, "base": base_blocks(out, block_table)}

    holders: dict[str, dict[str, set[str]]] = {}
    for condition in ("base", "raw"):
        texts = text_units(out / "libraries" / condition)
        holders[condition] = {}
        for qid, markers in PROSE_MARKERS.items():
            found = {u for u, t in texts.items() if u not in unit_table and all(m in t for m in markers)}
            if not found:
                sys.exit(f"{qid}: no text FEU in {condition} holds its prose markers {markers}")
            holders[condition][qid] = found

    results: dict[str, Any] = {"run": run_id, "questions": {}}
    for q in qs:
        entry: dict[str, Any] = {"text": q["text"], "gold": q["gold"], "prose": q["prose"], "need": q["need"]}
        for condition in ("base", "raw"):
            r = retrieval[condition][q["id"]]
            label = unit_table if condition == "raw" else {}
            entry[condition] = {m: ranks(r[m], label, q, holders[condition].get(q["id"], set())) for m in METHODS}
            entry[condition]["lexical_any_total"] = r["lexical_any_total"]
            entry[condition]["analyser"] = session_facts(
                out / "analyser" / condition / q["id"], q, blocks_by_condition[condition], captions
            )
            entry[condition]["judgement"] = judgements.get(condition, {}).get(q["id"])
        results["questions"][q["id"]] = entry
    (out / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    (out / "RESULTS.md").write_text(render(run, qs, results), encoding="utf-8")
    print(f"wrote {out / 'RESULTS.md'}")


def render(run: dict[str, Any], qs: list[dict[str, Any]], results: dict[str, Any]) -> str:
    R = results["questions"]
    answerable = [q for q in qs if q["gold"]]
    lines = [
        f"# Raw-table baseline, {run['run']}: results (generated by report.py)",
        "",
        f"Document `{run['document']}`. Base: {run['checks']['text_units_base']} text FEUs. Raw: the same plus "
        f"{run['libraries']['raw']['table_units']} table units. Ranks are over every unit of the library; – means "  # noqa: RUF001 (intended Unicode)
        "not retrieved (lexical: no match).",
        "",
        "## Table units",
        "",
        "| Table | Pages | Characters | Units | Kind | Tokens (Ollama) |",
        "|---|---|---|---|---|---|",
    ]
    tokens = run["checks"]["table_unit_tokens"]
    for t in run["libraries"]["raw"]["tables"]:
        kinds = ", ".join(sorted({p["kind"] for p in t["units"]}))
        toks = ", ".join(str(tokens[p["unit_id"]]["tokens_ollama"]) for p in t["units"])
        pages = ", ".join(str(p + 1) for p in t["pages"])
        lines.append(f"| T{t['table']} | {pages} | {t['chars']} | {len(t['units'])} | {kinds} | {toks} |")

    def summary(method: str) -> list[str]:
        out = [
            f"### {method}",
            "",
            "| Condition | Gold table at 1 | in top 5 | in top 10 | MRR (gold table) | Answer at 1, table or prose |",
            "|---|---|---|---|---|---|",
        ]
        for condition in ("base", "raw"):
            rk = [R[q["id"]][condition][method]["gold_rank"] for q in answerable]
            pr = [R[q["id"]][condition][method]["prose_rank"] for q in answerable]
            pr = [x if isinstance(x, int) else None for x in pr]
            either = [
                min([x for x in (a, b) if x] or [None]) if (a or b) else None for a, b in zip(rk, pr, strict=True)
            ]
            mrr = statistics.fmean(1 / x if x else 0 for x in rk)
            out.append(
                f"| {condition} | {sum(1 for x in rk if x == 1)} | {sum(1 for x in rk if x and x <= 5)} | "
                f"{sum(1 for x in rk if x and x <= 10)} | {mrr:.3f} | {sum(1 for x in either if x == 1)} |"
            )
        return [*out, ""]

    lines += ["", f"## Retrieval over {len(answerable)} questions with a gold table", ""]
    lines += [
        "Base has no table units, so its gold-table columns are 0 by construction; its last column counts questions "
        "whose prose holder ranked first.",
        "",
    ]
    for method in METHODS:
        lines += summary(method)

    lines += [
        "## Per question: retrieval",
        "",
        "| Q | Prose | Need | Gold | Raw sem. rank | score | margin | near miss | prose rank base / raw | "
        "lex all | lex any | Raw top |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for q in qs:
        e = R[q["id"]]
        s, b = e["raw"]["semantic"], e["base"]["semantic"]
        lines.append(
            f"| {q['id']} | {q['prose']} | {q['need']} | {','.join(q['gold']) or '–'} | {fmt(s['gold_rank'])} | "  # noqa: RUF001 (intended Unicode)
            f"{fmt(s['gold_score'])} | {fmt(s['margin'])} | {fmt(s['near_miss_rank'])} | "
            f"{fmt(b['prose_rank'])} / {fmt(s['prose_rank'])} | {fmt(e['raw']['lexical_all']['gold_rank'])} | "
            f"{fmt(e['raw']['lexical_any']['gold_rank'])} | {s['top']} ({fmt(s['top_score'])}) |"
        )

    lines += [
        "",
        "## Per question: analyser",
        "",
        "Gold shown: the first tool call whose result held the gold table's caption line (call number and tool). "
        "Verdict: the independent judgement, where present.",
        "",
        "| Q | Condition | Outcome | Calls | Searches | Gold shown | Cited tables | Verdict |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for q in qs:
        for condition in ("base", "raw"):
            a = R[q["id"]][condition]["analyser"]
            if a.get("missing"):
                lines.append(f"| {q['id']} | {condition} | not run | | | | | |")
                continue
            shown = "; ".join(
                f"{t}: {v['call']} {v['tool']}{'/' + v['method'] if v.get('method') else ''}" if v else f"{t}: no"
                for t, v in a["gold_shown"].items()
            )
            j = R[q["id"]][condition]["judgement"]
            verdict = j["verdict"] if j else "–"  # noqa: RUF001 (intended Unicode)
            lines.append(
                f"| {q['id']} | {condition} | {a['outcome']} ({a['validation']}) | {a['tool_calls']} | "
                f"{len(a['searches'])} | {shown or '–'} | {','.join(a['cited_tables']) or '–'} | {verdict} |"  # noqa: RUF001 (intended Unicode)
            )

    tally = {c: Counter() for c in ("base", "raw")}
    for q in qs:
        for c in ("base", "raw"):
            j = R[q["id"]][c]["judgement"]
            if j:
                tally[c][j["verdict"]] += 1
    if any(tally.values()):
        lines += ["", "## Judgements", "", "| Condition | " + " | ".join(sorted(set().union(*tally.values()))) + " |"]
        keys = sorted(set().union(*tally.values()))
        lines.append("|---|" + "---|" * len(keys))
        for c in ("base", "raw"):
            lines.append(f"| {c} | " + " | ".join(str(tally[c][k]) for k in keys) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
