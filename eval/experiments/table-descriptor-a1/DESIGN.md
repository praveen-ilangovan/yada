# Track A, run A1: representation — design, version 2 (for review before any model evaluation)

Status: **infrastructure built and self-tested; no model has been run for A1 (2026-12-11).** Draft 1, reviewed on
2026-12-11, is kept in `history/DESIGN-draft-1.md`; this version applies that review (journal J-016). Nothing in
Experiment 01, Experiment 02 or production is changed. Plan context: `docs/research/knowledge-description/TRACK-A-table-descriptor.md`.

## 1. What A1 asks

With one model, one prompt and full context held constant, which input representation of a table produces the best
table knowledge description, judged on physical structure, logical organisation, meaning and enrichment, with
faithfulness and honest uncertainty? Does deterministic structure improve it? Does a model add anything over
deterministic text? It also produces the first rubric and the first judge calibration (A-Q1). Its answers to A-Q2 and
A-Q3 hold **for this model only** (J-013); A4 tests whether they generalise.

## 2. Tables (approved)

T02 water quality, T03 heat pumps (two header levels), T05 timetable (merged cells, no caption), T09 groundwater assay
(180 rows over 4 pages), all from Experiment 01 (constructed ground truth). `common.tables()` rebuilds them from
Experiment 01's code and refuses to run if they differ from its frozen JSON.

## 3. Inputs (approved), and what they are not

Nine arms and four deterministic baselines, prepared by `prepare.py` into `inputs/<T>/` with a manifest (file,
provenance, SHA-256, token estimate per part):

| Arm | Table body | Provenance |
|---|---|---|
| I1 | Extracted PDF text (`yada_pdf`) | observed |
| I2 | Markdown (`yada_md`) | observed |
| I3 | HTML grid (`html.bare`) | ground truth (control) |
| I4 | Cell JSON (`cell_json.bare`) | ground truth (control) |
| I5 | DOCX XML (`yada_docx`) | observed |
| I6 | Page image(s), 150 dpi (rendered here with PyMuPDF; Experiment 01's 110 dpi files untouched) | observed (rendered document) |
| I7 | I6 + I1 | observed |
| I8 | I6 + structure block | structure: ground truth |
| I9 | I1 + structure block | structure: ground truth |
| B1-B4 | Caption; + header paths; + notes; Docling-style "row header, column header = value" lines + notes | deterministic, no model |

Every model arm also gets the **context block** (ground truth, identical in every arm): heading, caption (with its
position) or "no caption", notes with markers, paragraphs before and after. The **structure block** gives counts,
header rows, each column's header path, spanning header cells, row roles and merged body cells with what they cover;
no units, roles or interpretation (`inputs/<T>/structure.txt`).

**A1 compares practical representations; it does not establish that they carry the same information** (review of
2026-12-11). Known differences beyond the table body, recorded in `inputs/fidelity.json` ("extras"):
- **Full-page images (I6-I8)** also show layout (alignment, rules, bold headers), the page's other text (heading,
  paragraphs, caption and notes, which the context block also gives) and, for T09, the page breaks. The context block
  does not equalise this.
- **I4** adds interpretation the table does not state: the generator's unit, kind and role for each column and kind for
  each cell (T03's unit "heat pumps installed (count)" appears in the table only through the caption; T09's "ISO date").
- **I5** adds markup and costs 19-27 times Markdown's tokens (B1).

Because the context block is ground truth, A1 restores the caption and notes that B1 shows today's PDF extraction
loses; realistic, lossy context is A2's question.

## 4. Input fidelity: physical structure and logical organisation apart

Computed before any model runs by `fidelity.py`; matrix in `inputs/FIDELITY.md`. The information elements now separate
**physical layout** from **logical organisation** (review of 2026-12-11): `header_paths` (each column's full path,
however written) versus `header_layout` (header rows and spanning cells); `merge_coverage` (what a merged cell applies
to) versus `merge_layout` (that it is merged); plus `row_boundaries`, `cell_markers`, `placement`, and the text elements.
A flattened Markdown header ("2025 Q1") therefore carries T03's year-quarter organisation but not its two header rows.

