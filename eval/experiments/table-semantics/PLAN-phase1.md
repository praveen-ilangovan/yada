# Experiment 01, phase 1: generating a semantic description of a table — plan for review

Status: **plan only**. No model has been run for this phase, no production code has changed, and the dataset is
unchanged. `PLAN.md` is the earlier, broader draft; this plan narrows it and supersedes it for phase 1.

## 1. Scope

**Objective.** Determine how to generate a faithful, semantically rich textual description of a table, suitable for
embedding and later semantic discovery: it tells an investigating agent what information the table holds, without the
agent reading the whole table.

**Not the objective.** Answering questions about the table, summarising its findings, or drawing conclusions from its
data.

**Primary question.** What information should a model be given to generate the best semantic description of a table?

**Out of scope for this phase** (observations are recorded in §10, nothing more): embeddings, retrieval, ranking,
table selection, localisation, navigation, question answering, cross-table reasoning, production extraction, a
canonical table schema, migrations, agent tools, UI or CLI changes, end-to-end benchmarks. Nothing here may claim
anything about embedding quality or retrieval effectiveness; those stay unverified until a later experiment.

**Completion criteria** (§7 maps each to the run that answers it):
1. What constitutes a good semantic description.
2. Which input representations produce one.
3. Whether deterministic metadata improves it.
4. How much surrounding context is needed.
5. Whether the whole table must be presented.
6. How the approach behaves as size and complexity grow.
7. Whether model-generated descriptions add meaningful enrichment over deterministic alternatives.

## 2. The three components of a table

| Component | What it is | In this phase |
|---|---|---|
| A. Structural and contextual metadata | Identifiers, caption or label, section hierarchy, page range, source regions, row and column counts, column headers and their hierarchy, header row count, group, subtotal and total rows, footnotes | A controlled **input** to some arms; never the output under test |
| B. Semantic description | Natural language saying what information the table contains | The **output** under test |
| C. Original table content | The authoritative evidence | Unchanged; the reference for judging faithfulness |

These are conceptual attributes, not a production schema.

### Provenance of metadata

Every metadata value used in an input is labelled with one of four statuses, recorded in the run's manifest:

- **observed**: present in what YADA extracts today, as is;
- **derived**: computable deterministically from what YADA extracts today (for example, counting the rows of a
  Markdown pipe table);
- **inferred**: obtainable only by interpretation (a model, a heuristic);
- **unavailable**: not obtainable from today's extraction for that format.

When an arm uses metadata taken from the generator's **ground truth**, because today's extraction cannot provide it,
the manifest says `ground_truth` and the findings report says so wherever that arm is discussed. Ground truth is never
presented as information YADA extracted.

### What today's extraction can provide (from the dataset's 36 documents and `docs/table-extraction-findings.md`)

| Attribute | Markdown | DOCX | PDF |
|---|---|---|---|
| Table identifier, document identifier | observed | observed | observed |
| Caption or label | unavailable as linked: a separate BODY block, adjacent | unavailable as linked: a separate BODY block, adjacent | observed when "Table N"/"Exhibit" is above the table (grouped into its text); misassigned below it (T02: a SECTION heading; T09: in no block) |
| Section hierarchy | observed (block tree) | observed (block tree) | observed (block tree), with T02's caption mistaken for a section |
| Page range | n/a | unavailable (the word processor paginates) | observed per block; a continued table is several unlinked blocks |
| Source regions | observed (line range) | observed (paragraph range) | observed (one box per block) |
| Row and column counts | derived (parse the pipe table) | derived (parse `w:tbl`) | unavailable (flat text) |
| Column headers | derived, one flattened level | derived, with hierarchy (`gridSpan`) | unavailable |
| Header row count | derived (always 1) | derived where `w:tblHeader` marks them, otherwise inferred | unavailable |
| Group, subtotal and total rows | inferred | inferred | unavailable |
| Merged cells | unavailable (no syntax) | derived (`gridSpan`, `vMerge`) | unavailable |
| Footnotes | unavailable as linked: separate blocks | unavailable as linked: separate blocks | unavailable: dropped from the tree in 9 of 10 tables |

