"""Discovery 001: are tables discoverable from whole-table D and whole-table E? Runs the approved experiment.

The representation is the only variable. For each configuration (D, E), an isolated scratch YADA library is built
with YADA's real components (its own data directory and SQLite database, migrated with YADA's migrations; nothing
else is touched). It holds the three tables' representations and nothing else: no source documents, no prose, no
captions (DECISIONS.md), no descriptions.

1. **Inputs.** For each table, its approved representation (``../representations/<ID>/D.txt`` or ``E.txt``, checked
   against the hashes recorded in ``inputs.json`` at the first run) is copied to ``<library>/sources/table-<n>.md``.
   The neutral names are the same in both libraries (PGS = 1, T03 = 2, T05 = 3).
2. **Library.** Each file is stored and parsed by YADA (Markdown: one body block per record in D, per statement in
   E). Then, in place of YADA's unit packing (512-token budget), **one unit holding the whole representation** is
   stored: every block's projected text joined by YADA's block separator. The run checks that this equals the file's
   text exactly. YADA's ingestion then embeds it and admits the document to the library's default collection, which
   the analyser searches. Each stored vector is checked against a fresh embedding, and Ollama's token count against
   ``num_ctx``, so nothing is truncated.
3. **Direct semantic search.** Every question (16 approved, plus 2 negative controls) is embedded as YADA embeds a
   query (``EmbeddingService.embed_query``: the query instruction first) and ranked against all three units by
   ``ExactCosineSearch``, YADA's semantic search. The full ranking and every score are kept.
4. **Analyser discovery.** Every question is asked, as its text alone, with ``yada ask -c <default collection>`` in a
   new session, by ``eval/run_benchmark.py``'s ``ask`` (resumed while paused or interrupted, at most ``RESUMES``
   times) and exported by its ``export`` (answer, cited sources, every tool call with arguments and results, model
   calls, tokens, the full event log). The model profile is ``eval/profiles/qwen3.6-35b-a3b-32k.toml``, the
   benchmark's local profile, unchanged. Agent settings are YADA's defaults, the same for both libraries.

Writes ``runs/<run>/``: ``run.json`` (configuration, versions, checks), ``libraries/<config>/`` (the scratch
libraries: not for the repository), ``semantic.json`` (rankings and scores), ``analyser/<config>/<question>/``
(``answer.md``, ``process.json``, ``session.json``). Scoring and the report are ``report.py``.

Usage (from the repository root): uv run python eval/experiments/table-ter/discovery-001/run.py [run-id]
    [--only semantic|analyser] [--questions P1 H3 ...]
"""

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
TER = HERE.parent
ROOT = TER.parents[2]
for name in [n for n in os.environ if n.startswith("YADA_")]:
    del os.environ[name]
sys.path.insert(0, str(ROOT / "eval"))
import run_benchmark as benchmark  # noqa: E402  (ask, export, llm_settings, agent_settings)

TABLES = {"PGS": 1, "T03": 2, "T05": 3}
CONFIGS = ("D", "E")
PROFILE = ROOT / "eval" / "profiles" / "qwen3.6-35b-a3b-32k.toml"
RESUMES = 2


def sha256(data: bytes | str) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def questions() -> list[dict[str, Any]]:
    q = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    return [*q["questions"], *[{**n, "negative": True} for n in q["optional_negative_controls"]]]


def check_inputs() -> dict[str, Any]:
    """The approved inputs and their hashes; the first run records them, later runs refuse to run if any changed."""
    files = {f"representations/{t}/{c}.txt": TER / "representations" / t / f"{c}.txt" for t in TABLES for c in CONFIGS}
    files |= {
        "discovery-001/questions.json": HERE / "questions.json",
        "discovery-001/DECISIONS.md": HERE / "DECISIONS.md",
        "profile": PROFILE,
    }
    current = {k: sha256(p.read_bytes()) for k, p in files.items()}
    frozen = HERE / "inputs.json"
    if frozen.exists():
        recorded = json.loads(frozen.read_text())["sha256"]
        changed = [k for k in current if recorded.get(k) != current[k]]
        if changed:
            sys.exit(f"approved inputs changed since they were recorded, refusing to run: {changed}")
    else:
        frozen.write_text(json.dumps({"recorded_at": now(), "sha256": current}, indent=1) + "\n")
    return current


def now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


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
    with urllib.request.urlopen(
        urllib.request.Request(url, data, {"Content-Type": "application/json"}), timeout=600
    ) as r:
        return json.loads(r.read())


