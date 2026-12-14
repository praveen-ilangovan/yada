# Discovery 002: dataset expansion (proposal for joint review)

Status: **proposal only.** Nothing has been run. No representation, descriptor or embedding was generated, and no
prompt, parser, input assembly or production code was changed. Discovery 001's dataset, questions and results are
untouched. Nothing is committed.

What this folder holds:
- `PROPOSAL.md`: this file.
- `questions.draft.json`: the draft questions, with gold tables, distance, answerability and limitations.
- `audit/`: two read-only audit scripts and their outputs.
  - `corpus_tables.py` profiles all 168 DOCX tables in the corpus (`corpus_tables.json`).
  - `sizes.py` applies the unchanged D/E rules in memory to 45 candidate tables, to see which header rows and
    identifier they detect and to estimate token size (`sizes.json`). It writes no representation files.

## 1. Existing dataset inventory

The table material already in the repository comes from three sources:

| Source | Tables | Formats | Ground truth |
|---|---|---|---|
| Experiment 01 (`table-semantics/dataset`) | 12 synthetic logical tables, each rendered three ways | MD, DOCX, PDF | Constructed: every cell, span, header row, caption and note |
| Experiment 02 (`table-retrieval/tables`) | 15 real tables from 5 corpus documents | PDF 8, DOCX 6, MD 1 | Reference: transcribed (PDF) or converted (DOCX, MD) |
| Rest of the evaluation corpus (`eval/corpus`) | 168 DOCX tables in 6 documents (162 not used by any experiment yet); 7 Markdown pipe tables in 2 documents (6 not used) | DOCX, MD | None; profiled by this audit |

The PDF tables were characterised for completeness. PDF stays out of scope for discoverability (§3.4, decision D4).

### 1.1 Experiment 01 (synthetic, all invented content)

| Table | Rows × cols (D/E grid) | Header levels | Structure | Content | Subject stated in | Notes or markers | PDF pages | D / E tokens (est.) |
|---|---|---|---|---|---|---|---|---|
| T01 seed bank | 6 × 4 | 1 | tiny; total row; empty "not applicable" cell | numeric + categorical | caption; prose | none | 1 | 197 / 282 |
| T02 water quality | 15 × 7 | 1 | units in headers; censored value `>400`; empty row | numeric, codes | headers (pH, oxygen); caption | 3 (markers on cells) | 1 | 851 / 1,440 |
| **T03 quarters** | 8 × 10 | 2 | year › quarter column spans | numeric | caption only | 1 (header marker) | 1 | 799 / 1,155 (measured) |
| T04 budget | 24 × 5 | 1 | row-group rows; subtotals; total; negatives | numeric | headers (budget years in £); caption | 1 | 1 | 1,548 / **2,201** |
| **T05 timetable** | 8 × 8 | 2 | no caption; body column span; full-height row span; journeys as columns | times, text | prose only | 0 | 1 | 812 / 1,040 (measured) |
| T06 risk register | 8 × 7 | 1 | free-text cells; composite values "20 (High)" | textual + numeric | caption ("Exhibit C"); cells name the move | 1 (scale) | 1 | 525 / 691 |
| T07 PM2.5 | 12 × 17 | 2 | wide; landscape | numeric | headers (µg/m³); caption | 1 | 1 | **2,103 / 3,302** |
| T08 maintenance | 262 × 8 | 1 | large; header repeated | mixed | headers; caption | 1 | 6 | **17,851 / 40,964** |
| T09 assay | 181 × 7 | 1 | large; header not repeated; long format | mixed | headers; caption below | 2 | 4 | **9,027 / 18,270** |
| T10 survey | 10 × 9 | 3 | three header levels; row-spanning stub | numeric (%) | headers (Q1, Q2); caption | 1 | 1 | 1,342 / 1,880 |
| T11 energy | 8 × 9 | 1 | years across columns; `0` vs `-` | numeric | row labels (Wind, Coal…); caption (GWh) | 2 | 1 | 669 / 981 |
| T12 compatibility | 12 × 9 | 2 | sparse; blank = "not tested" | categorical | headers; caption | 1 (meaning of values) | 1 | 1,292 / 1,916 |

