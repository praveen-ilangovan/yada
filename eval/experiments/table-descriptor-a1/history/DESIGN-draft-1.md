# Track A, run A1: representation — detailed design for review

Status: **design only, for joint review (2026-12-11).** No model has been run for A1; nothing in Experiment 01's
dataset, Experiment 02 or production is changed. Plan context: `docs/research/knowledge-description/TRACK-A-table-descriptor.md`.

## 1. What A1 asks

With one model, one prompt and full context held constant, which input representation of a table produces the best
table knowledge description, judged on structural understanding, semantic understanding and enrichment, with
faithfulness and honest uncertainty? Does deterministic structure improve it? And a first look at whether a model adds
anything over deterministic text.

It also produces the first rubric and the first judge calibration (A-Q1). Its answers to A-Q2 and A-Q3 hold **for this
model only** (J-013): A4 tests whether they generalise.

## 2. Tables

Four of Experiment 01's synthetic tables (constructed ground truth, invented vocabulary):

| Table | Why |
|---|---|
| T02 water quality | Units in headers, notes on cells, a row empty because not sampled, a censored value, caption below |
| T03 heat pumps | Two header levels; the unit only in the caption; a provisional-figures note on a header |
| T05 timetable | No caption; merged cells that carry meaning; columns are journeys |
| T09 groundwater assay | 180 rows over 4 PDF pages; long format with units in a column; flags defined only in notes; header not repeated |

Experiment 02's real tables are not used in A1 (they are kept for A5's milestone evaluation).

## 3. Inputs

The table body varies; the context block is the same in every arm.

