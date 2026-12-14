"""Raw-table baseline, fourth condition: Descriptor, single FEU. Retrieval only (no analyser yet, by decision).

Rationale: in the Descriptor condition (``runs/bert/descriptor-001``) every description exceeded YADA's 512-token unit
budget and was split into two units by YADA's unit builder; semantic discoverability was poor. This condition asks
whether that splitting contributed: each table's **complete** description, byte-identical to the one the Descriptor
condition embedded (``descriptor/descriptions.json``, checked against descriptor-001's recorded hash), is one unit,
bypassing the 512-token unit budget for these experimental units only. Everything else is the Descriptor condition's:
the same 53 text FEUs (checked identical, vectors equal to run-001's Base), each unit's span naming its table block
with the table's section ancestry, saved with ``UnitRepository`` (FTS5 too), embedded by YADA's ingestion with the
same model, ``num_ctx`` 2,048 and ``truncate: false``.

1. ``validate``: before anything is built, each complete description's token count from Ollama (YADA's model, document
   instruction, ``num_ctx``, ``truncate: false``) against ``num_ctx``; stops if any exceeds it (``validation.json``).
2. ``build``: the library and its control checks (``run.json``).
3. ``retrieval``: direct semantic and lexical search for the 30 questions (``retrieval.json``).

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/run_descriptor_single.py [--only validate|build|retrieval]
"""

import argparse
import json
import platform
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run  # noqa: E402  (run-001's runner, unchanged)
import run_descriptor as rd  # noqa: E402  (descriptor-001's runner, unchanged)

DOC = "bert"
OUT = HERE / "runs" / DOC / "descriptor-single-001"
CONDITION = "descriptor_single"


def descriptions() -> dict[str, str]:
    recorded = json.loads((rd.OUT / "inputs.json").read_text())["sha256"]["descriptions"]
    if run.sha256(rd.DESCRIPTIONS.read_bytes()) != recorded:
        sys.exit("descriptions.json differs from what descriptor-001 embedded: refusing to run")
    return {k: v["description"] for k, v in json.loads(rd.DESCRIPTIONS.read_text()).items()}


def ollama_tokens(settings, text: str) -> dict[str, Any]:
    body = {
        "model": settings.embedding_model,
        "input": [settings.embedding_document_instruction + text],
        "truncate": False,
        "options": {"num_ctx": settings.embedding_max_input_tokens},
    }
    try:
        fresh = run.ollama(settings, "/api/embed", body)
    except Exception as error:  # truncate: false makes Ollama refuse an input over num_ctx
        return {"tokens_ollama": None, "refused": repr(error)}
    return {"tokens_ollama": fresh["prompt_eval_count"], "vector": fresh["embeddings"][0]}


def validate() -> dict[str, Any]:
    from yada.units import approximate_tokens

    settings = run.settings_for(OUT / "validation-settings")
    original = json.loads((rd.OUT / "run.json").read_text())["library"]["tables"]
    rows = {}
    for table, text in descriptions().items():
        n = int(table[1:])
        measured = ollama_tokens(settings, text)
        tokens = measured["tokens_ollama"]
        rows[table] = {
            "characters": len(text),
            "tokens_unit_counter": approximate_tokens(text),
            "units_descriptor_original": len(original[n - 1]["units"]),
            "units_single": 1,
            "tokens_ollama_embedding_input": tokens,
            "num_ctx": settings.embedding_max_input_tokens,
            "fits": tokens is not None and tokens <= settings.embedding_max_input_tokens,
            "truncated": False if tokens is not None else None,
            "refused": measured.get("refused"),
        }
    over = [t for t, r in rows.items() if not r["fits"]]
    return {
        "model": settings.embedding_model,
        "truncate": False,
        "document_instruction": settings.embedding_document_instruction,
        "tables": rows,
        "stops": [f"{t} exceeds the embedding input limit" for t in over],
    }


