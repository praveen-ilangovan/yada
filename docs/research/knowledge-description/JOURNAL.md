# Research journal: knowledge description

Chronological and append-only (convention in [`README.md`](README.md)). Participants: Harvey and Donna (the reviewers,
who set the research direction and make the decisions) and Mike (the coordinating agent, who investigates, builds and
reports). Times are UTC, as the records give them.

**Entries J-001 to J-012 were reconstructed on 2026-12-11** from the contemporaneous records each one cites: the
reviewers' written briefs (dated and timed in the session transcript), files in the repository, and experiment outputs.
Nothing in them is added from memory: where a record is missing, the entry says so. Entries from J-013 on are written
at the time.

---

## J-001 · 2026-11-28 · Tables first appear in YADA's evidence model

- Kind: decision (context)
- Record: reconstructed 2026-12-11
- Sources: reviewers' brief "Architectural decision: FEU as the canonical unit of evidence", 2026-11-28 10:16

The decision that FEUs (fundamental embedding units) are the canonical unit of evidence for every investigator tool
added that this "should also remain consistent when we introduce image and table embeddings in the future". This is
the earliest record of tables being expected to become searchable. At the time, tables were not in FEUs at all (J-002).

## J-002 · 2026-12-10 · The table discoverability problem

- Kind: question, observation
- Record: reconstructed 2026-12-11
- Sources: brief "Workstream B — Table extraction investigation", 2026-12-10 09:32; `docs/table-extraction-findings.md`
  (2026-12-10, read-only investigation)

The brief asked for a read-only investigation of table extraction across PDF, DOCX and Markdown, and stated the
eventual objective: "a format-independent canonical table representation that supports both semantic discovery and
deterministic investigation tools", without designing it yet.

What the investigation found (each with code or report evidence in the findings document):
- A table is stored as a typed block with a location; no cell, header, span or caption is stored, and content is
  re-read from the source.
- **Table text is in neither search**: only section and body blocks become FEUs, so tables are never embedded or
  lexically indexed (7 Markdown, 168 DOCX and 198 PDF table blocks left out in the corpus).
- What the agent reads back depends on the format: Markdown pipe source, raw DOCX XML (up to 900 KB), flat PDF text.
- PDF loses rows, columns, header levels, spans and empty cells; captions are mixed into the table text or detached;
  notes may be dropped; a continued table is one unlinked block per page.
- Twelve open questions were recorded for designing a canonical representation.

## J-003 · 2026-12-10 · Experiment 01 prepared: what does a model need to describe a table?

- Kind: question, experiment
- Record: reconstructed 2026-12-11
- Sources: brief "Workstream B — Table semantic understanding", 2026-12-10 10:38;
  `eval/experiments/table-semantics/README.md`, `PLAN.md`, `dataset/`, `runs/smoke-2026-12-10/`

The research question as briefed: **"What information does a model require to generate an accurate, semantically rich
description of a table?"** The brief referred to "the detailed experimental specification we established earlier";
that specification is not in the available record, and the experiment's README notes that "no earlier written
specification exists, so the brief is the specification".

Prepared: a deterministic synthetic dataset (seed 20261210) of 12 logical tables rendered as Markdown, DOCX and PDF,
chosen to stress structure (hierarchical headers, spans, totals, notes, missing captions, wide and multi-page tables);
ground-truth inventories (181 facts); 20–21 candidate inputs per table, including YADA's real extraction of each
document; a local runner and a deterministic scorer; a plan with a model shortlist and a pilot matrix.

A local smoke test (10 descriptions, `gpt-oss:20b` and `qwen3.6:35b-a3b`) checked the plumbing: deterministic check
pass rates 0.57–1.00; one model reproduced the table instead of describing it; a page image led to a misread merged
cell; changing one prompt example moved one score from 0.86 to 0.57.

**Interpretation at the time (implicit in the brief and the objective in J-002):** a good description would make a
table semantically discoverable. It was not yet stated as a hypothesis to test (see J-008).

## J-004 · 2026-12-10 · Methodology review: the evaluation measured a summariser

- Kind: observation, hypothesis
- Record: reconstructed 2026-12-11
- Sources: brief "YADA — Table Semantic Understanding" (methodology review), 2026-12-10 22:17; the review page
  published for the reviewers that evening (private, not linked here)

The review found the dataset sound but the evaluation misaligned with discoverability: it scored a 150–400 word
description by recall of an inventory in which 41 of 181 facts were derived (extremes, trends, comparisons) and only 6
were values read from cells. It proposed measuring five dimensions apart (extraction fidelity, structural
understanding, semantic understanding, factual preservation, unsupported interpretation) and a discovery-first
evaluation, with hypotheses H1–H6 (index at the end).

Status: the discovery-first framing was narrowed the same evening (J-005) and later placed downstream of description
(J-010). The five dimensions reappear in the two tracks (J-012).

## J-005 · 2026-12-10 · Scope narrowed: generate a faithful description, then stop

- Kind: decision, question
- Record: reconstructed 2026-12-11
- Sources: brief "Table Semantic Understanding: Scope Definition", 2026-12-10 22:44;
  `eval/experiments/table-semantics/PLAN-phase1.md` (2026-12-10)

Objective: "how to generate a faithful, semantically rich textual description of a table that is suitable for
embedding and subsequent semantic discovery", not answering questions or summarising findings. Three components were
separated: structural and contextual metadata (with provenance: observed, derived, inferred, unavailable), the
semantic description, and the original table as authoritative evidence. Primary question: what information should a
model be given to generate the best description? Retrieval, discovery ranking, canonical storage and tools were put
out of scope.

The Phase 1 plan proposed a first run: 4 tables (T02, T03, T05, T09), 9 inputs, one local model
(`qwen3.6:35b-a3b`), a rubric of semantic targets, a cross-family judge with human calibration. Not run.

## J-006 · 2026-12-10 · Literature review: nobody has tested this task

- Kind: observation
- Record: reconstructed 2026-12-11
- Sources: brief "Table Semantic Understanding: Literature Review", 2026-12-10 22:51;
  `eval/experiments/table-semantics/research/reports/Table semantic description literature.md` and its six notes

The research gap: no published study, benchmark, metric or vendor pipeline found generates and evaluates a
description of **what knowledge a table makes available**, as opposed to its findings or answers. Table-to-text
benchmarks (ToTTo, QTSumm, LogicNLG and others) reward findings; format studies measure QA and fact verification.

Closest prior work: AutoDDG (dataset descriptions grounded in a profile computed over all rows; human faithfulness
about 9.0/10 against 7.59 for an LLM alone). Transferable findings, all from QA: formats without spans lose hierarchy;
format effects depend on the model; pre-resolved structure helps; whole large tables fail where schema plus statistics
do better. Industry keeps structure separately but has no consensus on what to embed; the one controlled comparison
(TARGET) found description-only indexing retrieved worse than embedding the table itself.

The review recommended keeping most of the Phase 1 plan and adding a deterministic triplet baseline, image and model
records, claim decomposition in judging, and a Run 3 built on profiles. Not yet applied.

> Annotation 2026-12-11 (reviewers, J-013): the heading overstates the finding. It should read "a research gap within
> the reviewed literature": the review found no study of this task among the sources it covered, which is not a claim
> that no such work exists.

## J-007 · 2026-12-11 · Experiment 02 designed: do descriptions help discovery?

- Kind: question, hypothesis, experiment, decision
- Record: reconstructed 2026-12-11
- Sources: briefs 2026-12-11 10:54, 11:06, 11:24, 11:48; `eval/experiments/table-retrieval/PROPOSAL.md`, `NOTES.md`,
  `queries.json`, `FREEZE.json`, `descriptions/`

Objective (10:54): "whether semantic descriptions of tables provide meaningful benefits for knowledge discovery
compared with indexing raw table content", with descriptions written by hand rather than generated automatically.

Design, as approved:
- 15 real tables from 5 openly licensed corpus documents, with deliberate near-miss groups; raw content as Markdown
  (8 PDF tables transcribed by hand, all 234 numbers verified against the text layer).
- Conditions: A raw table; B description; C description and raw table as one item; D both as two items resolving to
  one table (reported per item and per table).
- Descriptions written by an independent agent that saw the tables, their context and a rubric, never the queries;
  then revised by the same agent to apply the reviewers' decisions.
- **Principle stated (11:24): "a knowledge description may enrich the semantic expression of the knowledge contained
  within a table, but must not expand its factual scope."**
- 42 queries in six types, gold tables verified against the tables, unavailable queries verified against the whole
  source documents; all 765 units of the five documents as competing passages; YADA's own semantic search and both
  lexical modes, isolated per condition.
- Methodological considerations recorded before the run (11:48): descriptions combine rephrasing, terminology and
  context, so their effects cannot be separated; "not stated" sentences may add associations; legitimate references to
  related concepts may affect discrimination.
- Hypotheses 1–6 in the proposal (index at the end). Inputs frozen and hashed before the run.

> Annotation 2026-12-11 (reviewers, J-013): the brief of 10:54 asked to "Manually author" the descriptions; as built,
> the reference descriptions were generated by an independent model-based agent and then reviewed and approved by the
> reviewers. They are model-generated, reviewed references, not human-written descriptions.

## J-008 · 2026-12-11 · Experiment 02 results (run-001)