| Arm | Input | Source | Provenance | Tokens T02 / T03 / T05 / T09 |
|---|---|---|---|---|
| I1 | Extracted text | `yada_pdf` (YADA's PDF extraction today) | observed | 161 / 126 / 121 / 1,846 |
| I2 | Markdown | `yada_md` (YADA's Markdown extraction today) | observed | 226 / 158 / 172 / 2,550 |
| I3 | HTML | `html.bare` (lossless grid, spans, row roles) | ground truth (control) | 478 / 339 / 319 / 5,380 |
| I4 | Structured JSON | `cell_json.bare.txt` (one object per cell, header and row paths) | ground truth (control) | 3,980 / 2,784 / 1,970 / 43,826 |
| I5 | DOCX XML | `yada_docx` (YADA's DOCX extraction today) | observed | 5,856 / 4,348 / 3,242 / 62,797 |
| I6 | Page image(s) | the PDF pages rendered at 150 dpi for A1 (Experiment 01 stores 110 dpi; see below) | observed (rendered document) | measured per page |
| I7 | Image + extracted text | I6 + I1 | observed | I6 + I1 |
| I8 | Image + structure block | I6 + the structure block | structure: ground truth | I6 + structure |
| I9 | Extracted text + structure block | I1 + the structure block | structure: ground truth | I1 + structure |

Deterministic baselines, no model (scored with the same rubric):

| Arm | Text |
|---|---|
| B1 | The caption (T05: none) |
| B2 | Caption + full column header paths |
| B3 | Caption + header paths + notes |
| B4 | Caption, then every cell as "row header, column header = value" (Docling's default table serialisation), then notes |

**The structure block** (ground truth, labelled as such in the manifest; derivable from today's Markdown and DOCX
extraction for some features, unavailable for PDF): row count, column count, header row count, header orientation
(which axis holds the headers), each column's full header path, group, subtotal and total rows by label, merged cells
(their text and what they cover). No units, roles or interpretation.

**The context block** (ground truth, labelled; identical in every arm): section heading, caption or "Caption: none",
notes with their markers, the paragraphs before and after the table.

**Images:** rendered from the Experiment 01 PDFs at 150 dpi into this folder (deterministic, PyMuPDF), because the
literature review found resolution loss harmful and T09's small text may not be legible at 110 dpi. Image tokens are
recorded per page from Ollama's counts. Experiment 01's files are not changed.

**Input fidelity, before any model runs:** for each arm and rubric target, whether the input carries the information
elements the target requires (from each representation's `carries` in the Experiment 01 manifests, extended for the
context block and structure block). This is computed deterministically and reported beside the results, so a target an
input could not carry is never counted as a descriptor failure. B1's audit (`../table-access-b1/FINDINGS.md`) supplies
the measured facts for the observed arms (I1, I2, I5): for example, I1 (PDF text) carries no column, span or header-level
structure, and today's PDF extraction loses most notes and, for T09, the caption.

**A consequence to keep in view:** because the context block is ground truth and identical in every arm, A1 restores
the caption and notes that B1 shows today's PDF extraction loses. A1 therefore measures what each representation of the
table body contributes when context is complete; what a realistic, lossy context does is A2's question.

## 4. Structured output (experimental format, not a schema)

One JSON object per description, requested with Ollama's structured output. The model fills the knowledge fields; the
runner fills the metadata.

```json
{
  "description": "First-class natural-language description of the knowledge the table contains (plain prose, no length limit).",
  "structure": {
    "dimensions": "what a row is, what a column is, how many of each",
    "header_levels": "header rows and how they nest",
    "columns": [{"header": "full header path", "kind": "e.g. category, number, date, text", "unit": "if stated", "role": "e.g. identifier, dimension, measure, annotation"}],
    "organisation": "e.g. wide, long, transposed, grouped rows, totals",
    "merged_cells": ["what each merged cell covers and means, if stated"],
    "annotations": [{"marker": "note marker or symbol", "meaning": "as stated", "applies_to": "cell, row, column"}]
  },
  "semantics": {
    "subject": "...",
    "entities": "...",
    "measurements": ["..."],
    "relationships": ["how dimensions relate (what is measured against what), never derived findings"],
    "coverage": {"time": "...", "place": "...", "population_or_setting": "..."},
    "scope_and_qualifications": ["..."],
    "special_values": [{"notation": "...", "meaning": "...", "stated": true}]
  },
  "enrichment": [{"term": "...", "expresses": "what in the table it renders differently", "basis": "table | caption | notes | context | general knowledge"}],
  "uncertainties": [{"about": "...", "effect": "why it matters for understanding the table"}],
  "provenance": {"sources_used": ["table", "caption", "notes", "context"]}
}
```

Runner-filled metadata (never asked of the model): input arm and its provenance, the context block's hash, model name
and digest, prompt version, generation settings, Ollama version, tokens in and out, latency, timestamp.

Risk recorded: constraining output to JSON may change how the model writes the prose; A1 measures the description field
as prose regardless, and the stability check (§8) reveals variance.

## 5. Generation

- **Model:** `qwen3.6:35b-a3b` (local, vision, 262K context; strongest documented document scores among installed
  models). Thinking off; temperature 0; seed 0; `num_ctx` 131,072; no system prompt; one user message.
- **Prompt** (`describe-v3`):

```text
You will be given a table from a document, with what is known about its context. Describe the knowledge this
table contains, for someone who needs to understand what information it holds without seeing it.

Describe, as far as the input supports:
- its structure: what a row and a column represent, how many there are, header levels, how observations and
  variables are organised, merged cells, groups and totals, units and scales, captions and notes;
- its meaning: the subject, entities, attributes and measurements, how the dimensions relate to each other,
  the period, places and setting it covers, its scope and qualifications, and what special values and notation
  mean;
- other words for the same knowledge: expansions of abbreviations, synonyms and domain terms, where they
  follow from the table and its context.

Rules:
- Describe the knowledge the table represents. Do not investigate it: do not derive trends, rankings,
  comparisons, totals, findings or conclusions from its values. Direction or magnitude may be described only
  where the table itself states it.
- State only what the input supports. Where something that matters for understanding the table is not stated
  (a unit, a period, what a symbol means), say so; do not list things the table simply does not contain.
- Every term you add from general knowledge goes in "enrichment" with its basis.
- Describe the table, not the input's format.
- Be as complete as the table needs; do not pad.

Answer with one JSON object in the given format.

{{CONTEXT}}

{{TABLE_LABEL}}
{{TABLE}}
```

## 6. Evaluation

**Deterministic checks first:**
- Structural fields against the logical table: row and column counts, header levels, each column's header path, units
  where the table states them, merged cells, note markers and their meanings.
- Figures in the output that occur nowhere in the input (candidate unsupported numbers).
- Input fidelity per arm and target (§3).

**Judge** (`gpt-6.2-sol`, a different family from the generator; never told the arm or model), per description:
1. **Targets:** each rubric target conveyed, partly conveyed, missing or contradicted. End-to-end coverage uses all
   targets; description fidelity uses only the targets the input carried.
2. **Claims:** the description and the structured fields decomposed into atomic claims; each labelled supported by the
   input, true of the table but not in the input (a grounding error), unsupported, or contradicted; typed structural,
   semantic, enrichment, uncertainty, or investigation (a derived finding); errors categorised (number, name, unit,
   structure, context, not checkable).
3. **Enrichment:** each enrichment entry faithful or unsupported; its stated basis correct or not.
4. **Uncertainty:** the rubric's material uncertainties acknowledged or not; each stated uncertainty correct or not.
5. **Content that adds nothing:** statements neither supported nor informative, counted.

The judge sees the full reference (`html.ctx` plus the context block), the rubric, the input as the descriptor saw it
(for image arms, its text equivalent and a note of what the image shows, since hosted image input is unverified), and
the output. Judge prompt: `prompts/judge-a1.md` (to be written after this design is approved).

**Reported per arm and table** (no single score): input fidelity; description fidelity; end-to-end coverage, each by
dimension (structural, semantic) and materiality; faithfulness (claims by label and type); enrichment (faithful,
unsupported); uncertainty; content adding nothing; and, separately, efficiency (tokens in and out, latency, coverage per
token).

**Contrasts:** I3 vs I1, I2, I5 (today's extraction against a lossless grid); I3 vs I4 (explicit vs implicit structure);
I1 vs I9 and I6 vs I8 (does deterministic structure help); I6 vs I1 and I7 (does an image recover what text loses);
all model arms vs B1–B4 (does a model add coverage and faithful enrichment over deterministic text).

## 7. Calibration

- **Human verdicts** (Harvey and Donna, blind to arm and to the judge's verdicts) on 12 descriptions: each table × I1, I3
  and I6, plus at least one description the judge rates heavy in investigation claims. Same target and claim labels.
- **Planted-error items:** 4 copies of real outputs with known errors inserted (a wrong unit, an invented finding, a
  misread merged cell, a false "not stated"); the judge must catch each.
- **Agreement:** reported separately for target verdicts and claim labels (percentage agreement and Cohen's κ). If
  target agreement is below about 80%, or any planted error is missed, the judge prompt is revised and re-run before any
  result is read.
- **Judge self-consistency:** 10% of items judged twice.

## 8. Stability

T02 and T09 × all 9 arms, 3 further runs at temperature 0.3, except T09-I5 (63K tokens), run once more only; plus one
repeat at temperature 0 of every T02 arm to confirm determinism. Variance is read before differences between arms.

## 9. Resources (estimates)

| Item | Calls | Tokens (in / out) | Time | Cost |
|---|---|---|---|---|
| Image rendering, structure blocks, baselines | — | — | minutes | $0 |
| Generation, primary | 36 | about 0.2M / 45K | 30–45 min | $0 (local) |
| Generation, stability | about 52 | about 0.3M / 65K | 45–60 min | $0 |
| Judge | about 105 (88 descriptions, 12 baselines, 4 planted, about 10 repeats) | about 0.55M / 0.3M | about 1 h | about $4 (up to about $7 with reasoning tokens) |
| Human calibration | 12 descriptions + flagged claims | — | about 2 h | — |

Prices from `run-006-prices.json` (`gpt-6.2-sol`: $2.00 in, $10.00 out per million). Tokens are estimates (characters
/ 4) until the runner records real counts.

## 10. What A1 cannot show

How much context is needed (A2); whether the whole table is needed (A3); whether its best input generalises to other
models (A4); performance on real documents (A5).

## 11. To build after approval (experiment code only, in this folder)

Image rendering at 150 dpi; structure and context block builders; the B4 serialiser; the input-fidelity table; the
runner (structured output, multi-image input, real token counts and timings); `prompts/describe-v3.md` and
`prompts/judge-a1.md`; the scorer. Rubrics: `rubric/T02.json`, `T03.json`, `T05.json`, `T09.json` (drafts, for your
review: each existing inventory fact relabelled as structural, semantic, investigation or absence, plus targets added for
organisation, coverage, terminology, special values and material uncertainties, marked "added for A1 (to review)").