The token figures are estimates: `audit/sizes.py` explains how they are made, and they run about 30% high. Figures over
2,048, YADA's embedding context, are in bold. T03 and T05 show the counts measured in discovery 001. Every table has
context paragraphs before and after it. Captions sit above the table in 9 tables, below it in 2 (T02, T09), and T05
has none.

### 1.2 Experiment 02 (real)

| Id | Document (format) | Rows × cols | Structure | Content | Subject stated in | Status for discovery |
|---|---|---|---|---|---|---|
| BT1, BT2, BT3, BT6, BT8 | BERT paper (PDF) | small to medium | two-level headers in the source, flattened in the reference; row groups | numeric scores | caption inside the PDF table block | PDF: out of scope |
| WF1, WF2 | Wellbeing guidance (PDF), p. 34 | small | wrapped cells; notes | numeric + text | heading/caption | PDF: out of scope |
| WA1 | Wellbeing guidance (PDF), pp. 52-53 | small | **only real multi-page table**: its last row continues on the next page | textual | caption | PDF: out of scope |
| CB2, CB3, CB5, CB8 | Concrete appendices (DOCX) | 10 × 10 | vMerge row groups (36 per table); near-identical siblings B-2 to B-10 | numeric (82%) | caption paragraph before the table | **no header row marked**: D/E read 0 header rows |
| **PGS** | Privacy Act 1988 (DOCX) | 9 × 4 | in-table title row; two marked header rows; multi-paragraph cells | legal text | in-table title row | discovery 001 |
| PRP | Privacy Act 1988 (DOCX) | 12 × 3 | in-table title row; two marked header rows | legal text with periods | in-table title row | eligible |
| MDS | GitHub docs (MD) | 9 × 5 (+1) | inline markup and HTML in cells; one row has a trailing HTML comment that a pipe parse reads as a 6th cell | code / syntax | prose ("emphasis"), document title | eligible if a Markdown reader is approved (D1) |

### 1.3 The rest of the corpus (profiled by `audit/corpus_tables.py`)

| Document | Tables | What they are | Header rows marked | Eligible under the current D/E rules |
|---|---|---|---|---|
| docx/document-002, surveillance self-assessment | 123 | **form and layout tables**: question boxes, Yes/No grids, signature fields; 99 are more than half empty | none | no: these are not data tables |
| docx/document-001, assurance review guide | 14 | 11 near-identical RAG rating tables (Colour × criteria); a 44-row classification list (120 vMerges); 2 templates | none | no: 0 header rows detected (every row would be a record keyed "column N") |
| docx/document-006, concrete appendices | 12 | B-1 mix-design form (37 × 12, irregular); B-2 to B-10 (CB*) | none | no, as above |
| docx/document-004, Privacy Act | 10 | 6 provision tables (PGS, PCD, PRP, PIR, PCU, PEA); 4 endnote tables (abbreviation key; legislation and amendment history, 21-859 rows) | 9 | 6 provision tables and the abbreviation key; the history tables are too large (11k-39k tokens est.) |
| docx/document-003, Acts Interpretation Act | 7 | 4 provision tables (Ministers, Departments, authorities, calculating time); 3 endnote tables | 6 | 3 provision tables. "Calculating time" is excluded: its title row has `w:gridAfter`, so the reader's grid gets an unmarked empty cell and detects 0 header rows. History tables too large |
| docx/document-005, AIDAinnova deliverable | 2 | cover-page key-value table; delivery slip | none | no |
| markdown/document-004, Node.js fs API | 4 | file-mode constants (FSC); octal digit meanings; two glob-pattern tables | (GFM: always one) | if D1 is approved |
| markdown/document-005, GitHub docs | 3 | MDS (text styles); colour models; relative links | (GFM: always one) | if D1 is approved |

