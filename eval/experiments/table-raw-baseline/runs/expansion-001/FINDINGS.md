# Cross-document Raw baseline, expansion-001: direct retrieval findings (for review)

All numbers come from `RESULTS.md` and `results.json`, which `../../expansion/analyse_expansion.py` generates from the
frozen inputs (`../../expansion/inputs.json`, 54 hashes) and the saved rankings. No analyser session has been run.
Raw is exactly run-001's representation: no parser, representation or unit change.

## Run integrity

- **Libraries.** Eight scratch libraries were built with YADA's real pipeline:
  - Corpus A, Base and Raw: six documents, 1,165 text FEUs, plus 1,230 table units in Raw;
  - Corpus B, Base and Raw for each of Markdown, DOCX and PDF: twelve documents each.
- **Every stop rule held** (`run.json` `checks`):
  - text FEUs identical between Base and Raw for every document, with vectors cosine ≥ 0.9999;
  - every parser table block present, its content equal to the frozen parse;
  - units reconstruct every table apart from the whitespace at cuts;
  - every table unit within `num_ctx`, at 14–1,481 tokens by Ollama's count, with each stored vector equal to a fresh
    embedding;
  - `src/` unmodified.
- **Questions.** 131 in Corpus A (115 with a gold table) and 52 in Corpus B (48 with a gold table), asked in both
  conditions with semantic search and lexical search (`any` and `all`).
- **One correction to the analysis after the first pass** (definition, not data). The "evidence (table units)" measure
  first required caption and prose items to be in table units, which they never are by design. It now considers table
  items only. Captions and prose count in the "any unit" measure. The first output was overwritten; the rankings are
  unchanged.

## 1. Headline: Raw makes tables discoverable, and how well depends on the format

