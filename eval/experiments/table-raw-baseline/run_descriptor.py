"""Raw-table baseline, third condition: Descriptor. Text FEUs plus table descriptions, without raw table content.

Base and Raw are run-001 (``runs/bert/run-001``), kept unchanged and only read here. This builds one more isolated
scratch library, ``runs/bert/descriptor-001/libraries/descriptor``, from the same source document with YADA's real
components:

- the same text FEUs (``UnitService.build``), checked identical to run-001's Base and Raw (position, text, kind, size,
  section depth) and their vectors equal to Base's;
- for each table block, units holding its validation-011 description (``descriptor/descriptions.json``) instead of
  its content. As in Raw, the text goes through YADA's existing unit builder (512-token budget, ``approximate_tokens``)
  as a body block would, so a long description is split by YADA's own rules. Each unit's span names the **table
  block** (so search hits resolve to the table, and the analyser can navigate to and read the table itself), with the
  table's section ancestry; the span's offsets index the description, not the block's content (a deviation recorded in
  ``run.json``). Units come after the text FEUs, saved with ``UnitRepository`` (FTS5 too), embedded by YADA's
  ingestion.

Then, as for run-001: control checks, a pre-run check of the agent's tools on a descriptor unit (``precheck.json``),
direct semantic and lexical retrieval (``retrieval.json``), and the analyser for all 30 questions
(``analyser/descriptor/<question>/``). Comparison across the three conditions is ``compare.py``.

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/run_descriptor.py [--only build|precheck|retrieval|analyser]
"""

import argparse
import dataclasses
import json
import os
import platform
import sqlite3
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run  # noqa: E402  (run-001's runner, imported unchanged: settings, migrate, ollama, retrieval, analyse ...)

DOC = "bert"
RUN001 = HERE / "runs" / DOC / "run-001"
OUT = HERE / "runs" / DOC / "descriptor-001"
DESCRIPTIONS = HERE / "descriptor" / "descriptions.json"
CONDITION = "descriptor"


def check_inputs() -> dict[str, str]:
    files = {
        "document": run.DOCUMENTS[DOC]["file"],
        "questions": run.DOCUMENTS[DOC]["questions"],
        "profile": run.PROFILE,
        "descriptions": DESCRIPTIONS,
        "run_py": HERE / "run.py",
    }
    current = {k: run.sha256(p.read_bytes()) for k, p in files.items()}
    recorded = json.loads((HERE / "inputs.json").read_text())[DOC]["sha256"]
    for key in ("document", "questions", "profile"):
        if recorded[key] != current[key]:
            sys.exit(f"{key} differs from run-001's recorded input: refusing to run")
    frozen = OUT / "inputs.json"
    if frozen.exists():
        old = json.loads(frozen.read_text())["sha256"]
        changed = [k for k in current if old.get(k) != current[k]]
        if changed:
            sys.exit(f"inputs changed since they were recorded: {changed}")
    else:
        frozen.write_text(json.dumps({"recorded_at": run.now(), "sha256": current}, indent=1) + "\n")
    return current


def descriptor_units(documents, document_id, budget, count_tokens, first_position, texts: dict[str, str]):
    from yada.models import BlockType
    from yada.projection import PageRange
    from yada.units import build_units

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
        pages = {}
        if "start_page" in location:
            pages[block.id] = tuple(
                PageRange(0, len(text), p) for p in range(location["start_page"], location["end_page"] + 1)
            )
        built = build_units([(block.model_copy(update={"type": BlockType.BODY}), text)], budget, count_tokens, pages)
        pieces = []
        for unit in built:
            units.append(dataclasses.replace(unit, position=first_position + len(units), section_ids=sections))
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
        records.append(
            {
                "table": ordinal,
                "block_id": str(block.id),
                "pages": [p.page for p in pages.get(block.id, ())],
                "section_ids": [str(s) for s in sections],
                "description_chars": len(text),
                "description_sha256": run.sha256(text),
                "tokens_counter": count_tokens(text),
                "units": pieces,
                "only_whitespace_lost": all(
                    not text[a["end"] : b["start"]].strip()
                    for a, b in zip(pieces, pieces[1:], strict=False)  # noqa: RUF007 (kept as written)
                ),
            }
        )
    return units, records


