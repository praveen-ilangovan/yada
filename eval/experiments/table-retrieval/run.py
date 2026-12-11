"""Experiment 02 runner: do knowledge descriptions of tables improve table discovery with YADA's existing search?

Isolated and reproducible. Everything it writes is under ``results/<run>/``: a scratch YADA library (its own data
directory and SQLite database, migrated with YADA's migrations), one copy of it per condition, and the raw results.
It never touches the Library, production code or model defaults: it uses YADA's real components as they are.

1. Checks the frozen inputs (``FREEZE.json``): it refuses to run if any changed.
2. Ingests the five source documents into the scratch library with YADA's real pipeline (store, parse, units,
   embeddings, lexical index): their units are the competing passages.
3. For each condition (A raw table, B description, C description + raw table as one item, D both as two items), copies
   the base database (so BM25 statistics see only that condition's items) and adds the table items as units of
   synthetic documents, indexed lexically by ``Fts5LexicalSearch`` and embedded by ``EmbeddingService.embed_document``.
4. Records every indexed item's token count from Ollama itself (same model, ``num_ctx`` and ``truncate: false`` as
   YADA's provider) and checks that its vector equals the stored one (so nothing was truncated or embedded otherwise).
5. Runs every query: semantic (``EmbeddingService.embed_query`` + ``ExactCosineSearch``, the full ranking) and lexical
   (``Fts5LexicalSearch``, modes ``all`` and ``any``, relevance order, no stemming, no fuzzy matching: the agent's
   defaults), and stores the rankings, scores, matched terms and the text of the top hits.
6. Computes the metrics and writes ``summary.json`` and ``report.md``.

Usage (from the repository root): ``uv run python eval/experiments/table-retrieval/run.py [run-id]``
"""

from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
import platform
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for name in [n for n in os.environ if n.startswith("YADA_")]:
    del os.environ[name]

TABLES = ["BT1", "BT2", "BT3", "BT6", "BT8", "CB2", "CB3", "CB5", "CB8", "MDS", "PGS", "PRP", "WA1", "WF1", "WF2"]
SOURCES = {
    "bert": ROOT / "eval/corpus/pdf/files/document-001.pdf",
    "wellbeing": ROOT / "eval/corpus/pdf/files/document-006.pdf",
    "concrete": ROOT / "eval/corpus/docx/files/document-006.docx",
    "privacy-act": ROOT / "eval/corpus/docx/files/document-004.docx",
    "github-guide": ROOT / "eval/corpus/markdown/files/document-005.md",
}
CONDITIONS = {"A": ("raw",), "B": ("description",), "C": ("combined",), "D": ("raw", "description")}
METHODS = ("semantic", "lexical_all", "lexical_any")
TOP = 20
KS = (1, 3, 5, 10)
NOT_FOUND_BEYOND = 50


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_freeze() -> dict[str, Any]:
    freeze = json.loads((HERE / "FREEZE.json").read_text())
    changed = [p for p, h in freeze["inputs"].items() if sha256(HERE / p) != h]
    changed += [p for p, h in freeze["source_documents"].items() if sha256((HERE / p).resolve()) != h]
    if changed:
        sys.exit(f"frozen inputs changed, refusing to run: {changed}")
    return freeze


def raw_table(tid: str) -> str:
    text = (HERE / "tables" / f"{tid}.md").read_text(encoding="utf-8")
    if text.lstrip().startswith("<!--"):
        text = text[text.index("-->") + 3 :]
    return text.strip()


def description(tid: str) -> str:
    return (HERE / "descriptions" / f"{tid}.md").read_text(encoding="utf-8").strip()


def item_text(tid: str, variant: str) -> str:
    if variant == "raw":
        return raw_table(tid)
    if variant == "description":
        return description(tid)
    return description(tid) + "\n\n" + raw_table(tid)


def settings_for(data_dir: Path):
    from yada.settings import Settings

    return Settings(_env_file=None, data_dir=data_dir)