**Table level** (gold table's best unit; n = questions with a gold table). Base has no table units, so its counts are
0 by construction.

| Group | n | Semantic top 5 / top 10 | Lexical `any` top 5 | Neither in top 5 | Neither in top 10 |
|---|---|---|---|---|---|
| Corpus A, PDF (BERT, wellbeing) | 50 | 44 / 47 | 36 | 4 | 2 |
| Corpus A, DOCX (Privacy Act, concrete) | 43 | 25 / 32 | **1** | **18** | 11 |
| Corpus A, Markdown (Node.js fs, GitHub) | 22 | 19 / 20 | 15 | 3 | 2 |
| Corpus B, Markdown | 48 | 48 / 48 | 29 | 0 | 0 |
| Corpus B, DOCX | 48 | 45 / 48 | **14** | 3 | 0 |
| Corpus B, PDF | 48 | 48 / 48 | 40 | 0 | 0 |

**Evidence level: all required evidence retrievable**, combined (semantic or lexical `any`). The table-unit column's
n is questions with at least one table item.

| Group | Table units: top 5 / top 10 | Any unit (Raw): top 5 / top 10 | Any unit (Base): top 5 |
|---|---|---|---|
| Corpus A, PDF | 44 / 47 of 49 | 45 / 48 of 50 | 1 |
| Corpus A, DOCX | **18 / 19 of 42** | 21 / 22 of 43 | 5 |
| Corpus A, Markdown | 19 / 20 of 22 | 19 / 20 of 22 | 0 |
| Corpus B, Markdown | 47 / 47 of 47 | 48 / 48 of 48 | 12 |
| Corpus B, DOCX | **28 / 34 of 47** | 31 / 36 of 48 | 12 |
| Corpus B, PDF | 46 / 47 of 47 | 43 / 44 of 48 | 5 |

Corpus B shows the same twelve tables, with the same questions, in each format. The format effect is therefore not a
content effect. Markdown and PDF raw content is found for nearly every question. DOCX raw content is found at the
table level (45 of 48 semantic), but its evidence is found much less often (28 of 47).

## 2. Where Raw fails, and why

### 2.1 DOCX: the problem exists, and it is large

- **Lexical search almost never ranks a DOCX table first or near it.**
  - In Corpus A, the gold table is in the lexical top 5 for 1 of 43 DOCX questions. The gold unit typically ranks
    50–700, below text FEUs.
  - In Corpus B, 14 of 48.
  - The units are 88–99.7% markup, so BM25's length normalisation and markup tokens dilute the cell words.
- **Semantic search finds the Privacy Act tables, mostly** (24 of 30 in the top 5). Of the six misses, four are
  paraphrase or explicit questions where a text FEU about the same provision ranks above the table (ranks 6–16). One
  is outranked by its near-miss table (D2-PCU.3, rank 11), and one is the abbreviation key (rank 84).
- **Semantic search almost never finds the concrete tables** (1 of 13 in the top 5).
  - For 11 of 13 concrete questions the top unit is a text FEU, usually the table's own caption paragraph ("Table B-3
    Compressive strength results…", up to 0.895), which YADA keeps as a paragraph outside the table block.
  - The tables' own units, mostly markup with a handful of numbers and no header or caption, score 0.50–0.67 and
    rank 8–30 (except C-04, rank 1).
  - The caption is found in Base too, so the table is reachable through its caption in both conditions. But nothing
    links the caption unit to the table's units, and the values themselves are not found.
- **Evidence is separated from what identifies it.**
  - Corpus A questions labelled `separated` before the run (all but two of them DOCX) find all their evidence in
    the top 5 for 4 of 25. Questions labelled co-located find it for 76 of 88.
  - In Corpus B DOCX, header rows sit only in the first units, so values such as "8.1" for AQ-03 in August rank
    around 95 even when the table's header unit is found.
- **Classification (rule-based, preliminary; §4 of `RESULTS.md`).** All Corpus A DOCX table-level failures carry the
  representation factor (markup-dominated units, cell text under 20%), and 14 of the 18 also carry unit construction
  (separated evidence). There are no extraction failures in DOCX: the content is all there.

### 2.2 PDF and Markdown: genuine retrieval limits, smaller

**Questions labelled complete and co-located (an adequate unit existed) whose gold table was in neither top 5:**

| Question | Need | Semantic rank | What ranked first |
|---|---|---|---|
| X-C6 converting wellbeing impacts into money | paraphrase | 9 | another table |
| W-03 stated-preference flooding values | distinguish | 8 | a text FEU |
| W-06 National Citizen Service wellbeing gains (Annex 2, page 9 of 10) | lookup | 82 | another table |
| D2-FSC.3 setting file permissions with chmod | paraphrase | 19 | a text FEU |
| D2-MDS.1 emphasising words in a GitHub comment | paraphrase | 17 | a text FEU |
| F-04 the * and ? wildcards | comparison | 9 | a text FEU |
| D1-P1, D1-P2 (Privacy Act, DOCX, but labelled co-located) | paraphrase | 6, 16 | a text FEU |
| P-04 'rs' in the abbreviation key (DOCX) | lookup | 84 | another table |

These are representation-independent retrieval misses. They are mostly **paraphrase** questions, where prose on the
same topic outranks the table, often narrowly (ranks 6–19). Two continuations or long tables rank far down (W-06 on an
Annex 2 page block; P-04). Across Corpus A, paraphrase is the weakest need: 15 of 25 in the semantic top 5, against
27 of 31 for lookup.

**Extraction failures (PDF):** four Corpus B PDF questions need a note or legend that the PDF parser drops (S-03,
S-08, S-10, I25). The text is in the PDF's text layer but in no block, so no unit can find it. These are counted in
the any-unit measure and are the only extraction failures in the run.

**Unit construction in PDF:** WA1's anxiety question, split across a page (X-S6, W-10), loses its row label in the
continuation block.

### 2.3 What did not matter for direct retrieval

- **Section alignment.** The nine questions on BERT tables whose section is wrong (T3, T4, T6) all found their table
  in the semantic top 5. Section association does not enter retrieval, as the investigation established.
- **Cross-document competition.** Each document's within-document rank equals its overall rank in Corpus A
  (`RESULTS.md` §1). Other documents never displaced a gold table from the top 5.
- **Table kind.** Continuation blocks were found as often as first blocks (4 of 5 with all evidence in the top 5).

## 3. Table recognition limitation (separate)

The five HTML tables in the Node.js fs documentation are body blocks in YADA, so they have no Raw unit. Their content
is in ordinary text units in both conditions, and no question's gold table is among them. I16's near-miss is one; I16
itself ranked its gold table first.

## 4. Base against Raw, on the same footing

**Base cannot reach table values at all.** With any unit accepted, Base retrieves all of a question's evidence in the
top 5 for 6 of 115 Corpus A questions (Raw: 85), and for 5–12 of 48 per Corpus B format, through captions and notes
kept as paragraphs.

**Raw adds discoverability in every format.** Its gains are largest in Markdown and PDF and smallest in DOCX.

## 5. Limitations of this run

- **Rule-based failure classification.** The representation factor is assigned to every DOCX failure by the
  cell-text rule. It names a plausible cause; it does not prove the markup is what cost the rank.
- **Sighted questions.** 75 + 34 sighted questions, mitigated by 28 blind ones (I01–I28), and one embedder.
- **Corpus B is synthetic.** It has twelve documents per library and little competition (1 `distinguish` question).
- **Lexical truncation.** Lexical rankings stop at the first 1,000 matches. A gold unit beyond that counts as not
  retrieved.
- **Prose controls.** Only three, all in Corpus A.

## 6. What the evidence says, for the review

- **A problem exists and is measurable in DOCX.**
  - The table is found semantically, though not by its caption, for the Privacy Act: 24 of 30.
  - It is found for the concrete tables mainly through their caption paragraphs, not their own units.
  - Lexical search does not work on DOCX raw units.
  - Required evidence is retrievable for under half of DOCX questions (18 of 42 in Corpus A; 28 of 47 in Corpus B),
    against 44 of 49 and 19 of 22 for Corpus A's PDF and Markdown documents.
- **For PDF and Markdown, the remaining failures are few.**
  - Corpus A: 4 PDF and 3 Markdown questions miss both top 5s.
  - They are mostly paraphrase questions narrowly outranked by prose, plus the PDF parser's lost notes.
- **No remediation is proposed here.** The analyser evaluation, if approved next, would show the impact on answers.