def build(data_dir: Path) -> dict[str, Any]:
    from yada.ids import DocumentId
    from yada.models import SourceType
    from yada.services.document_service import create_document_service
    from yada.services.ingestion_service import create_ingestion_service
    from yada.services.unit_service import create_unit_service
    from yada.units import DocumentUnits, approximate_tokens

    texts = {k: v["description"] for k, v in json.loads(DESCRIPTIONS.read_text()).items()}
    data_dir.mkdir(parents=True)
    run.migrate(data_dir)
    settings = run.settings_for(data_dir)
    documents = create_document_service(settings)
    unit_service = create_unit_service(settings)
    ingestion = create_ingestion_service(settings)
    document_id = DocumentId(documents.ingest(str(run.DOCUMENTS[DOC]["file"]), SourceType.FILE))
    documents.parse(document_id)
    text_units = unit_service.build(document_id)
    tables, records = descriptor_units(
        documents, document_id, unit_service.config.token_budget, approximate_tokens, len(text_units), texts
    )
    unit_service._repository.save(DocumentUnits(document_id, unit_service.config, (*text_units, *tables)))
    embedded = ingestion.ingest(document_id)
    connection = sqlite3.connect(data_dir / "yada.db")
    library = {
        "document_id": str(document_id),
        "tables": records,
        "text_units_built": len(text_units),
        "table_units": len(tables),
        "units_embedded": len(embedded.units),
        "unit_config": unit_service.config.to_dict(),
        "collection_id": connection.execute("SELECT id FROM collections").fetchone()[0],
        "collection_documents": connection.execute("SELECT count(*) FROM collection_documents").fetchone()[0],
        "block_types": dict(connection.execute("SELECT type, count(*) FROM blocks GROUP BY type").fetchall()),
    }
    connection.close()
    return library


def checks(library: dict[str, Any]) -> dict[str, Any]:
    """Text FEUs identical to run-001's Base and Raw, vectors equal to Base's; descriptor units within num_ctx."""
    data_dir = OUT / "libraries" / CONDITION
    mine = run.stored_units(data_dir)
    ids = {p["unit_id"] for t in library["tables"] for p in t["units"]}
    text = [u for u in mine if u["id"] not in ids]

    def held(u: dict[str, Any]) -> tuple:
        return (u["position"], u["text"], u["kind"], u["tokens"], len(json.loads(u["section_ids"])))

    run001 = json.loads((RUN001 / "run.json").read_text())
    raw_ids = {p["unit_id"] for t in run001["libraries"]["raw"]["tables"] for p in t["units"]}
    base = run.stored_units(RUN001 / "libraries" / "base")
    raw_text = [u for u in run.stored_units(RUN001 / "libraries" / "raw") if u["id"] not in raw_ids]
    vb, vm = run.stored_vectors(RUN001 / "libraries" / "base"), run.stored_vectors(data_dir)
    cos = [run.cosine(vb[a["id"]], vm[b["id"]]) for a, b in zip(base, text, strict=True)]
    settings = run.settings_for(data_dir)
    tokens = {}
    for unit in mine:
        if unit["id"] not in ids:
            continue
        body = {
            "model": settings.embedding_model,
            "input": [settings.embedding_document_instruction + unit["text"]],
            "truncate": False,
            "options": {"num_ctx": settings.embedding_max_input_tokens},
        }
        fresh = run.ollama(settings, "/api/embed", body)
        tokens[unit["id"]] = {
            "tokens_ollama": fresh["prompt_eval_count"],
            "within_num_ctx": fresh["prompt_eval_count"] <= settings.embedding_max_input_tokens,
            "stored_vector_cosine_to_fresh": round(run.cosine(vm[unit["id"]], fresh["embeddings"][0]), 6),
        }
    out = {
        "text_units": len(text),
        "text_units_identical_to_base": [held(a) for a in base] == [held(b) for b in text],
        "text_units_identical_to_raw": [held(a) for a in raw_text] == [held(b) for b in text],
        "text_vector_cosine_min_vs_base": round(min(cos), 6),
        "table_unit_tokens": tokens,
        "all_table_units_within_num_ctx": all(t["within_num_ctx"] for t in tokens.values()),
    }
    stops = []
    if not (out["text_units_identical_to_base"] and out["text_units_identical_to_raw"]):
        stops.append("text FEUs differ from run-001")
    if min(cos) < 0.9998:
        stops.append(f"text FEU vectors differ from Base (min cosine {min(cos):.6f})")
    if not out["all_table_units_within_num_ctx"]:
        stops.append("a descriptor unit exceeds num_ctx")
    out["stops"] = stops
    return out


