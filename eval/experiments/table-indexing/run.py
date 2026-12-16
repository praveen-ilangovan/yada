"""Table indexing: corpus acceptance (S7) and the header repetition evaluation (S4), on YADA's production ingestion.

Plan: ``docs/table-indexing-plan.md``; decisions: ``TABLE-DISCOVERABILITY.md`` §1.4 (Q8, Q9) and §1.5.

**Libraries.** Fresh scratch libraries ingested by YADA itself (``IngestionService``: parse, units with table FEUs,
embedding with the configured model): ``A`` (Corpus A: BERT and wellbeing PDF, Privacy Act and concrete DOCX, Node.js
fs and GitHub Markdown) and ``B-md``, ``B-docx``, ``B-pdf`` (Experiment 01's twelve tables in each format, one library
per format, as in ``expansion-001``).

**Acceptance (S7).** Per document: its status; per table, the outcome event (indexed with how many FEUs, or why not);
FEUs by kind; tokens by YADA's counter and by Ollama's count (``prompt_eval_count`` of each table FEU, embedded again
with the document instruction, ``truncate: false``); the DOCX conversion time (Docling's conversion of the original,
timed separately); embedding refusals (a failed ``EMBED`` step).

**Header repetition (S4).** Eligible tables: table blocks with more than one FEU in the baseline, and source-declared
header rows (DOCX: the leading rows marked ``w:tblHeader``; Markdown: the header and delimiter lines; PDF excluded).
Eligible questions: Corpus A and B questions whose gold table is eligible, in the library of its format. Conditions:
- ``baseline``: the libraries as ingested (no repetition: production);
- ``repeat``: a copy of each library in which every document with an eligible table has its units made again: the same
  units, except that each eligible table's FEUs after its first carry the header rows before their own rows (counted
  within the same budget), and then embedded; everything else is identical (text FEUs, other tables, model, budget).
The packing of ``repeat`` is checked to reproduce the baseline exactly when no header is given.
Measures, per question, semantic and lexical (``any``) separately, over all units of the library: the gold table's
rank (its best FEU); top-5 and top-10 success; the largest share of the top k held by one table; distinct tables and
distinct canonical blocks in the top k (k = 5, 10); and, per eligible table, the indexed tokens (counter and Ollama).

Nothing here changes production code or the real Library. Usage (from the repository root):
    uv run python eval/experiments/table-indexing/run.py [run-id] [--only build|accept|s4]
"""

import argparse
import json
import os
import shutil
import sqlite3
import time
import urllib.request
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXPANSION = ROOT / "eval/experiments/table-raw-baseline/expansion"
DATASET = ROOT / "eval/experiments/table-semantics/dataset/documents"
LIBRARIES = {
    "A": [
        ROOT / "eval/corpus/pdf/files/document-001.pdf",
        ROOT / "eval/corpus/pdf/files/document-006.pdf",
        ROOT / "eval/corpus/docx/files/document-004.docx",
        ROOT / "eval/corpus/docx/files/document-006.docx",
        ROOT / "eval/corpus/markdown/files/document-004.md",
        ROOT / "eval/corpus/markdown/files/document-005.md",
    ],
    **{f"B-{fmt}": sorted((DATASET / fmt).glob(f"*.{fmt}")) for fmt in ("md", "docx", "pdf")},
}
NAMES = {  # Corpus A names, as the questions use them
    "document-001.pdf": "bert",
    "document-006.pdf": "wellbeing",
    "document-004.docx": "privacy",
    "document-006.docx": "concrete",
    "document-004.md": "nodefs",
    "document-005.md": "github",
}
KS = (5, 10)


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


def ollama_count(settings, text: str) -> int:
    body = {
        "model": settings.embedding_model,
        "input": [settings.embedding_document_instruction + text],
        "truncate": False,
        "options": {"num_ctx": settings.embedding_max_input_tokens},
    }
    url = str(settings.embedding_url or "http://localhost:11434").rstrip("/") + "/api/embed"
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        return int(json.loads(response.read())["prompt_eval_count"])


def doc_name(library: str, path: Path) -> str:
    return NAMES[path.name] if library == "A" else f"{path.name[:3]}-{library[2:]}"


