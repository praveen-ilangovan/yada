"""Raw-table baseline: does the parser's own table content, made searchable, support discovery and answering?

The only variable is whether table blocks are in the searchable index. Two isolated scratch YADA libraries are built
from the same source document with YADA's real components (own data directory and SQLite database, migrated with
YADA's migrations; the Library is never touched):

- **Base**: the document ingested by YADA exactly as today (text FEUs from section and body blocks; tables unindexed).
- **Raw**: the same text FEUs (built by ``UnitService.build``, checked identical to Base's), plus units holding each
  table block's content exactly as the format's content reader returns it (Markdown source, DOCX XML, PDF text).
  Table content goes through YADA's existing unit builder (``units.build_units``: the same 512-token budget and
  ``approximate_tokens`` counter, its own splitting rules) as a body block would; a table that fits is one unit, a
  larger one is split by those rules, never transformed. Table units keep their table block as their span, the
  table's section ancestry, and come after the text FEUs. They are saved with ``UnitRepository`` (which also indexes
  them in FTS5) and embedded by YADA's ingestion. No production code or setting changes.

Steps: inputs check (``inputs.json``), both libraries with their control checks, a pre-run check of the agent's tools
on a table unit (``precheck.json``), direct semantic and lexical search for every question (``retrieval.json``), and
the analyser (``yada ask`` with the benchmark's 32k profile) for every question in both libraries
(``analyser/<condition>/<question>/``). Scoring and the report are ``report.py``.

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/run.py <doc> [run-id] [--only build|precheck|retrieval|analyser]
        [--questions R01 N03 ...] [--profile eval/profiles/<model>-32k.toml]
"""

import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import math
import os
import platform
import shutil
import sqlite3
import struct
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for _name in [n for n in os.environ if n.startswith("YADA_")]:
    del os.environ[_name]
sys.path.insert(0, str(ROOT / "eval"))
import run_benchmark as benchmark  # noqa: E402  (ask, export, llm_settings, agent_settings)

DOCUMENTS = {"bert": {"file": ROOT / "eval/corpus/pdf/files/document-001.pdf", "questions": HERE / "questions.json"}}
CONDITIONS = ("base", "raw")
PROFILE = ROOT / "eval" / "profiles" / "qwen3.6-35b-a3b-32k.toml"
RESUMES = 2
TABLE_UNIT_KINDS = ("block", "split")


def sha256(data: bytes | str) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def check_inputs(doc: str) -> dict[str, str]:
    """Hashes of the approved inputs; the first run records them, later runs refuse to run if any changed."""
    files = {
        "document": DOCUMENTS[doc]["file"],
        "questions": DOCUMENTS[doc]["questions"],
        "profile": PROFILE,
    }
    current = {k: sha256(p.read_bytes()) for k, p in files.items()}
    frozen = HERE / "inputs.json"
    recorded = json.loads(frozen.read_text()) if frozen.exists() else {}
    if doc in recorded:
        changed = [k for k in current if recorded[doc]["sha256"].get(k) != current[k]]
        if changed:
            sys.exit(f"approved inputs changed since they were recorded, refusing to run: {changed}")
    else:
        recorded[doc] = {"recorded_at": now(), "sha256": current}
        frozen.write_text(json.dumps(recorded, indent=1) + "\n")
    return current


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


def ollama(settings, path: str, body: dict | None) -> dict:
    url = str(settings.embedding_url or "http://localhost:11434").rstrip("/") + path
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.loads(response.read())


def cosine(a: list[float], b: list[float]) -> float:
    dot = math.fsum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(math.fsum(x * x for x in a)) * math.sqrt(math.fsum(y * y for y in b)))


def stored_vectors(data_dir: Path) -> dict[str, list[float]]:
    connection = sqlite3.connect(data_dir / "yada.db")
    rows = connection.execute("SELECT unit_id, vector FROM unit_embeddings").fetchall()
    connection.close()
    return {u: list(struct.unpack(f"<{len(b) // 4}f", b)) for u, b in rows}  # as EmbeddingRepository packs it


def stored_units(data_dir: Path) -> list[dict[str, Any]]:
    connection = sqlite3.connect(data_dir / "yada.db")
    connection.row_factory = sqlite3.Row
    rows = [dict(r) for r in connection.execute("SELECT * FROM units ORDER BY position").fetchall()]
    connection.close()
    return rows