**What this shows about real DOCX:** only 15 of the 168 real tables mark header rows with `w:tblHeader`, and all 15
are in the two Australian Acts. The approved DOCX rule (header rows = rows marked `tblHeader`) therefore reads real
tables from any other document without a header. Discovery 001 avoided header-detection failures on purpose, so
under the unchanged rules every eligible real DOCX table is Australian legislation (§6, bias B2).

## 2. Coverage of discovery 001 and the gaps

| Dimension | Discovery 001 (PGS, T03, T05) | Gap |
|---|---|---|
| Source format | DOCX (real); two synthetic tables read from Experiment 01's logical model | **no Markdown source rule**; no real Markdown table; PDF out of scope |
| Size | 642-1,155 tokens; 6-9 body rows | **no tiny table**; **no large or wide table** (none fits whole-table embedding at 2,048: §3.4) |
| Header structure | 2-level (T03, T05); title row + 2 marked rows (PGS) | **1-level flat**, **3-level**, row-group rows, row-spanning stub |
| Merges | column spans (T03, T05), row span (T05) | row spans in the stub (T10), group rows spanning the table (T04) |
| Content type | legal text; numbers; times | **free text (synthetic)**, **categorical**, **code/identifiers**, units in headers |
| Semantic explicitness | PGS explicit (title row); T03, T05 implicit (topic in caption or prose, excluded) | more tables whose topic is in the cells (T02, T12, PCU, RMA); more implicit ones in other shapes (T01, FSC) |
| Context dependency | T03's note, T05's prose | notes that give cells their meaning (T02 `>400`, T12 blank, T06 scale); **cross-references to another table** (PCU) |
| Pagination | single-page only | multi-page tables exist only in PDF (WA1, T08, T09) or as large tables; out of scope (§3.4) |
| Domain | privacy law, energy, transport | 10 more domains in the proposal (§3.1) |
| **Competition** | **none: three unrelated tables** | **near-miss tables** (shared vocabulary, different content). Discovery 001's saturation came from this |

### 2.1 Further dimensions the evidence points to

Discovery 001 and the audit suggest these matter for discoverability. They are reported with the results, but not
balanced in the selection:

1. **Where the subject is stated:** in the cells or headers, in a title row inside the table (PGS, PRP, PCU, RMA),
   in a caption or note (excluded), or only in the section heading or prose (T05, PIR, FSC). Discovery 001 showed
   caption absence in the answers, not the rankings; with competition, it may reach the rankings.
2. **Near-miss siblings in the collection:** whether another table shares the question's vocabulary. The proposal
   includes pairs on purpose (§3.2).
3. **Header marking and reader recovery:** whether the input assembly finds the header at all (`tblHeader`;
   `gridAfter`). This is an input-assembly property, not a representation property, so affected tables are excluded,
   not tested (D6).
4. **Vocabulary type:** natural language, codes (`S_IWGRP`, `CM-E`, `WQ-03`) or numbers. Digits cost about one token
   each (T03: 1,066 characters, 799 tokens), and they also set how many words a question can share with the table.
5. **What E's identifier is:** a meaningful key (Station, Constant, ID), a bare item number (legislation tables), a
   misread column (T10: "Respondents (n)", because Age band is row-spanned and Tenure repeats), or positional (T04:
   group rows break uniqueness). This is the approved rule's behaviour; it is recorded, not changed.
6. **Row hierarchy in the body:** T04's department names appear only on group rows. D and E do not carry them onto
   member rows (approved rules: no fill for row groups), so "Libraries" is not attached to "Mobile library".
7. **Form or layout tables:** document-002 has 123 table elements that hold no data. They matter for a production
   index, but not for a test of D against E.

## 3. Proposed expanded inventory: 15 tables

