"""DOCX D/E experiment, step 2 (YADA's environment): libraries D and E beside expansion-001's Raw, their checks, direct
retrieval for the DOCX questions, and the measures.

**Conditions.** Each is expansion-001's Raw library rebuilt the same way (``run_expansion.build``'s steps: YADA's
ingestion, ``UnitService.build`` text FEUs, table units after them through ``units.build_units`` with the 512-token
budget and ``approximate_tokens``, ``UnitRepository``, YADA's embedding), except that the table units of every
**constructible** DOCX table (``construct.json``) are built from its representation's text instead of its raw block
content:
- ``d``: D, header-bound records; ``e``: E, value statements (``representations/<table>/{D,E}.txt``).
- Everything else is unchanged from Raw: text FEUs; the table units of PDF and Markdown tables; and the table units of
  DOCX tables that are **not constructible** (no header marked in the document), which keep their raw content.
The representation is offered to ``build_units`` as one body block, exactly as Raw's content is, so its units follow
YADA's splitting rules: whole records (D) or statements (E), separated by blank lines, packed while they fit 512
approximate tokens (2,048 characters); a record longer than that is split at the next most natural boundary (line
breaks, sentences, words).

Libraries: ``runs/<run>/A/{d,e}`` (the six Corpus A documents) and ``runs/<run>/B-docx/{d,e}`` (the twelve Experiment
01 DOCX documents).

**Checks (stop rules).** Per document, against expansion-001's Raw library: text FEUs identical (text, position, kind,
tokens, section count) with vectors cosine >= 0.9998; table units of unchanged tables identical in text; for each
representation, its units reconstruct its text but for whitespace at cuts; every table unit within ``num_ctx`` by
Ollama's own count, its stored vector equal to a fresh embedding; ``src/`` unmodified; frozen inputs unchanged.

**Retrieval.** ``run.retrieval`` (semantic ``ExactCosineSearch`` over every unit; lexical FTS5 ``any`` and ``all``),
for the frozen DOCX questions: Corpus A questions whose gold table is in a DOCX document (43), and all Corpus B
questions (52) in ``B-docx``.

**Measures.** ``analyse_expansion.measure``, unchanged (table level, evidence level in gold-table units and in any
unit, top 5 and top 10, combined), for Raw (expansion-001's library and saved rankings), D and E. Evidence matching
there is ``label.norm`` substring matching, so a multi-cell evidence value written in row order (e.g. "3 days 65") is
found only where the cells are adjacent: true of Raw's XML, not of D or E, which put header labels between cells. A
second, representation-neutral evidence match is therefore added for all three conditions: a unit holds an item when
every word of the item's value occurs among the unit's words (tags removed; cell and paragraph ends as word breaks).

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/docx-ter/run_docx_ter.py [run-id]
        [--only build|check|retrieval|analyse]
"""

import argparse
import dataclasses
import html
import json
import re
import shutil
import sqlite3
import statistics
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASELINE = HERE.parent
sys.path.insert(0, str(BASELINE / "expansion"))
import run_expansion  # noqa: E402  (freeze check; LIBRARIES; imports run-001's run.py unchanged)
from analyse_expansion import FORMAT, METHODS, K, Library, best, load, measure, ranks_of, within  # noqa: E402
from label import norm  # noqa: E402

run = run_expansion.run
EXPANSION = BASELINE / "runs" / "expansion-001"
LIBS = ("A", "B-docx")
CONDITIONS = ("d", "e")
DOCX = ("privacy", "concrete")


def constructed() -> dict[str, dict]:
    c = load(HERE / "construct.json")
    return {t["table_id"]: t for t in c["tables"]}


def representation(tid: str, condition: str) -> str:
    return (HERE / "representations" / tid.replace(":", "_") / f"{condition.upper()}.txt").read_text(encoding="utf-8")


def is_docx(key: str) -> bool:
    return key in DOCX or key.endswith("-docx")


# --- build ------------------------------------------------------------------------------------------------------------


