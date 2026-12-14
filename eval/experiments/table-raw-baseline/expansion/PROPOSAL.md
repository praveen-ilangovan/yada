# Raw table baseline: cross-document expansion, proposal for approval

Status: **revised 2026-12-14, not executed.** Nothing has been embedded, searched or asked.
- **Approved:** X1–X4 and X7.
- **Approved with refinements:** X5 and X6. They are now §4.3–§4.4 (labels and failure classification), §5 (metrics)
  and §6 (acceptance).
- **Prerequisite done:** the DOCX representation investigation (`../audit/docx/FINDINGS.md`).
- **Only profiling was done.** The candidate documents were profiled read-only with YADA's existing parsers and
  content readers: `../audit/expansion/profile.py` and `profile.json`.
- **Unchanged:** the BERT runs (run-001, descriptor-001, descriptor-single-001), the audits, production code,
  parsers, models and limits. Descriptor research stays parked.

## 1. Objective and boundaries

**Objective.** Find what raw table representations can and cannot do for discovery, across PDF, DOCX and Markdown and
across table structures. The aim is to find genuine limitations of Raw, not to make a case for any other
representation.

**Conditions:**
- **Base:** today's text FEUs.
- **Raw:** the same text FEUs plus each table block's content exactly as YADA's content reader returns it.

**Raw is built exactly as in run-001** (`run.py` `table_units`):
- **Text.** The block's content, byte for byte: Markdown source, DOCX `<w:tbl>` XML, or PDF text.
- **Units.** The content goes through YADA's existing unit builder, with its 512-token budget and `approximate_tokens`
  counter. A table that fits is one unit, and a larger one is split by the builder's own rules.
- **Link to the table.** Each unit's span is its table block, with the block's structural section ancestry.

**Not introduced:** caption enrichment, descriptors, new serialisation, FEU changes, other parsers, OCR, vision
extraction, and any manual reconstruction of table content.

**Extraction gaps stay in the results.** Where extraction is incomplete, the affected questions are labelled before
the run and reported, not excluded.

**Analyser deferred.** No analyser sessions until the direct retrieval results have been reviewed.

## 2. Dataset

Two corpora, chosen for different jobs.

### 2.1 Corpus A: real documents in one combined library

Cross-document and within-document competition, as a user's collection would have it.

| Document | Format | Text FEUs | Table blocks (YADA) | Raw units | Why it is included |
|---|---|---|---|---|---|
| BERT paper (`pdf/document-001`, CC-BY-4.0) | PDF | 53 | 8 | 8 | The completed baseline, re-measured among other documents; near-miss pair (T2/T3); 3 tables misaligned with their section |
| Wellbeing guidance (`pdf/document-006`, OGL-UK-3.0) | PDF | 156 | 33 | 44 | Real government PDF: flooding tables WF1/WF2 and a third one (near-miss trio); a table continued onto the next page (WA1); a genuine multi-page table (Annex 3, pp. 64–73, 10 blocks); text-heavy framework tables; layout blocks the parser reports as tables (§4.2) |
| Privacy Act 1988 (`docx/document-004`, CC-BY-4.0) | DOCX | 483 | 10 | 761 | Merged title row and marked header rows (PGS); near-miss tables (retention periods PRP/PIR; permitted uses PGS/PCU); very large history tables (217 and 443 units); XML split by the builder |
| Concrete appendices (`docx/document-006`, CC-BY-4.0) | DOCX | 22 | 12 | 410 | Nine near-identical result tables (B-2 to B-10); vertical merges; captions as separate paragraphs; cell text under 1% of the XML; no headings |
| Node.js fs documentation (`markdown/document-004`) | MD | 400 | 4 | 4 | Two near-miss pairs (two file-mode tables, two glob tables); code-identifier vocabulary; topic only in headings and prose |
| GitHub writing guide (`markdown/document-005`, CC-BY-4.0) | MD | 51 | 3 | 3 | Simple pipe tables with examples and markup in cells; no captions |

Totals: 1,165 text FEUs and 1,230 table units.

**Not selected:**
- Acts Interpretation Act (DOCX): it repeats the Privacy Act's structure.
- The surveillance forms document (DOCX): layout forms, not data tables.
- The RAG tables (DOCX): no header marks, and a third DOCX document adds little.
- Other PDFs: their tables are untested.

### 2.2 Corpus B: Experiment 01's 12 synthetic tables, one library per format

Controlled structure. The same table and the same questions in each format, so format and extraction effects can be
separated from content.