Each part's carriage is stated with its basis: B1's measurements for I1, I2 and I5 (with B1's qualification: cell text
found is presence, not cell identity), construction for the controls, the structure and context blocks, and the
baselines. Image arms are marked as carrying what the page shows, with legibility unverified. Main gaps: I1 cannot
carry T03's and T05's header layout or T05's merged cells, carries their header paths, T05's row boundaries and the
cell markers only partially; I2 cannot carry header layout or merges for T03 and T05; no text arm shows that T09's
header is not repeated over pages.

## 5. Descriptor output: three things, evaluated separately

`schema/descriptor.schema.json` (experimental, not a production schema), requested with Ollama's structured output:
- **`description`**: the first-class prose, which must stand on its own for a reader who has seen neither the table nor
  the other fields;
- **structured fields**: `structure` (rows, columns, organisation, extent, physical_layout, merged_cells, annotations,
  and `interpretations` for structural readings inferred rather than shown, each with what it rests on), `semantics`,
  `enrichment` (each with its basis), `uncertainties`, `provenance`;
- the **complete record**: both together.

The runner adds metadata outside the record: arm, model and digest, Ollama version, prompt version and hash, schema
hash, context-block hash, settings, real token counts, timings, timestamp.

## 6. Generation

`describe.py`: `qwen3.6:35b-a3b` (installed; nothing is downloaded, a missing model is an error), thinking off,
temperature 0, seed 0, `num_ctx` 131,072, `num_predict` 8,192, one user message, localhost only. Prompt
`prompts/describe-v3.md`, revised after review: the prose must stand alone; describe the logical table as far as the
input establishes it and never invent physical structure; keep stated structure apart from interpreted structure
(`interpretations`, and worded as interpretation in the prose); the description-investigation boundary as in §7;
enrichment only with its basis and not stated as fact unless supported. Without `--execute` the runner is a dry run that
writes every request for inspection.

## 7. Rubrics, version 2