# --- table units -----------------------------------------------------------------------------------------------------


def table_units(documents, document_id, budget: int, count_tokens, first_position: int) -> tuple[list, list[dict]]:
    """Units of every table block's raw content, by YADA's own unit builder, and a record of each table."""
    from yada.models import BlockType
    from yada.projection import PageRange
    from yada.units import BLOCK_SEPARATOR, build_units

    walked = list(documents.walk_content(document_id, frozenset({BlockType.TABLE})))
    by_id = {block.id: block for block, _ in walked}
    units, records = [], []
    ordinal = 0
    for block, content in walked:
        if block.type is not BlockType.TABLE:
            continue
        ordinal += 1
        if content.data is None:
            records.append({"table": ordinal, "block_id": str(block.id), "content": None})
            continue
        raw = content.data.decode("utf-8") if isinstance(content.data, bytes) else content.data
        ancestry = []
        parent = block.parent_id
        while parent is not None:
            ancestry.insert(0, parent)
            parent = by_id[parent].parent_id
        sections = tuple(b for b in ancestry if by_id[b].type is BlockType.SECTION)
        location = block.source_location or {}
        pages = {}
        if "start_page" in location:
            pages[block.id] = tuple(
                PageRange(0, len(raw), p) for p in range(location["start_page"], location["end_page"] + 1)
            )
        # The builder splits body text; the table block is offered to it as one, unchanged (the stored block is not).
        as_body = block.model_copy(update={"type": BlockType.BODY})
        built = build_units([(as_body, raw)], budget, count_tokens, pages)
        pieces = []
        for unit in built:
            placed = dataclasses.replace(unit, position=first_position + len(units), section_ids=sections)
            units.append(placed)
            (span,) = unit.spans
            pieces.append(
                {
                    "unit_id": str(unit.id),
                    "kind": unit.kind.value,
                    "start": span.start,
                    "end": span.end,
                    "chars": len(unit.text),
                    "tokens_counter": unit.tokens,
                }
            )
        covered = sum(p["end"] - p["start"] for p in pieces)
        gaps = [raw[a["end"] : b["start"]] for a, b in zip(pieces, pieces[1:], strict=False)]  # noqa: RUF007 (kept as written)
        records.append(
            {
                "table": ordinal,
                "block_id": str(block.id),
                "media_type": content.media_type,
                "pages": [p.page for p in pages.get(block.id, ())],
                "section_ids": [str(s) for s in sections],
                "chars": len(raw),
                "tokens_counter": count_tokens(raw),
                "content_sha256": sha256(raw),
                "units": pieces,
                "in_order_and_contiguous": all(
                    a["end"] <= b["start"]
                    for a, b in zip(pieces, pieces[1:], strict=False)  # noqa: RUF007 (kept as written)
                ),
                "chars_not_in_any_unit": len(raw) - covered,
                "only_whitespace_lost": all(not g.strip() for g in gaps)
                and not raw[: pieces[0]["start"]].strip()
                and not raw[pieces[-1]["end"] :].strip(),
                "separator": BLOCK_SEPARATOR,
            }
        )
    return units, records


# --- 1. libraries -----------------------------------------------------------------------------------------------------


def build_library(doc: str, condition: str, data_dir: Path) -> dict[str, Any]:
    from yada.ids import DocumentId
    from yada.models import SourceType
    from yada.services.document_service import create_document_service
    from yada.services.ingestion_service import create_ingestion_service
    from yada.services.unit_service import create_unit_service
    from yada.units import DocumentUnits, approximate_tokens

    data_dir.mkdir(parents=True)
    migrate(data_dir)
    settings = settings_for(data_dir)
    documents = create_document_service(settings)
    unit_service = create_unit_service(settings)
    ingestion = create_ingestion_service(settings)
    document_id = DocumentId(documents.ingest(str(DOCUMENTS[doc]["file"]), SourceType.FILE))
    library: dict[str, Any] = {"document_id": str(document_id)}
    if condition == "raw":
        documents.parse(document_id)
        text_units = unit_service.build(document_id)
        if unit_service.config.token_counter != "approximate_tokens":
            sys.exit(f"unexpected unit counter {unit_service.config.token_counter}")
        tables, records = table_units(
            documents, document_id, unit_service.config.token_budget, approximate_tokens, len(text_units)
        )
        unit_service._repository.save(DocumentUnits(document_id, unit_service.config, (*text_units, *tables)))
        library["tables"] = records
        library["text_units_built"] = len(text_units)
        library["table_units"] = len(tables)
    embedded = ingestion.ingest(document_id)
    library["units_embedded"] = len(embedded.units)
    library["unit_config"] = unit_service.config.to_dict()
    connection = sqlite3.connect(data_dir / "yada.db")
    library["collection_id"] = connection.execute("SELECT id FROM collections").fetchone()[0]
    library["collection_documents"] = connection.execute("SELECT count(*) FROM collection_documents").fetchone()[0]
    library["block_types"] = dict(connection.execute("SELECT type, count(*) FROM blocks GROUP BY type").fetchall())
    connection.close()
    return library


