"""DOCX direct retrieval with Docling's native table exports as two conditions (YADA's environment).

**Conditions.** ``md`` and ``html``: expansion-001's Raw library rebuilt the same way (``docx-ter/run_docx_ter.py``'s
build, imported), except that **every** DOCX table block's units are built from Docling's existing export of that table
instead of its raw block content: ``eval/experiments/docling-docx/out/<doc>/T<n>.md`` (``export_to_markdown``) or
``T<n>.html`` (``export_to_html``), used exactly as written (no header correction, cleaning or enrichment). Docling's
table ``n`` of a document is YADA's table block ``n`` (same order; the counts, rows and grid columns are identical,
``docling-docx/comparison.json``; checked again here). Each export's units carry its canonical table block as their
span block and the block's section ancestry, as Raw's do. Text FEUs, and the table units of PDF and Markdown documents,
are unchanged.

**Units.** The export is offered to YADA's ``units.build_units`` as one body block (512-token budget,
``approximate_tokens``), as Raw content is: Markdown splits at table-row line breaks; Docling's HTML has no line
breaks between rows, so it splits at the builder's later boundaries (sentences, then any line break inside a cell, then
words).

**Checks, retrieval, measures:** as in ``run_docx_ter.py`` (text FEUs and unchanged table units identical to Raw with
equal vectors; export units reconstruct the export but for whitespace at cuts; within ``num_ctx`` by Ollama's count;
vectors equal fresh embeddings; frozen inputs and ``src/`` unchanged). Retrieval: the 43 Corpus A DOCX questions and
the 52 Corpus B questions. Measures: ``analyse_expansion.measure`` (strict evidence) and the word match, for Base and
Raw (expansion-001), Markdown and HTML (this run), the word match breaking words at HTML cell ends too (``words``); D
and E are read from ``docx-ter-001`` for their eligible subset.

**Strata** (header structure of the gold table, from the investigation of 2026-12-14; ground truth for the synthetic
tables from Experiment 01's ``dataset.json``): single-level header, multi-level header, headerless.

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/docling-exports/run_docling_exports.py [run-id]
        [--only build|check|retrieval|analyse]
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASELINE = HERE.parent
sys.path.insert(0, str(BASELINE / "docx-ter"))
sys.path.insert(0, str(BASELINE / "expansion"))
import run_docx_ter as ter  # noqa: E402  (build, check, measures; imported unchanged, parameterised below)

run, run_expansion = ter.run, ter.run_expansion
DOCLING = BASELINE.parent / "docling-docx"
CONDITIONS = ("md", "html")
EXTENSION = {"md": "md", "html": "html"}
HEADERS = {
    **{f"concrete:T{n}": "headerless" for n in (1, 2, 3)},
    **{f"concrete:T{n}": "single-level" for n in range(4, 13)},
    **{f"privacy:T{n}": "multi-level" for n in (1, 2, 3, 5)},
    **{f"privacy:T{n}": "single-level" for n in (4, 6, 8, 9, 10)},
    "privacy:T7": "headerless",
}


def synthetic_headers() -> dict[str, str]:
    d = json.loads((BASELINE.parent / "table-semantics/dataset/dataset.json").read_text())
    return {f"{t['id'][:3]}-docx:T1": ("single-level" if t["header_rows"] == 1 else "multi-level") for t in d["tables"]}


def words(text: str) -> set[str]:
    """``run_docx_ter.words`` with HTML cell, row and paragraph ends also taken as word breaks (that function breaks
    only at DOCX ``w:p``/``w:tc``/``w:tr`` ends and ``<br>``, so adjacent HTML cells would run together, "65" and
    "8367" becoming "658367"). Raw's XML and D/E's plain text are tokenised exactly as before."""
    import html as _html
    import re as _re

    text = _re.sub(r"</w:(?:p|tc|tr)>|<br\s*/?>|</(?:td|th|tr|p|li)>", " ", text)
    text = _re.sub(r"<[^>]+>", "", text)
    text = _html.unescape(text).lower().replace("\u00a0", " ")
    return set(_re.findall(r"[0-9a-z]+", text))


def export_text(tid: str, condition: str) -> str:
    doc, t = tid.split(":")
    return (DOCLING / "out" / doc / f"{t}.{EXTENSION[condition]}").read_text(encoding="utf-8")


def all_docx_tables() -> dict[str, dict]:
    comparison = json.loads((DOCLING / "comparison.json").read_text())
    out = {}
    for doc, d in comparison["documents"].items():
        if d["xml_tables"] != d["docling_tables"]:
            sys.exit(f"{doc}: Docling and XML table counts differ")
        for t in d["tables"]:
            if (t["docling"]["rows"], t["docling"]["cols"]) != (t["xml"]["rows"], t["xml"]["grid_cols"]):
                sys.exit(f"{doc}:T{t['table']}: Docling's grid differs from the XML")
            out[f"{doc}:T{t['table']}"] = {"constructible": True}
    return out


def strata() -> dict[str, str]:
    return HEADERS | synthetic_headers()


def stratum_of(gold_tables: list[str], s: dict) -> str:
    kinds = {s[t] for t in gold_tables}
    return kinds.pop() if len(kinds) == 1 else "mixed"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run", nargs="?", default="docling-exports-001")
    parser.add_argument("--only", choices=("build", "check", "retrieval", "analyse"))
    options = parser.parse_args()
    hashes = run_expansion.freeze()
    if run.git("status", "--porcelain", "src", "alembic.ini"):
        sys.exit("src/ has uncommitted changes: refusing to run")
    # parameterise run_docx_ter for these conditions: the export replaces every DOCX table's raw content
    ter.CONDITIONS = CONDITIONS
    ter.representation = export_text
    ter.words = words
    out = BASELINE / "runs" / options.run
    out.mkdir(parents=True, exist_ok=True)
    state_file = out / "run.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {"run": options.run, "started_at": run.now()}
    expansion = json.loads((ter.EXPANSION / "run.json").read_text())
    tables = all_docx_tables()

    def save() -> None:
        state_file.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n")

    state.update(
        inputs_sha256=hashes,
        docling_versions=json.loads((DOCLING / "comparison.json").read_text())["versions"],
        exports_sha256={
            f"{p.parent.name}/{p.name}": run.sha256(p.read_bytes())
            for p in sorted((DOCLING / "out").glob("*/T*.*"))
            if p.suffix in (".md", ".html")
        },
        script_sha256=run.sha256(Path(__file__).read_bytes()),
        yada_commit=run.git("rev-parse", "HEAD"),
    )
    state.setdefault("libraries", {})
    if options.only in (None, "build"):
        for library in ter.LIBS:
            for c in CONDITIONS:
                if c in state["libraries"].get(library, {}):
                    continue
                data_dir = out / library / c
                shutil.rmtree(data_dir, ignore_errors=True)
                print(f"building {library}/{c}", flush=True)
                state["libraries"].setdefault(library, {})[c] = ter.build(library, c, data_dir, tables)
                save()
    if options.only in (None, "check"):
        state.setdefault("checks", {})
        for library in ter.LIBS:
            for c in CONDITIONS:
                if c not in state["checks"].get(library, {}):
                    state["checks"].setdefault(library, {})[c] = ter.check(library, c, state, expansion, out)
                    save()
        stops = [s for lib in state["checks"].values() for c in lib.values() for s in c["stops"]]
        if stops:
            sys.exit(f"stop rule: {stops}")
        print("checks: passed", flush=True)
    if options.only in (None, "retrieval"):
        stops = [s for lib in state.get("checks", {}).values() for c in lib.values() for s in c["stops"]]
        if stops or sum(len(v) for v in state.get("checks", {}).values()) < len(ter.LIBS) * len(CONDITIONS):
            sys.exit("checks have not all passed: refusing to run retrieval")
        results = {}
        for library in ter.LIBS:
            qs = ter.questions(library)
            for c in CONDITIONS:
                print(f"retrieval {library}/{c}: {len(qs)} questions", flush=True)
                results.setdefault(library, {})[c] = run.retrieval(c, out / library / c, qs)
        (out / "retrieval.json").write_text(json.dumps(results) + "\n")
        state["retrieval_finished_at"] = run.now()
        save()
    if options.only in (None, "analyse"):
        labels = json.loads((BASELINE / "expansion" / "labels.json").read_text())
        results = ter.analyse(out, state, expansion, labels, tables)  # raw, md, html
        # Base, on the same footing (expansion-001's library and rankings)
        base_rank = json.loads((ter.EXPANSION / "retrieval.full.json").read_text())
        s = strata()
        for library in ter.LIBS:
            base = ter.Library(ter.EXPANSION, library, "base", expansion)
            import sqlite3

            connection = sqlite3.connect(ter.EXPANSION / library / "base" / "yada.db")
            base_words = {uid: ter.words(text) for uid, text in connection.execute("SELECT id, text FROM units")}
            connection.close()
            for q in ter.questions(library):
                lab = labels["corpusA"][q["id"]] if library == "A" else labels["corpusB"][q["id"]]["docx"]
                ranking = base_rank[library]["base"][q["id"]]
                e = results[library][q["id"]]
                e["base"] = {
                    "strict": ter.measure(q, base, ranking, lab),
                    "words": ter.word_evidence(q, base, ranking, lab, base_words),
                }
                e["stratum"] = stratum_of(e["gold_tables"], s) if e["gold_tables"] else None
        units = []
        for tid in tables:
            library = "B-docx" if tid.startswith("t") else "A"
            key = tid.split(":")[0]
            raw_t = next(
                x
                for x in expansion["libraries"][library]["raw"]["documents"][key]["tables"]
                if f"{key}:T{x['table']}" == tid
            )
            raw_tokens = expansion["checks"][library]["documents"][key]["table_unit_tokens_ollama_all"]
            row = {
                "table_id": tid,
                "stratum": s[tid],
                "raw": {
                    "units": len(raw_t["units"]),
                    "chars": raw_t["chars"],
                    "tokens_ollama_total": sum(raw_tokens[p["unit_id"]] for p in raw_t["units"]),
                    "tokens_ollama_max": max(raw_tokens[p["unit_id"]] for p in raw_t["units"]),
                },
            }
            for c in CONDITIONS:
                rec = next(
                    x for x in state["libraries"][library][c]["documents"][key]["tables"] if x["table_id"] == tid
                )
                toks = state["checks"][library][c]["documents"][key]["representation_unit_tokens_ollama_all"]
                row[c] = {
                    "units": len(rec["units"]),
                    "chars": rec["chars"],
                    "tokens_ollama_total": sum(toks[p["unit_id"]] for p in rec["units"]),
                    "tokens_ollama_max": max(toks[p["unit_id"]] for p in rec["units"]),
                }
            units.append(row)
        (out / "results.json").write_text(json.dumps({"questions": results, "units": units}, indent=1) + "\n")
        print("analysis: done", flush=True)


if __name__ == "__main__":
    main()
