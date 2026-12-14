"""Cross-document Raw baseline: freeze, build Base and Raw libraries, check, and run direct retrieval.

Raw is built exactly as in run-001 (``../run.py`` ``table_units``, imported unchanged): each table block's content as
YADA's content reader returns it, through YADA's unit builder (512-token budget, ``approximate_tokens``), appended after
the document's text FEUs and saved with ``UnitRepository``; Base is YADA's ingestion as today. Libraries:
- Corpus A: ``A/base`` and ``A/raw``, each holding the six documents;
- Corpus B: ``B-md``, ``B-docx``, ``B-pdf`` (``base`` and ``raw`` each), each holding Experiment 01's twelve documents
  in that format.

Steps (``--only`` runs one): ``freeze`` (hash the inputs into ``inputs.json``; later runs refuse changed inputs),
``build`` (libraries), ``check`` (stop rules: text FEUs identical between Base and Raw, vectors equal; every parser
table block present with its content; every table unit within ``num_ctx`` by Ollama's count with its stored vector
equal to a fresh embedding; units reconstruct each table but for whitespace at cuts; ``src/`` unmodified),
``retrieval`` (semantic ``ExactCosineSearch`` over every unit, lexical FTS5 ``any`` and ``all``, for every question;
full rankings to ``retrieval.full.json``, which is regenerable and not for the repository).

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/expansion/run_expansion.py [run-id] [--only STEP]
"""

import argparse
import json
import shutil
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASELINE = HERE.parent
sys.path.insert(0, str(BASELINE))
import run  # noqa: E402  (run-001's runner, unchanged)

ROOT = run.ROOT
CORPUS = ROOT / "eval" / "corpus"
SYNTH = ROOT / "eval" / "experiments" / "table-semantics" / "dataset" / "documents"
A_DOCS = {
    "bert": CORPUS / "pdf/files/document-001.pdf",
    "wellbeing": CORPUS / "pdf/files/document-006.pdf",
    "privacy": CORPUS / "docx/files/document-004.docx",
    "concrete": CORPUS / "docx/files/document-006.docx",
    "nodefs": CORPUS / "markdown/files/document-004.md",
    "github": CORPUS / "markdown/files/document-005.md",
}
B_DOCS = {
    fmt: {p.stem[:3] + f"-{fmt}": p for p in sorted((SYNTH / fmt).glob(f"*.{fmt}"))} for fmt in ("md", "docx", "pdf")
}
LIBRARIES = {"A": A_DOCS, **{f"B-{fmt}": docs for fmt, docs in B_DOCS.items()}}
FROZEN = [
    "questions/corpusA.json",
    "questions/corpusB.json",
    "questions/independent.raw.json",
    "labels.json",
    "integrity.json",
    "questions/build_questions.py",
    "label.py",
    "integrity.py",
    "prepare.py",
    "run_expansion.py",
    "../run.py",
]


def freeze() -> dict:
    files = {name: HERE / name for name in FROZEN}
    files |= {f"document:{k}": p for lib in LIBRARIES.values() for k, p in lib.items()}
    files["profile"] = run.PROFILE
    current = {k: run.sha256(p.read_bytes()) for k, p in files.items()}
    path = HERE / "inputs.json"
    if path.exists():
        recorded = json.loads(path.read_text())["sha256"]
        changed = [k for k in current if recorded.get(k) != current[k]]
        if changed:
            sys.exit(f"frozen inputs changed, refusing to run: {changed}")
        return current
    path.write_text(json.dumps({"frozen_at": run.now(), "sha256": current}, indent=1) + "\n")
    return current


