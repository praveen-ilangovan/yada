# DOCX: Docling's native Markdown and HTML table exports as retrieval conditions (for review)

All numbers come from `RESULTS.md` and `results.json`, which `../../docling-exports/run_docling_exports.py` and
`report.py` generate.

## Setup

- **Conditions.** `md` and `html` replace the raw block content of **all 34 DOCX tables** with Docling's existing
  exports (`eval/experiments/docling-docx/out/<doc>/T<n>.{md,html}`; docling 2.154.0), used as written.
- **Linking.** Docling's table *n* is YADA's table block *n*: the counts, rows and columns are identical (checked).
  Each export's units carry that canonical block as their span block, and its section ancestry.
- **Unchanged:** text FEUs, PDF and Markdown table units, the unit builder (512 approximate tokens), the embedding
  configuration and the retrieval configuration.
- **Checks.** All passed:
  - text units and vectors equal to Raw's;
  - every export unit within `num_ctx`, at most 1,409 tokens by Ollama's count;
  - vectors equal fresh embeddings.
- **Strata.** Each question is stratified by the header structure of its gold table, from the header investigation:
  - single-level: concrete T4–T12, Privacy T4, T6, T8–T10, and seven synthetic tables;
  - multi-level: Privacy T1–T3, T5, and five synthetic tables;
  - headerless: Privacy T7 and concrete T1–T3.
- **Not done:** no analyser sessions; no new questions or documents.

## Units

| All 34 DOCX tables | Raw | Docling MD | Docling HTML |
|---|---|---|---|
| Units | 1,617 | 598 | 111 |
| Tokens (Ollama, total) | 1,771,312 | 80,395 | 97,823 |

- **Markdown** splits at table-row line breaks. Docling pads every column to its widest cell, so tables with one long
  cell inflate: privacy T10's export is 726 KB, giving 430 units. The padding costs few tokens.
- **HTML** has no line breaks between rows, so the builder splits it at sentences or words, cutting through rows. Units
  are larger, up to 1,409 tokens.

## Retrieval (combined means semantic or lexical `any`; top 5 unless stated)

| | Raw | Docling MD | Docling HTML |
|---|---|---|---|
| **Corpus A, all DOCX (43)**: semantic top 5 / lexical top 5 / combined | 25 / 1 / 25 | 24 / 21 / 28 | 30 / 14 / 32 |
| Corpus A: all evidence in gold-table units (strict; words), of 42 | 18; 18 | 24; 25 | 26; 26 |
| — single-level (20): combined / evidence (words, of 19) | 9 / 6 | 11 / 8 | 11 / 8 |
| — multi-level (19): combined / evidence (of 19) | 14 / 12 | 14 / 14 | 18 / 16 |
| — headerless (3): combined / evidence (of 3) | 1 / 0 | 2 / 2 | 2 / 2 |
| **Corpus B DOCX (48)**: semantic top 5 / lexical top 5 / combined | 45 / 14 / 45 | 48 / 27 / 48 | 48 / 26 / 48 |
| Corpus B: all evidence (strict; words), of 47 | 28; 26 | 45; 42 | 46; 42 |
| — single-level (23): evidence strict (of 22) | 12 | 22 | 21 |
| — multi-level (25): evidence strict (of 25) | 16 | 23 | 25 |

- **Base** retrieves all of a question's evidence (any unit) for 8 of 43 Corpus A and 12 of 48 Corpus B questions. It
  has no table units.

### D and E's eligible subset (header-marked tables)

| Corpus A (29 questions) | Raw | MD | HTML | D | E |
|---|---|---|---|---|---|
| Combined top 5 | 24 | 24 | 28 | 27 | 27 |
| Semantic top 5 | 24 | 21 | 27 | 26 | 26 |
| Lexical top 5 | 1 | 17 | 11 | 16 | 16 |
| All evidence (words) | 18 | 22 | 23 | 23 | 24 |

- **Corpus B t08 (3 questions):** all evidence (words) Raw 1, MD 3, HTML 2, D 3, E 2.

## Observations

- **Both exports improve on Raw for DOCX in both corpora**, mainly in lexical search and in evidence.
  - Corpus B DOCX evidence rises from 28 to 45–46 of 47.
  - That is close to what Raw achieves for the same tables in Markdown and PDF.
- **HTML ranks best semantically.** **Markdown is better lexically, but loses some semantic first places**: 14 against
  Raw's 19 in Corpus A.
- **On D and E's eligible subset, HTML matches or exceeds them at table level** (28 against 27), with similar evidence.
  - Unlike D and E, the exports also cover the 24 tables without header marks.
- **Docling's header rule:**
  - it is wrong for multi-level headers (only row 0) and gives headerless tables a header;
  - but multi-level questions did well with both exports (HTML 18 of 19 combined), and headerless with both (2 of 3);
  - so in this data a wrong header did not visibly hurt direct retrieval. The exports keep all the cell text in table
    order whatever Docling marks as header.
- **Concrete stays the hardest case** (13 questions): combined top 5 rises from 1 (Raw) to 4 (MD and HTML).
  - Most concrete questions ask to distinguish or compare nine tables of identical structure. The table's own
    identifying caption is outside the block in every condition.
  - That is an observed pattern, not a tested cause.
- **Sample.** Most strata are small (headerless: 3 questions), and Corpus A's DOCX results rest on two documents.

## Measurement notes

- **Word match for HTML.** The word match first broke words only at DOCX cell ends, so adjacent HTML cells ran
  together and HTML evidence fell to 3 of 47. This run's `words` also breaks at HTML cell and row ends. Raw's and D/E's
  tokenisation is unchanged, and `run_docx_ter.py` was not modified.
- **Strict match.** The strict (frozen) match strips tags, pipes and asterisks, so it applies to both exports
  unchanged.