def migrate(data_dir: Path) -> None:
    from alembic import command
    from alembic.config import Config

    os.environ["YADA_DATA_DIR"] = str(data_dir)
    try:
        command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    finally:
        del os.environ["YADA_DATA_DIR"]


def ollama_embed(settings, text: str) -> tuple[list[float], int]:
    """Embed one text exactly as YADA's Ollama provider does, returning the vector and Ollama's token count."""
    url = str(settings.embedding_url or "http://localhost:11434").rstrip("/") + "/api/embed"
    body: dict[str, Any] = {
        "model": settings.embedding_model,
        "input": [text],
        "truncate": False,
        "options": {"num_ctx": settings.embedding_max_input_tokens},
    }
    if settings.embedding_dimensions:
        body["dimensions"] = settings.embedding_dimensions
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        answer = json.loads(response.read())
    return answer["embeddings"][0], int(answer["prompt_eval_count"])


def cosine(a: list[float], b: list[float]) -> float:
    dot = math.fsum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(math.fsum(x * x for x in a)) * math.sqrt(math.fsum(y * y for y in b)))


# --- building the libraries ---------------------------------------------------------------------------------------


def build_base(base: Path, log: dict[str, Any]) -> dict[str, str]:
    from yada.models import SourceType
    from yada.services.document_service import create_document_service
    from yada.services.ingestion_service import create_ingestion_service

    base.mkdir(parents=True)
    migrate(base)
    settings = settings_for(base)
    documents = create_document_service(settings)
    ingestion = create_ingestion_service(settings)
    ids = {}
    for name, path in SOURCES.items():
        started = time.monotonic()
        document_id = documents.ingest(str(path), SourceType.FILE)
        embedded = ingestion.ingest(document_id)
        ids[name] = str(document_id)
        log["ingestion"][name] = {
            "document_id": str(document_id),
            "file": str(path.relative_to(ROOT)),
            "units": len(embedded.units),
            "seconds": round(time.monotonic() - started, 1),
        }
        print(f"  ingested {name}: {len(embedded.units)} units in {log['ingestion'][name]['seconds']} s", flush=True)
    return ids


def copy_database(base: Path, target: Path) -> None:
    target.mkdir(parents=True)
    source = sqlite3.connect(base / "yada.db")
    copy = sqlite3.connect(target / "yada.db")
    with copy:
        source.backup(copy)
    source.close()
    copy.close()


def add_items(condition: str, directory: Path) -> dict[str, tuple[str, str]]:
    """Adds the condition's table items as units of synthetic documents; returns document ID -> (table, variant)."""
    from sqlmodel import Session

    from yada.database import create_db_engine
    from yada.ids import BlockId, DocumentId, new_id
    from yada.models import Document, FileType, SourceType
    from yada.providers.search.fts5 import Fts5LexicalSearch
    from yada.repositories.unit_repository import UnitRepository
    from yada.services.embedding_service import create_embedding_service
    from yada.units import DocumentUnits, EmbeddingUnit, SourceSpan, UnitConfig, UnitKind, approximate_tokens, unit_id

    settings = settings_for(directory)
    engine = create_db_engine(settings)
    units = UnitRepository(engine, [Fts5LexicalSearch(engine)])
    embedding = create_embedding_service(settings)
    items: dict[str, tuple[str, str]] = {}
    for tid in TABLES:
        for variant in CONDITIONS[condition]:
            text = item_text(tid, variant)
            document = Document(
                storage_id=new_id(),
                source_type=SourceType.FILE,
                location=f"experiment-02:{condition}:{tid}:{variant}",
                file_type=FileType.MD,
            )
            with Session(engine) as session, session.begin():
                session.add(document)
                session.flush()
                document_id = DocumentId(document.id)
            spans = (SourceSpan(BlockId(new_id()), 0, len(text)),)
            unit = EmbeddingUnit(
                id=unit_id(document_id, spans),
                document_id=document_id,
                position=0,
                text=text,
                spans=spans,
                section_ids=(),
                kind=UnitKind.BLOCK,
                tokens=approximate_tokens(text),
            )
            units.save(DocumentUnits(document_id, UnitConfig(), (unit,)))
            embedding.embed_document(document_id)
            items[str(document_id)] = (tid, variant)
    engine.dispose()
    return items