def control_checks(doc_run: dict[str, Any], out: Path) -> dict[str, Any]:
    """Text FEUs identical in both libraries; table units within num_ctx and stored as embedded."""
    base_dir, raw_dir = out / "libraries" / "base", out / "libraries" / "raw"
    base, raw = stored_units(base_dir), stored_units(raw_dir)
    table_ids = {p["unit_id"] for t in doc_run["libraries"]["raw"]["tables"] for p in t.get("units") or []}
    raw_text = [u for u in raw if u["id"] not in table_ids]

    # Unit and block IDs are derived from each library's own document ID, so units are compared by what they hold.
    def held(u: dict[str, Any]) -> tuple:
        return (
            u["position"],
            u["text"],
            u["kind"],
            u["tokens"],
            u["section_ids"] and len(json.loads(u["section_ids"])),
        )

    same = [held(a) for a in base] == [held(b) for b in raw_text]
    vb, vr = stored_vectors(base_dir), stored_vectors(raw_dir)
    text_cos = [cosine(vb[a["id"]], vr[b["id"]]) for a, b in zip(base, raw_text, strict=False)]
    settings = settings_for(raw_dir)
    tokens = {}
    for unit in raw:
        if unit["id"] not in table_ids:
            continue
        body = {
            "model": settings.embedding_model,
            "input": [settings.embedding_document_instruction + unit["text"]],
            "truncate": False,
            "options": {"num_ctx": settings.embedding_max_input_tokens},
        }
        fresh = ollama(settings, "/api/embed", body)
        tokens[unit["id"]] = {
            "tokens_ollama": fresh["prompt_eval_count"],
            "within_num_ctx": fresh["prompt_eval_count"] <= settings.embedding_max_input_tokens,
            "stored_vector_cosine_to_fresh": round(cosine(vr[unit["id"]], fresh["embeddings"][0]), 6),
        }
    checks = {
        "text_units_base": len(base),
        "text_units_raw": len(raw_text),
        "text_units_identical": same,
        "text_vector_cosine_min": round(min(text_cos), 6),
        "table_unit_tokens": tokens,
        "all_table_units_within_num_ctx": all(t["within_num_ctx"] for t in tokens.values()),
    }
    stops = []
    if not same:
        stops.append("text FEUs differ between Base and Raw")
    if min(text_cos) < 0.9998:
        stops.append(f"text FEU vectors differ (min cosine {min(text_cos):.6f})")
    if not checks["all_table_units_within_num_ctx"]:
        stops.append("a table unit exceeds num_ctx")
    checks["stops"] = stops
    return checks


# --- 2. pre-run check of the agent's tools ---------------------------------------------------------------------------