| Table | Feature it isolates |
|---|---|
| T01 seed bank | tiny |
| T02 water quality | units and notes |
| T03 regional quarters | two-level header (merged column group) |
| T04 budget | row groups and subtotals |
| T05 timetable | merged cells, no caption |
| T06 risk register | free-text cells |
| T07 PM2.5 | wide (17 columns) |
| T08 maintenance | large, multi-page, repeated header |
| T09 assay | large, multi-page, no repeated header |
| T10 survey | three-level header |
| T11 energy | time series |
| T12 compatibility | sparse matrix |

Each format library holds the 12 one-table documents with their context paragraphs and captions. Profile: Markdown 1
unit each except T08 (10) and T09 (6); DOCX 3–219 units; PDF 1 block each except T08 (6 blocks) and T09 (4 blocks).

The limits of this corpus are recorded in §7. Its tables are synthetic, with invented vocabulary and clean layouts,
and only 12 compete in each library.

### 2.3 Feature coverage

| Feature | Corpus A | Corpus B |
|---|---|---|
| PDF / DOCX / Markdown | 2 / 2 / 2 documents | all 12 tables in each |
| Small tables | BERT T4 (130 tokens), GitHub, Node fs, WF1 | T01 |
| Large tables | Privacy history tables (217 and 443 units), concrete (21–102 units), Annex 3 | T08, T09 |
| Simple headers | Node fs, GitHub, WF1/WF2 | T01, T02, T11 |
| Hierarchical headers | BERT T2, T3, T6, T8; PGS (merged title, two header rows) | T03 (two levels), T10 (three) |
| Merged cells | PGS, concrete (vertical merges) | T03, T05, T10 |
| Captioned | BERT, wellbeing (caption inside the PDF block); concrete (caption as a paragraph) | 11 of 12 |
| Uncaptioned | Node fs, GitHub; Privacy (title as a row inside the table) | T05 |
| Multi-page | WA1 (continuation block), Annex 3 (10 blocks) | T08, T09 (PDF blocks; DOCX and Markdown as one block) |
| Closely related tables | BERT T2/T3; WF1/WF2/flooding valuations; PRP/PIR, PGS/PCU; concrete B-2 to B-10; Node fs pairs | few (unrelated topics by design) |

## 3. Questions

### 3.1 Reuse (used verbatim; the discovery-002 draft questions were never reviewed, so they go through the same review as new ones)

| Source | Corpus A | Corpus B |
|---|---|---|
| BERT run-001 (`../questions.json`) | 30 (24 with a gold table, 4 absent, 2 prose controls) | – |
| Experiment 02 (`table-retrieval/queries.json`) | wellbeing 8 (+1 absent), Privacy 5 (+1), concrete 6 (+2), GitHub 2 (+1) | – |
| Discovery-001 | PGS: P1–P5; N1, N2 (N2 now has an answer, PRP) | T03: H1–H6; T05: S1–S5 |
| Discovery-002 draft | PIR 4, PRP+PIR 1, PCU 3, FSC 3, MDS 1; absent N3–N5 | T01 3, T02 4, T04 4, T06 3, T10 3, T12 3 |
| Total reused | about 78 | 31 |

### 3.2 New questions, to be drafted after approval

- **Corpus A, about 30 new questions:**
  - wellbeing: Annex 3 multi-page values (questions on rows from early, middle and late pages), WA1's continuation,
    the flooding trio's third table, framework tables;
  - Privacy: history tables (when a provision was amended), agencies;
  - concrete: further distinctions among B-tables;
  - Node fs: octal digits and globs, including near misses;
  - GitHub: colour models and relative links.
- **Corpus B, about 10 new questions:** T07, T08 (rows on later pages), T09 (rows past the first block), T11.

**Each question records:**
- gold table(s), `needs`, and near-miss tables;
- the expected answer and the evidence from the source document;
- `prose` (answer only in the table, also in prose, partly, or prose only);
- its discovery need: explicit term, paraphrase or conceptual, value lookup, comparison or relationship, or
  distinguishing similar tables. Absent questions and prose controls are included.

**Target:** at least 4 questions for each need in each format, and at least one near-miss question for each group of
related tables.

### 3.3 Authorship and bias control

- **The reused questions were sighted.** Their authors knew the tables, but they were written before Raw was measured.
- **I will draft the new ones from the source documents.**
- **Independent subset (approved, X4).** An independent agent writes about 20 more, given only the source documents
  (pages or files) and the five need types. It is kept blind to the Raw representations, the unit texts, the
  integrity records and every retrieval result, and its brief names none of them.
- **Review.** You review all new questions before freezing.

## 4. Integrity checks (per selected table, before any search)

### 4.1 Recorded for each table (`integrity.json`, frozen with the questions)

