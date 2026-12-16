# Table indexing: implementation plan (revision 3, approved 2026-12-15)

Status: **implemented and accepted; S8 done (journal J-044); uncommitted.** Decisions: `docs/research/knowledge-description/TABLE-DISCOVERABILITY.md`
§1, §1.2 (D1–D11), §1.4 (Q1–Q9, which supersede §1.3, D8's preservation requirement and D10's `table` kind). Journal
J-037 to J-040.

Revision 2 proposed oversized FEUs within the embedding limit, a `table` kind, coverage-based extent, representation
offsets and preserving IDs across re-ingestion. All are withdrawn by §1.4.

## 1. Findings that shape the work

- **Ingestion.** `PARSE → UNITS → EMBED`, each step all-or-nothing (`services/ingestion_service.py`). Today
  `units.build_units` builds FEUs from projected `section` and `body` blocks; every other block, tables included, closes
  the open unit, and no table text is indexed.
- **Tokens.** Only `approximate_tokens` (`ceil(len/4)`) is used, against `unit_token_budget` (512); no unit exceeds it.
  `embedding_max_input_tokens` (2,048) only has to exceed the budget: **there is no safety factor**. Ollama is called with
  `truncate: false`, so an over-limit input fails the document's `EMBED` step. No such failure has been observed; the
  largest observed count for a unit within budget is 1,509 (J-039).
- **Spans.** `[block, start, end, pages]`. Offsets are read only to derive the unit ID (until this work) and to find
  pages; every other consumer uses block IDs (J-040).
- **Kind.** Produced only by the builder; its one behavioural consumer is the toolbox extent rule (`split` → partial).
- **DOCX rows.** Docling's HTML rows equal the canonical `w:tbl`'s top-level `w:tr` rows, row for row, in all 34
  research tables, and nothing but whitespace lies between stored rows (J-040).
- **Docling.** `docling-slim[format-docx]==2.154.0` converts all 14 research DOCX with byte-identical table HTML in an
  isolated environment (158 MB, no torch). **In YADA's environment it does not resolve**: see §4.

## 2. Table FEU construction

Built by a pure function called from `build_units` at each table block, in place (D1): the open text unit is closed
as today, and the table's FEUs follow in canonical order. Text FEUs are unchanged in text, spans and kind.

- **Representation text.** Markdown: the block's stored content (pipe source). DOCX: Docling's `export_to_html` of the
  verified associated table. PDF: the block's stored content.
- **Hierarchy (Q1–Q3)**, every FEU within the estimated budget:
  1. the whole table;
  2. connected rowspan groups (rows connected transitively by `rowspan`);
  3. individual rows;
  4. cell boundaries;
  5. the existing generic splitter.

  Consecutive complete groups or rows are packed into one FEU up to the budget. A group over the budget is divided
  into its rows; a row over the budget into runs of its cells; a cell over the budget by the generic splitter.
  - **DOCX:** a row-group FEU is a `<table><tbody>…</tbody></table>` fragment holding complete `<tr>` rows. Pieces of a
    row need not be valid HTML (Q3).
  - **Markdown:** rows are lines; the header line and the delimiter line form one unit, kept together (D4 baseline);
    cells are delimited by unescaped `|`.
  - **PDF:** the whole content, or the existing generic splitter (D2).
- **Spans (Q4)** are offsets into the block's **stored content**, at row level: a row-group FEU spans its first to last
  row; a piece of a row spans that row. PDF pieces span their character ranges. DOCX offsets are those of the
  corresponding `w:tr` elements (row *n* of the HTML is the *n*th top-level `w:tr`).
- **Identity (Q4).** Every FEU, text or table, gets `new_id()`. Several FEUs may share a span.
- **Kind (Q6).** `block` for a whole table, `split` for a portion. Knowledge type is the block's type.
- **Outcomes.** A table whose content is unavailable, whose DOCX conversion fails or whose association is unverified
  is not indexed; the canonical block stays, the outcome is reported, and the document still ingests (D6).

## 3. Stages

