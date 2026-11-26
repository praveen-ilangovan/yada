"""Set up the retrieval benchmark: ingest its corpus with YADA's pipeline, and create its collections.

Reads ``eval/corpus/benchmark/manifest.json`` and, for each PDF (verified against its SHA-256), runs ``yada ingest``
as its own process, exactly as a user would: store, parse (with the PDF layout model) and embed, with the configured
providers. Everything goes into a dedicated data directory (``~/.local/share/yada-benchmark`` by default), so the
benchmark never mixes with other data; its ``models`` directory links to the default data directory's (the layout
model is never downloaded here).

Then creates the ``literature`` and ``reference`` collections of the documents ingested, as the manifest assigns
them, and ``all`` of every document, for questions spanning both (or adds documents missing from them).

Repeatable: what was done is kept in ``<data dir>/benchmark-state.json``, and running again does only what is left
(a document already ingested from the same file is not ingested again; a failed one is tried again). ``--fresh``
starts over with an empty data directory. Failures are recorded and reported, never worked around.

Reports each document's ingestion (time, stages, blocks, units) and any problem, on stdout and in
``eval/reports/benchmark-setup.md``.

    uv run --extra layout python eval/setup_benchmark.py [--data-dir DIR] [--fresh] [--only ID ...]
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "eval" / "corpus" / "benchmark"
REPORT = ROOT / "eval" / "reports" / "benchmark-setup.md"
DEFAULT_DATA_DIR = Path("~/.local/share/yada-benchmark").expanduser()
DEFAULT_MODELS = Path("~/.local/share/yada/models").expanduser()
STATE = "benchmark-state.json"
COLLECTIONS = ("literature", "reference", "all")
"""The collections: each document is in its manifest collection, and every document is in ``all``
(for questions that span collections)."""
_ID = re.compile(r"\bdocument ([0-9a-z]{21})\b")
_STAGE = re.compile(r"^[✓✗] .+")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="the benchmark's data directory")
    parser.add_argument("--fresh", action="store_true", help="start over with an empty data directory")
    parser.add_argument("--only", nargs="+", metavar="ID", help="ingest only these documents (manifest IDs)")
    options = parser.parse_args()
    data_dir: Path = options.data_dir.expanduser().resolve()
    manifest = json.loads((CORPUS / "manifest.json").read_text())
    verify(manifest)
    prepare(data_dir, fresh=options.fresh)
    env = {
        **os.environ,
        "YADA_DATA_DIR": str(data_dir),
        "YADA_STORAGE_PROVIDER": "local",
        "PYTHONUNBUFFERED": "1",
    }
    for setting in ("YADA_DATABASE_URL", "YADA_STORAGE_URL", "YADA_STORAGE_ENDPOINT"):
        env.pop(setting, None)
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True, capture_output=True
    )
    os.environ.update({k: env[k] for k in ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER")})
    for setting in ("YADA_DATABASE_URL", "YADA_STORAGE_URL", "YADA_STORAGE_ENDPOINT"):
        os.environ.pop(setting, None)

    state = load_state(data_dir)
    for entry in manifest:
        if options.only and entry["id"] not in options.only:
            continue
        done = state["documents"].get(entry["id"])
        if done and done["status"] == "ready" and done["sha256"] == entry["sha256"]:
            print(f"{entry['id']}: already ingested as {done['document_id']}")
            continue
        state["documents"][entry["id"]] = ingest(entry, env)
        save_state(data_dir, state)
    collect(manifest, state)
    save_state(data_dir, state)
    report(manifest, state, data_dir)
    failed = [k for k, v in state["documents"].items() if v["status"] != "ready"]
    return 1 if failed or state["collection_problems"] else 0


def verify(manifest: list[dict[str, Any]]) -> None:
    for entry in manifest:
        path = CORPUS / "files" / entry["filename"]
        if not path.exists():
            raise SystemExit(f"missing {path}: put the benchmark PDFs in {CORPUS / 'files'} (see its README)")
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise SystemExit(f"{path} does not match the manifest's SHA-256")


def prepare(data_dir: Path, fresh: bool) -> None:
    if fresh and data_dir.exists():
        if not (data_dir / STATE).exists() and any(data_dir.iterdir()):
            raise SystemExit(f"refusing to empty {data_dir}: it is not a benchmark data directory ({STATE} missing)")
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    models = data_dir / "models"
    if not models.exists():
        if not DEFAULT_MODELS.exists():
            raise SystemExit(f"no layout model in {DEFAULT_MODELS}: install it first (see the README)")
        models.symlink_to(DEFAULT_MODELS, target_is_directory=True)


def load_state(data_dir: Path) -> dict[str, Any]:
    path = data_dir / STATE
    state = json.loads(path.read_text()) if path.exists() else {}
    state.setdefault("documents", {})
    state.setdefault("collections", {})
    state["collection_problems"] = []
    return state


def save_state(data_dir: Path, state: dict[str, Any]) -> None:
    (data_dir / STATE).write_text(json.dumps(state, indent=2) + "\n")


def ingest(entry: dict[str, Any], env: dict[str, str]) -> dict[str, Any]:
    """``yada ingest`` of one manifest entry, as its own process; its progress is shown as it goes."""
    path = CORPUS / "files" / entry["filename"]
    print(f"\n{entry['id']}: ingesting {entry['filename']} ({entry['pages']} pages)", flush=True)
    started = time.perf_counter()
    process = subprocess.Popen(
        [sys.executable, "-m", "yada", "ingest", str(path)],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stderr is not None and process.stdout is not None
    lines = []
    for line in process.stderr:
        lines.append(line.rstrip("\n"))
        if _STAGE.match(line.strip()) or line.startswith("Error"):
            print(f"  {line.rstrip()}", flush=True)
    stdout = process.stdout.read().strip()
    code = process.wait()
    seconds = round(time.perf_counter() - started, 1)
    error = next((line for line in reversed(lines) if line.startswith("Error")), None)
    document_id = stdout if code == 0 else (m.group(1) if error and (m := _ID.search(error)) else None)
    result: dict[str, Any] = {
        "status": "ready" if code == 0 else "failed",
        "document_id": document_id,
        "sha256": entry["sha256"],
        "seconds": seconds,
        "stages": [line.strip() for line in lines if _STAGE.match(line.strip())],
        "error": error,
        "warnings": [line for line in lines if "warning" in line.lower()][:10],
        "ingested_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    if code == 0:
        result.update(statistics(document_id))
    print(f"  -> {result['status']} in {seconds:.0f}s" + (f": {error}" if error else ""), flush=True)
    return result


def statistics(document_id: str) -> dict[str, Any]:
    """What the pipeline made of the document: its blocks by type, and its stored units (FEUs)."""
    from yada.database import create_db_engine
    from yada.repositories.block_repository import BlockRepository
    from yada.repositories.unit_repository import UnitRepository
    from yada.settings import Settings

    engine = create_db_engine(Settings())
    blocks = BlockRepository(engine).list_for_document(document_id)
    units = UnitRepository(engine).count(document_id)
    return {"blocks": dict(Counter(block.type.value for block in blocks)), "units": units}


def collect(manifest: list[dict[str, Any]], state: dict[str, Any]) -> None:
    """Create each collection of its ingested documents, or add those it misses."""
    from yada.exceptions import YadaException
    from yada.ids import CollectionId, DocumentId
    from yada.services.collection_service import create_collection_service
    from yada.settings import Settings

    service = create_collection_service(Settings())
    for name in COLLECTIONS:
        members = [e for e in manifest if name in (e["collection"], "all")]
        ready = [
            state["documents"][e["id"]]["document_id"]
            for e in members
            if state["documents"].get(e["id"], {}).get("status") == "ready"
        ]
        missing = [e["id"] for e in members if state["documents"].get(e["id"], {}).get("status") != "ready"]
        if missing:
            state["collection_problems"].append(f"{name}: not ingested, so not added: {', '.join(missing)}")
        if not ready:
            continue
        try:
            existing = state["collections"].get(name)
            if existing is None:
                collection = service.create(name, [DocumentId(d) for d in ready])
                state["collections"][name] = collection.id
                print(f"\ncollection {name}: created {collection.id} with {len(ready)} documents")
            else:
                have = {d.id for d in service.documents(CollectionId(existing))}
                added = service.add_documents(CollectionId(existing), [DocumentId(d) for d in ready if d not in have])
                print(f"\ncollection {name}: {existing}, {len(have) + len(added)} documents ({len(added)} added)")
        except YadaException as error:
            state["collection_problems"].append(f"{name}: {error}")
            print(f"\ncollection {name}: {error}")


def report(manifest: list[dict[str, Any]], state: dict[str, Any], data_dir: Path) -> None:
    lines = [
        "# Benchmark setup",
        "",
        f"Data directory `{data_dir}`; collections: "
        + ", ".join(f"`{n}` {state['collections'].get(n, '(not created)')}" for n in COLLECTIONS),
        "",
        "| Document | Collection | Pages | Status | Time | Blocks | Units | Document ID |",
        "|---|---|---:|---|---:|---|---:|---|",
    ]
    for entry in manifest:
        done = state["documents"].get(entry["id"])
        if done is None:
            lines.append(f"| {entry['id']} | {entry['collection']} | {entry['pages']} | not run | | | | |")
            continue
        blocks = ", ".join(f"{k} {v}" for k, v in sorted(done.get("blocks", {}).items(), key=lambda kv: -kv[1]))
        minutes = f"{done['seconds'] / 60:.1f} min"
        lines.append(
            f"| {entry['id']} | {entry['collection']} | {entry['pages']} | {done['status']} | {minutes} "
            f"| {blocks} | {done.get('units', '')} | {done['document_id'] or ''} |"
        )
    lines += ["", "## Stages", ""]
    for entry in manifest:
        done = state["documents"].get(entry["id"])
        if done:
            lines.append(
                f"- **{entry['id']}**: "
                + "; ".join(done["stages"])
                + (f"; **{done['error']}**" if done["error"] else "")
            )
            lines += [f"  - warning: {w}" for w in done["warnings"]]
    if state["collection_problems"]:
        lines += ["", "## Collection problems", "", *(f"- {p}" for p in state["collection_problems"])]
    text = "\n".join(lines) + "\n"
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(text)
    print("\n" + text)


if __name__ == "__main__":
    sys.exit(main())