def rep_table_units(documents, document_id, key, condition, budget, count_tokens, first_position, tables):
    """``run.table_units`` (same walk, ancestry, builder call and record) with a constructible DOCX table's raw content
    replaced by its representation's text."""
    from yada.models import BlockType
    from yada.units import build_units

    walked = list(documents.walk_content(document_id, frozenset({BlockType.TABLE})))
    by_id = {block.id: block for block, _ in walked}
    units, records, ordinal = [], [], 0
    for block, content in walked:
        if block.type is not BlockType.TABLE:
            continue
        ordinal += 1
        tid = f"{key}:T{ordinal}"
        raw = content.data.decode("utf-8") if isinstance(content.data, bytes) else content.data
        use_rep = is_docx(key) and tables.get(tid, {}).get("constructible")
        text = representation(tid, condition) if use_rep else raw
        ancestry, parent = [], block.parent_id
        while parent is not None:
            ancestry.insert(0, parent)
            parent = by_id[parent].parent_id
        sections = tuple(b for b in ancestry if by_id[b].type is BlockType.SECTION)
        location = block.source_location or {}
        pages = {}
        if "start_page" in location and not use_rep:
            from yada.projection import PageRange

            pages[block.id] = tuple(
                PageRange(0, len(raw), p) for p in range(location["start_page"], location["end_page"] + 1)
            )
        as_body = block.model_copy(update={"type": BlockType.BODY})
        built = build_units([(as_body, text)], budget, count_tokens, pages)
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
        gaps = [text[a["end"] : b["start"]] for a, b in zip(pieces, pieces[1:], strict=False)]  # noqa: RUF007 (kept as written)
        records.append(
            {
                "table": ordinal,
                "table_id": tid,
                "block_id": str(block.id),
                "representation": condition.upper() if use_rep else "raw",
                "raw_content_sha256": run.sha256(raw),
                "chars": len(text),
                "tokens_counter": count_tokens(text),
                "units": pieces,
                "only_whitespace_lost": all(not g.strip() for g in gaps)
                and not text[: pieces[0]["start"]].strip()
                and not text[pieces[-1]["end"] :].strip(),
            }
        )
    return units, records


def build(library: str, condition: str, data_dir: Path, tables: dict) -> dict:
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
    for key, path in run_expansion.LIBRARIES[library].items():
        document_id = DocumentId(documents.ingest(str(path), SourceType.FILE))
        documents.parse(document_id)
        text_units = unit_service.build(document_id)
        units, records = rep_table_units(
            documents,
            document_id,
            key,
            condition,
            unit_service.config.token_budget,
            approximate_tokens,
            len(text_units),
            tables,
        )
        unit_service._repository.save(DocumentUnits(document_id, unit_service.config, (*text_units, *units)))
        embedded = ingestion.ingest(document_id)
        out[key] = {
            "document_id": str(document_id),
            "file": str(path.relative_to(run.ROOT)),
            "text_units": len(text_units),
            "table_units": len(units),
            "tables": records,
            "units_embedded": len(embedded.units),
        }
        print(f"  {library}/{condition} {key}: {len(embedded.units)} units", flush=True)
    connection = sqlite3.connect(data_dir / "yada.db")
    collection = connection.execute("SELECT id FROM collections").fetchone()[0]
    connection.close()
    return {"documents": out, "collection_id": collection, "unit_config": unit_service.config.to_dict()}


# --- checks -----------------------------------------------------------------------------------------------------------


