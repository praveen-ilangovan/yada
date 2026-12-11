# Experiment 01: Table Semantic Understanding

**Question:** what information does a model need to write an accurate, semantically rich description of a table?

This folder prepares the experiment. It contains:
- a synthetic, deterministic dataset of 12 logical tables, each rendered as Markdown, DOCX and PDF;
- a ground-truth semantic inventory per table;
- 20-21 candidate model inputs per table;
- a local-only runner, a deterministic scorer, and the plan (`PLAN.md`: representations, model shortlist, pilot
  matrix, prompt, scoring, cost).

**No hosted model has been called.**

It is independent of production ingestion and of the benchmark. Nothing under `src/`, `app/`, the rest of `eval/`,
the benchmark data or the Library is touched. YADA's parsers are only *used* (read-only), to record what YADA extracts
today. The candidate representations are **experimental inputs, not proposals** for a canonical table representation,
embeddings, retrieval or tools.

## 1. Regenerate

From the repository root:

```sh
uv run python eval/experiments/table-semantics/generate.py            # everything (about 25 s)
uv run python eval/experiments/table-semantics/generate.py --no-yada  # without YADA's parsers (no yada_* inputs)
```

- **Deterministic:** seed `20261210` (`--seed`). Two runs give byte-identical output; `dataset/SHA256SUMS` lists all
  335 files (checked on 2026-12-10).
- **No new dependencies:**
  - DOCX is written as raw OOXML with the standard library.
  - PDF is drawn with PyMuPDF (already a dependency) and its base-14 Helvetica. That font is Latin-1 only, so the
    dataset uses no other characters: an em dash renders as "·".
  - The `yada_*` inputs need the `layout` extra and the PP-DocLayoutV3 weights already in `~/.local/share/yada/models`.
    They are loaded locally, never downloaded (`PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK` is set by YADA).
- **Optional schema check:** ephemeral, not added to the project:
  `uv run --with jsonschema python -c "..."` validates every inventory against `schema/inventory.schema.json` (all
  12 pass).

Pilot tools (local Ollama only; the runner refuses non-localhost URLs):

```sh
uv run python eval/experiments/table-semantics/run_pilot.py --model qwen3.6:35b-a3b --think false \
    --tables t03_hierarchical_quarters --reps yada_pdf html.cap page_image --run my-run
uv run python eval/experiments/table-semantics/score.py --run my-run
```

The Python here passes `ruff check` and `ruff format --check`. `mypy` covers only `src` and `tests`.

## 2. Layout