- Kind: experiment, observation
- Record: reconstructed 2026-12-11 (from the run's outputs, written the same morning)
- Sources: `eval/experiments/table-retrieval/results/run-001/` (`run.json`, `results.json`, `tables.md`, `FINDINGS.md`)

Configuration: YADA `201fb3e`, `qwen3-embedding:0.6b` (digest `f2d9809d46a6…`), Ollama 0.34.3, `num_ctx` 2,048,
`truncate: false`. No item truncated (largest 941 tokens); stored vectors reproduced exactly.

Measured (35 answerable queries):
- Semantic MRR: A 0.67, B 0.62, C 0.67, D 0.73. B gained on conceptual queries and lost on derived and fact queries; D
  best, with two chances per table (+68% table tokens, +2.4% index tokens).
- Lexical `any` MRR: A 0.54, B 0.77, C 0.79, D 0.77; conceptual queries 0.37 → 0.90. Lexical `all` rarely matched
  natural-language queries (0.12–0.25).
- Near misses: gold above every near miss in 9 of 12 queries (A), 11 of 12 (B, C). One failure in every condition
  where the source uses the query's phrase for both tables.
- Unavailable queries: a topically close table ranked first in 4 of 7 in every condition; scores overlap with
  answerable queries.
- DOCX captions are already indexed as passages and ranked above their own tables.

Interpretation recorded with the results: descriptions help mainly by supplying the words questions use; they
complement the raw table rather than replace it (consistent with TARGET, J-006); C and D trade off; a small run, so
differences of one or two queries are within noise.

## J-009 · 2026-12-11 · Description is a standalone capability; discovery and investigation are its consumers

- Kind: understanding
- Record: reconstructed 2026-12-11
- Sources: brief 2026-12-11 12:32

The reviewers' evolved understanding:
- **Knowledge description** is a standalone capability: given an artefact, describe the knowledge it contains,
  independent of ingestion, collections, embeddings, search and the investigator. A family of descriptors is envisaged
  (table, image, chart, code, diagram), starting with tables and without a premature generic framework.
- Three responsibilities: **description** (what knowledge does this artefact contain?), **discovery** (where can I
  find relevant knowledge?), **investigation** (what can I establish from it?). A descriptor is query-independent;
  search, the investigator and people are downstream consumers. Experiment 02 is evidence for one downstream use.
- A table knowledge description has three dimensions: structural understanding, semantic understanding and semantic
  enrichment (faithful to the source), with structural facts obtained deterministically where practical.
- **Extraction is purpose-driven**: extraction for description (feeding the description model) differs from
  extraction for investigation (faithful, programmatic access for tools: cell identities, spans, headers, original
  values, provenance, perhaps a pandas view). Neither should impose its representation on the other prematurely.
- Two research tracks: A (table descriptor) and B (tabular knowledge access), independent of each other.

This revises the framing of J-004 (discovery-first) and J-005 (description "suitable for embedding"): discovery is now
a downstream use, not the descriptor's purpose.

## J-010 · 2026-12-11 · Alignment review: tensions raised

- Kind: observation
- Record: reconstructed 2026-12-11
- Sources: Mike's response to the brief of 12:32 (session transcript)

Points raised against the evolved understanding:
1. Standalone cannot mean context-free: several tables were only intelligible through their context, and selecting
   that context is a document-structure task.
2. Deterministic structural facts and independence from the canonical representation are in tension: both need grid
   recovery; two extraction pipelines should be avoided.
3. A structured output (structural facts, description, enrichment terms) would let consumers choose what to use and
   make the contributions separable, which Experiment 02 could not do.
4. Discrimination cannot be the descriptor's job if it sees one table; it can only follow from describing scope fully.
5. The line between description and findings needed a sharper rule, and differs by artefact.
6. The frozen retrieval benchmark is small and its queries were written with the tables at hand: a check, not a target.
7. Overlooked: layout tables, logical multi-page tables, description versioning, cost at ingestion scale.

## J-011 · 2026-12-11 · Alignment decisions and foundational principles

- Kind: decision
- Record: reconstructed 2026-12-11
- Sources: brief 2026-12-11 12:39

Decisions:
1. **Context:** the descriptor accepts an artefact and optional context; context selection and bundle assembly belong
   to the caller (ingestion, a person or another application). "Context-aware does not mean context-dependent."
2. **Output:** structured, with a first-class natural-language description; conceptually it holds structural facts,
   the semantic description, terminological enrichment, provenance, uncertainties and limitations, and generation and
   reproducibility metadata. Not an approved schema.
3. **Scope and discrimination:** describe one artefact's scope faithfully and completely; discrimination is an external
   evaluation property, to see whether faithful, complete descriptions naturally distinguish similar artefacts.
4. **Description versus findings:** "Describe the knowledge that is represented. Do not perform an investigation to
   establish new knowledge from that representation." Direction or magnitude that the table itself represents may be
   described; derived trends, findings, comparisons and conclusions may not. The boundary may differ by artefact.
5. **Shared extraction:** share reliable grid recovery; no duplicate implementations; Track A need not consume Track B's
   canonical representation; it starts on controlled inputs and existing extraction.
6. **Retrieval evaluation:** the Experiment 02 benchmark stays frozen, a downstream evaluation and never a tuning
   target; the reviewed descriptions are reference material, not gold; a held-out query set later.
7. **Assigned for the tracks:** layout versus knowledge-bearing tables, logical multi-page tables, description provenance
   and versioning, efficiency at ingestion scale, original values in computational views, canonical storage and content
   retention.

Foundational principles:
- **Statelessness:** every description request is independent of previous requests, other artefacts, collections and
  objectives; it uses only the supplied artefact, context and generation configuration.
- **Input-dependent richness:** description quality follows input quality; more relevant, accurate context should allow
  richer descriptions.
- **Descriptive richness:** maximise the meaningful, faithful information conveyed, not brevity; richness from
  understanding and coverage, not verbosity or unsupported inference.

This journal was established at the same time.

## J-012 · 2026-12-11 · Track plans drafted for review

- Kind: decision (proposed)
- Record: contemporaneous
- Sources: `TRACK-A-table-descriptor.md`, `TRACK-B-tabular-access.md`, `README.md`

Track A and Track B research plans and the map of shared assets drafted for joint review. Nothing executed.

## J-013 · 2026-12-11 · Review of the research documents; corrections, refinements and authorisation

- Kind: decision
- Record: contemporaneous
- Sources: reviewers' brief of 2026-12-11 (review of J-001 to J-012, `README.md` and the two track plans)

The reviewers approved the research direction, the organisation, the journal convention and the separation of
responsibilities, with these refinements:

- **Journal corrections**, recorded as annotations to J-006 (a research gap within the reviewed literature, not a
  universal novelty claim) and J-007 (reference descriptions were model-generated by an independent agent and then
  reviewed, not written by people). The original text is kept.
- **Track A:**
  - Distinguish **input fidelity** (what of the artefact's knowledge reaches the descriptor), **description fidelity**
    (how faithfully the descriptor represents what it was given) and **end-to-end coverage** (how much of the artefact's
    knowledge ends up in the description). Missing information in an input is not a descriptor failure.
  - Coverage per token is an efficiency measure only; coverage and faithfulness are evaluated independently of
    efficiency; brevity is not rewarded at the expense of coverage.
  - Uncertainty is acknowledged where it materially affects understanding; exhaustive lists of what the artefact does not
    contain are not encouraged.
  - A1 may use one model, but its best representation is not assumed to generalise; A4 keeps a few promising, distinct
    representations to study model–representation interactions.
- **Track B:**
  - Distinguish the verification levels of synthetic ground truth and real-document reference tables; record which
    structural features and values were actually verified (verified numbers are not verified structure).
  - Do not assume layout or form tables carry no knowledge: investigate label–value relationships and other information
    worth preserving and describing.

**Authorised, in parallel:** Track A, the detailed A1 design (inputs, structured output, prompt, rubric, judge,
calibration, resources), for review before any model evaluation; Track B, B1, the deterministic fidelity audit against
the available ground truth, with detailed results and limitations by format and structural feature. Not authorised:
production changes, model downloads or installations, architectural commitments.

## J-014 · 2026-12-11 · B1: what today's extraction keeps of a table

- Kind: finding
- Record: contemporaneous
- Sources: `eval/experiments/table-access-b1/FINDINGS.md`; `results/run-003` (re-measured over `run-002`'s extractions);
  `results/run-001/SUPERSEDED.md`

B1 ran YADA's production parsers and content readers, read-only, over Experiment 01's 36 synthetic documents and
Experiment 02's 5 source documents (15 reference tables), and measured what the content an agent receives keeps of each
table.

- **No body cell is lost in any format; organisation is what varies.** Markdown and DOCX return the source (pipe text;
  `w:tbl` XML with spans and superscript markers): their structure is there to parse. PDF returns flat lines: columns,
  spans and header levels are gone, and on the real tables row boundaries too (12% of real rows on a line of their own;
  BERT's tables run row groups onto single lines; the wellbeing tables wrap cells over many lines).
- **Notes are the most fragile element.** In PDF, 11 of 14 synthetic notes and 2 of 4 real ones are in no block at all,
  though every one is in the text layer. In MD and DOCX notes and captions are separate body blocks.
- **Multi-page:** T09 (header not repeated) lost its caption and both notes and absorbed the preceding paragraph; WA1's
  last row continues as a separate fragment on the next page.
- **DOCX XML** keeps everything but costs 19–27 times the tokens of Markdown, and its markers fuse with cell text
  ("Q4p") when read as plain text.

Interpretation (for review): grid recovery (I1) is parsing for MD and DOCX and recovery for PDF; note linkage needs
explicit handling in every format.

Method note: the audit script was corrected twice before interpretation, each time to remove a measurement artefact
found while checking outliers (DOCX captions in XML runs; unrelated blocks matched; flattened reference headers;
over-broad notation; a row check that passed run-together rows). The superseded run is kept. Structural features of the
reference tables were not measured (J-013): the references flatten them.

> Annotation 2026-12-11 (reviewers, J-016): "No body cell is lost" overstates what was measured. The cell measure is a
> normalised substring test: it shows that cell text is present and discoverable, not that each cell occurrence, its
> multiplicity or its identity is preserved. Supported: most body cell text remains discoverable in the extracted
> content; complete cell-level preservation has not been established. `FINDINGS.md` now carries this qualification.

## J-015 · 2026-12-11 · A1 designed in detail

- Kind: plan
- Record: contemporaneous
- Sources: `eval/experiments/table-descriptor-a1/DESIGN.md`; `rubric/T02.json`, `T03.json`, `T05.json`, `T09.json`

The detailed A1 design was drafted for review: 9 inputs and 4 deterministic baselines on T02, T03, T05 and T09; an
experimental structured output with a first-class description; the prompt `describe-v3`; rubrics relabelling each
inventory fact as structural, semantic, investigation or absence, with added targets marked for review; input fidelity
computed before any model runs (using B1's measurements); a cross-family judge with target verdicts and claim
decomposition; calibration by the reviewers on 12 descriptions, planted errors and agreement thresholds; a stability
check; estimated at about 1.5 hours of local generation, about 1 hour and $4–7 of judging, and about 2 hours of human
calibration. Noted: A1's ground-truth context block restores what B1 shows PDF extraction loses, so A1 measures the
table body's representation with complete context. Nothing run.

> Annotation 2026-12-11 (J-016): superseded in part by the reviewed design (`DESIGN.md`, version 2): rubrics revised
> to version 2, calibration sample reconciled to 17 items, and judging estimated at about 215 calls and about $10 (about
> $16 with reasoning tokens), not about 105 calls and $4–7.

## J-016 · 2026-12-11 · Review of B1 and the A1 design; A1 infrastructure built

- Kind: decision
- Record: contemporaneous
- Sources: reviewers' brief of 2026-12-11 (review of B1's findings and tables, the A1 design and its four draft
  rubrics); `eval/experiments/table-descriptor-a1/DESIGN.md` (version 2; draft 1 in `history/`);
  `eval/experiments/table-access-b1/FINDINGS.md`

The reviewers approved the overall direction, with refinements:

- **B1:** the cell measure establishes textual presence, not preservation of each cell occurrence, multiplicity or
  identity. Supported conclusion: most body cell text remains discoverable; complete cell-level preservation has not
  been established. Measured results and limitations kept (annotation to J-014; `FINDINGS.md` qualified, its first
  report kept in `history/`).
- **A1 inputs:** the four tables, nine inputs, four baselines and 150 dpi rendering approved. Recorded: full-page images
  may expose context and layout that table-only text does not, despite the shared context block; A1 compares practical
  representations and does not establish information equivalence.
- **Descriptor output:** evaluate the prose description, the structured fields and the complete record separately; the
  prose is never credited with what only the fields contain, and must be useful on its own.
- **Prompt:** the prose stands alone; describe the logical table as far as the input supports it, never inventing
  physical structure; keep supplied structural facts apart from supported interpretations.
- **Rubrics:** distinct, atomic targets grouped by dimension, with no implicit duplicate weighting; physical structure
  distinct from semantic organisation (a flattened header may keep year-quarter relationships without header rows or
  merged cells), reflected in the input-fidelity elements; the boundary between descriptive computation (counting rows,
  columns, categories or observations to describe extent, coverage or organisation) and investigative computation
  (trends, rankings, exceedances, comparisons, findings), decided by what is established; enrichment reviewed for
  unsupported domain assumptions (an action level is not regulatory unless the input says so).
- **Judge and calibration:** verify whether the judge can see the images, and if not, state the limits of
  image-grounding judgements; Harvey is the human reviewer and Donna an independent AI reviewer, with verdicts kept
  separately; reconcile the calibration sample with the judge call count.

**Authorised and done:** the isolated A1 infrastructure: input preparation, 150 dpi rendering, baselines, structured
output handling, input-fidelity assessment, revised rubrics, generation and judge prompts, runners and scoring. Not
authorised: model evaluations (pending review of the final prompts, rubrics, input-fidelity matrix, calibration procedure
and resource estimates), production changes, model downloads, changes to frozen datasets.

What was found while building:
- **The judge cannot see the images:** YADA's hosted provider sends text only and nothing records whether
  `gpt-6.2-sol` accepts images; no probe was run. Image arms are judged against the pages' text layer, with "not in
  input" labels reported as not assessable, and legibility left to Harvey.
- **I4 is not a neutral control:** Experiment 01's cell JSON carries the generator's unit, kind and role per column
  (T03's caption-only unit among them). Recorded as an information difference, not changed.
- **Rubrics v2:** 55 atomic targets (physical, logical, semantic, uncertainty), every draft-1 id mapped; one boundary
  case left for review (T09's count of results below the limit of quantification, classed as investigation).
- **Judging separately doubles the description calls:** 215 judge calls, about $10 (about $16 with reasoning tokens);
  17 calibration items (13 prose, 4 fields).

Checks: Experiment 01's 335 checksums and the retrieval experiment's 38 frozen files unchanged. Nothing run.

## J-017 · 2026-12-11 · Incremental validation 001: one descriptor output, before the A1 experiment

- Kind: observation
- Record: contemporaneous
- Sources: reviewers' brief of 2026-12-11 (validate the descriptor incrementally); `eval/experiments/table-descriptor-a1/runs/validation-001/`
  (`REVIEW.md`, `T02/I2/r0.json`, `assessment-mike.md`)

**Not part of the formal A1 experiment.** Before scaling, the reviewers asked to see what the revised prompt and
structured output actually produce. One description was generated: T02, Markdown (I2) with the agreed context block,
`qwen3.6:35b-a3b` (digest a7eb95c5…), prompt `describe-v3`, temperature 0, seed 0, thinking off, Ollama 0.34.3;
1,351 tokens in, 1,611 out, 32.5 s (12.2 s model load); valid against the schema. The exact input, prompt, settings,
raw output and parsed record are kept. No other arm, no stability run, no automated judge call and no capability test.

Review arrangement: Mike and Donna assess the output independently; Harvey reviews both assessments.

Mike's assessment (`assessment-mike.md`, written before seeing Donna's): the prose is close to what is envisaged
(standalone, accurate, both notes right, no investigation); the structured fields are weaker. Most field meanings
were never given to the model (column `role` filled with descriptions), `physical_layout` describes the Markdown
format, `interpretations` holds stated facts, and both uncertainties are immaterial. Suggested before scaling: give the
model the field definitions and re-run this item.

## J-018 · 2026-12-11 · Incremental validation 002: does the output contract influence description quality?

- Kind: observation
- Record: contemporaneous
- Sources: reviewers' brief of 2026-12-11 (after Donna's and Mike's independent assessments of validation 001);
  `eval/experiments/table-descriptor-a1/runs/validation-002/` (`REVIEW.md`, `PROMPT-DIFFS.md`, `V2/`, `V3/`)

**Not the formal A1 experiment.** Donna's and Mike's assessments of V1 (J-017) were substantially aligned: promising
structural and semantic understanding, faithful enrichment, the describe-not-investigate boundary kept; but questions
about the output contract (field definitions not communicated, repetition across fields, fields inviting unnecessary
interpretations and uncertainties, enrichment in the fields but not the prose).

**Question:** before comparing representations or adding tables, does the output contract itself influence description
quality?

**Conditions** (T02; identical Markdown input and context block; `qwen3.6:35b-a3b`; temperature 0, seed 0, `num_ctx`
131,072, `num_predict` 8,192, thinking off; one generation each):
- **V1:** the existing output (validation 001), prompt `describe-v3`, structured output. Preserved unchanged.
- **V2:** V1's prompt plus a definition of every field (`describe-v3-fields`): kind versus role, stated facts versus
  interpretations, physical layout of the table rather than its serialisation, empty lists allowed, the prose useful on
  its own including expansions, each fact in its own field. Same schema and constraint.
- **V3:** V1's prompt with every instruction about the structured output removed and no output constraint
  (`describe-v3-prose`); the substantive instructions kept, with the two rules that named fields reworded without
  them. No word limit or headings.
The filled context and table text are byte-identical in all three; the template differences are in `PROMPT-DIFFS.md`.
`describe.py` gained `--prompt-version` and `--prose` options (defaults unchanged).

**Observations (factual; the reviewers' assessments follow separately):**

| | Tokens in | Tokens out | Latency (generating) | Description words | Issues |
|---|---|---|---|---|---|
| V1 | 1,351 | 1,611 | 20.3 s (+12.2 s load) | 155 | none |
| V2 | 2,062 | 1,517 | 18.6 s (+13.2 s load) | 157 | none (schema valid) |
| V3 | 1,217 | 708 | 9.0 s | 416 | none |

V3 organised its prose under headings and bullets that follow the prompt's own list, and puts expansions (NTU,
mg/L as N) in the description itself; V1 and V2 keep them only in `enrichment`. Mike's assessment is written and held
separately (`assessment-mike.md`) until Donna's is complete; Harvey reviews both.

## J-019 · 2026-12-11 · Decision: the model only describes; validation 003 on T05

- Kind: decision; observation
- Record: contemporaneous
- Sources: reviewers' brief of 2026-12-11; `eval/experiments/table-descriptor-a1/runs/validation-003/T05/I2/`

**Decision (reviewers):** the model's sole responsibility is to describe the knowledge in the supplied artefact.
Structured responses, deterministic metadata and provenance are runtime concerns.

**Validation 003 (not the formal A1 experiment):** one description of T05 (timetable), Markdown (I2) with its context
block, prompt `describe-v3-prose` (V3), no output constraint, `qwen3.6:35b-a3b`, temperature 0, seed 0, `num_ctx`
131,072, `num_predict` 8,192, thinking off. 983 tokens in, 763 out, 12.1 s (2.3 s model load). Stopped normally.
Nothing else run. For joint review.

## J-020 · 2026-12-11 · Descriptor scope, realistic inputs, and the validation-011 baseline

- Kind: decision; observation
- Record: contemporaneous
- Sources: reviewers' briefs of 2026-12-11 (after J-019); `eval/experiments/table-descriptor-a1/runs/validation-004/` to
  `validation-011/`; `prompts/describe-v4.md`

All of this is incremental validation, not the formal A1 experiment. One generation per run, `qwen3.6:35b-a3b`
(digest a7eb95c5…), temperature 0, seed 0, `num_ctx` 131,072, `num_predict` 8,192, thinking off, Ollama 0.34.3.

**Decisions (reviewers):**
- **Scope of any knowledge descriptor** (table, image, chart, diagram, code): a faithful textual description of what the
  content is about and what knowledge it contains, for knowledge discovery, not investigation; no analysis, evaluation
  or derived findings. Context is for understanding the content, not for describing the surrounding document.
  Deterministic metadata, provenance and response structure are runtime responsibilities.
- **Prompt `describe-v4`:** the simplified prompt reflecting that scope (three rules; no structured output). Kept
  unchanged from validation 004 on.
- **Inputs must be what YADA can assemble during ingestion:** only the table representation, metadata and context
  obtainable programmatically; no hand-selected paragraphs, reconstructed tables or evaluation-specific hints; what is
  unavailable stays unavailable.
- **Input assembly (approved in validation 007 and 010):** document file name and type; title, author and subject from
  the document's own metadata where present; the section hierarchy; the containing section's blocks in YADA's canonical
  order, with body blocks and nested headings as text, other tables and other blocks as placeholders without contents,
  and the target at its own position between explicit markers. Captions are left as the parser provides them; no
  caption is identified or associated by hand.
- **Representations:** PDF, the table block's regions rendered from the original PDF at 150 dpi; DOCX, HTML converted
  from the block's `w:tbl` XML (gridSpan as colspan, vMerge as rowspan, tblHeader rows as header cells); Markdown, the
  block content as YADA returns it.
- **Validation 011 is the baseline** for the model comparison. Next: Gemma 4 31B (`gemma4:31b`, installed) on the
  identical inputs and instructions. Not started.

**Runs:**
- 004: `describe-v4` on T05 (Markdown). 005: the same on T05 as HTML with spans.
- 006: the 15 real tables of Experiment 02 with hand-curated inputs (reviewed transcriptions, hand-selected paragraphs);
  superseded as unrealistic by the reviewers' review, kept.
- 007: BT1's input as ingestion could assemble it (YADA's flat PDF text, caption inside the table block, section
  context); 008: the same with the table region rendered as an image.
- 009: all 15 with realistic inputs and the section's body blocks as context.
- 010: CB8 reassembled in canonical block order, after 009 showed that the section rule gave CB8 every caption of
  Appendix B (B-1 to B-10) with nothing marking which was its own; in block order the caption "Table B-8 …" is the body
  block immediately before the table.
- 011: all 15 with the approved assembly; 15 generations, 638–1,562 tokens in, 388–941 out, 5–25 s each, all stopped
  normally. `REVIEW.md` holds only the original tables and descriptions; exact prompts, images and records in
  `inputs/<ID>/`.

**Findings while building:**
- YADA's table blocks carry their page regions (`source_location.regions`), so the table image can be cropped from the
  original PDF without searching.
- In Ollama 0.34.3 an image is placed where a literal `[img]` appears in the message text; otherwise it goes to the
  front of the message (verified from the source: the model's renderer is `qwen3.5`, which honours `[img]`, and the
  server substitutes the image at that point). Validation 011 places each image with `[img]` at the target's
  position; validations 008 and 009 had no placeholder, so their images preceded all the text.
- DOCX "No merged cells" in Experiment 02's notes covered only horizontal merges: the concrete tables carry vertical
  merges (`vMerge`), which the HTML now preserves (e.g. a slump value spanning all nine rows).

**Remaining limitations:**
- Image placement is verified from source, not by a model probe; it assumes the installed build matches the v0.34.3
  source. A literal `[img]` or `[img-` in a document's own text would be misread; none occurs in these inputs, but
  ingestion would need to escape it.
- Metadata is read from top-level keys only, so DOCX core properties (nested, e.g. `dc:creator`) are never used; the
  Word documents show only their file names.
- WA1: its section starts at the table, so it has no preceding text, and its continuation on the next page is a
  separate table block, shown only as a placeholder; the end of its last question is unavailable.
- PDF captions are in the image only where YADA's layout region includes them; footnote texts are not linked to
  their markers.
- Placeholders reveal that other tables exist and where, not their contents (11 in the concrete appendix).
- PDF section context depends on YADA's heading detection; tables are chosen for the evaluation by matching the
  reference cells (selection only; nothing of the reference enters the input).
- One generation per table at temperature 0: no measure of variance; no automated evaluation was run.

Checks: Experiment 02's frozen inputs and source documents, Experiment 01's checksums, and production code unchanged.

> Annotation 2026-12-11 (Mike, at commit): before the first commit of this work the experiment scripts were brought
> to the repository's lint and format rules (`make check`), with the reviewers' approval: formatting, long strings
> split into adjacent literals, docstrings rewrapped, intentional Unicode characters marked `noqa`, and a few
> equivalent rewrites. Behaviour was checked unchanged: every deterministic output was regenerated byte-identical and
> every runner was run dry. Consequence: B1's `run.json` files record the SHA-256 of `b1.py` as it ran; the committed
> `b1.py` is the restyled version, so its hash differs.

## J-021 · 2026-12-12 · Focus moves to table discoverability; table embedding representation (TER) principles

- Kind: decision; understanding
- Record: reconstructed 2026-12-14
- Sources: reviewers' briefs of 2026-12-12 (session transcript);
  `eval/experiments/table-semantics/research/reports/Table embedding representation.md` and its research notes

- **Decision.** Descriptor work is paused at the validation-011 baseline (J-020). The reviewers moved the research to
  table discoverability: how a table should be represented so that semantic and lexical search find it.
- **Literature review.** A literature review on table embedding representation was written. It covers serialisation,
  granularity, contextualisation, structure, segmentation and evaluation, and labels each finding by its evidence
  strength.
- **Principles the reviewers agreed:**
  - express relationships explicitly;
  - be independent of source and size;
  - keep representation separate from segmentation;
  - prefer meaning over token efficiency;
  - be faithful, but not a factual index.

## J-022 · 2026-12-12 · TER task 1: deterministic representations D and E

- Kind: experiment
- Record: reconstructed 2026-12-14
- Sources: `eval/experiments/table-ter/` (`extract.py`, `generate.py`, `REVIEW.md`; isolated environment with
  docling-core 2.108.0)

- **D, header-bound records,** and **E, value statements,** are generated deterministically from a table's model in
  docling-core's `TableData`.
- **PGS (Privacy Act).** Read from YADA's canonical `w:tbl`. Header rows come from `w:tblHeader`.
- **T03 and T05 (Experiment 01).** Read from the logical table JSON, because their DOCX renderings do not mark header
  rows.
- PDF and Markdown were not built.
- **Review.** `REVIEW.md` presents what each representation loses, repeats or transforms, and recommends neither.

## J-023 · 2026-12-12 · Discovery-001: D against E, three tables

- Kind: experiment; observation
- Record: reconstructed 2026-12-14
- Sources: `table-ter/discovery-001/` (`PROPOSAL.md`, `DECISIONS.md`, `runs/run-001/RESULTS.md`, `OBSERVATIONS.md`)

- **Setup.** Two libraries holding only PGS, T03 and T05, each embedded whole as one unit. T03's caption and footnote
  were excluded as not associable in ingestion.
- **Saturated.**
  - Every question ranked its table first in both, 16 of 16.
  - All 36 analyser sessions answered.
- **Margins differed by table, in opposite directions.** With three tables, this is a pattern, not a finding.

## J-024 · 2026-12-13 · Discovery-002 proposed and parked; a raw-table baseline first

- Kind: decision
- Record: reconstructed 2026-12-14
- Sources: `table-ter/discovery-002/PROPOSAL.md` (proposal only, nothing run); `table-raw-baseline/PROPOSAL.md`

- **Discovery-002** proposed a dataset expansion (15 tables, 65 draft questions). It was parked.
- **Decision.** The reviewers asked first for a simpler baseline: table blocks embedded exactly as YADA's parser
  returns them (Raw), against today's ingestion (Base).

## J-025 · 2026-12-13 · Raw table baseline on BERT (PDF)

- Kind: experiment; observation
- Record: reconstructed 2026-12-14
- Sources: `table-raw-baseline/runs/bert/run-001/` (`OBSERVATIONS.md`, `RESULTS.md`, `judgements.json`)

- **Setup.** 8 table blocks and 30 frozen questions, 24 with a gold table. The analyser ran in both conditions (60
  sessions), judged blind.
- **Retrieval (Raw).**
  - Semantic: gold table first for 14 of 24, top 5 for 24 of 24.
  - Lexical `any`: first for 11.
  - Base cannot retrieve tables.
- **Answers.** Raw 24 correct, 6 partial; Base 29 correct, 1 wrong.
  - Raw reached tables sooner and with fewer calls and tokens.
  - Observed causes of the partial answers:
    - the analyser stopped at a flat-text hit and misaligned columns;
    - a misplaced section;
    - invention.
- **Interpretation.** Discoverability improved; answer quality did not, on this document.

## J-026 · 2026-12-13 · Descriptor condition on BERT

- Kind: experiment; observation
- Record: reconstructed 2026-12-14
- Sources: `table-raw-baseline/runs/bert/descriptor-001/DISCOVERABILITY.md`, `COMPARISON.md`

- **Setup.** The validation-011 descriptions are embedded as units linked to their table blocks, two units each.
- **Semantic.** First for 4 of 24 and top 5 for 16, against Raw's 14 and 24. A descriptor never ranked first where Raw
  did not.
- **Lexical `any`.** Complementary to Raw.
- **Answers.** 30 analyser sessions are preserved. Judging was deferred, by decision.

## J-027 · 2026-12-14 · Single-unit descriptors and the descriptor audit

- Kind: experiment; observation
- Record: reconstructed 2026-12-14
- Sources: `runs/bert/descriptor-single-001/FINDINGS.md`; `audit/descriptors/REPORT.md`

- **Whole descriptions as one unit:** first for 0 and top 5 for 17. Splitting was not the cause.
- **Audit (observed).**
  - Descriptors were 44% about their table.
  - 6% of their text is values.
  - Their embedding inputs are 1.7–5.2 times the raw units.
  - The best two descriptors (T7, T8) did not outrank Raw.
  - Off-table content had two sources: PDF section misplacement in the inputs, and the prompt's scope.
  - The only gain over raw content was lexical (5 questions).
- **Not established:** whether a descriptor confined to its table would match Raw semantically.

## J-028 · 2026-12-14 · Section association of tables

- Kind: observation; understanding
- Record: reconstructed 2026-12-14
- Sources: `table-raw-baseline/audit/sections/FINDINGS.md`, `trace.py`

- **Placement.** BERT's T3, T4 and T6 sit under later sections in YADA's structure, and T5 under its parent chapter.
  The cause is float placement in reading order: expected structural behaviour, with no evidence of a parser defect.
- **Direct retrieval is unaffected.** The analyser's structural navigation carries the limitation, equally in every
  condition.
- **Recorded as a semantic navigation limitation,** not fixed.

## J-029 · 2026-12-14 · DOCX stays XML in the baseline; what the XML units contain

- Kind: decision; observation
- Record: reconstructed 2026-12-14
- Sources: reviewers' ruling of 2026-12-13 (session transcript); `table-raw-baseline/audit/docx/FINDINGS.md`,
  `analysis.json`

- **Ruling.** DOCX Raw stays the canonical `w:tbl` XML, and is not excluded for size.
- **Investigation.**
  - 22 DOCX blocks make 1,171 units of at most 2,048 characters.
  - 88–99.7% of the characters are markup.
  - Headers sit only in the first units.
  - Captions are outside the block.
- **The reviewers' position.** These limitations are reasons to evaluate the baseline, not to change it before
  evaluation.

## J-030 · 2026-12-14 · Cross-document Raw baseline: design, frozen inputs, expansion-001

- Kind: experiment; observation
- Record: reconstructed 2026-12-14
- Sources: `table-raw-baseline/expansion/` (`PROPOSAL.md`, decisions X1–X8, `INPUTS.md`, `REVIEW.md`,
  `CORRECTIONS.md`, `inputs.json`); `runs/expansion-001/` (`FINDINGS.md`, `RESULTS.md`)

- **Corpora.**
  - Corpus A: six real documents in one library (two each of PDF, DOCX, Markdown), 131 questions.
  - Corpus B: Experiment 01's 12 tables in each format, 52 questions.
  - 28 questions were written by a blind agent.
- **Inputs.** Evidence labels were spot-checked and one corrected (D2-XR.2), then frozen (54 hashes).
- **Raw results.**
  - Semantic top 5: PDF 44 of 50, DOCX 25 of 43, Markdown 19 of 22.
  - DOCX lexical: 1 of 43.
  - All evidence in the top 5:
    - Corpus A: PDF 44 of 49, DOCX 18 of 42, Markdown 19 of 22;
    - Corpus B: Markdown 47 of 47, PDF 46 of 47, DOCX 28 of 47.
- **Not a factor:** section misalignment and cross-document competition did not displace gold tables.
- **Correction.** The "evidence (table units)" measure was redefined after the first pass. Denominators changed;
  rankings did not.
- **Recognition limitation.** Five Node.js HTML tables are parsed as body blocks.

## J-031 · 2026-12-14 · End-to-end analyser evaluation approved, started and stopped

- Kind: decision; observation
- Record: reconstructed 2026-12-14
- Sources: `runs/expansion-001/ANALYSER-STOPPED.md`, `analyser.json`, `analyser.log`;
  `expansion/analyser_expansion.py`, `analyse_sessions.py`

- **Plan.** 574 sessions (Base and Raw, every library), on the existing libraries and frozen inputs.
- **Pilot (C-01, concrete DOCX).** Both conditions used all 24 steps without an answer.
  - Base: 98 s.
  - Raw: 1,076 s, about 1,000 s of it in YADA's context curator, which run-001 never triggered.
  - An earlier report attributed the slowness to Ollama contention. That was wrong, and was corrected the same day.
- **Stopped** at the reviewers' request to reassess scope.
  - 15 sessions complete; one interrupted (Raw B-R07, empty folder).
  - Index hashes unchanged.
  - No answers judged.

## J-032 · 2026-12-14 · D and E on all DOCX tables (docx-ter-001)

- Kind: experiment; observation
- Record: reconstructed 2026-12-14
- Sources: `table-raw-baseline/docx-ter/` (`construct.py`, `construct.json`, `representations/`, `run_docx_ter.py`);
  `runs/docx-ter-001/FINDINGS.md`, `RESULTS.md`

- **Method recalled first.** D and E come from YADA's canonical DOCX blocks with docling-core, with no Docling
  converter. They need header rows marked `w:tblHeader`.
- **Coverage.** 10 of 34 DOCX tables qualify; tables that do not keep their Raw units.
  - Corpus A Privacy subset (29 questions): combined top 5 rises from 24 to 27, lexical top 5 from 1 to 16, all
    evidence (word match) from 18 to 23–24.
  - Semantic first places fall from 18 to 16.
- **Corrections.**
  - T10's check was made whitespace-tolerant.
  - A word match was added because the frozen substring match depends on the representation.

## J-033 · 2026-12-14 · Why D and E need `w:tblHeader`

- Kind: observation; understanding
- Record: reconstructed 2026-12-14
- Sources: read-only inspection (scripts in the session scratchpad, not kept); `table-semantics/render_docx.py`;
  `table-ter/generate.py`

- **Where the requirement comes from.** The experiment's constructibility rule. docling-core and the generator accept
  tables without headers and degrade to positional labels; E's identifier choice degrades further.
- **What `w:tblHeader` is.** Word's repeat-header-row option.
- **The 24 rejected tables carry no header-specific marker:**
  - concrete: uniform paragraph style; bold and shading inconsistent;
  - synthetic: header rows shaded and bold, but so are group and total rows;
  - `tblLook firstRow` is a one-row display default.
- **Headers present but unmarked:** 9 concrete and 11 synthetic tables. **Genuinely headerless:** 4 (Privacy T7,
  concrete T1–T3).

## J-034 · 2026-12-14 · Docling's DOCX converter, standalone

- Kind: experiment; observation
- Record: reconstructed 2026-12-14
- Sources: `eval/experiments/docling-docx/` (`convert.py`, `uv.lock`, `comparison.json`, `FINDINGS.md`)

- **Setup.** docling 2.154.0 in an isolated environment, on the original files. Nothing from YADA was imported.
- **Preserved exactly:** every table, every cell's text and position, every merge.
- **Header rule.** Fixed: `column_header = (row_idx == 0)`, ignoring `w:tblHeader`.
  - Correct for the 21 one-row headers.
  - Wrong for 9 multi-level headers and 4 headerless tables.
- **Incidental.** table-ter's reader drops `w:noBreakHyphen`.

## J-035 · 2026-12-14 · Docling's Markdown and HTML exports as retrieval conditions

- Kind: experiment; observation
- Record: reconstructed 2026-12-14
- Sources: `table-raw-baseline/docling-exports/`; `runs/docling-exports-001/FINDINGS.md`, `RESULTS.md`

- **Setup.** All 34 DOCX tables, with the exports used as written and linked to their canonical blocks.
- **Corpus A DOCX** (combined top 5 / all evidence, word match):
  - Raw: 25 / 18;
  - Markdown: 28 / 25;
  - HTML: 32 / 26.
- **Corpus B DOCX** (all evidence, strict): Raw 28, Markdown 45, HTML 46 of 47.
- **HTML ranks best semantically.** Markdown is better lexically but loses semantic first places.
- **On D and E's subset,** HTML matched or exceeded them.
- **Headers.** Wrong header marking did not visibly reduce direct retrieval.
- **Concrete:** 4 of 13 under either export.
- **Correction.** The word match now also breaks at HTML cell ends.

## J-036 · 2026-12-14 · Decisions: searchable table representations; deferred research; phase closed

- Kind: decision
- Record: contemporaneous
- Sources: reviewers' brief of 2026-12-14; [`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md)

- **Approved searchable representations** for semantic and lexical indexing:
  - **Markdown:** the existing raw Markdown table syntax;
  - **DOCX:** the HTML table representation generated by Docling;
  - **PDF:** the table text retained by the existing PDF extraction pipeline.
  - They do not replace or redefine canonical table blocks.
- **Deferred:**
  - generated semantic descriptors;
  - D and E;
  - header inference;
  - caption enrichment;
  - table-aware FEU construction;
  - semantic relationships between tables and surrounding passages;
  - a comprehensive end-to-end analyser evaluation.
- **This phase of table discoverability research is complete.**
  - The evidence, limitations, measurement corrections, open questions and artefacts are consolidated in
    `TABLE-DISCOVERABILITY.md`.
  - No further experiments were run, no production code was changed, and ingestion integration has not begun.


> Annotation 2026-12-14 (Mike, at commit): before this work was committed, the experiment scripts in
> `eval/experiments/table-raw-baseline/` and `eval/experiments/docling-docx/` were brought to the repository's lint and
> format rules (`make check`), with the reviewers' approval.
>
> What changed:
> - formatting;
> - 90 long strings split into adjacent literals;
> - docstrings and comments rewrapped;
> - intentional Unicode and a few rules marked `noqa` on their lines;
> - three trivially equivalent edits: an import order, an unused loop variable renamed, an unused local removed.
>
> Behaviour was checked unchanged. Every script's parsed code matches the original, apart from those three edits.
> Every deterministic output was regenerated and is byte-identical, with three exceptions:
> - `docx-ter/construct.json` differs only in its own script hash;
> - `expansion/spotcheck.txt` and `runs/expansion-001/sessions.json` differ because their inputs changed after they
>   were written (the D2-XR.2 label correction; more completed sessions). The original scripts give the same new
>   outputs.
>
> What was kept:
> - The as-run `construct.json` and `spotcheck.txt` (the spot-check as reviewed).
> - `sessions.json` regenerated, covering all 15 completed sessions.
>
> Consequence: the SHA-256 values recorded for scripts no longer match the committed, restyled files. This applies to
> `expansion/inputs.json` and the `script_sha256` fields in the `run.json` files and `construct.json`, which record the
> scripts as they ran. `run_expansion.py`'s freeze check would therefore refuse a re-run until its inputs are
> re-frozen.


## J-037 · 2026-12-14 · Engineering phase begins: row-aware table FEUs approved as a refinement

- Kind: decision
- Record: contemporaneous
- Sources: reviewers' brief of 2026-12-14 (engineering phase); `docs/table-indexing-plan.md`

The reviewers opened the engineering phase for table indexing on the approved representations (J-036). They approved
row-aware table FEU construction as an engineering refinement, distinct from the representations evaluated in
research. The rules are in [`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) §1.1.

- **Docling's role.** It is introduced for DOCX table representation only, not as a replacement for YADA's parser.
- **Association.** Tables may not be associated by position unless the correspondence is verified.
- **Plan.** An implementation plan in stages, with the open engineering decisions, was presented for approval. No
  production code is changed before it is approved.

## J-038 · 2026-12-15 · Engineering decisions D1–D11; plan revised after targeted inspections

- Kind: decision
- Record: contemporaneous
- Sources: reviewers' decisions of 2026-12-15; read-only inspection of `src/yada` at `7ff1b5a`; the Docling research
  environment's package metadata (`eval/experiments/docling-docx/.venv`); `runs/docling-exports-001/results.json`

The reviewers decided D1–D11. The decisions and the guiding principles behind them are in
[`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) §1.2.

What changed from the plan of J-037:
- FEUs follow canonical document order (D1).
- Row boundaries became preferred rather than hard (D3, D6). A row over the embedding limit is now split
  deterministically rather than left unindexed.
- Header repetition became a controlled evaluation (D4).
- Docling became required (D9).
- There is one kind, `table` (D10).
- The incremental upgrade path was removed in favour of full re-ingestion (D8).
- Outcomes go to the event log, not the unit config (D7).

The targeted inspections found the following.

- **Token counting (D5).**
  - Units are counted only with `approximate_tokens` (one token per four characters), and every unit fits the
    512-token budget by that count.
  - The embedding limit is a separate setting, `embedding_max_input_tokens`, 2,048 by default, which must exceed the
    budget. Ollama is called with `truncate: false`, so an over-limit input fails the whole document's `EMBED` step.
    No check happens before embedding.
  - On the research HTML units, which were at most 512 by the approximate count, Ollama counted up to 1,409 tokens.
    The approximate count therefore cannot decide between tiers 3 and 4 of D6 for HTML.
- **Outcomes (D7).** The document event log (`document_events`, ADR 0006) is the existing mechanism for outcomes.
  `UnitConfig` holds the processing configuration.
- **Re-ingestion (D8).**
  - The existing restart path clears and re-queues only failed documents.
  - Block IDs are random (`new_id`), so re-parsing gives new block and unit IDs. Existing sessions' citations,
    references and coverage notes would then name blocks that no longer exist.
- **Docling footprint (D9).** `docling` 2.154.0 is a meta-package, `docling-slim[standard]`, which brings torch and the
  OCR models. `docling-slim` ships the same Word backend and has a `format-docx` extra that adds only python-docx. It is
  unverified that the converter works without the other extras.
- **Kind and spans (D10).**
  - `UnitKind` today encodes construction extent (`block`, `packed`, `split`).
  - Unit IDs derive from spans, so FEUs whose spans all cover the whole table would collide.
  - Units have no metadata field for row coverage.

These conflicts and open questions were reported for decision and not resolved here. No production code was changed,
nothing was installed and nothing was re-ingested.
## J-039 · 2026-12-15 · Q1–Q3 decided: existing estimate and budget kept; oversized rows split at cell boundaries

- Kind: decision
- Record: contemporaneous
- Sources: reviewers' decisions of 2026-12-15; read-only inspection of `units.py`, `settings.py` and
  `providers/embeddings/ollama.py`; Ollama counts in `runs/docling-exports-001`, `runs/expansion-001`, `runs/docx-ter-001`

Before deciding, the reviewers asked whether table indexing introduces a genuinely new token problem. The inspection
found:
- **No safety margin exists.** J-038 stated correctly that the limit must exceed the budget, but the plan of the same
  day described a "4× headroom" or "safety ratio" protecting embedding. YADA applies no such factor: 4 is only the
  ratio of the defaults (2,048 / 512), and both were set in one commit with no recorded rationale. The plan's wording
  is corrected.
- **Observed:** no context-limit failure in any experiment record; the largest Ollama count of a unit within the
  estimated budget was 1,509 (PDF table text), with model-to-estimate ratios up to 3.2.
- **Existing data:** no corpus table row, and no rowspan group, exceeds the 512 estimate (largest DOCX HTML row 212,
  group 332; Markdown line 117). The oversized-row tiers of D6 would never have triggered on this corpus.
- **Conclusion:** the overflow risk came from the proposed tier 3 (FEUs over the budget), not from tables as such. A
  residual risk exists for any very dense text, table or not; it is anticipated, not observed.

The reviewers decided, recorded in [`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) §1.3:
- the existing estimate and the 512 estimated budget are retained for table FEUs;
- whole tables first, then complete rows and connected rowspan groups;
- an oversized row or group is split at cell boundaries, then by the existing generic splitter;
- an FEU need not be independently valid HTML;
- embedding context overflow is a separate, general ingestion concern.

This refines D6 tiers 3 and 4: no table FEU exceeds the budget. Q4–Q9 remain open. No production code was changed.

## J-040 · 2026-12-15 · Q1–Q9 decided; identity principle reinstated; Docling blocked in YADA's environment

- Kind: decision; finding
- Record: contemporaneous
- Sources: reviewers' decisions of 2026-12-15; read-only inspection of `src/yada`; a scratch copy of
  `runs/expansion-001/A/base`; `eval/experiments/docling-docx/comparison.json`; an isolated `docling-slim` environment;
  dependency resolution against YADA's `pyproject.toml`

**Findings reported before the decisions (Q4–Q7).**
- *DOCX rows.* All 34 research tables have equal row and grid-column counts in Docling and the XML; the 22 stored
  corpus table blocks have as many top-level `w:tr` as Docling rows, no nested tables, and only whitespace between
  rows. Cell-text differences were artefacts of the research reader.
- *Spans.* Offsets are read only to derive unit IDs and look up pages; coverage, navigation, sources and the CLI use
  block IDs. Two FEUs with equal spans would have had equal derived IDs, a primary-key violation failing the UNITS
  step (code reading).
- *Rebuild.* On the scratch copy, rebuilding units from stored blocks reproduced all 1,165 stored units; a regeneration
  of one document with existing components succeeded, with the document reading `failed` between deletion and
  embedding.
- *Kind.* Produced only by the builder; only the toolbox extent rule consumes it. `block`/`split` already describe
  whole and partial table FEUs.
- *Docling in isolation.* `docling-slim[format-docx]==2.154.0`: 14 of 14 documents converted; 34 of 34 table HTML
  byte-identical to the research outputs; 158 MB against 1.1 GB.

**Decisions** are in [`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) §1.4: the five-level splitting hierarchy;
spans into stored content at row level; FEU IDs from `new_id()`; full re-ingestion with accepted loss of references;
the existing kinds kept and D10's `table` kind superseded; `docling-slim[format-docx]==2.154.0` adopted; Q8 eligibility;
the Q9 evaluation design.

**Identity correction.** The original principle (`ids.py`, `ea75b3a`, 2026-11-17) is that identifiers are opaque and
random. `c6b4341` (2026-11-24) derived unit IDs from document and spans without a recorded decision. The principle is
reinstated for FEUs; embedding spec IDs stay derived (outside the decision).

**Blocker found on adoption (Q7).** `uv add "docling-slim[format-docx]==2.154.0"` fails: every `docling-slim` release
up to 2.159.0 requires `docling-core<3`, whose releases require `typer<0.28`, while YADA requires `typer>=0.29.1`
(`d7af71e`, when the CLI was established; no recorded reason for the floor). YADA's 54 CLI tests pass on `typer`
0.27.3 in a temporary overlay. Nothing was changed; the byte-identity reverification inside YADA's environment cannot
run until this is decided. Implementation that does not depend on Docling proceeds.

## J-041 · 2026-12-15 · Implementation: random FEU IDs, table FEUs for Markdown and PDF, outcomes; S4 eligibility

- Kind: implementation; finding
- Record: contemporaneous
- Sources: working tree on `experiment/table-semantic-understanding` (uncommitted); the test suite; a scratch library
  ingested from the evaluation corpus; `eval/experiments/docling-docx/out` and `comparison.json` for S4 counts

**Implemented (S3, S5, and S1 for Markdown and PDF).**
- *Identity.* Every FEU gets `new_id()`; `units.unit_id` is removed. Building is deterministic apart from IDs.
  Consequence found: `yada units` can no longer store units for a document whose vectors exist (its check compares
  IDs), so documents ingested before units were stored cannot be backfilled; it refuses safely and the document must be
  ingested again (Q5). No compatibility path was added.
- *Representations (`yada.tables`).* Markdown: the stored pipe source; rows are lines; header and delimiter lines one
  group; cells cut before unescaped `|`. PDF: the stored content, no rows. DOCX: Docling's HTML mapped row for row to
  the stored `w:tbl`'s top-level `w:tr` (rowspan groups transitive); written and tested on HTML strings, but not used in
  ingestion, because Docling cannot yet be installed (J-040).
- *Builder (`units.build_units(..., tables=)`).* Table FEUs in place; whole table, then packed groups, rows, cell runs,
  and the generic splitter, all within the 512 estimate. Row-group FEUs of DOCX are wrapped in `<table><tbody>`.
  Spans are stored-content offsets at row level; several pieces of a row share the row's span. Kinds: `block` whole,
  `split` portion. `RULES_VERSION` is "0.2".
- *Ingestion.* `UnitService` represents table blocks; `UnitConfig` records `table_strategy` (and `table_converter`,
  unused until Docling); a new document event, `TablesIndexed`, records per table its FEU count or why it was not
  indexed. DOCX tables are recorded as "no table representation for docx yet" and the document still ingests.
- *Tests.* 1,296 pass (unit tests of representations and every tier; integration tests of ingestion, outcomes, a lexical
  hit on a table FEU, event and config round-trips). Tests that asserted derived IDs were rewritten to assert the
  opposite (same provenance, different IDs).

**S4 eligibility (Q8, Q9), counted, not run.** Under the new builder: DOCX 34 tables, 14 span several FEUs, 10 declare
`w:tblHeader`, **8 eligible** (privacy T1, T2, T3, T5, T8, T9, T10; t08). Markdown 19 tables, 2 span several FEUs, both
have syntax headers, **2 eligible** (t08, t09). Six multi-FEU DOCX tables have no declared header (concrete T1–T3, t04,
t07, t09). Questions with an eligible gold table: **26 DOCX** (of 91 with a DOCX gold table), **5 Markdown** (of 70).
The population is small and dominated by one document (privacy).

**S7 engineering check, Markdown and PDF only** (a fresh scratch library, the real embedder, the 28 Markdown and PDF
documents of Corpus A and B; DOCX excluded while blocked). All 28 documents ready; 80 of 80 table blocks indexed, none
reported unindexed; 111 table FEUs (62 `block`, 49 `split`), every one within
the 512 estimate (largest 511) and within `num_ctx` by Ollama's count (largest 1,509; none over 2,048); zero embedding
refusals. Text FEU counts equal the pre-change baseline where it was checked (Corpus A Markdown 400 and 51, PDF 53 and
156).

## J-042 · 2026-12-15 · Typer relaxed; docling-slim resolved in YADA; table HTML differs under docling-core 2.110

- Kind: decision; finding
- Record: contemporaneous
- Sources: reviewers' approval of 2026-12-15 to relax Typer; `src/yada/cli.py`; `git show d7af71e`; PyPI release
  metadata; Typer's GitHub release notes for 0.28.0, 0.29.0 and 0.29.1; a byte comparison against
  `eval/experiments/docling-docx/out`

**Typer.** Approved to relax, subject to checks:
- *APIs used.* `typer.Typer` (with `no_args_is_help`), `add_typer`, `Option` (including `min`), `Argument` (with
  `show_default`), `echo`, `Exit`, `BadParameter`. All predate 0.27.3.
- *What came after 0.27.3.* 0.28.0: a metavar fix. 0.29.0: Pydantic-based parameter validation, `click_type` removed,
  some messages changed. 0.29.1: Python 3.15 support. None is a feature YADA uses.
- *Original rationale.* None recorded. `typer>=0.29.1` came in with the CLI (`d7af71e`, 2026-11-17); 0.29.1 was the
  latest release (2026-11-11), consistent with a tool's default lower bound.
- *Decision applied.* `typer>=0.27.3`; `docling-slim[format-docx]==2.154.0` added. Resolved: `typer` 0.27.3,
  `docling-core` 2.110.0, `doclang` 0.11.0, `lxml` 6.2.1, `python-docx` 1.2.0 and nine smaller packages; no torch.
  1,296 tests, ruff and mypy pass.

**Unexpected finding: the table HTML is not byte-identical.** Under YADA's resolution, 30 of 34 research tables are
identical; **privacy T6, T8, T9 and T10 differ**, in 23 places, every one the same change: a line break inside a cell is
serialised as `<br>` instead of a raw newline. The research environment had `docling-core` 2.108.0 and `doclang`
0.10.1. With `docling-core` 2.108.0 overlaid on YADA's environment (temporarily, not applied), all 34 are identical
again, so the change is `docling-core`'s (2.109.0 or 2.110.0). Its release notes do not mention it; the nearest entries
are the DocLang 0.11 adoption and a fix to rich table cells in 2.110.0. Reported before DOCX integration, S4 and S7
(the evaluated representation is the 2.108.0 output).

## J-043 · 2026-12-15 · docling-core pinned; DOCX tables indexed and verified; acceptance; header repetition results

- Kind: decision; implementation; finding
- Record: contemporaneous
- Sources: reviewers' approval of 2026-12-15 (pin `docling-core==2.108.0`); working tree (uncommitted);
  `eval/experiments/docling-docx/regression.py`; `eval/experiments/table-indexing/run.py`, `runs/run-001/`,
  `FINDINGS.md`

**Dependency.** `docling-core==2.108.0` pinned beside `docling-slim[format-docx]==2.154.0` (`doclang` resolves to
0.10.1). Rationale, recorded in [`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) §1.5: reproducibility of the
evaluated representation, not a judgement that 2.110.0's `<br>` is wrong. Byte comparison in YADA's environment: **34 of
34** tables identical. A regression check, `eval/experiments/docling-docx/regression.py`, now runs YADA's own adapter
against the 34 evaluated HTML files, for any future upgrade. No HTML normalisation was added.

**Implementation.**
- `yada.providers.tables.docling`: converts the stored original once per document (`DocumentConverter`, DOCX only;
  imported lazily), each table as its `export_to_html` and its grid; `converter_version()` is recorded in `UnitConfig`.
- `tables.docx_grid` reads the stored `w:tbl` with the DOCX parser's secure fragment reader (rows, `w:tblGrid` columns,
  cell text at grid starts with `w:gridBefore`, `w:gridSpan`, `w:vMerge`); `tables.association_problem` verifies size and
  every cell's text, ignoring whitespace and soft hyphens. On the research corpus all 34 pairs verify.
- `UnitService`: DOCX tables are indexed only when the converted and stored table counts match and the pair verifies;
  otherwise the outcome event says why ("conversion failed: ...", "unverified: ..."), and the document ingests.
- Known limitation, not addressed: if LibreOffice is installed, Docling uses it to render drawings and metafile images
  (an external process it starts itself). It is not installed here; the evaluated output was made without it.
- Tests: 1,301 pass; ruff and mypy clean.

**S7 acceptance.** 42 of 42 documents ready; 114 of 114 tables indexed (none unverified or failed); 215 table FEUs (82
whole, 133 split); at most 512 by the counter and 1,509 by Ollama; zero embedding refusals; DOCX conversion 4.5 s for
the Privacy Act. Text FEU counts equal the baseline.

**S4 header repetition** (10 tables, 31 questions, as reported before running). Semantic: no gain (top-5 29 and 29;
two questions worse by one or two places); crowding slightly up. Lexical `any`: top-5 11 → 14, top-10 16 → 17, paired 7
better and 5 worse, the gains concentrated in the Privacy Act's credit-reporting tables; crowding up (largest share of
the top 5, 0.17 → 0.24). Overhead: +9.0% indexed tokens by the counter, +5.4% by Ollama, 78 → 84 FEUs. The population
is small and two-thirds one document; no general conclusion. Production does not repeat headers.

## J-044 · 2026-12-16 · Experiment closed; real Library re-ingested; regression and table retrieval baselines

- Kind: decision; operation; finding
- Record: contemporaneous
- Sources: reviewers' approval of 2026-12-15; `eval/corpus/benchmark/evaluations/regression-2026-12-16/`;
  `eval/experiments/table-indexing/` (`FINDINGS.md`, `PROPOSALS.md`, `runs/run-001/`)

**Decisions** ([`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) §1.6): representations and splitting retained;
header repetition off in production; S4 evidence kept; scratch libraries local and git-ignored; LibreOffice and
graphics deferred to the visual knowledge investigation; embedding spec IDs unchanged; S8 approved.

**S8, the real Library.** Backed up (`~/.local/share/yada-backups/2026-12-15-before-table-reingestion`, integrity
checked, originals byte-identical), then re-ingested through the product's restart path (each document made failed by
clearing its vectors, `IngestionRequests.request`, the worker). Before → after: 4 PDF documents, all ready; blocks 124 →
124; text FEUs 22 → 22 (per document 10, 2, 6, 4, unchanged); table blocks 1, now indexed (1 FEU, `pdf-text`); no
unverified or failed table; collections 3, memberships 7 → 7; originals unchanged; 23 FEUs, at most 352 tokens by
Ollama; semantic and lexical search return results. Block and FEU IDs changed; the 2 sessions' references may be
stale (accepted).

**Regression, local** (the 2026-11-29 evaluation's `run.sh local`, unchanged, on a re-ingested benchmark copy whose 9
documents keep every block and text FEU count and gain 25 table FEUs): 30 of 30 answered; blind hybrid-rubric quality,
old → new with the same judges: Qwen3.6 0.779 → 0.752, Gemma 4 0.846 → 0.843, Qwen3.8 0.931 → 0.879. Tool replay of
the 298 recorded searches: table FEUs reach H3 and C8 only; text FEUs are displaced in H3 (11, 4 holding ground truth)
and X3 (1); every search of the questions whose scores fell (R4, N1, W3, U2) is unchanged. No regression attributable
to table indexing; H3's displacement is the one effect, and did not lower H3's scores in this sample.

**Table retrieval baseline** (production libraries, 259 gold-table question instances of the 183 research questions):
semantic top-1/5/10 148/236/247, MRR 0.723; lexical `any` 96/162/194, MRR 0.503; answer-bearing FEU in the top 5:
220 and 158 of 254. Weakest: DOCX lexical (top-5 38 of 91, MRR 0.32), and multi-FEU tables' answer FEU (37 of 51 in
the top 5). Against Raw: semantic 229 → 236, lexical 135 → 162 top-5; against Docling HTML with generic splitting:
semantic unchanged, lexical −2. 9 failures (gold table outside the top 10 by both methods).

**Proposals awaiting approval** (`PROPOSALS.md`): the table investigation baseline (287 sessions, qwen3.6 32k research
profile, about 4–7 h, blind verdicts plus mechanical facts, five outcome classes); the paid regression (the four
frontier configurations, about $4–6, spend limit $15).

---

## J-045 · 2026-12-16 · Paid frontier regression; Milestone 1 closure review

- Kind: operation; finding; decision
- Record: contemporaneous
- Sources: reviewers' instruction of 2026-12-16 (Milestone 1 only); OpenAI's billing and pricing pages, read
  2026-12-16; `eval/corpus/benchmark/evaluations/regression-2026-12-16/` (`REPORT.md`, `run-frontier.sh`,
  `hybrid-frontier/`)

**Pre-flight.** The $100 credit grant (received 2026-11-25) had $86.77 left, expiring 2026-12-25; no payment method,
so no top-up is possible. The four models are served and their list prices unchanged. Found: models from GPT-5.6 on
bill uncached input as cache writes at 1.25× the input rate, which the benchmark's price file does not count;
2026-11-29 billed $5.89 against a ledger of $4.74. The expected bill (about $5.20, up to about $7) crossed the $6
threshold, so approval was asked; the reviewers accepted up to about $19 billed (the $15 ledger cap) with the original
price file.

**Run** (`run-frontier.sh`: `eval-2026-11-29/run.sh frontier` unchanged but for the data directory, run IDs and the
cap; 2026-12-16 09:56–10:09 UTC): 40 of 40 answered; no failure, curation, compaction or spending stop. Ledger $4.05
(2026-11-29: $4.13); billed $4.92 (cache writes $4.45 of it); balance after, about $81.85.

**Quality** (blind hybrid rubric, old and new mixed, five fresh judges; valid): Astra 1.000 → 0.992, Sol 0.994 →
1.000, GPT-5.6 Luna 0.971 → 0.950, GPT-6 Luna 0.951 → 0.964. Table FEUs appeared in C8 (all four; cited by three, all
scoring 1.00), H3 (GPT-5.6 Luna, uncited, 1.00) and U2 (GPT-6 Luna, uncited, 0.88 → 1.00). Every fall is on a
question whose recorded searches the replay found unchanged; the judges' deductions on the new answers concern no
table and no passage the new index stopped returning. **No regression attributable to table indexing**, local or
frontier.

**Closure review.** Milestone 1 (table discoverability) delivered: production table FEUs for Markdown, DOCX and PDF;
the real Library re-ingested; corpus acceptance; the table retrieval baseline of record
(`eval/experiments/table-indexing/FINDINGS.md`); regressions across the seven configurations. Known limitations are
recorded in `FINDINGS.md`. Proposed for the reviewers: close Milestone 1. Not begun, as instructed: the table
investigation pilot and runs, retrieval improvements, the main evaluation's expansion.

---

## J-046 · 2026-12-16 · Milestone 1 closed

- Kind: decision
- Record: contemporaneous
- Sources: reviewers' approval of 2026-12-16

The reviewers approved closing Milestone 1, table discoverability ([`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md)
§1.7). Accepted conclusion: no regression attributable to table indexing was identified across the seven evaluated
configurations and 70 investigations. The evaluation evidence and documented limitations are kept as recorded. The
ledger's under-count of OpenAI's bill is an outstanding issue (`docs/known-issues.md`), not fixed. Milestone 2 and
retrieval improvements are not begun.

---

## J-047 · 2026-12-16 · Investigator audits; Workstreams A and B agreed

- Kind: finding; decision
- Record: contemporaneous
- Sources: `eval/experiments/table-indexing/audit/` (`INVESTIGATOR-EXPERIENCE.md`, `TEXT-VS-TABLE-FEUS.md`,
  `probe.py`, `responses/`); reviewers' instruction of 2026-12-16; `docs/investigator-interface-plan.md`

**Audit 1, the investigator's experience of tables** (read-only; production tools on copies of run-001's
libraries):
- Discovery is uniform.
- Reading diverges: DOCX tables read as Word XML (19,725 to 900,766 characters) while search shows Docling HTML.
- Continuation fragments carry no header or position.
- PDF t09 lost its caption and notes in parsing.
- No production session has read a table block.

**Audit 2, text and table FEUs side by side:**
- Navigation and provenance use the same code for both.
- The gaps are generic:
  - no block type or composition shown;
  - unlinked FEU and block keys;
  - split FEUs read from their block's start;
  - multi-block FEUs navigate from their edges.
- Introduced by table indexing:
  - searchable and readable text diverge, because the table representation joined the unit builder but not the
    projection layer;
  - two tool texts still describe tables as outside FEUs.

**Decision** ([`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) §1.8):
- Workstream A, the generic investigator interface, comes first.
- Workstream B, table retrieval and investigation research, follows.
- The plan for A is proposed: no data model change and no re-ingestion; decisions D1–D5 open. No production code
  changed.
- **Refined the same day** (plan revision 2):
  - FEUs facilitate discovery; blocks facilitate reading and navigation.
  - FEUs carry a concise content type (Text, Table, Image, Code), with no block keys, offsets or counts in search
    responses.
  - There is no FEU-level navigation; reads from a split FEU enter its block at its position.
  - Usage check: 4 recorded `navigate_document` calls started from an FEU key, each with another route, so the tool
    is proposed for document-level references only.


---

## J-048 · 2026-12-16 · Workstream A implemented; acceptance; local regression

- Kind: implementation; finding
- Record: contemporaneous
- Sources: `docs/investigator-interface-plan.md` (§11); `eval/corpus/benchmark/evaluations/workstream-a-2026-12-16/`
  (`ACCEPTANCE.md`, `REPORT.md`, `replay-summary.json`, `behaviour.json`, `hybrid/`); audit probes
  `eval/experiments/table-indexing/audit/responses-after/`

**Implemented** in the toolbox and reading service, with no data, retrieval or representation change:
- the FEU content type (Text, Table, Image, Code) in search and `list_feus` lines, and FEU counts by content type in
  `read_document_info`;
- navigation recovery for an FEU key (explains, lists the FEU's first source block, does not move);
- reads from a split FEU entering its block at its position;
- descriptions, tool reviews and ADR 0003 corrected.

**Found and fixed during acceptance:**
- A Word table's first FEU span starts at its first row: an FEU now enters part-way only after an earlier FEU of
  the block.
- DOCX table spans count decoded characters while reads slice stored bytes: the entry offset is converted.

**Results:**
- **Tests:** 1,312 pass.
- **Probes:** only the intended responses changed.
- **Replay:** 298 of 298 calls identical apart from the content type.
- **Local regression, blind end-to-end means before → after:** Qwen3.6 0.745 → 0.766, Gemma 4 0.863 → 0.884,
  Qwen3.8 0.870 → 0.881.
- **Lost question:** Qwen3.8 lost N1 to the 600-second Ollama timeout after a 112k-token context built by wide
  searches. Its search breadth rose in this sample only (other models unchanged); one sample cannot attribute it.
- **Behaviour:** one navigation recovery (followed by a page read) and three reads from FEUs, none from a split
  FEU. The new paths are verified, but barely exercised by investigators.


---

## J-049 · 2026-12-16 · Workstream A closed

- Kind: decision
- Record: contemporaneous
- Sources: reviewers' approval of 2026-12-16; `docs/investigator-interface-plan.md` §13

**Approved and closed.** The scope is satisfied: content-type labelling, navigation through the canonical document
structure, FEU navigation recovery, fragment-aware reading. The acceptance tests, search replay and local regression
suffice; no frontier evaluation is required.

**Verified, not demonstrated.** Implementation correctness is verified; investigator benefit remains unmeasured.

**Limitations recorded:**
- DOCX read positions are byte offsets labelled characters (`docs/known-issues.md`);
- investigators barely used the new paths;
- one isolated Qwen3.8 context-growth episode, not attributed.

Workstream B is not begun.

---

## J-050 · 2026-12-17 · What the existing evaluations say about answering from tables

- Kind: observation; understanding
- Record: contemporaneous
- Sources: reviewers' instruction of 2026-12-17; `eval/experiments/table-indexing/audit/EXISTING-EVIDENCE.md`

A read-only review of the evidence already collected, before Workstream B. No session was run, nothing re-judged, no
code changed.
- **One evaluation** holds judged answers to table-dependent questions: the BERT raw-table baseline (J-025), 24
  questions with a gold table, one model (Qwen3.6), one sample.
- **On those 24 [measured]:** Base 24 correct; Raw 18 correct, 6 partial; none wrong.
- **No judged answer exists** for Markdown or DOCX tables, for Docling-derived representations (D, E), or for
  descriptors. No production or benchmark session has read a table block.

**Interpretation (at the time):** a narrow comprehension problem, when the analyser answered from flattened PDF text
in a search hit without the surrounding prose. The evidence could not separate representation from investigator
behaviour. Revised by J-052.

---

## J-051 · 2026-12-17 · Local model selection; BERT Base vs Raw repeat approved

- Kind: decision
- Record: contemporaneous
- Sources: reviewers' instructions of 2026-12-17; the benchmark reports cited in J-044 and J-048

- **Existing evidence compared** (blind end-to-end means on the main evaluation):
  - Qwen3.6 0.729–0.779;
  - Gemma 4 0.843–0.884, with no failed tool calls in any run, at 2–3.4 times Qwen3.6's time;
  - Qwen3.8 0.870–0.931, with 600-second timeouts, at 4–12 times Qwen3.6's time.
- **Decision:** repeat the BERT Base vs Raw analyser once with Qwen3.6 and Gemma 4.
  - Scope: the 24 table-dependent questions, one fresh session per question, condition and model (96 sessions).
  - Code: from a separate checkout of the original implementation, on copies of the preserved libraries.
  - Judging: blind, with run-001's 48 answers.
  - No Qwen3.8.

---

## J-052 · 2026-12-17 · The Raw degradation did not reproduce; replication accepted

- Kind: experiment; observation; decision
- Record: contemporaneous
- Revises: J-025's and J-050's interpretations
- Sources: `eval/experiments/table-raw-baseline/runs/bert/repeat-001/` (`CRITERIA.md`, recorded before execution;
  `RUN-LOG.md`, `REPORT.md`, `FAILURES.md`, `analysis.json`, `judging/`); `runs/bert/run-002-qwen3.6/`,
  `runs/bert/run-002-gemma4/`; reviewers' acceptance of 2026-12-17

- **Reproduction:**
  - Code: checkout `cd5f07d`, whose `src/` and harness are identical to run-001's `2f86eef`.
  - Libraries and settings: byte-identical copies of the libraries; agent settings equal to run-001's records; same
    model digests.
  - Answers: all 96 sessions answered.
  - Runner change: `--profile` only.
- **Judging:**
  - One fresh agent judged all 144 answers blind, with run-001's prompt.
  - It agreed with run-001's judge on 46 of 48.
- **Answer quality, 24 questions [measured]:**

  | Run | Base | Raw | Raw − Base | Questions Raw worse / equal / better |
  |---|---|---|---|---|
  | Qwen3.6, run-001 re-judged | 0.979 | 0.854 | −0.125 | 7 / 16 / 1 |
  | Qwen3.6, new | 0.917 | 0.896 | −0.021 | 2 / 21 / 1 |
  | Gemma 4, new | 0.938 | 1.000 | +0.062 | 0 / 21 / 3 |

  No answer was wrong in any run.
- **Failure patterns [measured; classes coded by one coder]:**
  - **The original pattern** (a misassociation in an answer given from search results only): 4 in run-001, 1 in the
    new Qwen3.6 run, 0 with Gemma 4.
  - **Qwen3.6 misassociations:** 5 in each run. In the new run, 3 of them were in Base, after reading the section.
  - **Gemma 4:** answered 23 of 24 Raw questions from search results only, all correct.
- **Process [measured]:**
  - Raw reached the table sooner (median call 2) for both models.
  - Raw used fewer input tokens: about 45% fewer for Qwen3.6 and 56% for Gemma 4.
- **Pre-set labels:** Qwen3.6 inconclusive; Gemma 4 not observed.
- **Decision (reviewers):**
  - The replication is accepted.
  - The original Raw degradation has not reproduced at a comparable magnitude.
  - Gemma 4 shows that answering directly from raw table search results can be both accurate and efficient.

**Interpretation:**
- run-001's gap is better described as run-to-run variation around a Qwen3.6 tendency to misalign values in
  flattened PDF tables, in either condition.
- Answering from a search hit is not by itself a cause of error.
- One sample per cell; one PDF.

---

## J-053 · 2026-12-17 · Workstream B to be re-examined: sufficiency of table evidence

- Kind: question; decision
- Record: contemporaneous
- Sources: reviewers' instruction of 2026-12-17

**Decision:** the justification and objectives of Workstream B are to be revisited.

**Framing:**
- YADA is an investigative agent, not a table question-answering system. The ambition is closer to an accountant
  investigating years of records for discrepancies than to answering isolated facts.
- Factual retrieval stays important, and Raw's accuracy and efficiency are to be preserved.
- The broader challenge is questions whose evidence lies beyond single retrieval units:
  - rows far apart;
  - reasoning across rows and columns;
  - aggregations needing complete coverage;
  - anomalies, inconsistencies and patterns;
  - a table as a whole;
  - relationships across tables and documents.
- The investigator should set the depth and breadth of its investigation by the question.

**Central research question:** *Can YADA recognise and acquire sufficient table evidence to answer a question,
irrespective of how that evidence is distributed across retrieval units?*

**Next steps, as instructed:**
- Review Workstream B's objectives, the evaluation corpus and its coverage, and the gaps.
- Propose a baseline on the current implementation.
- Keep answer correctness apart from evidence sufficiency.
- No assumption that the current implementation fails; no new tools, representations or prompts before the
  baseline.
- No experiments or implementation yet.

---

## J-054 · 2026-12-18 · Workstream B review; text-investigation methodology reviewed

- Kind: observation; understanding
- Record: contemporaneous
- Sources: `eval/experiments/table-evidence/REVIEW.md` (2026-12-17); `eval/experiments/table-evidence/TEXT-METHODOLOGY.md`;
  reviewers' instruction of 2026-12-18

**Workstream B review** (`REVIEW.md`, read-only):
- Workstream B's objectives study the reading of one discovered table. They define no evidence sufficiency.
- The table corpus holds large, multi-unit tables, but its questions are almost all single-cell or single-row.
- No table question tests:
  - distant rows;
  - complete-coverage aggregation;
  - anomaly detection;
  - understanding a whole large table;
  - relationships across documents.

**Text methodology review** (`TEXT-METHODOLOGY.md`, read-only), as the reviewers asked before approving objectives:

| | State |
|---|---|
| **Have** | A ground-truth schema separating evidence from interpretation (components → required claims → evidence, with alternatives), on 10 of 50 questions, two of them cross-document. A hybrid rubric separating correctness from grounding, validated by three-judge agreement. Blind judging. Per-passage acquisition from traces (read, glimpsed). Detailed effort measures |
| **Measured, never interpreted** | Passage acquisition, recorded as "not a quality measure"; content coverage |
| **Missing, for text and tables alike** | Claim-level acquisition; correctness read against acquisition; support by *acquired* (not cited) evidence; distribution labels on retrieval units; calibration of effort to need; ground truth for 40 questions; repeat runs; validation of the matcher |
| **Open limitations bearing on this** | AL-09 (depth is the model's choice), AL-10 (coverage tools unused), AL-16 (gaps filled from the model's knowledge, undetected) |

**Interpretation:** tables fit the text framework as one form of evidence. Distributed table evidence is the
counterpart of distant-connection and multi-evidence text questions.

---

## J-055 · 2026-12-18 · Decision 1: Workstream B objectives approved

- Kind: decision
- Record: contemporaneous
- Sources: reviewers' decision of 2026-12-18; `eval/experiments/table-evidence/REVIEW.md` §1.1;
  [`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) §1.9

**Approved with refinements:**
- **Framing:**
  - YADA is fundamentally a researcher and investigator; tables are one form of evidence within that capability.
  - Workstream B keeps tabular evidence as its immediate subject, but its evaluation methodology must apply to
    evidence of any kind.
  - It reuses and extends the text-investigation framework, rather than building a separate one.
  - Textual evidence is included as a comparator, to establish whether differences are specific to tables or more
    fundamental.
- **Objectives:**
  - B-O1, capability (baseline);
  - B-O2, diagnosis, table-specific or shared;
  - B-O3, efficiency, only once capability is established;
  - B-O4, research directions after diagnosis.
- **Distinctions to preserve:**
  - acquisition vs utilisation;
  - sufficiency vs exhaustive coverage (the evidence required depends on the question);
  - capability vs efficiency.
- **Separately measurable:** answer correctness, evidence acquisition, evidential support and investigative effort.
- **Not predetermined:** delegation, deterministic computation, specialist agents and alternative representations
  remain potential directions, to be considered after baseline failures are diagnosed.
- **Not covered by this approval:**
  - the corpus;
  - the question count;
  - models and sampling;
  - production limits;
  - replacing `table-indexing/PROPOSALS.md` A (the 287-question plan).
- **Next:** Decision 2, the corpus. No experiments or implementation.

---

## J-056 · 2026-12-18 · Decision 2: a staged corpus, with a constructed organisation

- Kind: decision; observation
- Record: contemporaneous
- Sources: reviewers' decision of 2026-12-18; `eval/experiments/table-evidence/CORPUS-OPTIONS.md`;
  `eval/experiments/table-evidence/checks/ACTS-CROSS-DOCUMENT.md` (`acts_join.py`, `acts_join.txt`);
  [`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) §1.10

**Decision 2, with refinements:**
- **D2.1 · Staged expansion (Option 4), approved:**
  - the existing corpus, for continuity and comparison;
  - constructed records, for controlled investigation and precise ground truth;
  - real-world multi-year records later, informed by the baseline.
- **D2.2 · Constructed records:** a coherent fictional organisation with an underlying history, not isolated documents
  written around questions.
  - **Consistency:** entities, transactions and events are consistent across documents and periods.
  - **Investigations it must support:**
    - discrepancies within one document;
    - discrepancies visible only across individually consistent documents;
    - evidence spread across documents, tables, prose and periods;
    - conclusions needing complete coverage;
    - relationships to be discovered, not supplied by the question.
  - **Ground truth** is independently verifiable, including the evidence that justifies each conclusion.
  - **Negative investigations** are included: a justified conclusion of absence is distinguished from a failure to
    find existing evidence.
  - **No artificial cues.**
  - Document types are illustrative, not an approved inventory.
- **D2.3 · Prose-only twins, approved:**
  - They preserve evidential equivalence, not only factual equivalence: no summarising away investigative
    complexity, no conclusions made more explicit.
  - Each representation is evaluated in a separate library.
- **D2.4 · Text comparator, approved:** the 10 ground-truth questions plus A3, F2 and N3.
- **D2.5 · Privacy Act and Acts Interpretation Act:** verify, and include only if meaningful. **Checked the same
  day (read-only):**
  - 14 amending Acts appear in both legislation histories, with names and assent dates agreeing exactly.
  - Their weight is uneven: No. 46, 2011 is cited by 113 AIA rows and 5 Privacy Act rows; No. 197, 2012 by 291
    Privacy Act rows and 1 AIA row.
  - The Privacy Act's text cites the AIA 14 times.
  - No. 33, 2016 is listed in the Privacy Act's legislation history, but cited by none of its amendment-history rows.
    Unexplained, and not established as a discrepancy.
  - **Assessment:** a substantive, deterministic cross-document case needing complete coverage of four tables.
    Recommended for inclusion, after a manual check.
- **D2.6 · NIST SP 800-53:** deferred, until a capability is found that the current corpus cannot cover.

**Not approved:** the constructed corpus's specific design, size and document inventory.

**Next:** a design for the constructed corpus. No generation, experiments or production change before it is
reviewed.

---

## J-057 · 2026-12-18 · Constructed corpus design; real-data feasibility; evaluation principle

- Kind: decision; observation
- Record: contemporaneous
- Sources: `eval/experiments/table-evidence/CONSTRUCTED-CORPUS-DESIGN.md`; `REAL-DATA-FEASIBILITY.md`; reviewers'
  instruction of 2026-12-18

**Constructed corpus design proposed:**
- a fictional water utility over three years;
- world → books → documents, with provenance sidecars;
- discrepancies introduced as causes;
- independent re-derivation and a consistency sweep;
- prose twins in libraries T and P.

**Reviewers' decisions on it:**
- a water utility is acceptable, subject to a real-data feasibility check;
- the size is acceptable in principle, if evaluation stays manageable;
- DOCX first;
- the other design decisions pending.

**Evaluation principle (reviewers, standing):**
- The speed of the experimental feedback loop is the primary concern.
- Prefer deterministic verification; small, targeted evaluations per research question; representative controls for
  interventions.
- Reserve full matrices for baselines and significant regression checks.
- Estimate runtime before proposing substantial runs.
- The scope of an evaluation must be proportionate to the decision it informs.

**Feasibility, time-boxed [checked on pages read]:**
- **Thames Water:**
  - Publishes APR tables as xlsx for 2020-21 to 2025-26, and amendments for four years.
  - Its 2023-24 amendment summary lists corrected totals, transposition errors, prior-year capex corrections and
    cross-table identities.
  - Its terms reserve all rights and forbid changes to downloaded content, so the data can't be modified,
    re-rendered or committed.
- **Northumbrian Water:** publishes APR tables for 2022-23 to 2025-26 as xlsx and CSV under CC BY 4.0, in the same
  Ofwat table set.
- **Ofwat** pages refused automated access. Octopus Energy was not pursued.

**Recommendation:**
- approach 2 (real records with controlled synthetic modifications) on an openly licensed company's APR tables,
  under a fictional identity;
- inherited inconsistencies catalogued before any modification;
- synthetic transaction-level records where the APR has none.

**Next, if approved:** a deterministic probe of the NWG files, which needs approval to download them.

---

## J-058 · 2026-12-18 · Back to first principles: one large table in one document

- Kind: decision; observation
- Record: contemporaneous
- Sources: reviewers' instruction of 2026-12-18; `eval/experiments/single-table/PROPOSAL.md`

**Decision (reviewers):** before any multi-document corpus, establish whether YADA can investigate one large table in
one DOCX document.
- **Conditions:** evidence spread across many production FEUs; current production code, tools, prompts,
  representations and limits; one model; few scenarios.
- **Capabilities, in progression:**
  - factual control;
  - rows within one FEU;
  - distant rows;
  - distributed discrepancies;
  - complete coverage;
  - negatives.
  Each is tested with directed and open questions.
- **Progression after that:** several tables, mixed table and prose, several documents, then table-versus-prose
  and real-world investigations.
- **Deferred:** implementation of the constructed corpus (J-056, J-057). The design is kept.
- **NWG download:** approved, subject to its licence.

**Northumbrian Water checked [measured]:**
- Licence: CC BY 4.0 confirmed.
- The 2025-26 APR CSV holds 122,642 long-format rows, for one year.
- The largest tables: 4B, 454 populated lines × 50 columns; 7K, 239 populated lines × 36 columns.
- **Not suitable:** no table of thousands of rows, and exact negative ground truth would need an audit of inherited
  values. Files kept in scratch, not the repository.

**Proposed:** a deterministic synthetic payments register.
- 1,000 rows × 7 columns, an estimated 60–120 FEUs.
- Planted: a duplicate payment about 750 rows apart, split payments under a threshold, and a missing payment ID,
  with benign look-alikes and a clean-by-construction sweep.
- 10 scenarios, directed and open, positive and negative.
- The four measures, with exact acquisition from unique payment IDs.
- Qwen3.6 on the 32k profile; about 15–40 minutes of sessions.

---

## J-059 · 2026-12-18 · Single-table run-001: directed questions work; the whole-table question never finishes

**Ran:** 8 of the 12 approved sessions (S1–S8, 1,000-row register, Qwen3.6 32k, production unchanged). Stopped by
the reviewers at about 4 h against an estimate of 15–40 min.
- **Not run:** S9, S10 and the 200-row comparison.
- **Report:** `eval/experiments/single-table/runs/run-001/REPORT.md`.

**Directed questions (S1–S7) work:**
- every required row acquired, all through lexical search and its "no more" count;
- right conclusions; no unsupported IDs or amounts;
- 22–52 s each without a pause.

**The negatives (S5, S7) are justified absences:** search covered the whole domain.

**Overstated suspicion:** S4 states the duplicate as fact. S6 calls the near-threshold payments "structuring …
smurfing". The ground truth calls both patterns needing follow-up.

**The whole-table question (S8) failed on utilisation, not acquisition:**
- It saw 731/1,000 rows and searched for the missing PAY-00601 (0 hits).
- Then it ran out of 8 steps × 3 processes without answering, in 1 h 42 min.
- **Why:** prefix probes that lexical search cannot answer, re-reads that return 2–3 rows of Word XML, repeated
  searches (AL-17), and about 15–20 min of curation per pause.

**Lesson on runtime:** a session that pauses costs a curation of about 15–20 minutes. Estimates for whole-table
questions must assume every resume is used.

---

## J-060 · 2026-12-18 · Why curation takes so long (run-001, no new inference)

**Source:** `eval/experiments/single-table/runs/run-001/curation/CURATION-ANALYSIS.md`, from the database and the
Ollama server log.

**Where the time goes. [M]**
- **Curation** took 13,294 of the run's 14,203 s (94%).
- **Within curation:**
  - condensation decode 42%;
  - condensation prefill 35%;
  - selection decode 13%;
  - model swaps about 2%.
- **The curator** is gemma4:31b (dense), with `num_ctx` 262,144, `num_predict` 24,000 and thinking on. It runs at
  120–170 tokens/s prefill and 12–17 tokens/s decode on the M4 Max (62 and 5.8 at 157k tokens). The investigator
  runs at about 1,000 and 80.
- **Swapping:** every switch between the two models evicts the other (predicted 56.8 GiB against 9–24 GiB free).
  It costs about 25 s per curation, which is real but not the bottleneck.

**Why condensation is so heavy. [M]**
- Selection keeps nearly every event, so condensation reads the whole history: 30k–157k tokens, mostly
  `search_collection` HTML; Word XML is 8–22%.
- It then writes 4k–24k tokens, mostly thinking. Two calls hit the 24k cap.
- Each curation starts again from the original log, so S8's inputs grew 30k → 67k → 157k.
- Five failed selections ("replied without calling a tool") cost about 4.5 min each and were retried at every
  step.
- The characters ÷ 4 token estimate is up to 2× short for this content.

**Quality, not just time. [M]** S8's condenser twice replaced the history with the conclusion ("PAY-00601 is
missing"); the investigator still did not answer.

**Corrections to J-059 and the report:**
- Curation is triggered by context overflow, not by pauses.
- S9 ran 1 h 35 min.

**Open hypotheses:** thinking share, `num_ctx` cost, model choice, memory pressure from the concurrent app.

**Missing instrumentation:** Ollama durations per call, the curator's messages and thinking per call, residency and
memory.

---

## J-061 · 2026-12-18 · Frontier baseline (run-002): the architecture works; the step limit and curation remain

**Report:** `eval/experiments/single-table/runs/run-002/REPORT.md`.

**What ran:**
- **Investigators:** `gpt-6.2-astra` and `gpt-6.2-sol` (reasoning high), on run-001's libraries, questions, tools
  and prompts.
- **Unchanged:** the 27,648-token prompt budget, 8 steps and 2 resumes.
- **Changed:** the output limit is 16,384 (run-001: 4,096).
- **Curator:** `gpt-6-luna` (reasoning low) through a new Responses API curator (`ResponsesCurator`): the same
  prompts and rules; the Ollama curator unchanged.

**Results:**
- **Verdicts** (blind judge): Astra 10 correct, 1 partial, 1 not_found; Sol 9 correct, 1 partial, 2 not_found; none
  wrong.
- **S8** (the ID gap) correct in 27–47 s; Qwen never finished it.
- **S10** (the open review) unfinished at the step limit for both models.
- **Cost and time:** $5.45 in all, about 7–9 minutes per model for all 12 sessions, no limit reached.
- **Curation:** median 17.5 s (run-001: 11–47 min), $0.24 in all.

**Still open:**
- Condensation to a bare conclusion persists, and Sol r200 S9 ignored three such histories (as Qwen in run-001 S8).
- Six selections never submitted.
- r1000 S9's correct "none outside the year" rests on 4–27% of rows (unsupported absence).
- S4's duplicate is stated without "needs follow-up".

---

## J-062 · 2026-12-19 · Curation: deterministic assembly tried end to end; worse than condensation on whole-table questions

**Record:** `eval/experiments/curation/JOURNAL.md` (C-001, C-002); report `eval/experiments/curation/runs/e2e-001/REPORT.md`.

**What ran:**
- **Implementation:** deterministic assembly, an experimental alternative to condensation (b526ad9; default
  unchanged).
- **Evaluation:** A (condensation) against B (assembly), 18 Sol and Luna sessions over S9 r200, S8 r1000 and S7.

**Results:**
- **Overall:** A 9/9 correct; B 5/9.
- **Curated sessions:** A 4/4 correct, B 1/5.
- **B's failures:** a re-retrieval loop on table pages larger than the room. $5.90 in all.

---

## Hypothesis index

Updated in place as an index; the entries above are the record. Entries J-021 to J-062 stated no new indexed
hypotheses; their open questions are listed in [`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) §6.

| Id | Hypothesis | Stated | Status |
|---|---|---|---|
| E01-Q | What information a model needs to describe a table accurately and richly (research question, not a hypothesis) | J-003 | Open; reshaped by J-005 and J-009 |
| R-H1 | Structure-preserving extraction is a precondition: PDF text loses structure that readers then cannot recover | J-004 | First half supported: PDF text loses columns, spans, header levels, most notes and, on real tables, row boundaries (J-014). Whether readers can recover it is Track A's (input contrasts) |
| R-H2 | A deterministic, source-only table card is about as discoverable as an LLM description | J-004 | Superseded by J-009 (discovery is downstream); its deterministic-baseline idea lives on in Track A |
| R-H3 | LLM descriptions add derived or unsupported claims at a measurable rate | J-004 | Open (Track A faithfulness) |
| R-H4 | Caption, notes and context carry much of what makes a table discoverable | J-004 | Open. Observed only: DOCX concrete captions (outside the table block) outrank their tables (J-030); not tested, caption enrichment deferred (J-036) |
| R-H5 | Only bounded representations scale towards 1,000 × 100 | J-004 | Open (Track A size run) |
| R-H6 | Page images recover structure PDF text loses, with misreadings | J-004 | Open (Track A input contrasts) |
| X2-H1 | Descriptions help most on semantic-equivalent and conceptual queries | J-007 | Supported (preliminary) for conceptual queries in both methods; for semantic equivalents, lexically (B, C) and semantically only in C, not B (J-008) |
| X2-H2 | Raw content does at least as well on explicit and fact queries, and better lexically | J-007 | Semantically yes; lexically not supported: descriptions helped lexical fact queries too (J-008) |
| X2-H3 | C keeps A's strengths and adds B's, unless dilution | J-007 | Partly: C matched A semantically and was best lexically (J-008) |
| X2-H4 | D does at least as well as C at table level | J-007 | Supported (preliminary) semantically, with two chances per table (J-008) |
| X2-H5 | Near misses are told apart by captions in A and stated scope in B | J-007 | Partly: B and C fixed two cases A missed; one failure in all (J-008) |
| X2-H6 | B may raise false positives on unavailable queries | J-007 | Not observed: top scores barely changed; close tables ranked first in every condition (J-008) |
