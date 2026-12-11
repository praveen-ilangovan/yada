# Experiment 01: Table Semantic Understanding — experimental plan (draft for review)

**Research question.** What information does a model require to generate an accurate, semantically rich description of
a table?

**Approach.** Hold the table and the prompt fixed, and vary what the model is given about the table (its
*representation*). Score each description against a ground-truth inventory of what it should say. Each representation
declares which information elements it carries, and each inventory fact declares which elements it needs. So the
results can be read as "given element X, the model recovers facts that need X" (or does not). Models vary too, so
that the effect of the information can be separated from the effect of model capability.

Status: preparation only. The dataset, inventories, representations, the local runner and the deterministic scorer
exist. No hosted model has been called. One local smoke test was run (below).

---

## 1. Information elements

| Element | Meaning |
|---|---|
| `cells` | the cell values |
| `column_headers` | the leaf column headers, with any units written in them |
| `header_hierarchy` | the spanning parent headers above the leaf headers |
| `spans` | merged body cells (row and column spans) and what they cover |
| `row_structure` | row roles (group headers, subtotals, totals) and stub columns |
| `caption` | the caption or label (for example "Table 3", "Exhibit C") |
| `footnotes` | notes, the meaning of note markers, and the source line |
| `context` | the surrounding text: heading, paragraphs before and after |
| `all_rows` | every body row (needed for facts computed over the whole table) |

Representations mark each element `yes`, `partial` (present but not marked as such: e.g. a spanned value written once
in plain text) or `no`. Facts list the elements they `require`.

## 2. Candidate input representations

**These are experimental inputs, not proposals for YADA's production table representation.** All are generated for
every table, under `dataset/representations/<table>/`, and listed with their `carries` in `manifest.json`.

| id | What it is | Carries | Loses |
|---|---|---|---|
| `yada_md` | What YADA gives the agent today for the Markdown file: the GFM pipe-table source lines (real parser and content reader) | cells, leaf headers; header levels only as flattened text | caption, notes, context (separate body blocks); merges cannot be expressed |
| `yada_docx` | What YADA gives today for the DOCX file: the raw `<w:tbl>` XML (real parser and content reader) | everything in the grid, merges (`gridSpan`/`vMerge`), header rows, note markers | caption, notes, context (separate blocks); 10-30x the tokens of the other inputs (111K for T08) |
| `yada_pdf` | What YADA gives today for the PDF: the flat text of every TABLE block (real PDF parser with PP-DocLayoutV3, real content reader), one block per page | cell text in reading order; the caption when it was grouped | column alignment, header hierarchy, spans, empty cells; notes usually dropped (see README §4) |
| `yada_pdf.first_block` | Only the first TABLE block of a continued table (T08, T09) | the first page | the other pages |
| `plain_rows` | Cell text, tab-separated, header rows first | cells, headers as rows | spans and row roles unmarked; no caption or notes |
| `markdown.{bare,cap,ctx}` | GFM grid, header levels joined into one row, spanned text written once | cells, flattened header paths | merges, real header levels |
| `html.{bare,cap,ctx}` | HTML grid: `thead`/`tbody`, `th scope`, `colspan`/`rowspan`, row-role classes | all grid structure | nothing in the grid |
| `cell_json.{bare,cap,ctx}` | One JSON object per cell: position, spans, kind, parsed value, header path, row path | all grid structure, explicit header paths | verbose (8-9x HTML) |
| `records.{bare,cap,ctx}` | One line per row: `row path: header path = value; ...`, spanned values repeated into each covered row | explicit header paths per value | the span itself (repeated values look like ordinary values) |
| `html.cap.head_tail` | First 20 and last 5 data rows, plus group and total rows and the row count | structure, caption, notes | the middle rows (large tables only) |
| `html.cap.sample` | 30 evenly spaced data rows, plus group and total rows and the row count | structure, caption, notes | most rows (large tables only) |
| `profile.cap` | Column profiles over all rows (type, min, max, mean, sum, top values) and the first 5 rows | aggregates over every row | individual extremes' row identity, order, trends |
| `page_image` | The PDF page(s) the table is on, as PNG at 110 dpi (vision models only) | everything visible: layout, merges, caption and notes when on the same page | context on other pages; relies on the model's OCR |