def build(library: str, condition: str, data_dir: Path) -> dict:
    from yada.ids import DocumentId
    from yada.models import SourceType
    from yada.services.document_service import create_document_service
    from yada.services.ingestion_service import create_ingestion_service
    from yada.services.unit_service import create_unit_service
    from yada.units import DocumentUnits, approximate_tokens

    data_dir.mkdir(parents=True)
    run.migrate(data_dir)
    settings = run.settings_for(data_dir)
    documents = create_document_service(settings)
    unit_service = create_unit_service(settings)
    ingestion = create_ingestion_service(settings)
    out = {}
    for key, path in LIBRARIES[library].items():
        document_id = DocumentId(documents.ingest(str(path), SourceType.FILE))
        entry = {"document_id": str(document_id), "file": str(path.relative_to(ROOT))}
        if condition == "raw":
            documents.parse(document_id)
            text_units = unit_service.build(document_id)
            tables, records = run.table_units(
                documents, document_id, unit_service.config.token_budget, approximate_tokens, len(text_units)
            )
            unit_service._repository.save(DocumentUnits(document_id, unit_service.config, (*text_units, *tables)))
            entry |= {"text_units": len(text_units), "table_units": len(tables), "tables": records}
        embedded = ingestion.ingest(document_id)
        entry["units_embedded"] = len(embedded.units)
        out[key] = entry
        print(f"  {library}/{condition} {key}: {entry['units_embedded']} units", flush=True)
    connection = sqlite3.connect(data_dir / "yada.db")
    collection = connection.execute("SELECT id FROM collections").fetchone()[0]
    connection.close()
    return {"documents": out, "collection_id": collection, "unit_config": unit_service.config.to_dict()}