def build(data_dir: Path) -> dict[str, Any]:
    from yada.ids import DocumentId
    from yada.models import BlockType, SourceType
    from yada.services.document_service import create_document_service
    from yada.services.ingestion_service import create_ingestion_service
    from yada.services.unit_service import create_unit_service
    from yada.units import DocumentUnits, EmbeddingUnit, SourceSpan, UnitKind, approximate_tokens, unit_id

    texts = descriptions()
    data_dir.mkdir(parents=True)
    run.migrate(data_dir)
    settings = run.settings_for(data_dir)
    documents = create_document_service(settings)
    unit_service = create_unit_service(settings)
    ingestion = create_ingestion_service(settings)
    document_id = DocumentId(documents.ingest(str(run.DOCUMENTS[DOC]["file"]), SourceType.FILE))
    documents.parse(document_id)
    text_units = unit_service.build(document_id)
    walked = list(documents.walk_content(document_id, frozenset({BlockType.TABLE})))
    by_id = {block.id: block for block, _ in walked}
    units, records, ordinal = [], [], 0
    for block, _content in walked:
        if block.type is not BlockType.TABLE:
            continue
        ordinal += 1
        text = texts[f"T{ordinal}"]
        ancestry, parent = [], block.parent_id
        while parent is not None:
            ancestry.insert(0, parent)
            parent = by_id[parent].parent_id
        sections = tuple(b for b in ancestry if by_id[b].type is BlockType.SECTION)
        location = block.source_location or {}
        pages = tuple(range(location["start_page"], location["end_page"] + 1)) if "start_page" in location else ()
        # The whole description as one unit: no unit builder, so no 512-token budget (this condition's one change).
        span = SourceSpan(block.id, 0, len(text), pages)
        unit = EmbeddingUnit(
            id=unit_id(document_id, (span,)),
            document_id=document_id,
            position=len(text_units) + len(units),
            text=text,
            spans=(span,),
            section_ids=sections,
            kind=UnitKind.BLOCK,
            tokens=approximate_tokens(text),
        )
        units.append(unit)
        records.append(
            {
                "table": ordinal,
                "block_id": str(block.id),
                "pages": list(pages),
                "section_ids": [str(s) for s in sections],
                "description_chars": len(text),
                "description_sha256": run.sha256(text),
                "units": [
                    {"unit_id": str(unit.id), "kind": "block", "chars": len(text), "tokens_counter": unit.tokens}
                ],
            }
        )
    unit_service._repository.save(DocumentUnits(document_id, unit_service.config, (*text_units, *units)))
    embedded = ingestion.ingest(document_id)
    connection = sqlite3.connect(data_dir / "yada.db")
    library = {
        "document_id": str(document_id),
        "tables": records,
        "text_units_built": len(text_units),
        "table_units": len(units),
        "units_embedded": len(embedded.units),
        "unit_config": unit_service.config.to_dict(),
        "collection_id": connection.execute("SELECT id FROM collections").fetchone()[0],
        "block_types": dict(connection.execute("SELECT type, count(*) FROM blocks GROUP BY type").fetchall()),
    }
    connection.close()
    return library