| Path | What |
|---|---|
| `model.py` | The logical table (cells with spans, row roles, columns with units, notes, context) and grid expansion |
| `catalogue.py` | The 12 table builders: synthetic data from the seed, plus table-specific facts computed from the same values |
| `render_markdown.py`, `render_docx.py`, `render_pdf.py` | The three renderers |
| `inventory.py`, `schema/inventory.schema.json` | Ground-truth inventories (generic facts + builder facts) and their schema |
| `representations.py`, `yada_current.py` | Candidate inputs; YADA's current extraction (real parsers and content readers, read-only) |
| `generate.py` | Builds everything into `dataset/` and checks the pattern claims the facts make (trends, gradients) |
| `prompts/describe.md`, `prompts/judge.md` | The description prompt and the judge prompt |
| `run_pilot.py`, `score.py` | Local-only runner; deterministic scorer |
| `dataset/documents/{md,docx,pdf}/` | 12 documents per format (36 in all) |
| `dataset/tables/`, `dataset/inventories/` | Each logical table as JSON (the source of truth), and its inventory |
| `dataset/representations/<table>/` | Every input, `manifest.json` (what each carries, size), `yada_blocks.json` (YADA's full block tree per format), `page_image.p<N>.png` |
| `dataset/dataset.json` | The inventory of the dataset (one row per table) |
| `runs/smoke-2026-12-10/` | The local smoke test (10 descriptions) and its `scores.json` |

## 3. Dataset inventory

12 logical tables × 3 formats = 36 documents. Each document has a heading, context before and after the table, the
table, and its caption and notes where it has them. All content is invented: places, codes, roles and figures.

| Table | Rows × cols | Header levels | Structure stressed | PDF pages |
|---|---|---|---|---|
| `t01_seed_bank_tiny` | 4 (+total) × 4 | 1 | tiny; simple header; total row; not-applicable empty cell | 1 |
| `t02_water_quality_units_notes` | 14 × 7 | 1 | units in headers; note markers on cells; empty row explained by a note; censored value (`>400`); **caption below**; source line | 1 |
| `t03_hierarchical_quarters` | 6 × 10 | 2 | year > quarter header (column spans); row-spanning headers; **unit only in caption**; note marker on a header cell | 1 |
| `t04_budget_groups_subtotals` | 14 (+9) × 5 | 1 | row-group header rows; subtotals; grand total; negative values; units in headers and caption | 1 |
| `t05_timetable_merged_nocaption` | 6 × 8 | 2 | **no caption** (described only in the text); body column span; full-height row span; columns are entities (journeys) | 1 |
| `t06_risk_register_freetext` | 7 × 7 | 1 | free-text cells; **non-"Table N" label** ("Exhibit C"); scale defined in a note; composite values ("20 (High)") | 1 |
| `t07_wide_monthly_pm25` | 10 × 17 | 2 | **wide**; landscape page; group headers; seasonal pattern; missing value with a note | 1 |
| `t08_large_maintenance_repeated_header` | 260 (+total) × 8 | 1 | **large; multi-page; header repeated** (PDF on each page, DOCX `w:tblHeader`); aggregation needed | 6 |
| `t09_large_assay_no_repeated_header` | 180 × 7 | 1 | **large; multi-page; header not repeated**; long format; units in a column; flags explained in notes; caption below | 4 |
| `t10_survey_three_level_header` | 6 (+total) × 9 | 3 | **three header levels**; row-spanning stub; column span in the total row; percentages summing to 100 | 1 |
| `t11_energy_time_series` | 6 (+total) × 9 | 1 | years across columns; trends and a crossover; `0` vs `-`; unit only in caption | 1 |
| `t12_sparse_compatibility_matrix` | 10 × 9 | 2 | sparse matrix; blank cells that mean "not tested"; categorical values | 1 |

**Coverage by structure:**
- **Size:** tiny 1 (T01); medium 8; large 2 (T08, T09; 180-260 rows, 4-6 PDF pages); wide 1 (T07, 17 columns).
- **Header levels:** hierarchical headers in 5 tables (T03, T05, T07, T12 at 2 levels; T10 at 3).
- **Merges:** body merges in 3 tables (T05, T10, T04's group rows).
- **Totals and subtotals:** total rows in 5 tables (T01, T04, T08, T10, T11), subtotals in 1 (T04).
- **Captions:** above in 9, below in 2, none in 1.
- **Notes:** in 10 tables.
- **Empty cells:** with a meaning in 6 tables.

**Markdown limits:** GFM has no merges and one header row. Where a structure cannot be expressed, the table's
`markdown_losses` (in its inventory) says how it was flattened (T03, T04, T05, T07, T10, T12). Markdown has no
caption or note syntax: both are ordinary paragraphs.

**DOCX notes** are paragraphs under the table (style `TableNote`), as in most reports, not Word footnotes. DOCX page
breaks depend on the word processor. The files were not opened in Word or LibreOffice (neither is installed); YADA's
DOCX parser reads all 12.

**Inventories:**
- 181 facts, 13-17 per table: 119 core, 12 "absent" (must not be claimed).
- By source: 129 from the cells, 14 caption, 13 footnotes, 13 context, 12 derived.
- 103 facts carry a deterministic check.
- Every fact lists the information elements it `requires`.

**Representations per table:** `yada_md`, `yada_docx`, `yada_pdf` (+ `yada_pdf.first_block` for T08/T09),
`plain_rows`, `{markdown,html,cell_json,records}.{bare,cap,ctx}`, `html.cap.head_tail`, `html.cap.sample`,
`profile.cap`, and `page_image`. That is 20-21 per table, 335 dataset files in all (see `PLAN.md` §2).

## 4. What YADA extracts today (observed on this dataset)

Run with the real parsers and content readers. These observations confirm, and in places sharpen,
`docs/table-extraction-findings.md`:

- **Markdown:** one TABLE block per table, holding the pipe source. The caption and notes are separate BODY blocks.
- **DOCX:** one TABLE block, holding the raw `<w:tbl>` XML: about 1.5K tokens (T01) to about 111K (T08). The caption
  and notes are separate BODY blocks.
- **PDF captions:**
  - Above the table and starting "Table N": grouped into the table text (8 tables). "Exhibit C" was grouped too (T06).
  - T02's caption below the table became a **SECTION heading**, with the notes and closing text as its body.
  - T09's caption below the table, both its notes and the closing paragraph are **in no block at all**.
- **PDF notes:** dropped from the tree in 9 of the 10 tables that have them (all but T02). The findings had marked
  this as inferred; it is now observed.
- **PDF continued tables:** one TABLE block per page (T08: 6, T09: 4). T09's pages 2-4 have no header. T09's first
  block starts with the context paragraph that preceded the table.
- **PDF structure:**
  - Merges: T05's Sunday cell (spanning six rows) is spliced into the first row's line, followed by the next row.
  - Header levels: T03's year headers sit on one line and its quarters on the next, with nothing tying them together.
  - Empty cells: they vanish (T02's WQ-07 row is "WQ-07 a Calder Fen").

## 5. Assumptions

1. No earlier written specification exists, so the brief is the specification.
2. One table per document, with a little surrounding text, isolates the table. Multi-table documents and tables inside
   lists or text boxes are out of scope for this pilot.
3. Synthetic content stands in for real documents. Real-corpus tables (for example `acts1901`, `docx/document-006`)
   could be a later validation set.
4. "What YADA extracts today" is the content the agent's reading tools receive for the TABLE block(s). It does not
   include search results: tables are not indexed.
5. A "description" is free prose from one prompt. Structured output, the agent's tools and multi-turn use are out of
   scope.
6. Token sizes are estimated as characters / 4. Hosted prices come from the repository (OpenAI) or are marked
   unverified (Vertex).
7. Ground truth is defined by the generator. "Notable facts" were chosen by the author; the review may add or demote
   some.
8. The PDF is drawn by PyMuPDF, not by a word processor, so its layout is cleaner than many real PDFs.

## 6. Open decisions for review

1. **Vertex access:** there is no Vertex profile, provider or credential name in `.env`. Should the pilot include it,
   via its OpenAI-compatible endpoint with `openai_compatible`, or through a direct call in this runner only? And with
   which current model names and prices?
2. **Hosted vision:** confirm whether `gpt-6.2-sol` and `gpt-6-luna` accept images. If they do not, the page-image arm
   is local and Vertex only.
3. **Pilot size:** all 12 tables × 11 inputs × 4 models (about $22-25 hosted, mostly judging)? Or a smaller first
   stage? And should the optional Pro-tier and `gemma4:31b` stage run?
4. **Judge:** which hosted model is the primary judge, and is a second-provider judge on 25% enough? Is κ ≥ 0.6 against
   the human sample the bar?
5. **Human review:** who does it, and how many descriptions (about 40 proposed)? Should the user write the planted-error
   calibration descriptions?
6. **Inventory review:** are the "core" vs "detail" choices and the absent-polarity facts right? Facts are cheap to
   change in `catalogue.py`.
7. **Oversized inputs:** should `yada_docx` and `cell_json` for T08/T09, which exceed a 32K window, be run at each
   model's full window, or recorded as "does not fit"?
8. **Generated files in git:** should the 8 MB `dataset/` and `runs/` be committed, or only the generator (with
   `SHA256SUMS`), regenerating on demand?
9. **Real-document arm:** add a small validation set from the existing corpus after the pilot?