| Stage | Content | Status |
|---|---|---|
| **S0. Preconditions** | Docling verified in isolation (Q7); re-ingestion implications documented (§5). | Done |
| **S1. Representations** | `yada.tables`: per format, the representation text, its rows and cells, and their stored-content offsets. Markdown and PDF need no new dependency. DOCX: a Docling adapter converting the stored original once per document. | Done |
| **S2. DOCX association** | Docling's top-level body tables match the canonical table blocks in count; per pair, rows, grid columns and every cell's normalised text at its grid position. Unverified tables are not indexed. | Done: 34 of 34 research tables verified |
| **S3. Table FEU builder and identity** | §2 as a pure function in `units.py`, reusing `_Builder`'s splitter and the configured counter and budget. FEU IDs from `new_id()` for all FEUs. `RULES_VERSION` "0.2". | Done |
| **S4. Header repetition evaluation (Q8, Q9)** | Research, after S3: eligible table and question counts first, for review; then the paired evaluation. | Done: `eval/experiments/table-indexing/FINDINGS.md`; production unchanged |
| **S5. Ingestion integration** | `UnitService.build` supplies representations to `build_units`. `UnitConfig` records representation strategy and converter version. One new document event records per-table outcomes. | Done |
| **S6. Search and tools** | No change: FTS5 indexes FEU text, markup included (D11); extent keeps the kind rule; read tools show the canonical block. Tests confirm table hits resolve to the table block. | Done (no code change) |
| **S7. Corpus acceptance** | Ingest the evaluation corpus into a scratch library: tables indexed or reported with reasons; FEUs per tier; tokens by the configured counter and by the model; conversion time. | Done: 42 documents, 114 tables, zero refusals |
| **S8. Real Library** | Re-ingest only after S7 is reviewed and separately approved, with a backup. | Done 2026-12-16: 4 documents ready, 1 table indexed, text FEUs unchanged (J-044) |

## 4. Docling in YADA's environment

`typer>=0.27.3`, `docling-slim[format-docx]==2.154.0`, `docling-core==2.108.0` (§1.5 of the decision record; J-042,
J-043). 34 of 34 research tables byte-identical in YADA's environment; `eval/experiments/docling-docx/regression.py`
re-checks this before any upgrade.

## 5. Re-ingestion implications (Q5)

- Re-ingestion parses again: documents re-uploaded or restarted get new block IDs (`new_id`), and every FEU gets a new
  ID. With random FEU IDs, even rebuilding units from unchanged blocks gives new FEU IDs.
- Existing sessions' passage keys, citations, retrieved-unit records and reading-coverage notes may name blocks or
  FEUs that no longer exist. In the code, such a source is shown as unavailable and such coverage as unmeasured
  (`agent/conversation.py`, `agent/details.py`); nothing reconciles them. This is accepted.
- No migration, reconciliation, compatibility or regeneration machinery is added.

## 6. Exceptional cases

- **DOCX:** tables Docling outputs without canonical blocks (text boxes, headers, footers, notes), nested tables,
  tracked changes and content controls, header-only tables, conversion failures: unverified or failed, reported.
- **Markdown:** escaped pipes (not delimiters); a header-only table; a single cell over the budget.
- **PDF:** content unavailable; tables over the budget (generic splitter).
- **All:** an empty representation; a document whose every table fails still ingests its text.

## 7. Tests and acceptance

- Unit: Markdown rows, cells, escaped pipes; DOCX HTML rows, rowspan groups and cell runs; every tier; spans in stored
  content; random, unique IDs; kinds; no content lost (pieces together reproduce the representation, apart from
  whitespace at cuts); text FEUs unchanged apart from IDs.
- Integration: ingesting Markdown, PDF and DOCX fixtures stores table FEUs in canonical order, indexed and embedded;
  hits resolve to the table block; outcomes recorded; `UnitConfig` provenance.
- Acceptance (S7): every corpus table indexed or reported with a reason; nothing truncated; zero embedding refusals.

## 8. Out of scope

Generated descriptors; header inference; caption enrichment; multi-page reconstruction; new analyser tools; parser
changes; a separate lexical representation; a `table_representations` table; coverage columns; migration or
regeneration machinery; **embedding context overflow**, a separate general ingestion concern (an FEU within the
estimated budget whose text averages more than about one model token per character would be refused).

## 9. After acceptance (2026-12-16)

- Regression of the main evaluation (local): no regression attributable to table indexing
  (`eval/corpus/benchmark/evaluations/regression-2026-12-16/REPORT.md`).
- Table retrieval baseline: `eval/experiments/table-indexing/FINDINGS.md`.
- Regression of the main evaluation (frontier, paid; run 2026-12-16, billed $4.92): no regression attributable to
  table indexing (same report).
- Awaiting approval, for a later milestone: the table investigation baseline (`eval/experiments/table-indexing/PROPOSALS.md` A).
- Deferred: expanding the main evaluation suite with table questions, after the baselines are reviewed.

## 10. Milestone 1 closed (approved 2026-12-16)

Milestone 1 (table discoverability) is complete against this plan and closed: S0–S8 done; corpus acceptance (114 of
114 tables indexed, none over `num_ctx`); the real Library re-ingested; the table retrieval baseline of record and its
known limitations (`FINDINGS.md`); no regression attributable to table indexing across the seven evaluated
configurations and 70 investigations (`TABLE-DISCOVERABILITY.md` §1.7, J-045, J-046). Not part of it: the table
investigation runs, retrieval improvements, header repetition in production.