def cosine(a: list[float], b: list[float]) -> float:
    dot = math.fsum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(math.fsum(x * x for x in a)) * math.sqrt(math.fsum(y * y for y in b)))


# --- 1-2. libraries ------------------------------------------------------------------------------------------------


def build_library(config: str, data_dir: Path) -> dict[str, Any]:
    from yada.database import create_db_engine
    from yada.ids import DocumentId
    from yada.lexical import create_lexical_search
    from yada.models import SourceType
    from yada.projection import PROJECTED, create_text_projector
    from yada.repositories.unit_repository import UnitRepository
    from yada.services.document_service import create_document_service
    from yada.services.ingestion_service import create_ingestion_service
    from yada.units import (
        BLOCK_SEPARATOR,
        DocumentUnits,
        EmbeddingUnit,
        SourceSpan,
        UnitConfig,
        UnitKind,
        approximate_tokens,
        unit_id,
    )

    data_dir.mkdir(parents=True)
    migrate(data_dir)
    settings = settings_for(data_dir)
    engine = create_db_engine(settings)
    documents = create_document_service(settings)
    units = UnitRepository(engine, [create_lexical_search(settings, engine)])
    ingestion = create_ingestion_service(settings)
    (data_dir / "sources").mkdir()
    library: dict[str, Any] = {"documents": {}}
    for tid, n in TABLES.items():
        text = (TER / "representations" / tid / f"{config}.txt").read_text(encoding="utf-8")
        path = data_dir / "sources" / f"table-{n}.md"
        path.write_text(text, encoding="utf-8")
        document_id = DocumentId(documents.ingest(str(path), SourceType.FILE))
        documents.parse(document_id)
        document = documents.get_document(document_id)
        projector = create_text_projector(document.file_type)
        pieces = [
            (block, projector.project(block, content))
            for block, content in documents.walk_content(document_id, PROJECTED)
            if content.data is not None
        ]
        joined = BLOCK_SEPARATOR.join(t for _, t in pieces)
        if joined != text.rstrip("\n"):
            sys.exit(f"{config}/{tid}: the blocks' projected text is not the representation's text")
        spans = tuple(SourceSpan(block.id, 0, len(t)) for block, t in pieces)
        unit = EmbeddingUnit(
            id=unit_id(document_id, spans),
            document_id=document_id,
            position=0,
            text=joined,
            spans=spans,
            section_ids=(),
            kind=UnitKind.PACKED if len(spans) > 1 else UnitKind.BLOCK,
            tokens=approximate_tokens(joined),
        )
        units.save(DocumentUnits(document_id, UnitConfig(), (unit,)))
        embedded = ingestion.ingest(document_id)
        if len(embedded.units) != 1:
            sys.exit(f"{config}/{tid}: expected one embedded unit, got {len(embedded.units)}")
        body = {
            "model": settings.embedding_model,
            "input": [settings.embedding_document_instruction + joined],
            "truncate": False,
            "options": {"num_ctx": settings.embedding_max_input_tokens},
        }
        fresh = ollama(settings, "/api/embed", body)
        stored = stored_vector(data_dir, str(unit.id))
        library["documents"][str(document_id)] = {
            "table": tid,
            "file": path.name,
            "unit_id": str(unit.id),
            "blocks": len(spans),
            "chars": len(joined),
            "tokens_ollama": fresh["prompt_eval_count"],
            "within_num_ctx": fresh["prompt_eval_count"] <= settings.embedding_max_input_tokens,
            "stored_vector_cosine_to_fresh": round(cosine(stored, fresh["embeddings"][0]), 6),
            "text_sha256": sha256(joined),
        }
        print(f"  {config} {tid}: 1 unit, {len(spans)} blocks, {fresh['prompt_eval_count']} tokens", flush=True)
    connection = sqlite3.connect(data_dir / "yada.db")
    library["collection_id"] = connection.execute("SELECT id FROM collections").fetchone()[0]
    library["collection_documents"] = connection.execute("SELECT count(*) FROM collection_documents").fetchone()[0]
    library["units_total"] = connection.execute("SELECT count(*) FROM units").fetchone()[0]
    connection.close()
    engine.dispose()
    return library


def stored_vector(data_dir: Path, unit: str) -> list[float]:
    import struct

    connection = sqlite3.connect(data_dir / "yada.db")
    (blob,) = connection.execute("SELECT vector FROM unit_embeddings WHERE unit_id = ?", (unit,)).fetchone()
    connection.close()
    return list(struct.unpack(f"<{len(blob) // 4}f", blob))  # as EmbeddingRepository packs it


