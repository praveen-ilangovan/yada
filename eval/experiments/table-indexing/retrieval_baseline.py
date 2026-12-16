"""Table retrieval baseline: what YADA's existing retrieval achieves with the production table FEUs (no table-specific
retrieval, ranking, filtering, deduplication or query transformation).

Libraries: ``runs/<run>/libraries/baseline/`` (production ingestion, ``run.py``). Questions, labels and measures: the
expansion study's, unchanged (``table-raw-baseline/expansion``: ``questions/corpusA.json`` 131, ``corpusB.json`` 52,
each Corpus B question in Markdown, DOCX and PDF; ``labels.json``; ``analyse_expansion.measure``). Retrieval as in the
research runner: semantic over every unit of the library (exact cosine, YADA's query instruction), lexical FTS5 ``any``
and ``all`` (top 1000).

Per question and method: the gold table's rank (best FEU of the canonical table) and the rank of the FEU holding each
required evidence item (``analyse_expansion.measure``), plus top-1/5/10, reciprocal rank, and crowding by table (the
largest share of the top k held by one table; distinct tables in the top k). Gold tables are classed ``whole`` (one
FEU) or ``multi`` (several). Comparisons with ``expansion-001`` (Base, Raw) and ``docling-exports-001`` (HTML) read
their saved per-question results.

Usage (from the repository root): uv run python eval/experiments/table-indexing/retrieval_baseline.py [run-id]
"""

import json
import sqlite3
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXPANSION = ROOT / "eval/experiments/table-raw-baseline/expansion"
HISTORY = ROOT / "eval/experiments/table-raw-baseline/runs"
sys.path.insert(0, str(EXPANSION))
from analyse_expansion import FORMAT, Library, measure  # noqa: E402
from label import norm  # noqa: E402

METHODS = ("semantic", "lexical_any", "lexical_all")
KS = (1, 5, 10)


class ProductionLibrary(Library):
    """``analyse_expansion.Library`` over a production library: a unit's table is its span's table block, named
    ``<doc>:T<n>`` (the nth table block of its document in reading order), as the questions name tables."""

    def __init__(self, data_dir: Path, name: str, documents: dict[str, dict]):  # no super(): another source
        self.name, self.condition = name, "production"
        self.format = "pdf" if name == "A" else name.split("-")[1]
        self.doc_of_id = {d["document_id"]: key for key, d in documents.items()}
        connection = sqlite3.connect(data_dir / "yada.db")
        tables = {}
        for doc_id in self.doc_of_id:
            ids = walk_tables(connection, doc_id)
            tables |= {block: f"{self.doc_of_id[doc_id]}:T{n}" for n, block in enumerate(ids, 1)}
        rows = connection.execute("SELECT id, document_id, text, spans FROM units").fetchall()
        connection.close()
        self.unit = {}
        for uid, did, text, spans in rows:
            key = self.doc_of_id[did]
            fmt = FORMAT.get(key, key.split("-")[-1])
            self.unit[uid] = {"doc": key, "table": tables.get(json.loads(spans)[0][0]), "n": norm(text, fmt)}
        self.units_of_table = defaultdict(list)
        self.units_of_doc = defaultdict(list)
        for uid, u in self.unit.items():
            self.units_of_doc[u["doc"]].append(uid)
            if u["table"]:
                self.units_of_table[u["table"]].append(uid)


def walk_tables(connection: sqlite3.Connection, document_id: str) -> list[str]:
    """The document's table blocks in reading order (a depth-first walk by position, as ``DocumentService.walk``)."""
    rows = connection.execute(
        "SELECT id, parent_id, position, type FROM blocks WHERE document_id = ?", (document_id,)
    ).fetchall()
    children = defaultdict(list)
    for block_id, parent, position, kind in rows:
        children[parent].append((position, block_id, kind))
    order: list[str] = []

    def visit(parent):
        for _, block_id, kind in sorted(children[parent]):
            if kind == "table":
                order.append(block_id)
            visit(block_id)

    visit(None)
    return order