def check(library: str, condition: str, state: dict, expansion: dict, out: Path) -> dict:
    new_dir, raw_dir = out / library / condition, EXPANSION / library / "raw"
    new_lib, raw_lib = state["libraries"][library][condition], expansion["libraries"][library]["raw"]
    new_units, raw_units = run_expansion.units_by_document(new_dir), run_expansion.units_by_document(raw_dir)
    vn, vr = run.stored_vectors(new_dir), run.stored_vectors(raw_dir)
    settings = run.settings_for(new_dir)
    report, stops = {}, []

    def held(u: dict) -> tuple:
        return (u["position"], u["text"], u["kind"], u["tokens"], len(json.loads(u["section_ids"])))

    for key in run_expansion.LIBRARIES[library]:
        n_doc, r_doc = new_lib["documents"][key], raw_lib["documents"][key]
        n_table = {p["unit_id"] for t in n_doc["tables"] for p in t["units"]}
        r_table = {p["unit_id"] for t in r_doc["tables"] for p in t.get("units") or []}
        n_all, r_all = new_units[n_doc["document_id"]], raw_units[r_doc["document_id"]]
        n_text = [u for u in n_all if u["id"] not in n_table]
        r_text = [u for u in r_all if u["id"] not in r_table]
        same = [held(u) for u in n_text] == [held(u) for u in r_text]
        cos = (
            min((run.cosine(vn[x["id"]], vr[y["id"]]) for x, y in zip(n_text, r_text, strict=True)), default=1.0)
            if same
            else 0.0
        )
        texts = {u["id"]: u["text"] for u in n_all}
        r_texts = {u["id"]: u["text"] for u in r_all}
        unchanged_same = True
        for t_new, t_raw in zip(n_doc["tables"], r_doc["tables"], strict=True):
            if t_new["raw_content_sha256"] != t_raw["content_sha256"]:
                unchanged_same = False
            if t_new["representation"] == "raw":  # noqa: SIM102 (kept as written)
                if [texts[p["unit_id"]] for p in t_new["units"]] != [r_texts[p["unit_id"]] for p in t_raw["units"]]:
                    unchanged_same = False
        reconstruct = all(t["only_whitespace_lost"] for t in n_doc["tables"])
        changed = [p["unit_id"] for t in n_doc["tables"] if t["representation"] != "raw" for p in t["units"]]
        tokens, cos_tables = [], []
        for uid in changed:
            body = {
                "model": settings.embedding_model,
                "input": [settings.embedding_document_instruction + texts[uid]],
                "truncate": False,
                "options": {"num_ctx": settings.embedding_max_input_tokens},
            }
            fresh = run.ollama(settings, "/api/embed", body)
            tokens.append(fresh["prompt_eval_count"])
            cos_tables.append(run.cosine(vn[uid], fresh["embeddings"][0]))
        entry = {
            "text_units": len(n_text),
            "text_units_identical_to_raw": same,
            "text_vector_cosine_min": round(cos, 6),
            "unchanged_table_units_identical_to_raw": unchanged_same,
            "representation_units": len(changed),
            "representation_units_reconstruct_text": reconstruct,
            "representation_unit_tokens_ollama": {"min": min(tokens, default=None), "max": max(tokens, default=None)},
            "representation_units_within_num_ctx": all(t <= settings.embedding_max_input_tokens for t in tokens),
            "representation_vector_cosine_min": round(min(cos_tables, default=1.0), 6),
            "representation_unit_tokens_ollama_all": dict(zip(changed, tokens, strict=True)),
        }
        report[key] = entry
        for name, ok in (
            ("text FEUs identical to Raw", same),
            ("text vectors equal to Raw", cos >= 0.9998),
            ("unchanged table units identical to Raw", unchanged_same),
            ("representation units reconstruct its text", reconstruct),
            ("representation units within num_ctx", entry["representation_units_within_num_ctx"]),
            ("representation vectors equal fresh embeddings", entry["representation_vector_cosine_min"] >= 0.9998),
        ):
            if not ok:
                stops.append(f"{library}/{condition}/{key}: {name}")
        print(
            f"  check {library}/{condition}/{key}: {'ok' if not [s for s in stops if f'/{key}:' in s] else 'STOP'}",
            flush=True,
        )
    return {"documents": report, "stops": stops}


# --- questions and measures -------------------------------------------------------------------------------------------


def questions(library: str) -> list[dict]:
    if library == "A":
        qs = load(BASELINE / "expansion" / "questions" / "corpusA.json")["questions"]
        return [q for q in qs if q["gold"] and FORMAT[q["gold"][0].split(":")[0]] == "docx"]
    return load(BASELINE / "expansion" / "questions" / "corpusB.json")["questions"]


class RepLibrary(Library):
    """``analyse_expansion.Library`` for a D or E library: table units from this run's records."""

    def __init__(self, out: Path, name: str, condition: str, state: dict):
        self.name, self.condition = name, condition
        self.format = "pdf" if name == "A" else name.split("-")[1]
        lib = state["libraries"][name][condition]
        self.doc_of_id = {d["document_id"]: key for key, d in lib["documents"].items()}
        connection = sqlite3.connect(out / name / condition / "yada.db")
        rows = connection.execute("SELECT id, document_id, text FROM units").fetchall()
        connection.close()
        table_of = {
            p["unit_id"]: t["table_id"] for d in lib["documents"].values() for t in d["tables"] for p in t["units"]
        }
        self.unit, self.units_of_table, self.units_of_doc = {}, defaultdict(list), defaultdict(list)
        for uid, did, text in rows:
            key = self.doc_of_id[did]
            fmt = FORMAT.get(key, key.split("-")[-1])
            self.unit[uid] = {"doc": key, "table": table_of.get(uid), "n": norm(text, fmt), "text": text}
            self.units_of_doc[key].append(uid)
            if uid in table_of:
                self.units_of_table[table_of[uid]].append(uid)