## 3. What a good description is: the rubric

A description is judged against a per-table **rubric** of semantic targets, grouped by the aspects in the brief.
Targets say what information is available, not what the data shows.

| Aspect | Example target (T02) |
|---|---|
| Subject matter | Spring water-quality readings at river monitoring stations |
| Entities | Each row is one monitoring station (WQ-01 to WQ-14), in one of three catchments |
| Attributes and measurements | pH, dissolved oxygen, turbidity, nitrate, water temperature |
| Relationships between dimensions | Readings per station; stations grouped by catchment |
| Temporal and geographic coverage | April 2026, one sampling round; catchments Ash Brook, Calder Fen, Morrow Water |
| Units and conventions | mg/L, NTU, mg/L as N, °C, pH units |
| Categories and terminology | The three catchment names; "monitoring station"; "sampling round" |
| Scope, exclusions, qualifications | WQ-07 not sampled (closed for bank repairs); source: Riverwatch spring round |
| Special values and notation | ">400" means above the probe's range; blank row means not sampled |
| Structural meaning (where it affects meaning) | — (T02 has none); T05: a cell spanning all stops means one Sunday service for every stop |

**Scoring rules**, as the brief requires:
- **Rewarded:** each target conveyed (full credit) or partly conveyed (half), with accuracy.
- **Neither rewarded nor penalised:** omitting individual values; mentioning a value correctly.
- **Not rewarded, and flagged as interpretation:** aggregates, rankings, extremes, trends, comparisons and
  conclusions, whether right or wrong. Wrong ones also count as contradicted claims.
- **Penalised:** unsupported claims (not in the source), contradicted claims, and claiming what an absence target says
  the table lacks.
- **Enrichment:** words a description uses that are not in the source (synonyms, broader terms, domain vocabulary) are
  classified as faithful (follows from the content) or unsupported. This is what criterion 7 needs: deterministic
  baselines can only use the source's own words.

**Built from the existing inventories, as an overlay** (a new `rubric/phase1/<table>.json`; the inventories and
`catalogue.py` stay unchanged). Each existing fact gets a phase-1 role:
- `target`: categories subject, entity, measure, dimension, unit, caption, footnote, context, scope, definition,
  empty_cells, header_hierarchy, merge, structure;
- `neutral`: shape (row and column counts are metadata, not description), total (values);
- `interpretation`: extreme, trend, comparison, aggregate, derived, derived_total, count, context_join;
- `absence`: absent.

Then targets the inventories lack are added by hand for the run's tables: temporal coverage, geographic coverage,
category terminology, and any special value not already covered. **You review the rubric for the run's four tables
before anything runs.**

## 4. Variables

Each run varies one thing and holds the rest constant.

| Variable | Run 1 | Later runs |
|---|---|---|
| Input representation of the table | **varied** (9 inputs) | the best 2–3 carried forward |
| Structural metadata | varied as part of the inputs (3 combinations) | — |
| Context (caption, notes, headings, prose) | **constant**: all of it | Run 2 varies it alone |
| Table size | **constant**: whole table | Run 3 varies it alone |
| Model | **constant** | Run 4 adds models |
| Prompt and generation settings | **constant** | — |
| Tables | **4** | Run 4: all 12; Run 5: larger generated ones |

## 5. Run 1: the smallest useful experiment

### Tables (4 of the 12)

| Table | Why |
|---|---|
| T02 water quality | Units in headers, notes on cells, a row empty because not sampled, a censored value, caption below (misassigned by PDF extraction) |
| T03 heat pumps by quarter | Two header levels (year > quarter); the unit is only in the caption; a provisional-figures note on a header |
| T05 timetable | No caption; body cells spanning rows and columns carry meaning (Sunday service, Saturday closure); columns are journeys |
| T09 groundwater assay | Large (180 rows, 4 PDF pages); long format with units in a column; flags defined only in notes; header not repeated; caption and notes lost by PDF extraction |

Together they cover header hierarchy, merged cells, units in three places, notes and special values, a missing
caption, and one large multi-page table, while staying cheap.

### Inputs (the table body varies; the context block is identical in every arm)

