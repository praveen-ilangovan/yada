"""Cross-document Raw baseline: measures, aggregates, strata and failure classification from the frozen inputs and the
saved rankings. Writes ``runs/<run>/results.json`` and ``RESULTS.md`` (generated; do not edit).

Measures, per question, library and condition, each method separately (``semantic``, ``lexical_any``, ``lexical_all``):
- **table level**: rank of the best unit of a gold table (Corpus B: any table block of that document), its score and
  margin over the best unit not of a gold table; for ``needs: all``, the rank of the worst gold table's best unit; the
  best near-miss rank; what kind of unit ranked first;
- **evidence level, gold-table units**: for each required item, the best rank of a unit **of the gold table** whose text
  holds it (Base has none by construction);
- **evidence level, answer-bearing units**: for each required item, the best rank of **any** unit of the document whose
  text holds it (text FEU or table unit), so Base is measured on the same footing;
- **all evidence retrievable** at top 5 and top 10: every required item within k;
- **combined discoverability**: semantic or lexical (``any``) within k, at table and at evidence level.
Matching is ``label.norm`` (the labeller's normalisation), so a unit holds an item exactly when the labeller would say
so.

Failure classification (rule-based, preliminary; every factor listed, with its evidence), for every Raw failure at the
table level (gold table outside the top 5) and the evidence level (an item outside the top 5), per measure:
- ``extraction``: an item is labelled absent (not in any block YADA extracted);
- ``unit construction``: an item is separated from its identifiers or split across units (frozen labels);
- ``representation``: the gold table's units are markup-dominated (DOCX cell text under 20% of its characters), or a
  PDF table's header levels are flattened (multi-level header in its characteristics);
- ``retrieval``: none of the above, so an adequate unit exists and was outranked; the competitor that ranked first is
  recorded (near-miss table, other table, text FEU);
- ``unresolved``: an item has no unit holding it in the gold table though labelled present (e.g. split), and no other
  factor explains the miss.

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/expansion/analyse_expansion.py [run-id]
"""

import json
import sqlite3
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from label import norm  # noqa: E402

FORMAT = {"bert": "pdf", "wellbeing": "pdf", "privacy": "docx", "concrete": "docx", "nodefs": "md", "github": "md"}
METHODS = ("semantic", "lexical_any", "lexical_all")
K = (5, 10)


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class Library:
    def __init__(self, out: Path, name: str, condition: str, state: dict):
        self.name, self.condition = name, condition
        self.format = "pdf" if name == "A" else name.split("-")[1]
        lib = state["libraries"][name][condition]
        self.doc_of_id = {d["document_id"]: key for key, d in lib["documents"].items()}
        connection = sqlite3.connect(out / name / condition / "yada.db")
        rows = connection.execute("SELECT id, document_id, text FROM units").fetchall()
        connection.close()
        self.unit = {}
        table_of = {}
        if condition == "raw":
            for key, d in lib["documents"].items():
                for t in d["tables"]:
                    for p in t.get("units") or []:
                        table_of[p["unit_id"]] = f"{key}:T{t['table']}"
        for uid, did, text in rows:
            key = self.doc_of_id[did]
            fmt = FORMAT.get(key, key.split("-")[-1])
            self.unit[uid] = {"doc": key, "table": table_of.get(uid), "n": norm(text, fmt)}
        self.units_of_table = defaultdict(list)
        self.units_of_doc = defaultdict(list)
        for uid, u in self.unit.items():
            self.units_of_doc[u["doc"]].append(uid)
            if u["table"]:
                self.units_of_table[u["table"]].append(uid)

    def tables(self, gold: str) -> list[str]:
        """Table ids in this library for a question's table id (Corpus B ids name a logical table)."""
        if ":" in gold:
            return [gold]
        doc = f"{gold}-{self.format}"
        return sorted({u["table"] for u in self.unit.values() if u["doc"] == doc and u["table"]})


def ranks_of(ranking: list) -> dict[str, tuple[int, float]]:
    return {uid: (i, score) for i, (uid, score) in enumerate(ranking, 1)}


def best(rank: dict, units) -> tuple[int | None, float | None]:
    found = [rank[u] for u in units if u in rank]
    return min(found) if found else (None, None)