def words(text: str) -> set[str]:
    text = re.sub(r"</w:(?:p|tc|tr)>|<br\s*/?>", " ", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text).lower().replace(" ", " ")  # noqa: RUF001 (intended Unicode)
    return set(re.findall(r"[0-9a-z]+", text))


def word_evidence(q: dict, lib: Library, ranking_by_method: dict, labels: dict, unit_words: dict) -> dict:
    """Representation-neutral evidence: per method and combined, the best rank of a unit (of the gold table; of any
    unit of the document) holding every word of each item's value."""
    out = {}
    items = labels.get("items", [])
    gold_units = {u for g in q["gold"] for t in lib.tables(g) for u in lib.units_of_table[t]}
    for m in METHODS:
        rank = ranks_of(ranking_by_method[m])
        ev_t, ev_a = [], []
        for it in items:
            need = words(it["value"])
            if it["where"] == "table":
                cands = [u for t in lib.tables(it["table"]) for u in lib.units_of_table[t]]
                ev_t.append(best(rank, [u for u in cands if need <= unit_words[u]])[0])
            else:
                ev_t.append("n/a")
            doc = it.get("doc") or (lib.unit[next(iter(gold_units))]["doc"] if gold_units else None)
            ev_a.append(best(rank, [u for u in lib.units_of_doc.get(doc, []) if need <= unit_words[u]])[0])
        out[m] = {"evidence_table_units": ev_t, "evidence_any_unit": ev_a}
    comb = {}
    for kind in ("table_units", "any_unit"):
        items_best = [
            "n/a" if a == "n/a" else min([r for r in (a, b) if r is not None], default=None)
            for a, b in zip(out["semantic"][f"evidence_{kind}"], out["lexical_any"][f"evidence_{kind}"], strict=True)
        ]
        considered = [r for r in items_best if r != "n/a"]
        comb[f"evidence_{kind}"] = items_best
        for k in K:
            comb[f"all_evidence_{kind}_top{k}"] = bool(considered) and all(within(r, k) for r in considered)
        sem = [r for r in out["semantic"][f"evidence_{kind}"] if r != "n/a"]
        comb[f"semantic_all_evidence_{kind}_top5"] = bool(sem) and all(within(r, 5) for r in sem)
    out["combined"] = comb
    return out


def analyse(out: Path, state: dict, expansion: dict, labels: dict, tables: dict) -> dict:
    rankings = {"raw": load(EXPANSION / "retrieval.full.json")}
    rankings |= {c: load(out / "retrieval.json") for c in CONDITIONS}
    results = {}
    for library in LIBS:
        libs = {"raw": Library(EXPANSION, library, "raw", expansion)}
        libs |= {c: RepLibrary(out, library, c, state) for c in CONDITIONS}
        for q in questions(library):
            fmt = "docx"
            lab = labels["corpusA"][q["id"]] if library == "A" else labels["corpusB"][q["id"]][fmt]
            gold_ids = [t for g in q["gold"] for t in libs["raw"].tables(g)]
            entry = {
                "need": q["need"],
                "gold_tables": gold_ids,
                "constructible": bool(gold_ids) and all(tables.get(t, {}).get("constructible") for t in gold_ids),
                "items_where": [i["where"] for i in lab.get("items", [])],
            }
            for c, lib in libs.items():
                ranking = (rankings[c][library]["raw"] if c == "raw" else rankings[c][library][c])[q["id"]]
                unit_words = {u: words(x.get("text") or "") for u, x in lib.unit.items()} if c != "raw" else None
                if c == "raw":
                    unit_words = raw_words(library, lib)
                entry[c] = {
                    "strict": measure(q, lib, ranking, lab),
                    "words": word_evidence(q, lib, ranking, lab, unit_words),
                }
            results.setdefault(library, {})[q["id"]] = entry
    return results


_RAW_WORDS: dict = {}


def raw_words(library: str, lib: Library) -> dict:
    if library not in _RAW_WORDS:
        connection = sqlite3.connect(EXPANSION / library / "raw" / "yada.db")
        _RAW_WORDS[library] = {uid: words(text) for uid, text in connection.execute("SELECT id, text FROM units")}
        connection.close()
    return _RAW_WORDS[library]