### 3.1 The tables

The three original tables are kept unchanged and their representations reused. Twelve are added: 6 synthetic, 4 real
DOCX and 2 real Markdown (the Markdown pair depends on D1). Codes are new where Experiment 02 had none.

| # | Code | Source | Rows × cols | Characteristics | Why include it / what it adds beyond PGS, T03, T05 | Known limitations |
|---|---|---|---|---|---|---|
| 1 | PGS | Privacy Act, docx/document-004 table 1 | 9 × 4 | real; title row; 2 header rows; multi-paragraph legal text | original | as discovery 001 |
| 2 | T03 | Experiment 01, logical model | 8 × 10 | 2-level numeric matrix; topic only in caption | original | caption and note excluded (`../discovery-001/DECISIONS.md`) |
| 3 | T05 | Experiment 01, logical model | 8 × 8 | journeys as columns; merged cells; no caption | original | topic only in prose |
| 4 | PRP | Privacy Act table 3, "Retention period" | 12 × 3 | real; title row; durations in legal text | **near-miss partner** of PIR; same document as PGS, so within-document competition; turns discovery 001's N2 into a positive (D2) | item ids "2A"; cross-references "paragraph 6N(d)" unresolved |
| 5 | PIR | Privacy Act table 4 (s 20X, personal insolvency retention) | 6 × 3 | real; **no title row**; one marked header row; (a)/(b) multi-paragraph cells; "whichever ends later" | **subject partly only in the section heading** (that this is *credit* information) | heading excluded by design |
| 6 | PCU | Privacy Act table 5, "Permitted CP uses" | 9 × 3 | real; **three header rows** (title, "Column 1/Column 2", labels); abbreviation "CP" | 3-level real header; **context dependency on another table** ("item 2 of the table in subsection 20F(1)"); vocabulary close to PGS ("permitted") | the referenced table (PCD) is not in the set: reserve |
| 7 | RMA | Acts Interpretation Act, docx/document-003 table 1, "References to Ministers in Acts" | 6 × 3 | real; title row; first header cell empty | **second real document**; rule-like "If … then …" content of a different kind (interpretation, not privacy) | E's identifier label is "column 1" (empty header cell) |
| 8 | MDS | GitHub docs, markdown/document-005 | 9 × 5 | real Markdown; inline markup and `<kbd>` HTML in cells | **first real Markdown table**; software domain; syntax rather than prose (Experiment 02 queries exist) | needs D1; one row has an extra cell (trailing HTML comment); "emphasis"/GitHub only in prose |
| 9 | FSC | Node.js fs docs, markdown/document-004, "File modes" | 10 × 3 | real Markdown; code identifiers and octal literals | **code-identifier vocabulary**; topic (chmod, permissions) **only in heading and prose** | needs D1 |
| 10 | T01 | Experiment 01 | 6 × 4 | **tiny**; total row; empty cell | size extreme (≈200-280 tokens); subject implicit ("accessions") | caption excluded |
| 11 | T02 | Experiment 01 | 15 × 7 | **flat 1-level header with units**; codes; censored value; marker on an empty row | units in headers; notes that make cells interpretable | notes excluded |
| 12 | T04 | Experiment 01 | 24 × 5 | **row groups, subtotals, total** | body hierarchy; near-miss with T10 ("mobile library") | E est. 2,201 (upper bound): **size gate** (D3); group labels not propagated; positional identifier |
| 13 | T06 | Experiment 01 | 8 × 7 | **free-text cells** | textual content in a synthetic table; lexical near-miss with PIR ("insolvency") | caption ("relocation project") and scale note excluded |
| 14 | T10 | Experiment 01 | 10 × 9 | **three header levels**; row-spanning stub; percentages | deepest header; near-miss with T04 | E identifier is "Respondents (n)"; caption excluded |
| 15 | T12 | Experiment 01 | 12 × 9 | **sparse categorical matrix**; 2-level header | categorical values; blank cells with a meaning | "(empty)" meaning is a note (excluded) |