def units_by_document(data_dir: Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for u in run.stored_units(data_dir):
        out.setdefault(u["document_id"], []).append(u)
    return out


def check(library: str, state: dict, out: Path) -> dict:
    base_dir, raw_dir = out / library / "base", out / library / "raw"
    base_lib, raw_lib = state["libraries"][library]["base"], state["libraries"][library]["raw"]
    base_units, raw_units = units_by_document(base_dir), units_by_document(raw_dir)
    vb, vr = run.stored_vectors(base_dir), run.stored_vectors(raw_dir)
    settings = run.settings_for(raw_dir)
    report, stops = {}, []

    def held(u: dict) -> tuple:
        return (u["position"], u["text"], u["kind"], u["tokens"], len(json.loads(u["section_ids"])))

    for key in LIBRARIES[library]:
        b_doc, r_doc = base_lib["documents"][key], raw_lib["documents"][key]
        table_ids = {p["unit_id"] for t in r_doc["tables"] for p in t.get("units") or []}
        b = base_units[b_doc["document_id"]]
        r_text = [u for u in raw_units[r_doc["document_id"]] if u["id"] not in table_ids]
        same = [held(u) for u in b] == [held(u) for u in r_text]
        cos = min(run.cosine(vb[x["id"]], vr[y["id"]]) for x, y in zip(b, r_text, strict=True)) if same else 0.0
        snapshot = json.loads((HERE / "work" / f"{key}.json").read_text())
        parsed = [blk for blk in snapshot["blocks"] if blk.get("table_id")]
        contents_match = len(parsed) == len(r_doc["tables"]) and all(
            t.get("content_sha256") == run.sha256(p["text"]) for t, p in zip(r_doc["tables"], parsed, strict=False)
        )
        reconstruct = all(
            t.get("only_whitespace_lost") and t.get("in_order_and_contiguous", True) for t in r_doc["tables"]
        )
        tokens, cos_tables = [], []
        texts = {u["id"]: u["text"] for u in raw_units[r_doc["document_id"]]}
        for uid in sorted(table_ids):
            body = {
                "model": settings.embedding_model,
                "input": [settings.embedding_document_instruction + texts[uid]],
                "truncate": False,
                "options": {"num_ctx": settings.embedding_max_input_tokens},
            }
            fresh = run.ollama(settings, "/api/embed", body)
            tokens.append(fresh["prompt_eval_count"])
            cos_tables.append(run.cosine(vr[uid], fresh["embeddings"][0]))
        entry = {
            "text_units": len(b),
            "text_units_identical": same,
            "text_vector_cosine_min": round(cos, 6),
            "table_blocks": len(r_doc["tables"]),
            "table_blocks_match_parse": contents_match,
            "table_units": len(table_ids),
            "table_units_reconstruct_content": reconstruct,
            "table_unit_tokens_ollama": {"min": min(tokens, default=None), "max": max(tokens, default=None)},
            "table_units_within_num_ctx": all(t <= settings.embedding_max_input_tokens for t in tokens),
            "table_vector_cosine_min": round(min(cos_tables, default=1.0), 6),
            "table_unit_tokens_ollama_all": dict(zip(sorted(table_ids), tokens, strict=True)),
        }
        report[key] = entry
        for name, ok in (
            ("text FEUs identical", same),
            ("text vectors equal", cos >= 0.9998),
            ("table blocks match the parse", contents_match),
            ("units reconstruct tables", reconstruct),
            ("table units within num_ctx", entry["table_units_within_num_ctx"]),
            ("table vectors equal fresh embeddings", entry["table_vector_cosine_min"] >= 0.9998),
        ):
            if not ok:
                stops.append(f"{library}/{key}: {name}")
        print(
            f"  check {library}/{key}: "
            f"{'ok' if not [s for s in stops if s.startswith(library + '/' + key)] else 'STOP'}",
            flush=True,
        )
    return {"documents": report, "stops": stops}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run", nargs="?", default="expansion-001")
    parser.add_argument("--only", choices=("freeze", "build", "check", "retrieval"))
    options = parser.parse_args()
    hashes = freeze()
    if options.only == "freeze":
        print("frozen")
        return
    out = BASELINE / "runs" / options.run
    out.mkdir(parents=True, exist_ok=True)
    state_file = out / "run.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {"run": options.run, "started_at": run.now()}

    def save() -> None:
        state_file.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n")

    state.update(
        inputs_sha256=hashes,
        yada_commit=run.git("rev-parse", "HEAD"),
        yada_src_modified=bool(run.git("status", "--porcelain", "src", "alembic.ini")),
    )
    if state["yada_src_modified"]:
        sys.exit("src/ has uncommitted changes: refusing to run")
    state.setdefault("libraries", {})
    if options.only in (None, "build"):
        for library in LIBRARIES:
            for condition in ("base", "raw"):
                if condition in state["libraries"].get(library, {}):
                    continue
                data_dir = out / library / condition
                shutil.rmtree(data_dir, ignore_errors=True)
                print(f"building {library}/{condition}", flush=True)
                state["libraries"].setdefault(library, {})[condition] = build(library, condition, data_dir)
                save()
        settings = run.settings_for(out / "A" / "raw")
        state["embedding"] = {
            "model": settings.embedding_model,
            "num_ctx": settings.embedding_max_input_tokens,
            "document_instruction": settings.embedding_document_instruction,
            "query_instruction": settings.embedding_query_instruction,
            "ollama_version": run.ollama(settings, "/api/version", None)["version"],
            "digest": next(
                m["digest"]
                for m in run.ollama(settings, "/api/tags", None)["models"]
                if m["name"] == settings.embedding_model
            ),
        }
        save()
    if options.only in (None, "check"):
        state.setdefault("checks", {})
        for library in LIBRARIES:
            if library not in state["checks"]:
                state["checks"][library] = check(library, state, out)
                save()
        stops = [s for c in state["checks"].values() for s in c["stops"]]
        if stops:
            sys.exit(f"stop rule: {stops}")
        print("checks: passed", flush=True)
    if options.only in (None, "retrieval"):
        if any(c["stops"] for c in state.get("checks", {}).values()) or len(state.get("checks", {})) < len(LIBRARIES):
            sys.exit("checks have not all passed: refusing to run retrieval")
        corpora = {
            "A": json.loads((HERE / "questions" / "corpusA.json").read_text())["questions"],
            "B": json.loads((HERE / "questions" / "corpusB.json").read_text())["questions"],
        }
        results = {}
        for library in LIBRARIES:
            qs = corpora["A" if library == "A" else "B"]
            for condition in ("base", "raw"):
                print(f"retrieval {library}/{condition}: {len(qs)} questions", flush=True)
                results.setdefault(library, {})[condition] = run.retrieval(condition, out / library / condition, qs)
        (out / "retrieval.full.json").write_text(json.dumps(results) + "\n")
        state["retrieval_finished_at"] = run.now()
        save()
        print("retrieval: done", flush=True)


if __name__ == "__main__":
    main()