# --- build ------------------------------------------------------------------------------------------------------------


def build(out: Path) -> dict[str, Any]:
    from yada.models import SourceType
    from yada.services.document_service import create_document_service
    from yada.services.ingestion_service import create_ingestion_service

    built: dict[str, Any] = {}
    for library, files in LIBRARIES.items():
        data_dir = out / "libraries" / "baseline" / library
        if data_dir.exists():
            shutil.rmtree(data_dir)
        data_dir.mkdir(parents=True)
        migrate(data_dir)
        settings = settings_for(data_dir)
        documents, ingestion = create_document_service(settings), create_ingestion_service(settings)
        entries = {}
        for path in files:
            document_id = documents.ingest(str(path), SourceType.FILE)
            started = time.time()
            try:
                ingestion.ingest(document_id)
                status = "ready"
            except Exception as error:  # recorded: a failed document is an acceptance finding
                status = f"failed: {type(error).__name__}: {error}"
            entries[doc_name(library, path)] = {
                "document_id": str(document_id),
                "file": str(path.relative_to(ROOT)),
                "status": status,
                "seconds": round(time.time() - started, 2),
            }
            print(library, doc_name(library, path), status, flush=True)
        built[library] = entries
    return built


# --- acceptance (S7) --------------------------------------------------------------------------------------------------


def accept(out: Path, built: dict[str, Any]) -> dict[str, Any]:
    from yada.ingestion_events import TablesIndexed
    from yada.providers.tables.docling import convert_docx, converter_version
    from yada.services.ingestion_service import create_ingestion_service
    from yada.services.unit_service import create_unit_service

    report: dict[str, Any] = {"converter": converter_version(), "documents": {}}
    for library, entries in built.items():
        settings = settings_for(out / "libraries" / "baseline" / library)
        units, ingestion = create_unit_service(settings), create_ingestion_service(settings)
        for name, entry in entries.items():
            row: dict[str, Any] = {"library": library, "status": entry["status"]}
            if entry["status"] == "ready":
                document_id = entry["document_id"]
                events = [e for e in ingestion.events(document_id) if isinstance(e, TablesIndexed)]
                outcomes = events[0].tables if events else ()
                stored = units.get(document_id)
                tables = {o.block_id for o in outcomes}
                feus = [u for u in stored.units if u.block_ids[0] in tables]
                counts = [ollama_count(settings, u.text) for u in feus]
                row.update(
                    tables=[
                        {"block": o.block_id, "strategy": o.strategy, "units": o.units, "reason": o.reason}
                        for o in outcomes
                    ],
                    table_feus=len(feus),
                    kinds=dict(Counter(u.kind.value for u in feus)),
                    text_feus=len(stored.units) - len(feus),
                    max_tokens_counter=max((u.tokens for u in feus), default=0),
                    max_tokens_ollama=max(counts, default=0),
                    over_num_ctx=sum(c > settings.embedding_max_input_tokens for c in counts),
                    config=stored.config.to_dict(),
                )
                if entry["file"].endswith(".docx"):
                    started = time.time()
                    convert_docx(ROOT / entry["file"])
                    row["conversion_seconds"] = round(time.time() - started, 2)
            report["documents"][name] = row
            print("accept", name, {k: v for k, v in row.items() if k not in ("tables", "config")}, flush=True)
    rows = report["documents"].values()
    report["summary"] = {
        "documents": len(report["documents"]),
        "ready": sum(r["status"] == "ready" for r in rows),
        "tables": sum(len(r.get("tables", ())) for r in rows),
        "indexed": sum(1 for r in rows for t in r.get("tables", ()) if t["units"] > 0),
        "not_indexed": [
            (n, t["reason"]) for n, r in report["documents"].items() for t in r.get("tables", ()) if t["units"] == 0
        ],
        "table_feus": sum(r.get("table_feus", 0) for r in rows),
        "kinds": dict(sum((Counter(r.get("kinds", {})) for r in rows), Counter())),
        "max_tokens_counter": max(r.get("max_tokens_counter", 0) for r in rows),
        "max_tokens_ollama": max(r.get("max_tokens_ollama", 0) for r in rows),
        "over_num_ctx": sum(r.get("over_num_ctx", 0) for r in rows),
    }
    return report