def rankings(data_dir: Path, questions: list[dict]) -> dict[str, dict]:
    from yada.database import create_db_engine
    from yada.lexical import LexicalMode, LexicalOrder, words
    from yada.providers.search.exact import ExactCosineSearch
    from yada.providers.search.fts5 import Fts5LexicalSearch
    from yada.repositories.embedding_repository import EmbeddingRepository
    from yada.services.embedding_service import create_embedding_service
    from yada.settings import Settings

    settings = Settings(_env_file=None, data_dir=data_dir)
    engine = create_db_engine(settings)
    service = create_embedding_service(settings)
    vector, lexical = ExactCosineSearch(EmbeddingRepository(engine)), Fts5LexicalSearch(engine)
    connection = sqlite3.connect(data_dir / "yada.db")
    document_ids = [r[0] for r in connection.execute("SELECT id FROM documents")]
    total = connection.execute("SELECT count(*) FROM units").fetchone()[0]
    connection.close()
    out = {}
    for q in questions:
        embedded = service.embed_query(q["text"])
        entry = {
            "semantic": [
                [m.unit_id, float(m.score)]
                for m in vector.search(embedded.vector, embedded.spec.id, document_ids, total)
            ]
        }
        terms = tuple(words(q["text"]))
        for method, mode in (("lexical_all", LexicalMode.WORDS), ("lexical_any", LexicalMode.ANY)):
            page = lexical.search(terms, mode, document_ids, 1000, 0, None, LexicalOrder.RELEVANCE, False, False)
            entry[method] = [[m.unit_id, float(m.score)] for m in page.matches]
        out[q["id"]] = entry
    engine.dispose()
    return out


def crowding(ranking: list, lib: ProductionLibrary) -> dict:
    out = {}
    for k in (5, 10):
        per_table = Counter(lib.unit[u]["table"] for u, _ in ranking[:k] if lib.unit[u]["table"])
        out[f"max_share_top{k}"] = max(per_table.values(), default=0) / k
        out[f"distinct_tables_top{k}"] = len(per_table)
    return out