def checks(library: dict[str, Any]) -> dict[str, Any]:
    data_dir = OUT / "libraries" / CONDITION
    mine = run.stored_units(data_dir)
    ids = {p["unit_id"] for t in library["tables"] for p in t["units"]}
    text = [u for u in mine if u["id"] not in ids]

    def held(u: dict[str, Any]) -> tuple:
        return (u["position"], u["text"], u["kind"], u["tokens"], len(json.loads(u["section_ids"])))

    base = run.stored_units(rd.RUN001 / "libraries" / "base")
    vb, vm = run.stored_vectors(rd.RUN001 / "libraries" / "base"), run.stored_vectors(data_dir)
    cos = [run.cosine(vb[a["id"]], vm[b["id"]]) for a, b in zip(base, text, strict=True)]
    settings = run.settings_for(data_dir)
    texts = descriptions()
    tokens = {}
    for record in library["tables"]:
        (piece,) = record["units"]
        stored = next(u for u in mine if u["id"] == piece["unit_id"])
        fresh = ollama_tokens(settings, stored["text"])
        tokens[f"T{record['table']}"] = {
            "text_identical_to_description": stored["text"] == texts[f"T{record['table']}"],
            "tokens_ollama": fresh["tokens_ollama"],
            "within_num_ctx": fresh["tokens_ollama"] is not None
            and fresh["tokens_ollama"] <= settings.embedding_max_input_tokens,
            "stored_vector_cosine_to_fresh": round(run.cosine(vm[stored["id"]], fresh["vector"]), 6),
        }
    out = {
        "text_units": len(text),
        "text_units_identical_to_base": [held(a) for a in base] == [held(b) for b in text],
        "text_vector_cosine_min_vs_base": round(min(cos), 6),
        "table_units": tokens,
    }
    stops = []
    if not out["text_units_identical_to_base"] or min(cos) < 0.9998:
        stops.append("text FEUs or their vectors differ from Base")
    if not all(t["within_num_ctx"] and t["text_identical_to_description"] for t in tokens.values()):
        stops.append("a descriptor unit is over num_ctx or differs from its description")
    if not all(t["stored_vector_cosine_to_fresh"] >= 0.9998 for t in tokens.values()):
        stops.append("a stored descriptor vector differs from a fresh embedding of the whole description")
    out["stops"] = stops
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=("validate", "build", "retrieval"))
    options = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    run_file = OUT / "run.json"
    state = json.loads(run_file.read_text()) if run_file.exists() else {"run": "descriptor-single-001"}

    def save() -> None:
        run_file.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n")

    state.update(
        {
            "condition": CONDITION,
            "rationale": "Test whether splitting each description into two units (descriptor-001) contributed to its "
            "poor semantic discoverability: the same descriptions, each as exactly one unit.",
            "change_from_descriptor_001": "Each complete description is one unit; the 512-token unit budget is "
            "bypassed for these experimental units only. Descriptions, text FEUs, embedding, search and questions "
            "unchanged.",
            "descriptions_sha256": run.sha256(rd.DESCRIPTIONS.read_bytes()),
            "questions_sha256": run.sha256(run.DOCUMENTS[DOC]["questions"].read_bytes()),
            "yada_commit": run.git("rev-parse", "HEAD"),
            "yada_src_modified": bool(run.git("status", "--porcelain", "src", "alembic.ini")),
            "python": platform.python_version(),
            "script_sha256": run.sha256(Path(__file__).read_bytes()),
            "deviations": [
                "Units bypass YADA's 512-token unit budget (by design of this condition).",
                "As in descriptor-001, spans name the table block but their offsets index the description.",
            ],
        }
    )
    if state["yada_src_modified"]:
        sys.exit("src/ has uncommitted changes: refusing to run")
    if state["questions_sha256"] != json.loads((HERE / "inputs.json").read_text())[DOC]["sha256"]["questions"]:
        sys.exit("questions differ from run-001's")
    if "validation" not in state:
        state["validation"] = validate()
        save()
        shutil.rmtree(OUT / "validation-settings", ignore_errors=True)
    if state["validation"]["stops"]:
        sys.exit(f"stop rule: {state['validation']['stops']}")
    if options.only == "validate":
        save()
        return
    if "library" not in state:
        data_dir = OUT / "libraries" / CONDITION
        shutil.rmtree(data_dir, ignore_errors=True)
        state["library"] = build(data_dir)
        save()
    if "checks" not in state:
        state["checks"] = checks(state["library"])
        save()
    if state["checks"]["stops"]:
        sys.exit(f"stop rule: {state['checks']['stops']}")
    if options.only == "build":
        return
    qs = json.loads(run.DOCUMENTS[DOC]["questions"].read_text())["questions"]
    results = {CONDITION: run.retrieval(CONDITION, OUT / "libraries" / CONDITION, qs)}
    (OUT / "retrieval.json").write_text(json.dumps(results, indent=1) + "\n")
    print("retrieval: done", flush=True)
    save()


if __name__ == "__main__":
    main()