# --- searching ----------------------------------------------------------------------------------------------------


def load_units(directory: Path) -> dict[str, dict[str, Any]]:
    connection = sqlite3.connect(directory / "yada.db")
    rows = connection.execute("SELECT id, document_id, position, text, tokens FROM units").fetchall()
    connection.close()
    return {r[0]: {"document_id": r[1], "position": r[2], "text": r[3], "estimate": r[4]} for r in rows}


def search_condition(directory: Path, queries: list[dict[str, Any]], query_vectors: dict[str, Any]) -> dict[str, Any]:
    from yada.database import create_db_engine
    from yada.lexical import LexicalMode, LexicalOrder, words
    from yada.providers.search.exact import ExactCosineSearch
    from yada.providers.search.fts5 import Fts5LexicalSearch
    from yada.repositories.embedding_repository import EmbeddingRepository

    settings = settings_for(directory)
    engine = create_db_engine(settings)
    connection = sqlite3.connect(directory / "yada.db")
    document_ids = [r[0] for r in connection.execute("SELECT id FROM documents ORDER BY id").fetchall()]
    total_units = connection.execute("SELECT count(*) FROM units").fetchone()[0]
    connection.close()
    vector_search = ExactCosineSearch(EmbeddingRepository(engine))
    lexical = Fts5LexicalSearch(engine)
    out: dict[str, Any] = {}
    for query in queries:
        vector, spec_id = query_vectors[query["id"]]
        semantic = vector_search.search(vector, spec_id, document_ids, total_units)
        out[(query["id"], "semantic")] = [(m.unit_id, float(m.score)) for m in semantic]
        terms = tuple(words(query["text"]))
        for method, mode in (("lexical_all", LexicalMode.WORDS), ("lexical_any", LexicalMode.ANY)):
            page = lexical.search(terms, mode, document_ids, 1000, 0, None, LexicalOrder.RELEVANCE, False, False)
            out[(query["id"], method)] = [(m.unit_id, float(m.score)) for m in page.matches]
            out[(query["id"], method + "_total")] = page.total
    engine.dispose()
    return out


# --- metrics --------------------------------------------------------------------------------------------------------