# --- header repetition (S4) -------------------------------------------------------------------------------------------


def header_rows(strategy: str, table, content: str) -> int:
    """How many leading rows the source declares as headers: Markdown's header and delimiter lines; DOCX's leading
    rows marked ``w:tblHeader`` (in the row's own ``w:trPr``, before its first cell)."""
    from yada.tables import DOCX_HTML, MARKDOWN

    if strategy == MARKDOWN:
        return 2
    if strategy != DOCX_HTML:
        return 0
    count = 0
    for row in table.rows:
        start, end = row.source
        own = content[start:end].split("<w:tc", 1)[0]
        if "<w:tblHeader" not in own:
            break
        count += 1
    return count


def pack(table, count_tokens, budget: int, header: int) -> list[tuple[str, tuple[tuple[int, int], ...]]]:
    """A table's FEUs as ``(text, spans)``, as the production builder packs rows, with the first ``header`` rows before
    the rows of every FEU after the first (counted within the budget). Asserts what the eligible tables need: complete
    groups or rows only (no row too large for a unit), and the header rows forming whole groups."""
    rows, text = table.rows, table.text

    def joined(first: int, last: int, with_header: bool) -> str:
        head = text[rows[0].start : rows[header - 1].end] if with_header and header else ""
        sep = "\n" if head and table.prefix == "" else ""
        return table.prefix + head + sep + text[rows[first].start : rows[last].end] + table.suffix

    def fit(first: int, last: int, with_header: bool) -> bool:
        return count_tokens(joined(first, last, with_header)) <= budget

    if count_tokens(text) <= budget:
        return [(text, (table.source,))]
    assert all(last < header or first >= header for first, last in table.groups), "header rows split a group"
    atoms: list[tuple[int, int]] = []
    for first, last in table.groups:
        atoms.extend([(first, last)] if fit(first, last, False) else ((i, i) for i in range(first, last + 1)))
    feus: list[tuple[str, tuple[tuple[int, int], ...]]] = []
    packed: tuple[int, int] | None = None

    def close() -> None:
        if packed is not None:
            first, last = packed
            with_header = bool(feus) and header > 0
            spans = ((rows[first].source[0], rows[last].source[1]),)
            if with_header:
                spans = ((rows[0].source[0], rows[header - 1].source[1]), *spans)
            feus.append((joined(first, last, with_header), spans))

    for first, last in atoms:
        with_header = bool(feus) and header > 0
        if packed is not None and fit(packed[0], last, with_header):
            packed = (packed[0], last)
            continue
        close()
        packed = None
        assert fit(first, last, bool(feus) and header > 0), "a row too large for a unit"
        packed = (first, last)
    close()
    return feus


def representations(settings, document_id: str) -> dict[str, tuple[Any, str]]:
    """The document's table representations, by block, with each block's stored content, as ingestion made them."""
    from yada.models import BlockType
    from yada.services.document_service import create_document_service
    from yada.services.unit_service import create_unit_service

    service = create_unit_service(settings)
    documents = create_document_service(settings)
    document = documents.get_document(document_id)
    out = {}
    converted = service._convert(document) if document.file_type.value == "docx" else None
    walked = [
        (b, c)
        for b, c in documents.walk_content(document_id, frozenset({BlockType.TABLE}))
        if b.type is BlockType.TABLE
    ]
    for n, (block, content) in enumerate(walked):
        if content.data is None:
            continue
        tables: dict = {}
        # the production representation of this block, exactly as ``UnitService.build_with_tables`` makes it
        outcome = service._represent(document, block, content, tables, {}, converted, n, len(walked))
        if block.id in tables:
            data = content.data
            text = data.decode(content.metadata.get("encoding") or "utf-8") if isinstance(data, bytes) else data
            out[block.id] = (tables[block.id], text, outcome.strategy)
    return out


def gold_blocks(settings, document_id: str, table_ids: list[str]) -> list[str]:
    """The table blocks named ``T<n>`` (the nth table block in reading order), or every table block for ``*``."""
    from yada.models import BlockType
    from yada.services.document_service import create_document_service

    ids = [b.id for b in create_document_service(settings).walk(document_id) if b.type is BlockType.TABLE]
    return ids if table_ids == ["*"] else [ids[int(t[1:]) - 1] for t in table_ids]