**Domains:** privacy and credit law (PGS, PRP, PIR, PCU); statutory interpretation (RMA); software documentation
(MDS, FSC); energy (T03); transport (T05); conservation (T01); water quality (T02); local-government finance (T04);
project risk (T06); public-library survey (T10); hardware compatibility (T12).

**Reserves, in order** (in case one is excluded by D1 or the size gate):
- T11, energy time series: numeric years-across-columns, close to T03 in shape.
- PCD, Privacy Act "Permitted CRB disclosures", which PCU refers to.
- RDA, Acts Interpretation Act "References to Departments", a near-miss to RMA.
- The Node.js octal digit table, a near-miss to FSC.

### 3.2 Competition built into the set

No distractor documents are added (still deferred). The competition comes from the tables themselves:

| Group | Shared vocabulary | Tests |
|---|---|---|
| PRP ↔ PIR | "retention period", credit information | the near-miss pair; XR.1 names a term only PRP's cells contain ("credit reporting body") for information only PIR holds (bankruptcy) |
| PGS ↔ PCU ↔ PRP | "permitted", personal or credit information, conditions | within-document competition among four Privacy Act tables |
| T04 ↔ T10 | libraries, mobile library, council services | synthetic cross-table near miss |
| T06 ↔ PIR | "insolvency" | lexical near miss across domains |
| T02 ↔ N4, T10/T04 ↔ N3 | pH; opening hours, branch libraries | negative controls with a topical near miss |

### 3.3 Size: about 15 tables is enough for now

Fifteen tables are not a statistical sample. Each added table brings one or two characteristics not yet covered, and
the near-miss groups are what discovery 001 lacked. Going further would mean either:
- more Australian legislation, which adds no new kind of table; or
- tables the current rules cannot represent faithfully (unmarked headers, large or wide tables, PDF).

To widen real-world coverage beyond legislation, we would need **new real DOCX documents whose tables mark their
header rows**: reports with numeric or mixed tables. The corpus has none, so this requires downloading material and
is not proposed without your approval (D6).

### 3.4 Excluded, and why

| Excluded | Reason |
|---|---|
| T07 (wide), T08 and T09 (large, multi-page), the legislation and amendment history tables | Whole-table D/E exceeds the 2,048-token embedding context (T07's E est. 3,302; T08's E est. 40,964). Including them needs a larger `num_ctx` or segmentation. Both are methodological changes, and segmentation is out of scope. Recorded as the main coverage gap |
| All PDF tables (Experiment 02's eight, Experiment 01's renderings) | Discoverability scope is Markdown and DOCX. There is no D/E reading rule for PDF, and today's PDF table block is flat text without cell boundaries (Track B) |
| CB2-CB10, document-001's tables, Acts "Calculating time" | Header rows unmarked or unreadable under the approved DOCX rule: the representation would be keyed "column N". That would test input assembly, not D against E |
| document-002 and document-005 tables | Forms, layout and cover-page tables, not data tables |

## 4. Proposed question set

### 4.1 What is measured

- **Discoverability (the measure):** whether the expected table is ranked by direct semantic search and identified
  by the analyser, from the information need alone.
- **Answerability (reported, not scored):** whether the source information available to the approved assembly is
  enough to answer. Each question is labelled:
  - **A:** the cells suffice.
  - **P:** the right table, but part of the answer is in excluded information (caption, note, heading, prose), named
    per question.
  - **N:** no table in the set holds it.

  A P question that fails to be answered is not a representation failure.
- **Source-limited (flag):** the question's topic words occur only in excluded information, so even discoverability
  may depend on it. Misses on these are reported separately, as discovery 001 did for H1, H5, H6 and S1.

### 4.2 Semantic distance