def precheck(library: dict[str, Any], probe: str) -> dict[str, Any]:
    """The agent's tools on a descriptor unit, called directly (no model): search, read the section of its key (which
    must show the table block itself), describe the key, list FEUs, document info."""
    from yada.agent import create_toolbox
    from yada.agent.refs import References, RefKind
    from yada.agent.retrieved import TurnRetrieval
    from yada.ids import CollectionId
    from yada.llm import ToolCall
    from yada.providers.memory.journal import JournalMemory

    data_dir = OUT / "libraries" / CONDITION
    os.environ["YADA_DATA_DIR"] = str(data_dir)
    toolbox = create_toolbox(run.settings_for(data_dir), CollectionId(library["collection_id"]))
    refs, notes, retrieved = References(), JournalMemory(), TurnRetrieval()
    ids = {p["unit_id"] for t in library["tables"] for p in t["units"]}
    record: dict[str, Any] = {"probe": probe, "calls": []}

    def call(name: str, arguments: dict[str, Any]) -> str:
        result = toolbox.run(ToolCall("precheck", name, arguments), refs, notes, retrieved)
        record["calls"].append(
            {"name": name, "arguments": arguments, "failed": result.failed, "content": result.content}
        )
        return result.content

    call("search_collection", {"query": probe, "method": "semantic"})
    keys = [k for k in refs.keys(RefKind.PASSAGE) if refs.get(k).id in ids]
    record["descriptor_unit_keys_in_search"] = keys
    table_shown = False
    if keys:
        content = call("read_section", {"section": keys[0]})
        table_shown = "Table 3: SQuAD 2.0 results" in content or "Table 2: SQuAD 1.1 results" in content
        described = toolbox.describe(refs.get(keys[0]))
        record["describe"] = {
            "document_id": str(described.document_id),
            "block_ids": [str(b) for b in described.block_ids],
            "label": described.label,
        }
    record["read_section_shows_table_block"] = table_shown
    documents = refs.keys(RefKind.DOCUMENT)
    if documents:
        call("list_feus", {"scope": documents[0], "limit": 100})
        call("read_document_info", {"document": documents[0]})
    call("search_collection", {"query": probe, "method": "lexical"})
    del os.environ["YADA_DATA_DIR"]
    record["stops"] = (
        (["no descriptor unit returned by the probe search"] if not keys else [])
        + (["read_section from a descriptor unit did not show its table"] if keys and not table_shown else [])
        + [f"tool failed: {c['name']}" for c in record["calls"] if c["failed"]]
    )
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=("build", "precheck", "retrieval", "analyser"))
    parser.add_argument("--probe", default="SQuAD 2.0 results")
    options = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    hashes = check_inputs()
    qs = json.loads(run.DOCUMENTS[DOC]["questions"].read_text())["questions"]
    run_file = OUT / "run.json"
    state = (
        json.loads(run_file.read_text()) if run_file.exists() else {"run": "descriptor-001", "started_at": run.now()}
    )

    def save() -> None:
        run_file.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n")

    state.update(
        {
            "condition": CONDITION,
            "document": str(run.DOCUMENTS[DOC]["file"].relative_to(run.ROOT)),
            "compared_with": str(RUN001.relative_to(run.ROOT)),
            "inputs_sha256": hashes,
            "yada_commit": run.git("rev-parse", "HEAD"),
            "yada_src_modified": bool(run.git("status", "--porcelain", "src", "alembic.ini")),
            "python": platform.python_version(),
            "script_sha256": run.sha256(Path(__file__).read_bytes()),
            "deviations": [
                "Descriptor units' spans name the table block but their offsets index the description text, not the "
                "block's content (YADA's units assume spans index the block's projected text).",
                "Descriptions longer than the 512-token unit budget are split by YADA's unit builder, as raw table "
                "content would be; validation 011 described tables but never embedded them.",
                "Descriptions for T1, T2, T3, T6, T8 are validation 011's; T4, T5, T7 were generated by the same "
                "method for this run (descriptor/generate.py, reproduction.json).",
            ],
        }
    )
    if state["yada_src_modified"]:
        sys.exit("src/ has uncommitted changes: refusing to run")
    if "library" not in state:
        data_dir = OUT / "libraries" / CONDITION
        if data_dir.exists():
            import shutil

            shutil.rmtree(data_dir)
        print("building descriptor library", flush=True)
        state["library"] = build(data_dir)
        settings = run.settings_for(data_dir)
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
    if "checks" not in state:
        state["checks"] = checks(state["library"])
        save()
    if state["checks"]["stops"]:
        sys.exit(f"stop rule: {state['checks']['stops']}")
    if options.only == "build":
        return
    if options.only in (None, "precheck") and not (OUT / "precheck.json").exists():
        record = precheck(state["library"], options.probe)
        (OUT / "precheck.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
        if record["stops"]:
            sys.exit(f"stop rule: {record['stops']}")
        print("precheck: passed", flush=True)
    if options.only in (None, "retrieval"):
        results = {CONDITION: run.retrieval(CONDITION, OUT / "libraries" / CONDITION, qs)}
        (OUT / "retrieval.json").write_text(json.dumps(results, indent=1) + "\n")
        print("retrieval: done", flush=True)
    if options.only in (None, "analyser"):
        summary = run.analyse(
            CONDITION, OUT / "libraries" / CONDITION, state["library"], qs, OUT / "analyser" / CONDITION
        )
        previous = state.get("analyser", {"questions": {}})
        state["analyser"] = {**summary, "questions": {**previous["questions"], **summary["questions"]}}
        save()
    state["finished_at"] = run.now()
    save()


if __name__ == "__main__":
    main()