| Field | How |
|---|---|
| Format and characteristics | header levels, merges, caption location, pages, size: annotated from the source (Exp01: from the logical model) |
| Parsed representation and known parsing limits | the raw text, plus B1's measures where they exist (cells found, rows on their own line, notes found, caption found). Exp01's ground truth gives exact checks for Corpus B. |
| Raw token counts | `approximate_tokens` per unit at build; Ollama's count for every unit at build |
| Structural section | the block's section ancestry in YADA |
| Semantic section | the section(s) whose text refers to the table by label or title. Identified by reading; "not identifiable" where nothing refers to it. |
| Aligned? | yes / no / partly / not identifiable. Recorded as a **semantic navigation limitation**, separate from retrieval results; it does not enter the direct retrieval metrics. |
| Truncation, omission, fragmentation | truncation is impossible (`truncate: false`; an over-limit unit stops the run). Omission: cells, captions or notes missing from the block (PDF notes lost; T09 PDF caption lost). Fragmentation: units per table, cuts inside XML tags, units without cell text, a table split over several blocks, a cell split across blocks. |

### 4.2 Blocks the parser calls tables but are not

The wellbeing PDF yields 33 table blocks. Some are layout boxes or paragraphs. For example, block 4 begins "Where no
high-quality research or evaluation evidence…". They stay in Raw, because they are what the pipeline produces, and
each is labelled `false positive` in `integrity.json`. Their effect (displacing other units) is measured, not removed.

### 4.3 Question-level evidence labels (frozen before any embedding)

**Required evidence.** Every question with a gold table lists **all** the evidence an answer needs, as separate items.
- **A single lookup** has one item: the cell, plus the row and column labels that identify it.
- **A comparison** has one item per compared value.
- **A question needing two tables** has items in each.
- **A question answered by a caption or note** names that.
- **Location.** Each item records where it is in the source document: page or section, row and column.

**Labels.** Each item carries three labels, fixed from the source and the parsed blocks before any embedding:

| Label | Values | How it is decided |
|---|---|---|
| Extraction | `present` / `absent` / `partial` | Is the item's text in the gold table's canonical block (or, for a caption that YADA keeps as a paragraph, in that paragraph's block)? `partial`: some of it, e.g. a cell split across PDF blocks, a lost note marker. |
| Co-location | `with identifiers` / `separated` / `n/a` | Does one unit hold the item together with what identifies it (its row label, column heading, and the table's title or caption where the table has one inside the block)? `separated`: they are in different units or blocks (DOCX cuts, a PDF continuation block, a header only in the first unit). `n/a`: extraction `absent`. |
| Spread | number of units | How many units the question's items occupy (1 = all in one unit) |

The DOCX investigation shows what these labels will often say for DOCX. The header rows are only in a table's first
units and captions are paragraphs, so most DOCX value questions will be `separated` before any search
(`../audit/docx/FINDINGS.md` §4).

### 4.4 Failure classification (applied after the run, with evidence)

**When it applies.** Every question whose gold table, or one of its required evidence items, is outside the top 5 of a
measure in §5.5 gets a classification for that measure.

**The categories:**
- **Extraction failure:** required source information is absent from the canonical representation (the label is
  `absent` or `partial`).
- **Representation failure:** the information is retained, but represented in a way that impairs discoverability. For
  example, the unit's text is dominated by markup or metadata, or the PDF's flattened header leaves values unaligned.
  The evidence must name what impairs it, such as the unit's cell-text share or the absent alignment.
- **Unit construction failure:** related information is separated across units. The evidence is the `separated` or
  spread label, plus the units that hold the parts.
- **Retrieval failure:** an adequate representation exists (present, co-located, readable) but is not retrieved in
  the top 5. The ranking records what outranked it: a near-miss table, a prose unit or an unrelated unit, with scores.
- **Unresolved:** where the evidence does not settle which of the above applies.

**More than one factor may contribute.** For example, unit construction and representation together for a DOCX value
unit without headers. Each classification lists every contributing factor, with the label or ranking evidence for
each.

**Extraction against representation.** Extraction failures are limitations of source extraction. Representation and
unit-construction failures are limitations introduced by how YADA turns the canonical block into units. Retrieval
failures are limitations of the embedder or lexical index on an adequate representation. The four are reported
separately, never merged.

## 5. Methodology

1. **Freeze, before any embedding:** documents (hashes), questions with their required evidence, the labels in §4.3,
   and `integrity.json`.
2. **Build, with YADA's real pipeline** (store, parse, FEUs, embeddings, FTS5) in scratch libraries:
   - Corpus A: one Base library and one Raw library, each holding all six documents;
   - Corpus B: a Base and a Raw library per format.

   Table units are added exactly as in run-001: appended after the document's text FEUs, through `UnitRepository`.
3. **Checks (stop rules):**
   - text FEUs identical between Base and Raw for every document (position, text, kind, size; vectors cosine
     ≥ 0.9998);
   - every parser table block present in Raw;
   - every unit within `num_ctx` by Ollama's count, with its stored vector equal to a fresh embedding;
   - every table's units reconstruct its content apart from whitespace at cuts;
   - `src/` unmodified.
4. **Retrieval.** Every question in both conditions:
   - semantic search (`ExactCosineSearch` over every unit of the library);
   - lexical search (`Fts5LexicalSearch`, modes `any` and `all`, no section scope).
5. **Measures, each reported separately and never collapsed into one:**

   | Measure | At the table level | At the evidence level |
   |---|---|---|
   | Semantic | rank of the best unit of a gold table; top 1, top 5, top 10, MRR; score and margin | rank of the best unit holding each required evidence item |
   | Lexical (`any`; `all` reported alongside) | the same | the same |
   | Combined discoverability | the gold table is in neither the semantic nor the lexical (`any`) top 5 | an evidence item is in neither top 5 |

   - **Questions needing several items or several tables:** each item's best rank in each measure, and whether **all**
     required items are retrievable, with every item's unit in the top 5 and in the top 10. This is reported as
     "all evidence retrievable", per measure.
   - **Carried over from run-001:** prose-holder rank, answer-holding-unit rank, near-miss rank, and the
     within-document rank for Corpus A, all from the same rankings.
   - **Base:** the same measures, where Base can satisfy them through prose.
6. **Reporting:**
   - **Aggregates** per corpus and condition.
   - **Stratified** by format, document, table feature, discovery need, extraction label, co-location label, spread,
     and section alignment.
   - **Every question listed** with every measure, and every failure classified (§4.4) with its contributing factors.
   - Section-association findings are reported separately, as a semantic navigation limitation.
7. **Stop for review** before any analyser session.

## 6. Acceptance criteria

**A. The run is valid only if:**
- all stop rules in §5.3 hold;
- questions, required evidence, labels and `integrity.json` were frozen before the first embedding;
- no question, label, evidence item or table is changed or removed after results are seen;
- the independent subset's author never saw Raw units or results.

**B. The report is complete only if:**
- every frozen question appears with every measure in §5.5, failures included;
- every failure is classified per §4.4, with its contributing factors or `unresolved`;
- every table has its integrity record;
- aggregate and stratified results are both given;
- extraction, representation, unit-construction and retrieval failures are reported separately.

**C. No single definition of a "genuine Raw limitation."** The semantic, lexical and combined failures, at table and
evidence level, are reported side by side, with the classification of each. There is no pass threshold; judging the
rates is for your review.

## 7. Known limitations (before running)

- **Sighted questions.** Mitigated by the independent subset, not removed.
- **Corpus B is synthetic.** Its vocabulary is invented, its layouts clean, and its topics unrelated. Its rankings
  will be easier than real ones, and it is for format comparison only.
- **One embedder and one budget.** Results are specific to `qwen3-embedding:0.6b` at `num_ctx` 2,048 and YADA's
  512-token unit budget.
- **Semantic section association is read by hand,** from references by label or title.
- **Size.** Corpus A's Raw library is about 2,400 units (5,500 across all libraries). Embedding takes minutes, and
  retrieval for about 150 questions is quick.

## 8. Decisions

| # | Decision | Status |
|---|---|---|
| X1 | Corpus A: the six real documents, all table blocks included (false positives and history tables kept, labelled) | Approved |
| X2 | Corpus A as one combined library, with within-document ranks derived from the same ranking | Approved |
| X3 | Corpus B: Experiment 01's 12 tables, one library per format, the same questions in each | Approved |
| X4 | Questions: about 109 reused, about 40 new by me, about 20 by an independent agent blind to Raw and results; all new ones reviewed before freezing | Approved |
| X5 | Evidence labels (§4.3) and failure classification (§4.4) | Approved with refinements, now incorporated |
| X6 | Separate semantic, lexical and combined measures at table and evidence level, with no single limitation definition and no threshold (§5.5, §6C) | Approved with refinements, now incorporated |
| X7 | BERT re-measured inside Corpus A (run-001 stays its own record) | Approved |
| X8 | **New:** top 10 reported alongside top 5 for the "all evidence retrievable" measure, since DOCX evidence often spans several units | For your approval |

**Next steps, after you confirm the revisions and X8:**
1. Draft the new questions and required-evidence lists, and brief the independent agent.
2. Fill `integrity.json` and the labels.
3. Present them for review before freezing. Nothing is embedded before that.
