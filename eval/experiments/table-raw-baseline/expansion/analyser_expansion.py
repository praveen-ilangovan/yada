"""Cross-document Raw baseline, end-to-end: the analyser (``yada ask``) for every frozen question in the existing Base
and Raw libraries of ``runs/<run-id>/`` (built by ``run_expansion.py``; nothing is rebuilt or re-indexed).

Identical across conditions: the frozen profile (``run.PROFILE``, the benchmark's 32k qwen3.6 profile), YADA's default
agent settings (prompts, tools, step and token budgets), and run-001's resume rule (``run.RESUMES``: a session paused
at a limit or interrupted is resumed at most twice, as a user would). Each question is asked in Base and then in Raw,
so a stopped run leaves both conditions equally covered.

Stop rules, before any session: frozen inputs unchanged (``inputs.json``); ``src/`` unmodified; each library's index
(units, their embeddings, FTS rows) hashed, and hashed again at the end, so the sessions provably did not change it.

Writes ``runs/<run-id>/analyser/<library>/<condition>/<question>/`` (``process.json``, ``answer.md``,
``session.json``) and ``runs/<run-id>/analyser.json``. Resumable: a question with a ``session.json`` is skipped.

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/expansion/analyser_expansion.py [run-id]
        [--libraries A B-md ...] [--questions ID ...]
"""

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_expansion  # noqa: E402  (freeze check; imports run-001's run.py unchanged)

run = run_expansion.run
benchmark = run.benchmark
CONDITIONS = ("base", "raw")


def index_hash(db: Path) -> dict:
    """Content hash of what retrieval reads: units, their embeddings and the FTS content."""
    connection = sqlite3.connect(db)
    out = {}
    for name, query in (
        ("units", "SELECT * FROM units ORDER BY id"),
        ("unit_embeddings", "SELECT * FROM unit_embeddings ORDER BY 1, 2"),
        ("units_fts_content", "SELECT * FROM units_fts_content ORDER BY 1"),
    ):
        digest = hashlib.sha256()
        for row in connection.execute(query):
            digest.update(repr(row).encode())
        out[name] = digest.hexdigest()
    connection.close()
    return out


def questions(library: str) -> list[dict]:
    corpus = "corpusA.json" if library == "A" else "corpusB.json"
    return json.loads((HERE / "questions" / corpus).read_text())["questions"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run", nargs="?", default="expansion-001")
    parser.add_argument("--libraries", nargs="*", default=list(run_expansion.LIBRARIES))
    parser.add_argument("--questions", nargs="*")
    options = parser.parse_args()
    hashes = run_expansion.freeze()
    if run.git("status", "--porcelain", "src", "alembic.ini"):
        sys.exit("src/ has uncommitted changes: refusing to run")
    out = HERE.parent / "runs" / options.run
    state = json.loads((out / "run.json").read_text())
    path = out / "analyser.json"
    record = json.loads(path.read_text()) if path.exists() else {"started_at": run.now(), "libraries": {}}
    record.update(
        {
            "inputs_sha256": hashes,
            "script_sha256": run.sha256(Path(__file__).read_bytes()),
            "yada_commit": run.git("rev-parse", "HEAD"),
            "resumes": run.RESUMES,
        }
    )

    def save() -> None:
        path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")

    for library in options.libraries:
        qs = [q for q in questions(library) if not options.questions or q["id"] in options.questions]
        entry = record["libraries"].setdefault(library, {})
        for condition in CONDITIONS:
            c = entry.setdefault(condition, {"questions": {}})
            c.setdefault("index_before", index_hash(out / library / condition / "yada.db"))
        for q in qs:
            for condition in CONDITIONS:
                data_dir = out / library / condition
                folder = out / "analyser" / library / condition / q["id"]
                if (folder / "session.json").exists():
                    continue
                env = {
                    **{k: v for k, v in os.environ.items() if not k.startswith("YADA_")},
                    "YADA_DATA_DIR": str(data_dir),
                    "YADA_STORAGE_PROVIDER": "local",
                    "YADA_LLM_PROFILE": str(run.PROFILE),
                    "PYTHONUNBUFFERED": "1",
                }
                os.environ.update({k: env[k] for k in ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER", "YADA_LLM_PROFILE")})
                entry[condition].setdefault("llm", benchmark.llm_settings())
                entry[condition].setdefault("agent", benchmark.agent_settings())
                folder.mkdir(parents=True, exist_ok=True)
                print(f"{library} {condition} {q['id']}: {q['text']}", flush=True)
                processes, session = benchmark.ask(
                    env, state["libraries"][library][condition]["collection_id"], q["text"], run.RESUMES
                )
                (folder / "process.json").write_text(json.dumps(processes, indent=1, ensure_ascii=False) + "\n")
                (folder / "answer.md").write_text(processes[-1]["stdout"])
                exported = benchmark.export(session, folder) if session else None
                entry[condition]["questions"][q["id"]] = {
                    "session": session,
                    "processes": len(processes),
                    "exit_codes": [p["exit_code"] for p in processes],
                    "seconds": round(sum(p["seconds"] for p in processes), 1),
                    "outcome": exported["outcome"] if exported else None,
                    "state": exported["state"] if exported else None,
                }
                for name in ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER", "YADA_LLM_PROFILE"):
                    os.environ.pop(name, None)
                save()
        for condition in CONDITIONS:
            after = index_hash(out / library / condition / "yada.db")
            entry[condition]["index_after"] = after
            entry[condition]["index_unchanged"] = after == entry[condition]["index_before"]
        save()
    record["finished_at"] = run.now()
    save()


if __name__ == "__main__":
    main()