def s4(out: Path, built: dict[str, Any]) -> dict[str, Any]:
    from yada.database import create_db_engine
    from yada.ids import new_id
    from yada.lexical import create_lexical_search
    from yada.repositories.unit_repository import UnitRepository
    from yada.services.embedding_service import create_embedding_service
    from yada.services.unit_service import create_unit_service
    from yada.units import DocumentUnits, EmbeddingUnit, SourceSpan, UnitKind

    # 1. eligibility, from the baseline libraries
    eligible: dict[str, dict[str, Any]] = {}  # "<doc>:<block>" -> table facts
    for library, entries in built.items():
        if library == "B-pdf":
            continue
        settings = settings_for(out / "libraries" / "baseline" / library)
        units = create_unit_service(settings)
        for name, entry in entries.items():
            if entry["status"] != "ready" or entry["file"].endswith(".pdf"):
                continue
            document_id = entry["document_id"]
            per_block = Counter(u.block_ids[0] for u in units.get(document_id).units)
            for block_id, (table, content, strategy) in representations(settings, document_id).items():
                header = header_rows(strategy, table, content)
                if per_block[block_id] > 1 and header > 0:
                    assert [t for t, _ in pack(table, units._count_tokens, units._budget, 0)] == [
                        u.text for u in units.get(document_id).units if u.block_ids == (block_id,)
                    ], "the experiment's packing does not reproduce the baseline"
                    eligible[f"{name}:{block_id}"] = {
                        "library": library,
                        "doc": name,
                        "document_id": document_id,
                        "block": block_id,
                        "header_rows": header,
                        "baseline_feus": per_block[block_id],
                        "format": "md" if strategy == "markdown-source" else "docx",
                    }
    questions = eligible_questions(out, built, eligible)
    print("eligible tables", len(eligible), "questions", len(questions), flush=True)

    # 2. the repeat libraries: documents with eligible tables get their units made again, with headers repeated
    for library in {e["library"] for e in eligible.values()}:
        source, target = out / "libraries" / "baseline" / library, out / "libraries" / "repeat" / library
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        sqlite3.connect(source / "yada.db").backup(sqlite3.connect(target / "yada.db"))
        shutil.copytree(source / "documents", target / "documents")
        settings = settings_for(target)
        units = create_unit_service(settings)
        engine = create_db_engine(settings)
        repository = UnitRepository(engine, [create_lexical_search(settings, engine)])
        for document_id in sorted({e["document_id"] for e in eligible.values() if e["library"] == library}):
            stored = units.get(document_id)
            reps = representations(settings, document_id)
            made: list[EmbeddingUnit] = []
            done: set[str] = set()
            for unit in stored.units:
                block_id = unit.block_ids[0]
                key = f"{next(e['doc'] for e in eligible.values() if e['document_id'] == document_id)}:{block_id}"
                if key not in eligible:
                    made.append(replace(unit, position=len(made)))
                    continue
                if block_id in done:
                    continue
                done.add(block_id)
                table, _, _ = reps[block_id]
                for text, spans in pack(table, units._count_tokens, units._budget, eligible[key]["header_rows"]):
                    made.append(
                        EmbeddingUnit(
                            new_id(),
                            document_id,
                            len(made),
                            text,
                            tuple(SourceSpan(block_id, a, b) for a, b in spans),
                            unit.section_ids,
                            UnitKind.SPLIT,
                            units._count_tokens(text),
                        )
                    )
                eligible[key]["repeat_feus"] = sum(1 for u in made if u.block_ids[0] == block_id)
            with engine.begin() as connection:
                for table_name in ("unit_embeddings", "units", "unit_configs"):
                    connection.exec_driver_sql(f"DELETE FROM {table_name} WHERE document_id = ?", (document_id,))
            repository.save(
                DocumentUnits(
                    document_id, replace(stored.config, rules=stored.config.rules + "+header-repetition"), tuple(made)
                )
            )
            create_embedding_service(settings).embed_document(document_id)
        engine.dispose()

    # 3. tokens of the eligible tables, per condition
    for table in eligible.values():
        for condition in ("baseline", "repeat"):
            settings = settings_for(out / "libraries" / condition / table["library"])
            feus = [
                u
                for u in create_unit_service(settings).get(table["document_id"]).units
                if u.block_ids[0] == table["block"]
            ]
            table[f"{condition}_tokens_counter"] = sum(u.tokens for u in feus)
            table[f"{condition}_tokens_ollama"] = sum(ollama_count(settings, u.text) for u in feus)

    # 4. retrieval and measures
    results = {condition: retrieval(out, condition, questions) for condition in ("baseline", "repeat")}
    return {
        "eligible_tables": eligible,
        "questions": questions,
        "results": results,
        "summary": summarise(eligible, questions, results),
    }