Context levels: `bare` is the table only; `cap` adds the caption and notes (as text, labelled); `ctx` adds the section
heading and the paragraphs before and after. For tables with 30 data rows or fewer, `head_tail` and `sample` are the
same as `html.cap` (`same_as` in the manifest) and are not run.

How this ties to the question:
- **Structure** (yada_pdf → plain_rows → markdown → html / cell_json / records): does marking header levels, spans and
  row roles change what the model gets right, and is explicit structure (cell_json, records) better than implicit
  structure (HTML)?
- **Accompanying text** (bare → cap → ctx): how much of a rich description comes from the caption, notes and context
  rather than the cells? Facts with `source` caption, footnotes or context can only be recovered with them.
- **Completeness** (full → head_tail / sample / profile): which facts survive when a large table is cut, and does a
  computed profile substitute for the rows?
- **Modality** (text → page image): is the rendered page an adequate input for vision models, especially where text
  extraction loses structure (PDF)?
- **Today's baseline** (yada_*): how far YADA's current extraction is from the best input, per format.

## 3. Model shortlist

Verified on 2026-12-10 unless marked. "Context" is the model's window as served (local) or documented; "operating" is
the window YADA's profiles use.

### Local (Ollama 0.34.3 on the M4 Max, 64 GB; all installed)

| Model | Why | Context | Vision | Cost |
|---|---|---|---|---|
| `gpt-oss:20b` | YADA's historical default and benchmark baseline | 131,072 native; profile operates at 32,768 | **no** | free; about 6-7 s per small table (smoke test) |
| `qwen3.6:35b-a3b` | Fast MoE, strong in the v0.1 evaluation | 262,144 | **yes** (`ollama show`) | free; 7-20 s per small table (smoke test) |
| `gemma4:31b` | Dense, multimodal; YADA's curator model | 262,144 | **yes** (`ollama show`) | free; slower than Qwen (not measured here) |
| `qwen3.8:27b` | Best local model in run-006 (0.85); dense vision-language | 262,144 | **yes** (`ollama show`) | free; not measured here |

### OpenAI (profiles exist in `config/models/`; key name `YADA_LLM_API_KEY` in `.env`)

Prices are the list prices recorded in `eval/corpus/benchmark/results/run-006-prices.json` (read 2026-11-26, USD per
1M tokens, short-context tier). **Vision support of these models is not verified here.**

| Model | Why | Context | Price in / out | Vision |
|---|---|---|---|---|
| `gpt-6.2-sol` | Strong reasoning model; 0.87 in run-006 | 1.05M documented; profiles at 262K | $2.00 / $10.00 | *unverified* |
| `gpt-6-luna` (reasoning none) | Very cheap floor: does a weak model need more structure? | same | $0.10 / $0.50 | *unverified* |
| `gpt-6.2-astra` (optional) | Same score as Sol at 4x the price; only if Sol is inconclusive | same | $8.00 / $40.00 | *unverified* |

### Google Vertex AI (not configured in this project: no profile, no provider, no credential name in `.env`)

**Everything in this table is unverified**: model names and prices are as last known to the author (mid-2026) and
must be checked on Vertex AI's model garden and pricing page before use.

| Model | Why | Context | Price in / out | Vision |
|---|---|---|---|---|
| Gemini 3 Pro (or current Pro tier) | Frontier multimodal; strong on documents and images | about 1M | about $2 / $12 (prompts under 200K) | yes |
| Gemini 3 Flash (or current Flash tier) | Cheap multimodal comparison point | about 1M | about $0.50 / $3 | yes |

YADA has no Vertex provider (`src/yada/providers/llm/` has `ollama`, `openai_compatible`, `openai_responses`). Running
Vertex would need either its OpenAI-compatible endpoint through the existing `openai_compatible` provider (to be
checked) or a call made by this experiment's runner only. Either way it is an open decision (README §6).

## 4. Proposed pilot matrix