- **L1, literal:** distinctive words of the question occur in the cells or headers.
- **L2, paraphrase:** the same concept in other words.
- **L3, need:** a user's situation; the table's vocabulary is mostly absent.

### 4.3 Composition (`questions.draft.json`)

| Group | Count | Source |
|---|---|---|
| Discovery 001 questions | 16 positives + N1 | reused verbatim, by reference |
| Discovery 001's N2 | 1, now a positive (gold PRP) | reclassified (D2) |
| Experiment 02 queries | 7 positives + 2 negatives | reused verbatim: every query whose gold is in the set, plus the two near-miss unavailable queries (D5) |
| New | 35 positives + 3 negatives | written from the source tables and documents for this proposal |
| **Total** | **59 positives, 6 negatives = 65** | |

Of the 48 new and reused questions:
- **Distance:** L1 19, L2 15, L3 9, and 5 negatives.
- **Answerability:** A 33, P 10, N 5.
- **Source-limited:** 7.

I would read the discovery 001 questions roughly as follows. This is an annotation only; their file is not changed.
- L1: H2, H3, H4, S2, S3, S4.
- L2: P1, P2, P3, P5, H6, S5.
- L3: P4, H5, S1.
- H1 is L1 but source-limited.

**Per table** (positives with that table as gold):

| Table | Questions |
|---|---|
| PGS | P1-P5, X-C7 |
| T03 | H1-H6 |
| T05 | S1-S5 |
| PRP | X-E3, X-S2, X-D7, X-F3, N2, XR.2 |
| PIR | PIR.1-3, XR.1, XR.2 |
| PCU | PCU.1-3 |
| RMA | RMA.1-3 |
| MDS | X-E6, X-S7, MDS.1 |
| FSC | FSC.1-3 |
| T01 | T01.1-3 |
| T02 | T02.1-4 |
| T04 | T04.1-4 |
| T06 | T06.1-3 |
| T10 | T10.1-3 |
| T12 | T12.1-3 |

**Negatives:**
- N1 (near miss to T05).
- X-U3 (near miss to PRP, PIR, PGS).
- X-U6 (near miss to MDS).
- N3 (near miss to T10, T04).
- N4 (near miss to T02).
- N5 (near miss to the four Privacy Act tables).

Every new question was checked against the source table's cells. Each records the rows that hold the answer and a
rationale quoting the source. No question was written from a generated descriptor. Validation 009-011 produced
descriptors for PGS, PRP and MDS, and validations 001-008 for T02, T03, T05 and T09. I did not consult them for this
draft.

## 5. Controls preserved

Unchanged from discovery 001, and nothing in this proposal touches them:
- validation-011 and describe-v4. Discovery work generates no descriptors.
- The D and E rules (`generate.py`) and the representation sources:
  - DOCX `w:tbl` via `extract.py`;
  - Experiment 01's logical model for synthetic tables, the rule approved for T03 and T05.
- The caption and footnote decision. It applies to every new table:
  - Experiment 01 captions and notes are excluded.
  - In-table title rows (PRP, PCU, RMA) are cells, so they stay, as PGS's did.
  - Section headings and prose are excluded.
- Embedding: `qwen3-embedding:0.6b`, `num_ctx` 2,048, YADA's query instruction, no truncation.
- Search: `ExactCosineSearch`, whole table as one unit.
- Analyser: the same profile, tools and settings, one session per question per configuration.
- Libraries: isolated scratch libraries holding only the representations; neutral file names (`table-1.md` …).
- Discovery 001: its folder and runs are untouched. Discovery 002 gets its own `inputs.json`, frozen before running.

**One addition is needed for Markdown tables:** a pipe-table reader. Raised as D1, not assumed.

## 6. Limitations and sources of bias

- **B1. Sighted author.** I designed D and E and wrote the new questions knowing both. The reused discovery 001 and
  Experiment 02 questions have the same or a similar origin. D7 proposes a mitigation.