def evaluate(
    query: dict[str, Any],
    ranking: list[tuple[str, float]],
    who: dict[str, dict[str, Any]],
    dedupe: bool,
) -> dict[str, Any]:
    """Metrics of one ranking. ``who`` maps unit ID -> {kind: table|passage, table, variant, source}. With
    ``dedupe`` (condition D, table level), a table's second item is removed from the ranking."""
    seen_tables: set[str] = set()
    ranked = []
    for unit, score in ranking:
        entry = who[unit]
        if entry["kind"] == "table":
            if dedupe and entry["table"] in seen_tables:
                continue
            seen_tables.add(entry["table"])
        ranked.append((unit, score, entry))
    gold, near = set(query["gold"]), set(query["near_miss"])
    first: dict[str, tuple[int, float]] = {}
    for rank, (_unit, score, entry) in enumerate(ranked, 1):
        if entry["kind"] == "table" and entry["table"] not in first:
            first[entry["table"]] = (rank, score)
    gold_ranks = {t: first[t][0] for t in gold if t in first}
    first_gold = min(gold_ranks.values()) if gold_ranks else None
    all_gold = max(gold_ranks.values()) if gold and len(gold_ranks) == len(gold) else None
    above: dict[str, list[str]] = {"near_miss": [], "other_tables": [], "passages": []}
    if first_gold is not None:
        for _unit, _score, entry in ranked[: first_gold - 1]:
            if entry["kind"] == "passage":
                above["passages"].append(entry["source"])
            elif entry["table"] in near:
                above["near_miss"].append(entry["table"])
            else:
                above["other_tables"].append(entry["table"])

    def best(predicate) -> float | None:
        scores = [s for _u, s, e in ranked if predicate(e)]
        return max(scores) if scores else None

    found = first_gold is not None and first_gold <= NOT_FOUND_BEYOND
    result = {
        "matched_items": len(ranked),
        "first_gold_rank": first_gold,
        "gold_ranks": gold_ranks,
        "all_gold_rank": all_gold,
        "success_any": {k: bool(first_gold is not None and first_gold <= k) for k in KS},
        "success_all": {k: bool(all_gold is not None and all_gold <= k) for k in KS} if len(gold) > 1 else None,
        "reciprocal_rank": (1 / first_gold) if found else 0.0,
        "near_miss_ranks": {t: first[t][0] for t in near if t in first},
        "best_gold_score": max((first[t][1] for t in gold if t in first), default=None),
        "best_near_miss_score": max((first[t][1] for t in near if t in first), default=None),
        "best_passage_score": best(lambda e: e["kind"] == "passage"),
        "best_other_table_score": best(lambda e: e["kind"] == "table" and e["table"] not in gold | near),
        "above_first_gold": {k: len(v) for k, v in above.items()},
        "above_first_gold_detail": above,
        "gold_beats_near_misses": (
            all(first_gold < first[t][0] for t in near if t in first) if first_gold is not None and near else None
        ),
        "top": [
            {
                "rank": rank,
                "score": round(score, 6),
                "kind": entry["kind"],
                "table": entry.get("table"),
                "variant": entry.get("variant"),
                "source": entry.get("source"),
                "unit_id": unit,
            }
            for rank, (unit, score, entry) in enumerate(ranked[:TOP], 1)
        ],
    }
    return result