**Tables:** all 12 (they are small; the two large tables are where the size variants matter).

**Representations per table (11, plus 3 for the two large tables):**
`yada_md`, `yada_docx`, `yada_pdf`, `plain_rows`, `markdown.cap`, `html.bare`, `html.cap`, `html.ctx`,
`cell_json.cap`, `records.cap`, `page_image`; and for T08 and T09 also `html.cap.head_tail`, `html.cap.sample`,
`profile.cap` (and `yada_pdf.first_block`).

That is 12 × 11 + 2 × 4 = **140 descriptions per vision model**, 128 for a text-only model.

**Models (pilot):** `gpt-oss:20b`, `qwen3.6:35b-a3b`, `gpt-6.2-sol`, Gemini Flash-tier. Optional second stage: Gemini
Pro-tier and `gemma4:31b`, if the first stage shows model effects worth separating.

**Repeats:** one run of the full matrix at temperature 0, seed 0. Plus 3 repeats of a 4-table × 4-representation
subset (T03, T05, T08, T10 × `yada_pdf`, `markdown.cap`, `html.cap`, `page_image`) on each model, to measure run-to-run
variation. The smoke test already showed it matters: changing one example in the prompt moved Qwen's page-image score on
T01 from 0.86 to 0.57.

**Context-length caveat:** `yada_docx` for T08 (about 111K tokens) and T09 (about 63K) and `cell_json` for T08 (about
79K) do not fit gpt-oss's 32,768-token operating window. Run them at the model's real window (`--num-ctx 131072`) or
record them as "does not fit". Either way, that is itself a result about the representation.

## 5. The description prompt

`prompts/describe.md`: one user message, the same for every representation and model. Only the line that says what
accompanies the table ("with its caption and notes", "with the text around it", "as an image of the page") and the
input itself change. It asks for: subject and purpose; what rows and columns are, with units; organisation (header
levels, merges, groups, totals); notable facts with exact figures; and the meaning of notes and special values. It
also asks the model to say when something is not stated rather than guess, to mark calculations, and not to describe
the markup. Plain prose, 150-400 words. No system prompt; temperature 0; seed 0.

## 6. Scoring methodology

Every description is scored against its table's inventory (`dataset/inventories/<table>.json`; schema
`schema/inventory.schema.json`). 13-17 facts per table, 181 in all (119 core, 12 absent-polarity; 129 from the cells, 14 caption, 13 footnotes, 13 context, 12 derived), each with `category`, `importance` (core or
detail), `polarity` (present, or absent = must not be claimed), `source` (table, caption, footnotes, context, derived)
and `requires`.

**Layer 1: deterministic (`score.py`, implemented, free).**
- **Check pass rate:** 103 facts carry a machine check (required figures within tolerance, required terms). The pass
  rate is reported overall, for core facts, and split by whether the input carried what the fact requires. A pass is
  evidence, not proof (a figure can be mentioned in the wrong sense).
- **Unverified numbers:** figures in the description that occur nowhere in the source document or the inventory. These
  are either numeric hallucinations or legitimate calculations, and are sent to the judge.

**Layer 2: LLM-as-judge (`prompts/judge.md`, not yet run).** The judge sees the full reference (`html.ctx`), the
inventory and the description. It returns, per fact, `conveyed`, `partial`, `missing` or `contradicted`. It also lists
every other factual claim, each `supported`, `unsupported` or `contradicted`. The judge never sees which representation
or model produced the description. Metrics:
- **Inventory recall:** (conveyed + 0.5 × partial) / present facts, for core facts and for all facts.
- **Recall conditional on availability:** recall over the facts whose `requires` the input carried. This separates "the
  information was missing" from "the model failed to use it".
- **Precision / hallucination:** supported claims / all claims. Report the number of `contradicted` and `unsupported`
  claims per description, and absent-polarity violations, separately.
- **Numeric accuracy:** the share of figures in the description that match the reference. Use layer 1's unverified
  numbers, confirmed by the judge.
- **Contradictions:** any contradicted fact or claim, counted separately, since one wrong extreme matters more than one
  missing detail.