| # | Input | Source | Provenance | Tokens T02 / T03 / T05 / T09 |
|---|---|---|---|---|
| I1 | Raw extracted text | `yada_pdf`: YADA's PDF table text today | observed | 161 / 126 / 121 / 1,846 |
| I2 | Markdown | `yada_md`: YADA's Markdown table today (pipe source) | observed | 226 / 158 / 172 / 2,550 |
| I3 | HTML | `html.bare`: lossless grid with spans and row roles | ground_truth (a control: YADA does not produce it) | 478 / 339 / 319 / 5,380 |
| I4 | Structured JSON | `cell_json.bare`: one object per cell with header and row paths | ground_truth (a control) | 3,980 / 2,784 / 1,970 / 43,826 |
| I5 | Original DOCX XML | `yada_docx`: YADA's DOCX table today | observed | 5,856 / 4,348 / 3,242 / 62,797 |
| I6 | Table image | `page_image`: the PDF page(s), 110 dpi | observed (the rendered document) | about 1.1K per page (T09: 4 pages) |
| I7 | Image + raw text | I6 + I1 | observed | I6 + I1 |
| I8 | Image + deterministic structure | I6 + the structure block | structure: ground_truth | I6 + about 150–400 |
| I9 | Raw text + deterministic structure | I1 + the structure block | structure: ground_truth | I1 + about 150–400 |

**The structure block** (new, small, built from the logical table and marked `ground_truth`): row count, column count,
header row count, each column's full header path, the group, subtotal and total rows by label, and merged cells (text
and what they cover). No units, roles or interpretation: those are for the model to describe. For Markdown and DOCX
most of it is *derivable* from today's extraction (§2); for PDF it is *unavailable*, which is why it is ground truth
here. Run 1 asks whether such metadata helps at all; where it should come from is a later question.

**The context block, held constant:** section heading, caption, notes (with markers), and the paragraphs before and
after the table, labelled plainly ("Caption:", "Notes:", ...). It is taken from the generated documents' ground truth
and marked so in the manifest, because today's extraction does not link these to the table (and drops PDF notes).
T05 has no caption; its block says "Caption: none".

### Deterministic baselines (no model)

- B1: caption alone (T05: empty);
- B2: caption and column headers (full paths);
- B3: caption, column headers and notes.

They are scored with the same rubric. They are comparison baselines only, not a proposed design.

### Model and settings

- **`qwen3.6:35b-a3b`**, local (Ollama), installed. It reads images (all nine inputs need one model), has a 262K
  window (I5 for T09 is about 63K tokens), and ran 7–20 s per small table in the smoke test. Free.
- Temperature 0, seed 0, thinking off, `num_ctx` 131,072, no system prompt, one user message.
- **Stability check:** T02 and T09 × all 9 inputs, 3 more runs at temperature 0.3, to see how much a description
  varies by chance before reading differences between inputs.

### The generation prompt (new: `prompts/describe-v2.md`; the old prompt asked for figures and trends)

```text
You will be given a table from a document, together with the text that accompanies it in the document.
Write a description of the information this table contains, for someone who will use your description to
decide whether the table is relevant to their question, without seeing the table.

Describe, as far as the input supports:
- what the table is about, and what one row and one column represent;
- the attributes or measurements recorded, and how the table's dimensions relate to each other;
- the period and places covered;
- the units and measurement conventions;
- the categories, groups and terms the table uses, by name;
- what is included, excluded or qualified (for example by notes);
- what special values, symbols, markers and blank cells mean;
- how the table is organised, where that affects what it means (header levels, groups, subtotals and
  totals, merged cells, a table that continues across pages).

Rules:
- Describe what information is available, not what the data shows: do not report individual values,
  rankings, totals, trends or conclusions, except where a value defines the table's scope (such as a
  period or a threshold stated in a note).
- State only what the input supports. If something a reader would expect (a unit, a period, a place) is
  not stated, say that it is not stated.
- You may use common synonyms and broader terms for the subject where they follow from the content;
  do not add facts.
- Do not describe the input's format (markup, XML, JSON, image), only the table.
- Write plain prose, as long as the table needs and no longer.

{{CONTEXT}}

{{TABLE_LABEL}}
{{TABLE}}
```