def within(r: int | None, k: int) -> bool:
    return r is not None and r <= k


def measure(q: dict, lib: Library, ranking_by_method: dict, labels: dict) -> dict:
    out = {}
    gold_tables = [t for g in q["gold"] for t in lib.tables(g)]
    near_tables = [t for g in q["near_miss"] for t in lib.tables(g)]
    gold_units = {u for t in gold_tables for u in lib.units_of_table[t]}
    items = labels.get("items", [])
    for m in METHODS:
        rank = ranks_of(ranking_by_method[m])
        rec = {}
        if q["gold"]:
            r, s = best(rank, gold_units)
            other = [sc for uid, (i, sc) in sorted(rank.items(), key=lambda x: x[1][0]) if uid not in gold_units][:1]
            per_table = [best(rank, lib.units_of_table[t])[0] for t in gold_tables]
            if q["needs"] == "all":
                groups = [[t for t in lib.tables(g)] for g in q["gold"]]
                per_gold = [best(rank, {u for t in grp for u in lib.units_of_table[t]})[0] for grp in groups]
                rec["all_gold_rank"] = None if None in per_gold else max(per_gold)
            rec.update(
                gold_rank=r,
                gold_score=s,
                margin=(round(s - other[0], 4) if s is not None and other else None),
                per_table=per_table,
            )
            rec["near_rank"] = best(rank, {u for t in near_tables for u in lib.units_of_table[t]})[0]
            # within-document rank: the gold table's best unit among the units of its own document only
            gold_docs = {lib.unit[u]["doc"] for u in gold_units}
            in_doc = [
                uid for uid, _ in sorted(rank.items(), key=lambda x: x[1][0]) if lib.unit[uid]["doc"] in gold_docs
            ]
            rec["gold_rank_in_document"] = next((i for i, uid in enumerate(in_doc, 1) if uid in gold_units), None)
        top = min(rank.items(), key=lambda x: x[1][0])[0] if rank else None
        if top:
            u = lib.unit[top]
            rec["top"] = (
                "gold table"
                if top in gold_units
                else "near-miss table"
                if u["table"] in near_tables
                else "other table"
                if u["table"]
                else "text FEU"
            ) + ("" if u["doc"] == (items[0]["doc"] if items else u["doc"]) else " (other document)")
            rec["top_score"] = rank[top][1]
        ev_table, ev_any = [], []
        for it in items:
            fmt = FORMAT.get(it["doc"], it["doc"].split("-")[-1]) if it.get("doc") else lib.format
            v = norm(it["value"], fmt)
            if it["where"] == "table":
                cands = [u for t in lib.tables(it["table"]) for u in lib.units_of_table[t]]
                ev_table.append(best(rank, [u for u in cands if v in lib.unit[u]["n"]])[0])
            else:
                ev_table.append("n/a")  # captions and prose are never in table units: not part of this measure
            doc = it.get("doc") or (lib.unit[next(iter(gold_units))]["doc"] if gold_units else None)
            ev_any.append(best(rank, [u for u in lib.units_of_doc.get(doc, []) if v in lib.unit[u]["n"]])[0])
        rec["evidence_table_units"] = ev_table
        rec["evidence_any_unit"] = ev_any
        table_ranks = [r for r in ev_table if r != "n/a"]
        for k in K:
            rec[f"all_evidence_table_top{k}"] = bool(table_ranks) and all(within(r, k) for r in table_ranks)
            rec[f"all_evidence_any_top{k}"] = bool(items) and all(within(r, k) for r in ev_any)
        out[m] = rec
    sem, lex = out["semantic"], out["lexical_any"]
    comb = {}
    if q["gold"]:
        comb["table_found_top5"] = within(sem["gold_rank"], 5) or within(lex["gold_rank"], 5)
        comb["table_found_top10"] = within(sem["gold_rank"], 10) or within(lex["gold_rank"], 10)
    for kind in ("table_units", "any_unit"):
        best_items = [
            "n/a" if a == "n/a" else min([r for r in (a, b) if r is not None], default=None)
            for a, b in zip(sem[f"evidence_{kind}"], lex[f"evidence_{kind}"], strict=True)
        ]
        comb[f"evidence_{kind}"] = best_items
        considered = [r for r in best_items if r != "n/a"]
        for k in K:
            comb[f"all_evidence_{kind}_top{k}"] = bool(considered) and all(within(r, k) for r in considered)
    out["combined"] = comb
    return out