**Layer 3: human (the user), on a sample.** Stratified: 2 descriptions per model × representation family, about 40.
The human gives the same verdicts blind. This gives judge–human agreement (Cohen's κ on per-fact verdicts; agreement
on contradicted claims). The judge is trusted for the full matrix only if κ ≥ 0.6, a threshold to confirm.

**Judge reliability checks.**
- Two judges from different providers (for example `gpt-6.2-sol` and a Gemini Pro-tier model) on a 25% subset.
  Report inter-judge κ, and look at self-preference: does a judge favour its own family's descriptions?
- Re-judge a 10% subset with the same judge to measure the judge's own variation.
- Calibration items: 10 descriptions written by the user, with known planted errors (a wrong extreme, an invented unit,
  a mis-read merge). The judge must catch them.
- A local judge (`qwen3.8:27b`) on everything, as a free first pass to compare against the hosted judge.

**Analysis.** Mixed-effects model (or simply stratified means with bootstrap intervals, at pilot size): recall and
hallucination ~ representation + model + table, with table as a random effect. The key contrasts:
- yada_pdf vs html.cap (cost of today's PDF extraction);
- bare vs cap vs ctx (value of caption, notes and context);
- html vs cell_json vs records (explicit vs implicit structure);
- full vs head_tail, sample and profile on T08/T09;
- text vs page_image.

Recall is also broken down by fact category (extremes, merges, header hierarchy, footnotes, context joins, absences)
and by stress tag.

## 7. Estimated cost and runtime of the pilot

Token sizes are estimated as characters / 4 (the smoke test's Ollama counts were within about 10%). The text inputs
for one model total about 0.50M tokens over the matrix. Add about 0.05M for the prompt overhead, about 20 page images
(about 1-1.5K tokens each, *unverified* for hosted models; Qwen counted about 1.1K per page), and about 0.6K output
tokens per description (more with reasoning).

| Item | Tokens (in / out) | Cost |
|---|---|---|
| `gpt-oss:20b`, `qwen3.6:35b-a3b` | — | free; about 15 min and 30-45 min |
| `gpt-6.2-sol` (generation) | 0.58M / 0.08-0.17M | about $2-3 |
| Gemini Flash-tier (generation) | 0.58M / 0.08-0.17M | about $0.6-0.8 (*unverified prices*) |
| Repeats subset (3 × 16 per model) | about 0.15M per model | about $0.5 hosted in all |
| Judge `gpt-6.2-sol` on all about 740 descriptions (matrix and repeats) | about 3.6M / 0.75M | about $15 |
| Second judge (Gemini Pro-tier) on 25% | about 0.9M / 0.19M | about $4 (*unverified prices*) |
| **Pilot total** | | **about $22-25** (OpenAI about $18, within the $100 monthly credit; Vertex about $5, billed separately) |
| Optional: Gemini Pro-tier and `gemma4:31b` as generators | | about +$3; about +1.5 h local |

Runtime: about 2-3 hours of generation in all (local sequential, hosted about 10 s per call). Judging takes about 4-5 h
sequentially, or about 1 h with 4 parallel calls. Human review takes about 2-3 hours for 40 descriptions.

## 8. Smoke test (local only, 2026-12-10)

`runs/smoke-2026-12-10/`: `gpt-oss:20b` (think low) on T01 and T05 × `html.ctx`, `markdown.bare`, `yada_pdf`, and
`qwen3.6:35b-a3b` (think off) × `page_image`, `html.ctx`. All 10 calls succeeded in about 1.5 minutes. Deterministic
check pass rates were 0.57-1.00. Observations, not results:
- gpt-oss reproduced the whole table in Markdown instead of writing prose, and mentioned the input's HTML class, against
  the prompt.
- Qwen's T05 page-image description said College Road is skipped "on weekends" (only Saturday): a merge misread the
  inventory catches.
- Changing one example in the prompt moved one cell's score from 0.86 to 0.57, so repeats are needed.
- Prompt examples must not echo dataset values (an earlier draft cited "<LOQ" and ">400", and a model repeated them).
  Fixed.