def main() -> None:
    run_id = sys.argv[1] if len(sys.argv) > 1 else datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ")
    out = HERE / "results" / run_id
    if out.exists():
        sys.exit(f"{out} exists: choose another run id")
    freeze = check_freeze()
    queries = json.loads((HERE / "queries.json").read_text())["queries"]
    log: dict[str, Any] = {
        "run": run_id,
        "started_at": datetime.datetime.now(datetime.UTC).isoformat(),
        "ingestion": {},
    }
    print(f"run {run_id}", flush=True)

    from yada.lexical import terms
    from yada.services.embedding_service import create_embedding_service

    base = out / "scratch" / "base"
    source_ids = build_base(base, log)
    settings = settings_for(base)
    service = create_embedding_service(settings)
    from yada.embeddings import create_embedder

    model = create_embedder(settings).model()  # the model as YADA identifies it (name, digest, dimensions, context)
    spec = service.current_spec()
    git = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    git_dirty = subprocess.run(
        ["git", "status", "--porcelain", "--", "src"], capture_output=True, text=True, cwd=ROOT
    ).stdout.strip()
    with urllib.request.urlopen(
        str(settings.embedding_url or "http://localhost:11434").rstrip("/") + "/api/version"
    ) as r:
        ollama_version = json.loads(r.read())["version"]
    log["configuration"] = {
        "yada_commit": git,
        "yada_src_modified": bool(git_dirty),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "ollama_version": ollama_version,
        "embedding_model": {
            "provider": model.provider,
            "name": model.name,
            "revision": model.revision,
            "dimensions": model.dimensions,
            "max_input_tokens": model.max_input_tokens,
            "properties": model.properties,
        },
        "embedding_spec_id": str(spec.id),
        "settings": {
            "embedding_model": settings.embedding_model,
            "embedding_max_input_tokens (num_ctx)": settings.embedding_max_input_tokens,
            "embedding_document_instruction": settings.embedding_document_instruction,
            "embedding_query_instruction": settings.embedding_query_instruction,
            "embedding_batch_size": settings.embedding_batch_size,
            "unit_token_budget": settings.unit_token_budget,
            "lexical_search_provider": str(settings.lexical_search_provider),
            "truncate": False,
        },
        "lexical": {"modes": ["all (words)", "any"], "order": "relevance (BM25)", "stemmed": False, "fuzzy": False},
        "frozen_inputs": freeze,
    }

    # who is who: passages (base units)
    passages = load_units(base)
    source_of = {v: k for k, v in source_ids.items()}
    who_base = {
        u: {"kind": "passage", "source": f"{source_of[p['document_id']]}#{p['position']}"} for u, p in passages.items()
    }

    # token counts and truncation check for every passage
    print("  counting passage tokens with Ollama", flush=True)
    from yada.database import create_db_engine
    from yada.repositories.embedding_repository import EmbeddingRepository

    base_engine = create_db_engine(settings)
    stored = {}
    for document_id in source_ids.values():
        for unit in EmbeddingRepository(base_engine).get(document_id, spec.id).units:
            stored[unit.unit_id] = unit.vector
    base_engine.dispose()
    tokens: dict[str, dict[str, Any]] = {}
    worst = 1.0
    for unit, passage in passages.items():
        vector, count = ollama_embed(settings, settings.embedding_document_instruction + passage["text"])
        similarity = cosine(vector, list(stored[unit]))
        worst = min(worst, similarity)
        tokens[unit] = {"ollama": count, "estimate": passage["estimate"], "stored_vector_cosine": similarity}
    log["passages"] = {
        "count": len(passages),
        "ollama_tokens_total": sum(t["ollama"] for t in tokens.values()),
        "ollama_tokens_max": max(t["ollama"] for t in tokens.values()),
        "min_cosine_to_stored_vector": worst,
    }

    # query vectors (identical across conditions)
    query_vectors = {}
    for query in queries:
        embedded = service.embed_query(query["text"])
        query_vectors[query["id"]] = (embedded.vector, embedded.spec.id)

    results: dict[str, Any] = {}
    items_log: dict[str, Any] = {}
    for condition in CONDITIONS:
        print(f"  condition {condition}", flush=True)
        directory = out / "scratch" / condition
        copy_database(base, directory)
        items = add_items(condition, directory)
        units = load_units(directory)
        who = dict(who_base)
        engine = create_db_engine(settings_for(directory))
        repository = EmbeddingRepository(engine)
        item_rows = []
        for unit, row in units.items():
            if row["document_id"] in items:
                tid, variant = items[row["document_id"]]
                who[unit] = {"kind": "table", "table": tid, "variant": variant}
                vector, count = ollama_embed(settings, settings.embedding_document_instruction + row["text"])
                stored_vector = list(repository.get(row["document_id"], spec.id).units[0].vector)
                item_rows.append(
                    {
                        "table": tid,
                        "variant": variant,
                        "unit_id": unit,
                        "characters": len(row["text"]),
                        "words": len(row["text"].split()),
                        "estimate": row["estimate"],
                        "ollama_tokens": count,
                        "within_limit": count <= settings.embedding_max_input_tokens,
                        "stored_vector_cosine": cosine(vector, stored_vector),
                        "text": row["text"],
                    }
                )
        engine.dispose()
        items_log[condition] = {
            "items": sorted(item_rows, key=lambda r: (r["table"], r["variant"])),
            "table_tokens_total": sum(r["ollama_tokens"] for r in item_rows),
            "index_tokens_total": sum(r["ollama_tokens"] for r in item_rows) + log["passages"]["ollama_tokens_total"],
            "index_items": len(units),
        }
        raw = search_condition(directory, queries, query_vectors)
        for query in queries:
            for method in METHODS:
                ranking = raw[(query["id"], method)]
                levels = {"item": False, "table": True} if condition == "D" else {"item": False}
                for level, dedupe in levels.items():
                    metrics = evaluate(query, ranking, who, dedupe)
                    if method != "semantic":
                        metrics["lexical_total"] = raw[(query["id"], method + "_total")]
                        qterms = set(terms(query["text"]))
                        for hit in metrics["top"]:
                            hit["matched_terms"] = sorted(qterms & set(terms(units[hit["unit_id"]]["text"])))
                    for hit in metrics["top"]:
                        hit["text"] = units[hit["unit_id"]]["text"]
                    results[f"{condition}|{level}|{method}|{query['id']}"] = metrics
        print(f"    {len(item_rows)} items, {items_log[condition]['index_items']} indexed units", flush=True)

    log["finished_at"] = datetime.datetime.now(datetime.UTC).isoformat()
    log["items"] = items_log
    (out / "run.json").write_text(json.dumps(log, indent=1, default=str))
    (out / "passage_tokens.json").write_text(json.dumps(tokens, indent=0))
    (out / "results.json").write_text(json.dumps(results, indent=1, default=str))
    summarise(out, queries, results, log)
    print(f"done: {out}", flush=True)