def classify(q: dict, rec: dict, labels: dict, integrity: dict, fmt: str, measure_name: str, level: str) -> list[str]:
    factors = []
    items = labels.get("items", [])
    if any(i["extraction"] == "absent" for i in items):
        factors.append("extraction: an item is in no block YADA extracted")
    if labels.get("colocation") == "separated" or any("split" in i["extraction"] for i in items):
        factors.append("unit construction: an item is separated from its identifiers or split across units")
    reps = []
    for g in q["gold"]:
        for tid, r in integrity.items():
            if tid == g or (":" not in g and r.get("logical_table") == g and r["format"] == fmt):
                if "cell_text_share" in r and r["cell_text_share"] < 0.2:
                    reps.append(f"markup-dominated units ({tid}: cell text {round(100 * r['cell_text_share'], 1)}%)")
                if r["format"] == "pdf" and any(
                    w in r.get("characteristics", "") for w in ("two-level", "three-level", "two header rows")
                ):
                    reps.append(f"PDF header levels flattened ({tid})")
    if reps:
        factors.append("representation: " + "; ".join(sorted(set(reps))[:2]))
    if not factors:
        m = rec.get(measure_name.replace("combined", "semantic"), {})
        if level == "evidence" and any(r is None for r in m.get("evidence_table_units", []) if r != "n/a"):
            factors.append("unresolved: an item has no gold-table unit holding it in full")
        else:
            factors.append(f"retrieval: adequate unit outranked (first: {m.get('top', '?')})")
    return factors


def main() -> None:
    run_id = sys.argv[1] if len(sys.argv) > 1 else "expansion-001"
    out = HERE.parent / "runs" / run_id
    state = load(out / "run.json")
    rankings = load(out / "retrieval.full.json")
    labels = load(HERE / "labels.json")
    integ = load(HERE / "integrity.json")
    integrity = {r["table_id"]: r for r in integ["corpusA"]}
    integrity |= {r["table_id"]: r for r in integ["corpusB"]}
    corpora = {
        "A": load(HERE / "questions" / "corpusA.json")["questions"],
        "B": load(HERE / "questions" / "corpusB.json")["questions"],
    }
    results = {}
    for name in ("A", "B-md", "B-docx", "B-pdf"):
        qs = corpora["A" if name == "A" else "B"]
        for condition in ("base", "raw"):
            lib = Library(out, name, condition, state)
            for q in qs:
                lab = labels["corpusA"][q["id"]] if name == "A" else labels["corpusB"][q["id"]][lib.format]
                results.setdefault(name, {}).setdefault(condition, {})[q["id"]] = measure(
                    q, lib, rankings[name][condition][q["id"]], lab
                )
    # failure classification, Raw
    failures = []
    for name in results:
        qs = corpora["A" if name == "A" else "B"]
        for q in qs:
            if not q["gold"]:
                continue
            fmt = FORMAT.get((q["gold"][0]).split(":")[0], "pdf") if name == "A" else name.split("-")[1]
            lab = labels["corpusA"][q["id"]] if name == "A" else labels["corpusB"][q["id"]][fmt]
            rec = results[name]["raw"][q["id"]]
            for mname in ("semantic", "lexical_any", "combined"):
                m = rec[mname]
                table_fail = (not m["table_found_top5"]) if mname == "combined" else not within(m["gold_rank"], 5)
                ev_key = "all_evidence_table_units_top5" if mname == "combined" else "all_evidence_table_top5"
                ev_fail = any(i["where"] == "table" for i in lab.get("items", [])) and not m[ev_key]
                for level, failed in (("table", table_fail), ("evidence", ev_fail)):
                    if failed:
                        failures.append(
                            {
                                "library": name,
                                "format": fmt,
                                "question": q["id"],
                                "need": q["need"],
                                "measure": mname,
                                "level": level,
                                "factors": classify(q, rec, lab, integrity, fmt, mname, level),
                            }
                        )
    (out / "results.json").write_text(json.dumps({"results": results, "failures": failures}, indent=1) + "\n")
    (out / "RESULTS.md").write_text(render(results, failures, corpora, labels, integrity, state), encoding="utf-8")
    print(f"wrote {out / 'RESULTS.md'}")