# --- 3. direct semantic search --------------------------------------------------------------------------------------


def semantic(config: str, data_dir: Path, library: dict[str, Any], qs: list[dict[str, Any]]) -> dict[str, Any]:
    from yada.database import create_db_engine
    from yada.providers.search.exact import ExactCosineSearch
    from yada.repositories.embedding_repository import EmbeddingRepository
    from yada.services.embedding_service import create_embedding_service

    settings = settings_for(data_dir)
    engine = create_db_engine(settings)
    service = create_embedding_service(settings)
    search = ExactCosineSearch(EmbeddingRepository(engine))
    ids = list(library["documents"])
    out = {}
    for q in qs:
        embedded = service.embed_query(q["text"])
        matches = search.search(embedded.vector, embedded.spec.id, ids, library["units_total"])
        by_unit = {d["unit_id"]: d["table"] for d in library["documents"].values()}
        out[q["id"]] = [{"table": by_unit[str(m.unit_id)], "score": float(m.score)} for m in matches]
    engine.dispose()
    return out


# --- 4. analyser ------------------------------------------------------------------------------------------------


def analyse(config: str, data_dir: Path, library: dict[str, Any], qs: list[dict[str, Any]], out: Path) -> dict:
    env = {
        **{k: v for k, v in os.environ.items() if not k.startswith("YADA_")},
        "YADA_DATA_DIR": str(data_dir),
        "YADA_STORAGE_PROVIDER": "local",
        "YADA_LLM_PROFILE": str(PROFILE),
        "PYTHONUNBUFFERED": "1",
    }
    os.environ.update({k: env[k] for k in ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER", "YADA_LLM_PROFILE")})
    summary: dict[str, Any] = {"llm": benchmark.llm_settings(), "agent": benchmark.agent_settings(), "questions": {}}
    for q in qs:
        folder = out / q["id"]
        if (folder / "session.json").exists():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        print(f"  {config} {q['id']}: {q['text']}", flush=True)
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
    parser.add_argument("run", nargs="?", default="run-001")
    parser.add_argument("--only", choices=("semantic", "analyser"))
    parser.add_argument("--questions", nargs="*")
    options = parser.parse_args()
    hashes = check_inputs()
    out = HERE / "runs" / options.run
    out.mkdir(parents=True, exist_ok=True)
    qs = [q for q in questions() if not options.questions or q["id"] in options.questions]
    run_file = out / "run.json"
    run = json.loads(run_file.read_text()) if run_file.exists() else {"run": options.run, "started_at": now()}
    run.update(
        {
            "inputs_sha256": hashes,
            "yada_commit": subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True
            ).stdout.strip(),
            "yada_src_modified": bool(
                subprocess.run(
                    ["git", "status", "--porcelain", "src", "alembic.ini"], cwd=ROOT, capture_output=True, text=True
                ).stdout.strip()
            ),
            "python": platform.python_version(),
            "script_sha256": sha256(Path(__file__).read_bytes()),
        }
    )
    run.setdefault("libraries", {})
    for config in CONFIGS:
        data_dir = out / "libraries" / config
        if config not in run["libraries"]:
            print(f"building library {config}", flush=True)
            if data_dir.exists():
                shutil.rmtree(data_dir)
            run["libraries"][config] = build_library(config, data_dir)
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
                "search": "ExactCosineSearch over every unit of the library (3)",
            }
            run_file.write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n")
    if options.only in (None, "semantic"):
        results = json.loads((out / "semantic.json").read_text()) if (out / "semantic.json").exists() else {}
        for config in CONFIGS:
            results[config] = {
                **results.get(config, {}),
                **semantic(config, out / "libraries" / config, run["libraries"][config], qs),
            }
        (out / "semantic.json").write_text(json.dumps(results, indent=1) + "\n")
        print("semantic search: done", flush=True)
    if options.only in (None, "analyser"):
        run.setdefault("analyser", {})
        for config in CONFIGS:
            summary = analyse(
                config, out / "libraries" / config, run["libraries"][config], qs, out / "analyser" / config
            )
            previous = run["analyser"].get(config, {"questions": {}})
            run["analyser"][config] = {**summary, "questions": {**previous["questions"], **summary["questions"]}}
            run_file.write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n")
    run["finished_at"] = now()
    run_file.write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
