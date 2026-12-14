# DOCX D/E against Raw: direct retrieval findings (for review)

All numbers come from `RESULTS.md` and `results.json`, which `../../docx-ter/report.py` and `run_docx_ter.py` generate.
D and E were built by `../../docx-ter/construct.py` with table-ter's `generate.py` (unchanged; docling-core 2.108.0, in
table-ter's environment), from YADA's canonical DOCX table blocks only. Construction did not use the Docling converter,
change the parser, add captions, infer headers, or read the synthetic logical JSON. The frozen questions, labels and
expansion-001's Raw libraries and rankings were reused. No analyser session was run.

## 1. D and E can be built for only 10 of the 34 DOCX tables

- **The rule.** A table is constructible only when its header rows are marked `w:tblHeader` in the document.
- **Constructible (10):** Privacy Act T1–T6 and T8–T10, and Experiment 01's t08.
- **Not constructible (24), because no header is marked:**
  - Privacy Act T7;
  - all twelve concrete tables;
  - the other eleven Experiment 01 DOCX tables.
- **Privacy Act T10.** It passed only after `check` was applied with each paragraph stripped of surrounding whitespace.
  The one "missing" paragraph, `s 19 ` before a line break, is present in D and E. `check`'s raw output is kept in
  `construct.json`.
- **Questions covered:**
  - Corpus A: 29 of the 43 DOCX questions, all Privacy Act. Not covered: the 13 concrete questions, which were the
    largest DOCX failure in expansion-001, and P-04 (T7).
  - Corpus B: 3 of the 48 DOCX questions (S-04 to S-06, all on t08).
- **Tables that are not constructible keep their Raw units** in the D and E libraries. They act as controls: their
  results equal Raw's, except where competition from the changed tables moved a rank.

## 2. Units and information loss

- **Units.** D and E go through YADA's unit builder like Raw, as one body block per table: whole records (D) or
  statements (E), split at blank lines and packed up to 512 approximate tokens.
  - No record or statement exceeds a unit, so none is cut.
  - All units fit `num_ctx`: at most 1,247 tokens by Ollama's count, with every vector equal to a fresh embedding.
- **Units per table.** Privacy Act table units fall from Raw's 761 to 68 (D) and 88 (E), T7's Raw units included. For
  example:
  - T8: 217 Raw units → 14 (D), 17 (E);
  - T10: 443 → 27, 41;
  - t08: 219 → 19, 40.
  - Raw's units were 88–99.7% markup.
- **Text kept.** D and E keep 100% of each table's `w:t` text.
  - Lost relative to Raw: formatting and revision attributes only.
  - Added: header paths, and `(empty)` for empty cells.
- **One loss in E.** For T8 and T10, E's identifier rule finds no qualifying column, so each statement carries only a
  positional `[body row n]` instead of a row label.

## 3. Retrieval

### Privacy Act questions on constructible tables (29)

| | Raw | D | E |
|---|---|---|---|
| Semantic: gold table first / top 5 / top 10 | 18 / 24 / 27 | 16 / 26 / 28 | 16 / 26 / 28 |
| Lexical `any`: gold table in top 5 | **1** | **16** | **16** |
| Combined: gold table in top 5 / top 10 | 24 / 27 | 27 / 29 | 27 / 29 |
| All evidence, gold-table units, combined top 5 / 10 (strict, frozen match) | 18 / 19 | 21 / 23 | 21 / 23 |
| The same, representation-neutral word match | 18 / 20 | 23 / 25 | 24 / 26 |
| All evidence, any unit, top 5 (word match) | 21 | 24 | 25 |

- **Lexical search becomes usable.** The gold table is in the lexical top 5 for 16 questions, against 1 with Raw.
- **Paraphrase questions where Raw ranked the table low now rank higher semantically.** For example:
  - X-C7: 10 → 5 (D), 2 (E);
  - D1-P1: 6 → 2, 1;
  - D2-PCU.1: 7 → 2, 2;
  - D2-PCU.3: 11 → 4, 5.
- **Some semantic ranks get worse:**
  - P-03: 4 → 15 (D), 21 (E);
  - D2-XR.1: 1 → 5;
  - I12: 1 → 6–7;
  - I11 and I09: 1 → 4 and 1 → 2.
  - First places fall from 18 to 16.
  - P-03 still reaches lexical rank 1, so it is found in the combined measure.
- **Evidence still out of reach in all three conditions:** X-C7, D1-P2, P-02, I11 and I12.
- **D and E differ little.** E is slightly ahead on the word-match evidence measure.

### Corpus B t08 (3 questions)

- The gold table is first semantically in all three conditions.
- All evidence in the combined top 5: Raw 1, D 3, E 2.
- Three questions are too few to generalise from.

### Controls (tables without header marks, Raw in all three conditions)

- Corpus A concrete and P-04: identical in every measure (semantic top 5: 1 of 14).
- Corpus B's other 45 questions: table-level results identical. Evidence moves by one question either way, from
  competition with t08's changed units.

## 4. Measurement note

The frozen evidence match (`label.norm` substring) finds a multi-cell value written in row order, such as "3 days 65",
only where its cells are adjacent. That holds in Raw's XML, but not in D or E, which put header labels between cells.

- Both matches are therefore reported, for all three conditions.
- The word match is more lenient: it counts any unit containing every word of the value.

## 5. What this says about adoption

- **Where D or E can be built, both improve DOCX discoverability over Raw:**
  - lexical search goes from almost unusable to useful;
  - combined table-level top 5 rises from 24 to 27 of 29;
  - all-evidence top 5 rises from 18 to 21–24 of 29, depending on the match;
  - units are about ten times fewer, with no markup.
  - Semantic ranking alone is mixed: some first places are lost.
- **Applicability is limited by the source:** only documents that mark header rows qualify, which is 10 of 34 DOCX
  tables here.
  - The concrete tables, the worst DOCX case, cannot be built without inferring headers.
  - Neither can most of Corpus B's DOCX tables.
- **The sample is small and mostly one document:** 29 Privacy Act questions plus 3 synthetic. The questions were
  written before this experiment, against Raw.
- Whether the gain justifies adoption, given that it reaches only header-marked tables, is for the reviewers to
  decide.