def fmt_of(name: str, q: dict) -> str:
    return FORMAT.get(q["gold"][0].split(":")[0] if q["gold"] else "bert", "pdf") if name == "A" else name.split("-")[1]


def summary_rows(results, corpora, name, select, condition):
    qs = [q for q in corpora["A" if name == "A" else "B"] if q["gold"] and select(q)]
    if not qs:
        return None
    R = results[name][condition]
    row = {"n": len(qs)}
    for m in METHODS:
        rk = [R[q["id"]][m]["gold_rank"] for q in qs]
        row[m] = (
            sum(1 for r in rk if r == 1),
            sum(1 for r in rk if within(r, 5)),
            sum(1 for r in rk if within(r, 10)),
            statistics.fmean(1 / r if r else 0 for r in rk),
        )
        ev = [q for q in qs if q["evidence"]]
        evt = [q for q in ev if any(e["where"] == "table" for e in q["evidence"])]
        row[m + "_ev"] = (
            len(ev),
            sum(R[q["id"]][m]["all_evidence_table_top5"] for q in evt),
            sum(R[q["id"]][m]["all_evidence_table_top10"] for q in evt),
            sum(R[q["id"]][m]["all_evidence_any_top5"] for q in ev),
            sum(R[q["id"]][m]["all_evidence_any_top10"] for q in ev),
            len(evt),
        )
    ev = [q for q in qs if q["evidence"]]
    evt = [q for q in ev if any(e["where"] == "table" for e in q["evidence"])]
    row["combined"] = (
        sum(not R[q["id"]]["combined"]["table_found_top5"] for q in qs),
        sum(not R[q["id"]]["combined"]["table_found_top10"] for q in qs),
        len(ev),
        sum(R[q["id"]]["combined"]["all_evidence_table_units_top5"] for q in evt),
        sum(R[q["id"]]["combined"]["all_evidence_table_units_top10"] for q in evt),
        sum(R[q["id"]]["combined"]["all_evidence_any_unit_top5"] for q in ev),
        sum(R[q["id"]]["combined"]["all_evidence_any_unit_top10"] for q in ev),
        len(evt),
    )
    return row