`rubric/v2/<T>.json`, readable in `rubric/v2/RUBRICS.md`, generated by `rubric/v2.py`; draft 1 kept unchanged in
`rubric/draft-1/`, and every draft-1 id is mapped to the v2 target(s) that replace it.
- **Atomic, distinct targets grouped by dimension**: physical (layout), logical (organisation, extent), semantic, and
  material uncertainty. Overlaps removed (for example draft 1's subject, measures, terminology, coverage and caption
  targets restated the same facts; T05's merged-cell facts were counted in three targets). 55 targets in all
  (T02 14, T03 13, T05 13, T09 15), each with materiality and required elements.
- **Description and investigation**: counting rows, columns, categories or observations to state extent, coverage or
  organisation is description (and can be a target, e.g. T09's 12 batches of 15 and 36 results per analyte). Trends,
  rankings, extremes, exceedances, comparisons and totals about the measured phenomenon are investigation (never
  credited, flagged). What decides is what is established, not whether arithmetic was done. One boundary case is marked
  for review: T09's count of results below the limit of quantification (classed as investigation).
- **Enrichment reviewed for unsupported assumptions**: each rubric lists enrichment that earns credit, with its basis,
  and `unsupported_enrichment` that is an error if stated as fact: T09's action levels as regulatory limits (the note
  defines them only for flag H); T03's quarters as calendar quarters, and installations as domestic; T05's shuttle as a
  bus; T02's 6.0 mg/L concern level as a regulatory standard.

## 8. Evaluation

**Deterministic checks** (`score.py`): schema validity; stated columns and header paths against the logical table; row
and column counts; note markers; merged cells; numbers in the output that occur nowhere in the input (candidates only).

**Judge** (`judge.py`, `gpt-6.2-sol`, a different family from the generator; never told the arm or model, though an
input's format reveals its kind). **Two separate calls per record** so the prose is never credited with what only the
fields say: the description view (prose only, judged as a reader with nothing else, plus a standalone check) and the
fields view (structured fields only, plus whether stated structure is shown by the input and interpretations are marked).
The record view is derived per target: the better verdict of the two, or "contradicted" if either contradicts.
Prompt: `prompts/judge-a1.md` with `judge-view-description.md` and `judge-view-fields.md`; static parts first.
Per call: target verdicts; atomic claims labelled supported, not in input, unsupported or contradicted, and typed
physical, logical, semantic, enrichment, uncertainty or investigation, with error categories; enrichment faithfulness and
basis; uncertainty correctness; absence violations; content adding nothing.

**The judge cannot see the images.** Verified 2026-12-11: YADA's hosted provider sends text only, nothing in the
repository records whether `gpt-6.2-sol` accepts image input, and no capability probe has been run (it would be a model
call). For image arms the judge gets the PDF text layer of the rendered pages, labelled as what the page shows, not what
the descriptor could read, and without layout. That is not equivalent evidence: the judge cannot tell whether the model
could read a value at 150 dpi, or whether a layout claim is visible. So for I6-I8: "not in input" labels are reported as
not assessable; physical-structure claims are judged against the reference only; and image legibility is a question for
the human reviewer (Harvey sees the images). A probe of image input, if wanted, is a decision for review.

**Reported per arm and table, for each view** (no single score): input fidelity; end-to-end coverage (all targets) and
description fidelity (targets the input carried), each by dimension and materiality; contradictions; claims by label and
type; investigation claims; enrichment; uncertainty; content adding nothing; standalone prose; and, separately,
efficiency (tokens in and out, latency, words). Contrasts as in draft 1: I3 against I1, I2, I5; I3 against I4; I1
against I9 and I6 against I8; I6 against I1 and I7; all model arms against B1-B4.

## 9. Calibration

`calibration/calibration.py`; procedure in `calibration/PROCEDURE.md`.
- **Reviewers, kept apart:** Harvey (human reviewer) and Donna (independent AI reviewer). Each judges blind (no arm, no
  judge labels, not each other's verdicts) and fills their own files in `calibration/harvey/` and `calibration/donna/`.
  Their verdicts are never pooled; agreement is reported for Harvey and the judge, Donna and the judge, and Harvey and
  Donna, separately. Donna is GPT-based, like the judge, so Donna-judge agreement is not independent evidence of judge
  quality; the gate below uses Harvey's verdicts.
- **Sample, reconciled: 17 items.** 12 description-view items (each table × I1, I3, I6), 1 more (the description with
  the most investigation claims among the rest), and the fields view of each table's I3 output (4). Draft 1 said "12
  descriptions plus at least one"; the 4 fields items are new because the fields are now judged separately.
- **Planted errors (judge only): 4**, copies of real I3 outputs with one known error each: a wrong unit (T02, prose), an
  invented finding (T03, prose), a misread merged cell (T05, fields), a false "not stated" (T09, fields).
- **Gate:** target agreement between Harvey and the judge below about 80%, or any planted error missed: the judge prompt
  is revised and re-run before any result is read. Claim-label agreement is reported (percentage and Cohen's κ).
- **Judge self-consistency:** 10% of judged items judged twice (20 calls).

## 10. Stability

T02 and T09 × all 9 arms, 3 runs at temperature 0.3, except T09-I5 (63K tokens), run once more only: 52 generations,
each judged in both views. One repeat at temperature 0 of every T02 arm (9) to confirm determinism, judged only if its
text differs. Variance is read before differences between arms.

## 11. Resources (reconciled in `RESOURCES.md`, generated by `resources.py`)

| Item | Calls | Estimate |
|---|---|---|
| Generation (local, $0) | 97: 36 primary, 52 stability, 9 determinism | about 0.71M tokens in, 0.19M out; 1-1.5 h |
| Judge | 215: 72 primary, 104 stability, 15 baselines, 4 planted, 20 repeats | about 2.1M in, 0.59M out; **about $10** (about $16 if reasoning tokens double the output) |
| Calibration | 17 items for each reviewer | Harvey about 3 h; Donna separately; no extra judge calls |

Draft 1 estimated about 105 judge calls and $4-7: it counted 12 baselines (there are 15 to judge) and one call per
description; judging prose and fields separately doubles the description calls. Image tokens are probably
over-estimated (the smoke run measured about 950 tokens for a 110 dpi page).

## 12. What A1 cannot show

How much context is needed (A2); whether the whole table is needed (A3); whether its best input generalises to other
models (A4); performance on real documents (A5); information equivalence between representations (§3).

## 13. Built (experiment code only, in this folder)

`common.py` (paths, elements, table loading and checks), `prepare.py` (inputs, images, structure and context blocks,
baselines), `fidelity.py`, `schema/descriptor.schema.json`, `prompts/`, `describe.py`, `judge.py`, `score.py`,
`calibration/calibration.py`, `resources.py`, `rubric/v2.py`. Self-tested without any model call: dry runs of both
runners (all 36 generation requests and 91 judge requests built), schema validation, and the scorer and calibration
tools on a synthetic run kept outside the repository.