def summarise(out: Path, queries: list[dict[str, Any]], results: dict[str, Any], log: dict[str, Any]) -> None:
    types = ["explicit", "semantic", "conceptual", "derived", "fact", "unavailable"]
    variants = [("A", "item"), ("B", "item"), ("C", "item"), ("D", "item"), ("D", "table")]
    summary: dict[str, Any] = {"by_type": {}, "multi_table": {}, "near_miss": {}, "unavailable": {}}
    for condition, level in variants:
        for method in METHODS:
            key = f"{condition}/{level}/{method}"
            per_type = {}
            for qtype in types:
                rows = [results[f"{condition}|{level}|{method}|{q['id']}"] for q in queries if q["type"] == qtype]
                if qtype == "unavailable":
                    continue
                per_type[qtype] = {
                    **{f"S@{k}": sum(r["success_any"][k] for r in rows) for k in KS},
                    "MRR": round(sum(r["reciprocal_rank"] for r in rows) / len(rows), 3),
                    "n": len(rows),
                }
            answerable = [
                results[f"{condition}|{level}|{method}|{q['id']}"] for q in queries if q["type"] != "unavailable"
            ]
            per_type["all answerable"] = {
                **{f"S@{k}": sum(r["success_any"][k] for r in answerable) for k in KS},
                "MRR": round(sum(r["reciprocal_rank"] for r in answerable) / len(answerable), 3),
                "n": len(answerable),
            }
            summary["by_type"][key] = per_type
            multi = [q for q in queries if len(q["gold"]) > 1]
            summary["multi_table"][key] = {
                q["id"]: {
                    "needs": q["needs"],
                    "gold_ranks": results[f"{condition}|{level}|{method}|{q['id']}"]["gold_ranks"],
                    "any@10": results[f"{condition}|{level}|{method}|{q['id']}"]["success_any"][10],
                    "all@10": results[f"{condition}|{level}|{method}|{q['id']}"]["success_all"][10],
                }
                for q in multi
            }
            nm = [q for q in queries if q["near_miss"] and q["gold"]]
            summary["near_miss"][key] = {
                q["id"]: results[f"{condition}|{level}|{method}|{q['id']}"]["gold_beats_near_misses"] for q in nm
            }
            summary["unavailable"][key] = {
                q["id"]: [
                    (h["kind"], h.get("table") or h.get("source"), h["score"])
                    for h in results[f"{condition}|{level}|{method}|{q['id']}"]["top"][:3]
                ]
                for q in queries
                if q["type"] == "unavailable"
            }
    summary["tokens"] = {c: {k: v for k, v in i.items() if k != "items"} for c, i in log["items"].items()}
    summary["passages"] = log["passages"]
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