def main() -> None:
    run_id = sys.argv[1] if len(sys.argv) > 1 else "run-001"
    out = HERE / "runs" / run_id
    built = json.loads((out / "libraries.json").read_text())
    labels = json.loads((EXPANSION / "labels.json").read_text())
    corpora = {
        "A": json.loads((EXPANSION / "questions/corpusA.json").read_text())["questions"],
        "B": json.loads((EXPANSION / "questions/corpusB.json").read_text())["questions"],
    }
    results: dict = {}
    for name in ("A", "B-md", "B-docx", "B-pdf"):
        data_dir = out / "libraries" / "baseline" / name
        lib = ProductionLibrary(data_dir, name, built[name])
        qs = corpora["A" if name == "A" else "B"]
        ranked = rankings(data_dir, qs)
        for q in qs:
            lab = labels["corpusA"][q["id"]] if name == "A" else labels["corpusB"][q["id"]][lib.format]
            rec = measure(q, lib, ranked[q["id"]], lab)
            gold_tables = [t for g in q["gold"] for t in lib.tables(g)]
            feus = [len(lib.units_of_table[t]) for t in gold_tables]
            rec["gold_tables"] = gold_tables
            rec["gold_feus"] = feus
            rec["shape"] = None if not feus else "whole" if max(feus) == 1 else "multi"
            rec["format"] = (
                (FORMAT.get(q["gold"][0].split(":")[0]) if q["gold"] else None) if name == "A" else lib.format
            )
            for m in METHODS:
                rec[m] |= crowding(ranked[q["id"]][m], lib)
            results.setdefault(name, {})[q["id"]] = rec
        print(name, len(qs), "questions", flush=True)
    (out / "retrieval-baseline.json").write_text(json.dumps(results, indent=1) + "\n")
    summary = summarise(results, corpora)
    (out / "retrieval-baseline-summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary["overall"], indent=1))


def rows_for(results: dict, corpora: dict, select) -> list[tuple[str, str, dict]]:
    return [
        (name, q["id"], results[name][q["id"]])
        for name in results
        for q in corpora["A" if name == "A" else "B"]
        if q["gold"] and select(name, q, results[name][q["id"]])
    ]


def stats(rows: list, method: str, key: str = "gold_rank") -> dict:
    ranks = [r[method][key] for _, _, r in rows]
    found = [x for x in ranks if x is not None]
    n = len(ranks)
    out = {"n": n}
    if not n:
        return out
    for k in KS:
        out[f"top{k}"] = sum(1 for x in found if x <= k)
    out["mrr"] = round(sum(1 / x for x in found) / n, 3)
    out["median_rank"] = statistics.median(found) if found else None
    out["not_retrieved"] = n - len(found)
    if key == "gold_rank":
        out["mean_max_share_top5"] = round(statistics.mean(r[method]["max_share_top5"] for _, _, r in rows), 3)
        out["mean_max_share_top10"] = round(statistics.mean(r[method]["max_share_top10"] for _, _, r in rows), 3)
        out["mean_distinct_tables_top10"] = round(
            statistics.mean(r[method]["distinct_tables_top10"] for _, _, r in rows), 2
        )
    return out


def evidence_stats(rows: list, method: str) -> dict:
    """The answer-bearing FEU: questions whose every required table item is in a gold-table FEU within k."""
    considered = [r for _, _, r in rows if any(x != "n/a" for x in r[method]["evidence_table_units"])]
    return {
        "n": len(considered),
        **{
            f"all_evidence_top{k}": sum(1 for r in considered if r[method][f"all_evidence_table_top{k}"])
            for k in (5, 10)
        },
        "first_item_top1": sum(1 for r in considered if (r[method]["evidence_table_units"][0] or 999) == 1),
    }


def summarise(results: dict, corpora: dict) -> dict:
    groups = {
        "overall": lambda n, q, r: True,
        "format:md": lambda n, q, r: r["format"] == "md",
        "format:docx": lambda n, q, r: r["format"] == "docx",
        "format:pdf": lambda n, q, r: r["format"] == "pdf",
        "shape:whole": lambda n, q, r: r["shape"] == "whole",
        "shape:multi": lambda n, q, r: r["shape"] == "multi",
        "corpus:A": lambda n, q, r: n == "A",
        "corpus:B": lambda n, q, r: n != "A",
    }
    summary = {}
    for group, select in groups.items():
        rows = rows_for(results, corpora, select)
        summary[group] = {m: {"table": stats(rows, m), "evidence": evidence_stats(rows, m)} for m in METHODS}
    summary["comparison"] = compare(results, corpora)
    summary["failures"] = failures(results, corpora)
    return summary


def compare(results: dict, corpora: dict) -> dict:
    """Paired, on the same questions: Base and Raw (expansion-001, every library) and Docling HTML (docling-exports-001,
    the DOCX questions it ran); table rank top-5 and MRR."""
    expansion = json.loads((HISTORY / "expansion-001/results.json").read_text())["results"]
    exports = json.loads((HISTORY / "docling-exports-001/results.json").read_text())["questions"]
    out = {}
    for method in ("semantic", "lexical_any"):
        for condition in ("base", "raw"):
            pairs = [
                (expansion[name][condition][qid][method].get("gold_rank"), r[method]["gold_rank"])
                for name, qid, r in rows_for(results, corpora, lambda n, q, r: True)
            ]
            out[f"{method}/{condition}"] = paired(pairs)
        pairs = []
        for name in ("A", "B-docx"):
            for qid, e in exports.get(name, {}).items():
                html = e.get("html", {}).get("strict", {}).get(method)
                if html is None or qid not in results[name] or not e.get("gold_tables"):
                    continue
                pairs.append((html["gold_rank"], results[name][qid][method]["gold_rank"]))
        out[f"{method}/docling-html"] = paired(pairs)
    return out


def paired(pairs: list) -> dict:
    def top5(x):
        return x is not None and x <= 5

    def rr(x):
        return 0 if x is None else 1 / x

    n = len(pairs)
    return {
        "n": n,
        "then_top5": sum(top5(a) for a, _ in pairs),
        "now_top5": sum(top5(b) for _, b in pairs),
        "then_mrr": round(sum(rr(a) for a, _ in pairs) / n, 3) if n else None,
        "now_mrr": round(sum(rr(b) for _, b in pairs) / n, 3) if n else None,
        "now_better": sum(1 for a, b in pairs if rr(b) > rr(a)),
        "now_worse": sum(1 for a, b in pairs if rr(b) < rr(a)),
    }


def failures(results: dict, corpora: dict) -> dict:
    """Questions whose gold table is outside the top 10 by both semantic and lexical ``any``, and what ranked first."""
    out = []
    for name, qid, r in rows_for(results, corpora, lambda n, q, r: True):
        if not any(r[m]["gold_rank"] is not None and r[m]["gold_rank"] <= 10 for m in ("semantic", "lexical_any")):
            out.append(
                {
                    "library": name,
                    "question": qid,
                    "format": r["format"],
                    "shape": r["shape"],
                    "semantic_rank": r["semantic"]["gold_rank"],
                    "lexical_rank": r["lexical_any"]["gold_rank"],
                    "semantic_top": r["semantic"].get("top"),
                }
            )
    return {"count": len(out), "by_format": dict(Counter(f["format"] for f in out)), "questions": out}


if __name__ == "__main__":
    main()