def unit_stats(state: dict, expansion: dict, check_state: dict, tables: dict) -> list[dict]:
    rows = []
    for tid, t in tables.items():
        if not t["constructible"]:
            continue
        library = "A" if not tid.startswith("t") else "B-docx"
        key = tid.split(":")[0]
        raw_t = next(
            x
            for x in expansion["libraries"][library]["raw"]["documents"][key]["tables"]
            if f"{key}:T{x['table']}" == tid
        )
        row = {"table_id": tid, "raw_units": len(raw_t["units"]), "raw_chars": raw_t["chars"]}
        row["raw_tokens_ollama_max"] = max(
            expansion["checks"][library]["documents"][key]["table_unit_tokens_ollama_all"][p["unit_id"]]
            for p in raw_t["units"]
        )
        for c in CONDITIONS:
            rec = next(x for x in state["libraries"][library][c]["documents"][key]["tables"] if x["table_id"] == tid)
            toks = check_state[library][c]["documents"][key]["representation_unit_tokens_ollama_all"]
            row[c] = {
                "units": len(rec["units"]),
                "chars": rec["chars"],
                "split_units": sum(1 for p in rec["units"] if p["kind"] == "split"),
                "tokens_ollama_total": sum(toks[p["unit_id"]] for p in rec["units"]),
                "tokens_ollama_max": max(toks[p["unit_id"]] for p in rec["units"]),
                "tokens_ollama_median": statistics.median(toks[p["unit_id"]] for p in rec["units"]),
            }
        rows.append(row)
    return rows


# --- main -------------------------------------------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run", nargs="?", default="docx-ter-001")
    parser.add_argument("--only", choices=("build", "check", "retrieval", "analyse"))
    options = parser.parse_args()
    hashes = run_expansion.freeze()
    if run.git("status", "--porcelain", "src", "alembic.ini"):
        sys.exit("src/ has uncommitted changes: refusing to run")
    out = BASELINE / "runs" / options.run
    out.mkdir(parents=True, exist_ok=True)
    state_file = out / "run.json"
    state = load(state_file) if state_file.exists() else {"run": options.run, "started_at": run.now()}
    expansion = load(EXPANSION / "run.json")
    tables = constructed()

    def save() -> None:
        state_file.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n")

    state.update(
        inputs_sha256=hashes,
        construct_sha256=run.sha256((HERE / "construct.json").read_bytes()),
        representations_sha256={
            p.parent.name + "/" + p.name: run.sha256(p.read_bytes())
            for p in sorted((HERE / "representations").glob("*/*.txt"))
        },
        script_sha256=run.sha256(Path(__file__).read_bytes()),
        yada_commit=run.git("rev-parse", "HEAD"),
    )
    state.setdefault("libraries", {})
    if options.only in (None, "build"):
        for library in LIBS:
            for c in CONDITIONS:
                if c in state["libraries"].get(library, {}):
                    continue
                data_dir = out / library / c
                shutil.rmtree(data_dir, ignore_errors=True)
                print(f"building {library}/{c}", flush=True)
                state["libraries"].setdefault(library, {})[c] = build(library, c, data_dir, tables)
                save()
    if options.only in (None, "check"):
        state.setdefault("checks", {})
        for library in LIBS:
            for c in CONDITIONS:
                if c not in state["checks"].get(library, {}):
                    state["checks"].setdefault(library, {})[c] = check(library, c, state, expansion, out)
                    save()
        stops = [s for lib in state["checks"].values() for c in lib.values() for s in c["stops"]]
        if stops:
            sys.exit(f"stop rule: {stops}")
        print("checks: passed", flush=True)
    if options.only in (None, "retrieval"):
        stops = [s for lib in state.get("checks", {}).values() for c in lib.values() for s in c["stops"]]
        if stops or sum(len(v) for v in state.get("checks", {}).values()) < len(LIBS) * len(CONDITIONS):
            sys.exit("checks have not all passed: refusing to run retrieval")
        results = {}
        for library in LIBS:
            qs = questions(library)
            for c in CONDITIONS:
                print(f"retrieval {library}/{c}: {len(qs)} questions", flush=True)
                results.setdefault(library, {})[c] = run.retrieval(c, out / library / c, qs)
        (out / "retrieval.json").write_text(json.dumps(results) + "\n")
        state["retrieval_finished_at"] = run.now()
        save()
    if options.only in (None, "analyse"):
        labels = load(BASELINE / "expansion" / "labels.json")
        results = analyse(out, state, expansion, labels, tables)
        stats = unit_stats(state, expansion, state["checks"], tables)
        (out / "results.json").write_text(json.dumps({"questions": results, "units": stats}, indent=1) + "\n")
        print("analysis: done", flush=True)


if __name__ == "__main__":
    main()