- **B2. Real DOCX means Australian legislation.** All four real DOCX tables come from two Acts in the same drafting
  style, because only those mark header rows. Results on "real DOCX" generalise to that style, not to DOCX.
- **B3. Synthetic share.** 8 of 15 tables are synthetic: clean, small, with invented vocabulary. Read through
  Experiment 01's logical model, they are better structured than YADA would parse their DOCX renderings (only T08 marks
  `tblHeader`) or Markdown renderings (headers flattened).
- **B4. Prior exposure.** Experiment 02 already ran its queries on PRP, PGS and MDS (as raw Markdown tables), and
  discovery 001 ran on PGS, T03 and T05. Reuse is wholesale (no query picked or dropped by outcome), but the
  reviewers and I have seen how some of these behaved.
- **B5. Question style is mixed.** Experiment 02's queries are keyword-like ("retention period for repayment history
  information"); discovery 001's and the new ones are natural questions. Results will be reported by origin as well
  as by distance.
- **B6. Uneven questions per table** (3-6). Per-question and per-table reporting, never one pooled score.
- **B7. Size ceiling.** No large or wide table is tested, so nothing here speaks to tables beyond one embedding
  input.
- **B8. Analyser scale.** With 15 short documents the analyser may still list and read everything, as it did in 29
  of 36 discovery 001 sessions. Its results would then still measure reading more than discovering. Direct semantic
  search remains the sharper measure.
- **B9. One sample per question.** Unchanged methodology. With 65 questions × 2 configurations, there will be 130
  analyser sessions (discovery 001: 36), each sampled once.
- **B10. Token estimates.** Fit is estimated, not measured. T04 is close to the limit.

## 7. Decisions needed before execution

| # | Decision | My recommendation |
|---|---|---|
| **D1** | **Markdown reading rule.** No D/E reader exists for Markdown sources. Proposed rule: a GFM pipe table read deterministically into the same `TableData`: the first row is the header (GFM always has exactly one), cells verbatim including inline markup and HTML, escaped `\|` kept as text, no spans. A row with more cells than the header keeps them as "column N" | Approve, so the set includes real Markdown (MDS, FSC). Otherwise drop them and add reserves T11 and PCD (13 or 15 tables, no real Markdown) |
| **D2** | **N2 becomes a positive.** With PRP in the set, discovery 001's N2 ("How long may a credit reporting body keep repayment history information?") has a relevant table (PRP item 2) | Reclassify in discovery 002 only (gold PRP), reported as "former negative"; discovery 001's labels stay as they are |
| **D3** | **Size gate.** Measure every D and E with Ollama at freeze, before any search. A table over 2,048 tokens in either representation is excluded and replaced by the next reserve; neither `num_ctx` nor the representation changes | Approve. T04 is the only candidate at risk |
| **D4** | **PDF stays out**, characterised only | Confirm |
| **D5** | **Reuse Experiment 02 queries** verbatim, by the "all whose gold is in the set" rule | Approve. The alternative is new questions only, which loses continuity with Experiment 02 |
| **D6** | **Tables with unmarked headers** (CB*, document-001) are excluded rather than tested as a separately reported stratum. New real DOCX source documents with marked headers, to reduce B2, would need a download | Exclude for discovery 002; decide separately whether to source new documents |
| **D7** | **Question authorship.** Options: (a) the draft as is; (b) your review and edits; (c) additionally, an independent agent given only the source tables and documents (not D, E, descriptors or this draft) writes 2 questions per new table, kept as a separately reported subset | (b) + (c), to measure how far sighted questions differ from blind ones |
| **D8** | **Discovery 001's questions are re-asked** on the 15-table libraries, unchanged | Approve: whether their margins shrink under competition is the most direct follow-up to discovery 001 |

After your decisions, the next step would be to:
1. freeze the inputs;
2. generate the new D and E with the unchanged rules;
3. run the size gate;
4. stop again for review before any search.