No length limit, as the brief asks: length is measured, not imposed. Whether to forbid values outright is itself a
choice; this prompt forbids findings and allows scope-defining values.

### Evaluation

| Measure | How | Instrument |
|---|---|---|
| Semantic coverage | Each rubric target: conveyed, partial, missing, contradicted; coverage = (conveyed + 0.5 × partial) / targets, overall and per aspect | Judge, verified on a human sample |
| Factual faithfulness | Every claim in the description classified as supported, unsupported or contradicted against the full table (`html.ctx`); faithfulness = supported / all claims | Judge; figures not in the source flagged deterministically |
| Structural meaning | Coverage of the structural targets (hierarchy, merges, long format, groups and totals) | Judge |
| Context and qualifications | Coverage of the scope, note and special-value targets | Judge |
| Unsupported interpretation | Count of interpretation claims (rankings, totals, trends, conclusions), right or wrong; absence targets violated | Judge; the existing deterministic checks for interpretation facts as a cross-check |
| Enrichment | Words not in the source, classified as faithful or unsupported | Judge |
| Length | Words; output tokens | Deterministic |
| Tokens, time, cost | Ollama's `prompt_eval_count`, `eval_count` and durations per call; judge tokens and cost per call | Recorded by the runner |

**Lost in extraction or misunderstood.** Each rubric target lists the information elements it requires; each input's
manifest says which it carries (`carries`, as today). Coverage is reported separately for targets whose information
the input carried and targets it did not. A missing hierarchy target on I1 (flat PDF text) is a loss in extraction; on
I3 (HTML) it is a misunderstanding. Context is constant, so context-dependent targets are always "carried".