def eligible_questions(out: Path, built: dict[str, Any], eligible: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """The questions whose gold table is eligible, each with its library and gold blocks."""
    by_doc = {(e["library"], e["doc"]): e for e in eligible.values()}
    found = []
    corpus_a = json.loads((EXPANSION / "questions/corpusA.json").read_text())["questions"]
    settings = settings_for(out / "libraries" / "baseline" / "A")
    for q in corpus_a:
        blocks, formats = [], set()
        for gold in q["gold"]:
            doc, table = gold.split(":")
            entry = built["A"].get(doc)
            if entry is None or entry["status"] != "ready":
                continue
            for block in gold_blocks(settings, entry["document_id"], [table]):
                blocks.append(block)
                if f"{doc}:{block}" in eligible:
                    formats.add(by_doc[("A", doc)]["format"])
        if formats:
            found.append({"id": q["id"], "text": q["text"], "library": "A", "gold": blocks, "format": formats.pop()})
    corpus_b = json.loads((EXPANSION / "questions/corpusB.json").read_text())["questions"]
    for q in corpus_b:
        for fmt in ("md", "docx"):
            library, doc = f"B-{fmt}", f"{q['gold'][0]}-{fmt}" if q["gold"] else None
            entry = built[library].get(doc) if doc else None
            if entry is None or entry["status"] != "ready":
                continue
            blocks = gold_blocks(settings_for(out / "libraries" / "baseline" / library), entry["document_id"], ["*"])
            if any(f"{doc}:{b}" in eligible for b in blocks):
                found.append(
                    {"id": f"{q['id']}@{fmt}", "text": q["text"], "library": library, "gold": blocks, "format": fmt}
                )
    return found


def retrieval(out: Path, condition: str, questions: list[dict[str, Any]]) -> dict[str, Any]:
    from yada.database import create_db_engine
    from yada.lexical import LexicalMode, LexicalOrder, words
    from yada.providers.search.exact import ExactCosineSearch
    from yada.providers.search.fts5 import Fts5LexicalSearch
    from yada.repositories.embedding_repository import EmbeddingRepository
    from yada.services.embedding_service import create_embedding_service
    from yada.services.unit_service import create_unit_service

    results: dict[str, Any] = {}
    for library in sorted({q["library"] for q in questions}):
        data_dir = out / "libraries" / condition / library
        if not data_dir.exists():  # no eligible table in this library: the repeat condition is the baseline
            data_dir = out / "libraries" / "baseline" / library
        settings = settings_for(data_dir)
        engine = create_db_engine(settings)
        service, units = create_embedding_service(settings), create_unit_service(settings)
        vector, lexical = ExactCosineSearch(EmbeddingRepository(engine)), Fts5LexicalSearch(engine)
        connection = sqlite3.connect(data_dir / "yada.db")
        document_ids = [r[0] for r in connection.execute("SELECT id FROM documents")]
        tables = {r[0] for r in connection.execute("SELECT id FROM blocks WHERE type = 'table'")}
        total = connection.execute("SELECT count(*) FROM units").fetchone()[0]
        connection.close()
        for q in (q for q in questions if q["library"] == library):
            embedded = service.embed_query(q["text"])
            semantic = [m.unit_id for m in vector.search(embedded.vector, embedded.spec.id, document_ids, total)]
            page = lexical.search(
                tuple(words(q["text"])),
                LexicalMode.ANY,
                document_ids,
                1000,
                0,
                None,
                LexicalOrder.RELEVANCE,
                False,
                False,
            )
            lexical_ids = [m.unit_id for m in page.matches]
            found = units.get_many(list(dict.fromkeys(semantic[:50] + lexical_ids[:50])))
            results[q["id"]] = {
                method: measures([found[u] for u in ranked[:50] if u in found], set(q["gold"]), tables)
                for method, ranked in (("semantic", semantic), ("lexical", lexical_ids))
            }
        engine.dispose()
    return results


def measures(ranked: list, gold: set[str], tables: set[str]) -> dict[str, Any]:
    rank = next((i + 1 for i, u in enumerate(ranked) if u.block_ids[0] in gold), None)
    out: dict[str, Any] = {"rank": rank}
    for k in KS:
        top = ranked[:k]
        per_table = Counter(u.block_ids[0] for u in top if u.block_ids[0] in tables)
        out[f"top{k}"] = rank is not None and rank <= k
        out[f"max_share_top{k}"] = round(max(per_table.values(), default=0) / k, 3)
        out[f"distinct_tables_top{k}"] = len(per_table)
        out[f"distinct_blocks_top{k}"] = len({b for u in top for b in u.block_ids})
    return out


def summarise(eligible: dict, questions: list, results: dict) -> dict[str, Any]:
    out: dict[str, Any] = {
        "eligible_tables": len(eligible),
        "eligible_questions": len(questions),
        "questions_by_format": dict(Counter(q["format"] for q in questions)),
        "tokens": {
            c: {m: sum(t[f"{c}_tokens_{m}"] for t in eligible.values()) for m in ("counter", "ollama")}
            for c in ("baseline", "repeat")
        },
        "feus": {c: sum(t[f"{c}_feus"] for t in eligible.values()) for c in ("baseline", "repeat")},
    }
    for method in ("semantic", "lexical"):
        for condition in ("baseline", "repeat"):
            rows = [results[condition][q["id"]][method] for q in questions]
            ranks = sorted(r["rank"] for r in rows if r["rank"] is not None)
            out[f"{method}/{condition}"] = {
                "found_in_top50": len(ranks),
                "median_rank": ranks[len(ranks) // 2] if ranks else None,
                **{f"top{k}": sum(r[f"top{k}"] for r in rows) for k in KS},
                **{
                    f"mean_max_share_top{k}": round(sum(r[f"max_share_top{k}"] for r in rows) / len(rows), 3)
                    for k in KS
                },
                **{
                    f"mean_distinct_tables_top{k}": round(
                        sum(r[f"distinct_tables_top{k}"] for r in rows) / len(rows), 2
                    )
                    for k in KS
                },
                **{
                    f"mean_distinct_blocks_top{k}": round(
                        sum(r[f"distinct_blocks_top{k}"] for r in rows) / len(rows), 2
                    )
                    for k in KS
                },
            }
        pairs = [
            (results["baseline"][q["id"]][method]["rank"], results["repeat"][q["id"]][method]["rank"])
            for q in questions
        ]
        better = sum(1 for b, r in pairs if r is not None and (b is None or r < b))
        worse = sum(1 for b, r in pairs if b is not None and (r is None or r > b))
        out[f"{method}/paired"] = {"repeat_better": better, "repeat_worse": worse, "same": len(pairs) - better - worse}
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id", nargs="?", default="run-001")
    parser.add_argument("--only", choices=("build", "accept", "s4"))
    args = parser.parse_args()
    out = HERE / "runs" / args.run_id
    out.mkdir(parents=True, exist_ok=True)
    built_path = out / "libraries.json"
    if args.only in (None, "build"):
        built_path.write_text(json.dumps(build(out), indent=1) + "\n")
    built = json.loads(built_path.read_text())
    if args.only in (None, "accept"):
        (out / "acceptance.json").write_text(json.dumps(accept(out, built), indent=1) + "\n")
    if args.only in (None, "s4"):
        (out / "header-repetition.json").write_text(json.dumps(s4(out, built), indent=1, default=str) + "\n")


if __name__ == "__main__":
    main()