def precheck(doc_run: dict[str, Any], out: Path, probe: str) -> dict[str, Any]:
    """Calls the agent's tools directly (no model) on the Raw library: search, read the section of a table unit, list
    FEUs, document info, and resolve a table unit's key as answer validation does."""
    from yada.agent import create_toolbox
    from yada.agent.refs import References, RefKind
    from yada.agent.retrieved import TurnRetrieval
    from yada.ids import CollectionId
    from yada.llm import ToolCall
    from yada.providers.memory.journal import JournalMemory

    raw_dir = out / "libraries" / "raw"
    os.environ["YADA_DATA_DIR"] = str(raw_dir)
    settings = settings_for(raw_dir)
    library = doc_run["libraries"]["raw"]
    toolbox = create_toolbox(settings, CollectionId(library["collection_id"]))
    refs, notes, retrieved = References(), JournalMemory(), TurnRetrieval()
    table_ids = {p["unit_id"] for t in library["tables"] for p in t.get("units") or []}
    record: dict[str, Any] = {"probe": probe, "calls": []}

    def call(name: str, arguments: dict[str, Any]) -> str:
        result = toolbox.run(ToolCall("precheck", name, arguments), refs, notes, retrieved)
        record["calls"].append(
            {"name": name, "arguments": arguments, "failed": result.failed, "content": result.content}
        )
        return result.content

    call("search_collection", {"query": probe, "method": "semantic"})
    table_keys = [k for k in refs.keys(RefKind.PASSAGE) if refs.get(k).id in table_ids]
    record["table_unit_keys_in_search"] = table_keys
    if table_keys:
        key = table_keys[0]
        call("read_section", {"section": key})
        described = toolbox.describe(refs.get(key))
        record["describe"] = {
            "document_id": str(described.document_id),
            "block_ids": [str(b) for b in described.block_ids],
            "unit_id": str(getattr(described, "unit_id", "")),
        }
    documents = refs.keys(RefKind.DOCUMENT)
    if documents:
        call("list_feus", {"scope": documents[0], "limit": 100})
        call("read_document_info", {"document": documents[0]})
    call("search_collection", {"query": probe, "method": "lexical"})
    del os.environ["YADA_DATA_DIR"]
    failed = [c["name"] for c in record["calls"] if c["failed"]]
    record["stops"] = (["no table unit returned by the probe search"] if not table_keys else []) + [
        f"tool failed: {n}" for n in failed
    ]
    return record


# --- 3. direct retrieval ----------------------------------------------------------------------------------------------


def retrieval(condition: str, data_dir: Path, qs: list[dict[str, Any]]) -> dict[str, Any]:
    from yada.database import create_db_engine
    from yada.lexical import LexicalMode, LexicalOrder, words
    from yada.providers.search.exact import ExactCosineSearch
    from yada.providers.search.fts5 import Fts5LexicalSearch
    from yada.repositories.embedding_repository import EmbeddingRepository
    from yada.services.embedding_service import create_embedding_service

    settings = settings_for(data_dir)
    engine = create_db_engine(settings)
    service = create_embedding_service(settings)
    vector_search = ExactCosineSearch(EmbeddingRepository(engine))
    lexical = Fts5LexicalSearch(engine)
    connection = sqlite3.connect(data_dir / "yada.db")
    document_ids = [r[0] for r in connection.execute("SELECT id FROM documents").fetchall()]
    total = connection.execute("SELECT count(*) FROM units").fetchone()[0]
    connection.close()
    out: dict[str, Any] = {}
    for q in qs:
        embedded = service.embed_query(q["text"])
        semantic = vector_search.search(embedded.vector, embedded.spec.id, document_ids, total)
        entry: dict[str, Any] = {"semantic": [[str(m.unit_id), round(float(m.score), 6)] for m in semantic]}
        terms = tuple(words(q["text"]))
        for method, mode in (("lexical_all", LexicalMode.WORDS), ("lexical_any", LexicalMode.ANY)):
            page = lexical.search(terms, mode, document_ids, 1000, 0, None, LexicalOrder.RELEVANCE, False, False)
            entry[method] = [[str(m.unit_id), round(float(m.score), 6)] for m in page.matches]
            entry[method + "_total"] = page.total
        out[q["id"]] = entry
    engine.dispose()
    return out


# --- 4. analyser ------------------------------------------------------------------------------------------------------