def render(results, failures, corpora, labels, integrity, state) -> str:
    L = ["# Cross-document Raw baseline, direct retrieval (generated by analyse_expansion.py)", ""]
    L += [
        "Ranks are over every unit of the library: Corpus A, the six documents together; Corpus B, the twelve "
        "documents of one format. "
        '"Table" measures the gold table\'s best unit; "evidence (table units)" requires every required item to be '
        "held by a ranked unit of the gold table; "
        '"evidence (any unit)" accepts any unit of the document holding the item (text FEU or table unit), so Base is '
        "measured on the same footing. "
        "Lexical `any` and `all` are FTS5 relevance order (first 1,000 matches). Every count is over questions with a "
        "gold table; n is given per row.",
        "",
    ]
    groups = [
        ("Corpus A, all", "A", lambda q: True),
        ("Corpus A, PDF documents", "A", lambda q: fmt_of("A", q) == "pdf"),
        ("Corpus A, DOCX documents", "A", lambda q: fmt_of("A", q) == "docx"),
        ("Corpus A, Markdown documents", "A", lambda q: fmt_of("A", q) == "md"),
        ("Corpus B, Markdown", "B-md", lambda q: True),
        ("Corpus B, DOCX", "B-docx", lambda q: True),
        ("Corpus B, PDF", "B-pdf", lambda q: True),
    ]
    L += [
        "## 1. Table level",
        "",
        "| Group | Condition | n | Semantic: at 1 / top 5 / top 10 / MRR | Lexical any: at 1 / top 5 / top 10 / MRR | "
        "Lexical all: top 5 | Combined failure (neither top 5) | Combined failure (neither top 10) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for title, name, sel in groups:
        for condition in ("base", "raw"):
            r = summary_rows(results, corpora, name, sel, condition)
            if r:
                s, la, ll = r["semantic"], r["lexical_any"], r["lexical_all"]
                L.append(
                    f"| {title} | {condition} | {r['n']} | {s[0]} / {s[1]} / {s[2]} / {s[3]:.3f} | {la[0]} / {la[1]} "
                    f"/ {la[2]} / {la[3]:.3f} | {ll[1]} | {r['combined'][0]} | {r['combined'][1]} |"
                )
    L += [
        "",
        "Base has no table units, so its table-level counts are 0 by construction.",
        "",
    ]
    L += [
        "Within-document rank (Corpus A, Raw): the gold table's best unit ranked among its own document's units only.",
        "",
        "| Document | n | Semantic: at 1 / top 5 overall | Semantic: at 1 / top 5 within document | Lexical any: top "
        "5 overall / within document |",
        "|---|---|---|---|---|",
    ]
    RA = results["A"]["raw"]
    for doc in ("bert", "wellbeing", "privacy", "concrete", "nodefs", "github"):
        dq = [q for q in corpora["A"] if q["gold"] and q["gold"][0].startswith(doc + ":")]
        sr = [RA[q["id"]]["semantic"] for q in dq]
        lr = [RA[q["id"]]["lexical_any"] for q in dq]
        L.append(
            f"| {doc} | {len(dq)} | {sum(1 for r in sr if r['gold_rank'] == 1)} / "
            f"{sum(1 for r in sr if within(r['gold_rank'], 5))} | "
            f"{sum(1 for r in sr if r['gold_rank_in_document'] == 1)} / "
            f"{sum(1 for r in sr if within(r['gold_rank_in_document'], 5))} | "
            f"{sum(1 for r in lr if within(r['gold_rank'], 5))} / "
            f"{sum(1 for r in lr if within(r['gold_rank_in_document'], 5))} |"
        )
    L += [
        "",
        "## 2. Evidence level: all required evidence retrievable",
        "",
        "| Group | Condition | n: with evidence (any-unit columns) / with table items (table-unit columns) | "
        "Semantic, table units: top 5 / top 10 | Semantic, any unit: top 5 / top 10 | Lexical any, table units: top 5 "
        "/ top 10 | Lexical any, any unit: top 5 / top 10 | Combined, table units: top 5 / top 10 | Combined, any "
        "unit: top 5 / top 10 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for title, name, sel in groups:
        for condition in ("base", "raw"):
            r = summary_rows(results, corpora, name, sel, condition)
            if r:
                se, le, c = r["semantic_ev"], r["lexical_any_ev"], r["combined"]
                L.append(
                    f"| {title} | {condition} | {se[0]} / {se[5]} | {se[1]} / {se[2]} | {se[3]} / {se[4]} | {le[1]} / "
                    f"{le[2]} | {le[3]} / {le[4]} | {c[3]} / {c[4]} | {c[5]} / {c[6]} |"
                )

    # strata
    def strat(title, name, key_fn, condition="raw"):
        qs = [q for q in corpora["A" if name == "A" else "B"] if q["gold"]]
        keys = sorted({key_fn(q) for q in qs}, key=str)
        rows = [
            f"### {title}",
            "",
            "| Stratum | n | Semantic top 5 | Lexical any top 5 | Combined failure | All evidence (table units), "
            "combined top 5 / top 10 | All evidence (any unit), combined top 5 |",
            "|---|---|---|---|---|---|---|",
        ]
        for k in keys:
            r = summary_rows(results, corpora, name, lambda q, k=k: key_fn(q) == k, condition)
            if r:
                c = r["combined"]
                rows.append(
                    f"| {k} | {r['n']} | {r['semantic'][1]} | {r['lexical_any'][1]} | {c[0]} | {c[3]} / {c[4]} (of "
                    f"{c[7]}) | {c[5]} (of {c[2]}) |"
                )
        return rows + [""]  # noqa: RUF005 (kept as written; unpacking would accept non-list rows)

    L += ["", "## 3. Strata (Raw)", ""]
    labA = labels["corpusA"]
    alignA = lambda q: integrity.get(q["gold"][0], {}).get("aligned", "?")  # noqa: E731 (kept as written)
    L += strat("Corpus A by document", "A", lambda q: q["gold"][0].split(":")[0])
    L += strat("Corpus A by discovery need", "A", lambda q: q["need"])
    L += strat("Corpus A by extraction label", "A", lambda q: labA[q["id"]].get("extraction", "none"))
    L += strat("Corpus A by co-location label", "A", lambda q: labA[q["id"]].get("colocation", "none"))
    L += strat("Corpus A by spread", "A", lambda q: labA[q["id"]].get("spread", "none"))
    L += strat("Corpus A by section alignment of the (first) gold table", "A", alignA)
    L += strat("Corpus A by gold table kind", "A", lambda q: integrity.get(q["gold"][0], {}).get("kind", "?"))
    for f in ("md", "docx", "pdf"):
        L += strat(f"Corpus B ({f}) by discovery need", f"B-{f}", lambda q: q["need"])
        L += strat(
            f"Corpus B ({f}) by co-location label",
            f"B-{f}",
            lambda q, f=f: labels["corpusB"][q["id"]][f].get("colocation", "none"),
        )
        L += strat(f"Corpus B ({f}) by logical table", f"B-{f}", lambda q: q["gold"][0])
    # failures
    L += [
        "## 4. Raw failures and their classification (rule-based, preliminary)",
        "",
        "A failure is a question whose gold table (table level) or one of whose required items (evidence level, "
        "gold-table units) is outside the top 5 for that measure. "
        "Factors are listed together; the rules are in the script's docstring.",
        "",
    ]
    c = Counter()
    for f in failures:
        for fac in f["factors"]:
            c[
                (
                    f["library"] if f["library"] != "A" else "A-" + f["format"],
                    f["measure"],
                    f["level"],
                    fac.split(":")[0],
                )
            ] += 1
    L += ["| Library | Measure | Level | Factor | Questions |", "|---|---|---|---|---|"]
    for (lib, m, lev, fac), n in sorted(c.items()):
        L.append(f"| {lib} | {m} | {lev} | {fac} | {n} |")
    L += [
        "",
        "### Every Raw failure",
        "",
        "| Library | Question | Need | Measure | Level | Factors |",
        "|---|---|---|---|---|---|",
    ]
    for f in failures:
        L.append(
            f"| {f['library']}{'/' + f['format'] if f['library'] == 'A' else ''} | {f['question']} | {f['need']} | "
            f"{f['measure']} | {f['level']} | {'; '.join(f['factors'])} |"
        )
    # per question (Corpus A)
    L += [
        "",
        "## 5. Per question, Corpus A (Raw; Base answer-bearing rank in brackets)",
        "",
        "| Q | Need | Gold | Sem rank | Lex any rank | Lex all rank | Margin | Near miss | Evidence ranks, table "
        "units (sem) | Evidence ranks, any unit (sem) [Base] | Labels |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    R, B = results["A"]["raw"], results["A"]["base"]
    for q in corpora["A"]:
        if not q["gold"]:
            continue
        r, b = R[q["id"]], B[q["id"]]
        lab = labA[q["id"]]
        L.append(
            f"| {q['id']} | {q['need']} | {', '.join(q['gold'])} | {r['semantic']['gold_rank']} | "
            f"{r['lexical_any']['gold_rank']} | {r['lexical_all']['gold_rank']} | "
            f"{r['semantic']['margin']} | {r['semantic']['near_rank']} | {r['semantic']['evidence_table_units']} | "
            f"{r['semantic']['evidence_any_unit']} [{b['semantic']['evidence_any_unit']}] | "
            f"{lab.get('extraction')}, {lab.get('colocation')}, {lab.get('spread')} |"
        )
    L += [
        "",
        "## 6. Questions without a gold table (top unit, semantic, Raw)",
        "",
        "| Library | Q | Need | Top unit | Score |",
        "|---|---|---|---|---|",
    ]
    for name in results:
        for q in corpora["A" if name == "A" else "B"]:
            if not q["gold"]:
                s = results[name]["raw"][q["id"]]["semantic"]
                L.append(f"| {name} | {q['id']} | {q['need']} | {s.get('top')} | {s.get('top_score', 0):.3f} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