**The judge.** `gpt-6.2-sol`, a different family from the generator (so it is not judging its own model's writing).
It sees the full reference table with its context, the rubric and the description, never which input produced it.
Judge prompt: a revised `prompts/judge.md` with the phase-1 categories (targets; interpretation; enrichment).
**Human calibration:** you judge 12 descriptions blind (one per table for three inputs: I1, I3, I6), plus every claim
the judge marks contradicted or unsupported. If the judge and you disagree on more than about 1 in 5 target
verdicts, the judge prompt is revised before results are read.

**Reporting.** No single score. Per table and input: the coverage profile by aspect, faithfulness, interpretation and
enrichment counts, length, tokens and time; then the contrasts below, with the actual descriptions alongside.

### What Run 1 is expected to show

| Contrast | Question it answers | Criterion |
|---|---|---|
| I3 (lossless HTML) vs I1, I2, I5 (today's extractions) | How much today's extraction limits the description, per format | 2 |
| I3 vs I4 | Whether explicit structure (JSON) beats implicit structure (HTML), or verbosity costs | 2 |
| I1 vs I9; I6 vs I8 | Whether deterministic structure improves the description | 3 |
| I6 vs I1, I7 | Whether an image recovers what PDF text loses, and whether text alongside helps | 2 |
| All LLM inputs vs B1–B3 | Whether a model adds coverage and faithful enrichment over deterministic text | 7 (first evidence) |
| T09 across inputs | How a large, multi-page table fares, and what the 63K-token DOCX input costs | 6 (first evidence) |
| Coverage against length; the human sample | What a good description contains; whether the rubric captures it | 1 |

What it cannot show: how much context is needed (held constant), whether the whole table is needed (whole tables
only), whether results hold for other models or the other 8 tables.

### Estimated execution

| Item | Count | Tokens (in / out) | Time | Cost |
|---|---|---|---|---|
| Generation, primary | 36 | about 0.19M / 25K | 20–30 min | $0 (local) |
| Generation, stability | 54 | about 0.48M / 38K (T09's DOCX input is most of it) | 45–60 min | $0 |
| Baselines | 12 | — | seconds | $0 |
| Judge (`gpt-6.2-sol`) | 102 | about 0.49M / 0.15M (T09's reference table is 5.5K tokens) | about 40 min sequential | about $2.50 (up to about $4 with reasoning tokens) |
| Human calibration | 12 descriptions + flagged claims | — | about 1 hour | — |
| **Total** | | | **about 2–2.5 h machine time** | **about $2.50–4** |

Prices from `run-006-prices.json` (`gpt-6.2-sol`: $2.00 in, $10.00 out per million). Tokens estimated as characters / 4
until the runner records real counts.

### What has to be built first (experiment code only, after approval)

All under `eval/experiments/table-semantics/`; nothing in `src/`, `app/` or the dataset:
- `prompts/describe-v2.md` (above) and a revised judge prompt;
- `rubric/phase1/` for the four tables, from the inventories plus the added targets, for your review;
- the structure block and context block builders, and the three combined inputs (I7–I9), each with a manifest
  recording provenance;
- the runner: several images plus text in one message, the context block, and real token counts and timings recorded
  per call (it refuses non-local URLs today; a separate, explicit judge step calls the hosted judge);
- a phase-1 scorer that aggregates judge verdicts, the deterministic checks and the measurements.

## 6. After Run 1

Each run is reviewed before the next is designed in detail.

| Run | Varies | Holds constant | Answers |
|---|---|---|---|
| 2 · Context | None; caption; caption + notes; + section heading; + surrounding prose | The best 2 inputs from Run 1; same 4 tables (+ T06 "Exhibit C", T11 unit only in the caption) | 4 |
| 3 · Size | Full; headers only; headers + first rows; first and last rows; a row sample; a column profile; bounded combinations | The best input and context; T08, T09, plus larger generated variants of them | 5, 6 |
| 4 · Breadth | Model (a second local, `gpt-oss:20b` or `gemma4:31b`, and one hosted); all 12 tables | The chosen input, context and size strategy | 2, 7 (generality) |
| 5 · Scale and complexity | Generated tables towards 1,000 rows and 100 columns, deeper headers, sparsity | The chosen configuration; bounded strategies only | 6 |

Then the findings report: what a good description is, which inputs produce it, with the descriptions themselves.

## 7. Completion criteria and runs

| Criterion | Evidence from |
|---|---|
| 1. What a good description is | Run 1 (rubric and human calibration), refined in every run |
| 2. Which inputs produce it | Run 1; Run 4 for generality |
| 3. Whether deterministic metadata helps | Run 1 |
| 4. How much context is needed | Run 2 |
| 5. Whether the whole table is needed | Run 3 |
| 6. Behaviour with size and complexity | Runs 1 (T09), 3 and 5 |
| 7. Model enrichment over deterministic alternatives | Run 1 (first evidence), Run 4 |

## 8. Threats to validity

- **One model in Run 1.** Results may be Qwen's; Run 4 checks.
- **Ground-truth inputs** (I3, I4, the structure and context blocks) show what is possible with perfect extraction,
  not what YADA achieves; they are labelled as such throughout.
- **The judge.** It shares no family with the generator, and is checked against your verdicts; it can still miss
  subtle unsupported claims.
- **The rubric** is written by us; a description can be useful in ways it does not list. The human review reads the
  descriptions, not only the verdicts.
- **Synthetic tables** with invented names: models cannot lean on world knowledge, which suits faithfulness and
  understates enrichment.
- **Prompt sensitivity** (seen in the smoke test): the prompt is fixed for the whole phase unless a run shows it must
  change, and then the change is a run of its own.

## 9. What is reused

- The 12 tables, their 36 documents, and the existing inputs (`yada_*`, `html.*`, `cell_json.*`, `page_image`) with
  their manifests: unchanged.
- The inventories, as the basis of the rubric overlay: unchanged.
- `run_pilot.py`'s local-only Ollama runner, extended; `score.py`'s availability split, reused.
- The smoke run of 10 December stays as it is: it used the old prompt and is not evidence for this phase.

## 10. Observations for later phases (recorded, not pursued)

- Tables are in neither search today; any use of these descriptions for embedding is a later experiment.
- PDF extraction drops notes and misplaces captions below tables; a continued table is several unlinked blocks.
- DOCX tables reach the agent as XML at 10–30 times the size of other inputs.
- Where the structure block's attributes should come from (derived per format, inferred, or a structure model) is a
  production question for after this phase.