def analyse(
    condition: str,
    data_dir: Path,
    library: dict[str, Any],
    qs: list[dict[str, Any]],
    out: Path,
    profile: Path = PROFILE,
) -> dict:
    env = {
        **{k: v for k, v in os.environ.items() if not k.startswith("YADA_")},
        "YADA_DATA_DIR": str(data_dir),
        "YADA_STORAGE_PROVIDER": "local",
        "YADA_LLM_PROFILE": str(profile),
        "PYTHONUNBUFFERED": "1",
    }
    os.environ.update({k: env[k] for k in ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER", "YADA_LLM_PROFILE")})
    summary: dict[str, Any] = {"llm": benchmark.llm_settings(), "agent": benchmark.agent_settings(), "questions": {}}
    for q in qs:
        folder = out / q["id"]
        if (folder / "session.json").exists():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        print(f"  {condition} {q['id']}: {q['text']}", flush=True)
        processes, session = benchmark.ask(env, library["collection_id"], q["text"], RESUMES)
        (folder / "process.json").write_text(json.dumps(processes, indent=1, ensure_ascii=False) + "\n")
        (folder / "answer.md").write_text(processes[-1]["stdout"])
        record = benchmark.export(session, folder) if session else None
        summary["questions"][q["id"]] = {
            "session": session,
            "processes": len(processes),
            "exit_codes": [p["exit_code"] for p in processes],
            "seconds": round(sum(p["seconds"] for p in processes), 1),
            "outcome": record["outcome"] if record else None,
        }
    for name in ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER", "YADA_LLM_PROFILE"):
        os.environ.pop(name, None)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("doc", choices=list(DOCUMENTS))
    parser.add_argument("run", nargs="?", default="run-001")
    parser.add_argument("--only", choices=("build", "precheck", "retrieval", "analyser"))
    parser.add_argument("--questions", nargs="*")
    parser.add_argument("--probe", default="SQuAD 2.0 results")
    parser.add_argument("--profile", type=Path, default=PROFILE, help="the analyser's model profile")
    options = parser.parse_args()
    hashes = check_inputs(options.doc)
    out = HERE / "runs" / options.doc / options.run
    out.mkdir(parents=True, exist_ok=True)
    data = json.loads(DOCUMENTS[options.doc]["questions"].read_text())
    qs = [q for q in data["questions"] if not options.questions or q["id"] in options.questions]
    run_file = out / "run.json"
    run = json.loads(run_file.read_text()) if run_file.exists() else {"run": options.run, "started_at": now()}

    def save() -> None:
        run_file.write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n")

    run.update(
        {
            "document": str(DOCUMENTS[options.doc]["file"].relative_to(ROOT)),
            "inputs_sha256": hashes,
            "yada_commit": git("rev-parse", "HEAD"),
            "yada_src_modified": bool(git("status", "--porcelain", "src", "alembic.ini")),
            "python": platform.python_version(),
            "script_sha256": sha256(Path(__file__).read_bytes()),
        }
    )
    if run["yada_src_modified"]:
        sys.exit("src/ has uncommitted changes: refusing to run")
    run.setdefault("libraries", {})
    for condition in CONDITIONS:
        if condition in run["libraries"]:
            continue
        data_dir = out / "libraries" / condition
        print(f"building {condition}", flush=True)
        if data_dir.exists():
            shutil.rmtree(data_dir)
        run["libraries"][condition] = build_library(options.doc, condition, data_dir)
        settings = settings_for(data_dir)
        run["embedding"] = {
            "model": settings.embedding_model,
            "num_ctx": settings.embedding_max_input_tokens,
            "document_instruction": settings.embedding_document_instruction,
            "query_instruction": settings.embedding_query_instruction,
            "ollama_version": ollama(settings, "/api/version", None)["version"],
            "digest": next(
                m["digest"]
                for m in ollama(settings, "/api/tags", None)["models"]
                if m["name"] == settings.embedding_model
            ),
        }
        save()
    if "checks" not in run:
        run["checks"] = control_checks(run, out)
        save()
    if run["checks"]["stops"]:
        sys.exit(f"stop rule: {run['checks']['stops']}")
    if options.only == "build":
        return
    if options.only in (None, "precheck") and not (out / "precheck.json").exists():
        record = precheck(run, out, options.probe)
        (out / "precheck.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
        if record["stops"]:
            sys.exit(f"stop rule: {record['stops']}")
        print("precheck: passed", flush=True)
    if options.only in (None, "retrieval"):
        path = out / "retrieval.json"
        results = json.loads(path.read_text()) if path.exists() else {}
        for condition in CONDITIONS:
            results[condition] = {
                **results.get(condition, {}),
                **retrieval(condition, out / "libraries" / condition, qs),
            }
        path.write_text(json.dumps(results, indent=1) + "\n")
        print("retrieval: done", flush=True)
    if options.only in (None, "analyser"):
        run.setdefault("analyser", {})
        for condition in CONDITIONS:
            summary = analyse(
                condition,
                out / "libraries" / condition,
                run["libraries"][condition],
                qs,
                out / "analyser" / condition,
                options.profile.resolve(),
            )
            previous = run["analyser"].get(condition, {"questions": {}})
            run["analyser"][condition] = {**summary, "questions": {**previous["questions"], **summary["questions"]}}
            save()
    run["finished_at"] = now()
    save()


if __name__ == "__main__":
    main()
