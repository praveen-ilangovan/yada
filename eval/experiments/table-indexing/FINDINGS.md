# Table indexing: corpus acceptance (S7) and header repetition (S4), run-001

Runner: `run.py` (YADA's production ingestion; scratch libraries under `runs/run-001/libraries/`). Plan:
`docs/table-indexing-plan.md`. Decisions: `TABLE-DISCOVERABILITY.md` §1.4, §1.5. Journal J-043.
Converter: `docling-slim 2.154.0; docling-core 2.108.0`; representation regression 34 of 34 byte-identical
(`../docling-docx/regression.py`).

## S7: corpus acceptance (`acceptance.json`)

| | Result |
|---|---|
| Documents | 42 of 42 ready (Corpus A: 6; Corpus B: 12 each in Markdown, DOCX, PDF) |
| Tables | 114 of 114 indexed; none unverified, failed or unavailable (all 22 + 12 DOCX tables verified) |
| Table FEUs | 215: 82 `block` (whole table), 133 `split` |
| Tokens, YADA's counter | at most 512 (the budget) |
| Tokens, Ollama | at most 1,509; **none over `num_ctx` 2,048; zero embedding refusals** |
| DOCX conversion | Privacy Act 4.5 s, concrete 2.0 s, synthetic ≤ 0.25 s |
| Text FEUs | equal in number to the pre-change baseline (e.g. Privacy 483, concrete 22, Node.js fs 400) |

## S4: header repetition (`header-repetition.json`)

**Population** (reported before running: J-041; recomputed from production ingestion, identical): 10 eligible tables
(DOCX: privacy T1, T2, T3, T5, T8, T9, T10 and t08; Markdown: t08, t09); 31 questions (26 DOCX, 5 Markdown).
Conditions differ only in the eligible tables' FEUs after the first, which carry the declared header rows; the
experiment's packer was checked to reproduce the baseline FEUs exactly without headers.

| Measure (31 questions) | Semantic baseline | Semantic repeat | Lexical (`any`) baseline | Lexical repeat |
|---|---|---|---|---|
| Gold table in top 50 | 31 | 31 | 24 | 24 |
| Median rank (when found) | 1 | 1 | 9 | 2 |
| Top-5 success | 29 | 29 | 11 | 14 |
| Top-10 success | 31 | 31 | 16 | 17 |
| Paired: repeat better / worse / same | | 0 / 2 / 29 | | 7 / 5 / 19 |
| Mean largest share of top 5 held by one table | 0.42 | 0.47 | 0.17 | 0.24 |
| Mean largest share of top 10 | 0.37 | 0.40 | 0.17 | 0.23 |
| Mean distinct tables in top 5 / 10 | 1.06 / 1.35 | 1.03 / 1.35 | 0.58 / 1.03 | 0.61 / 1.00 |
| Mean distinct canonical blocks in top 5 / 10 | 31.7 / 68.7 | 30.2 / 66.7 | 49.1 / 98.7 | 45.5 / 94.9 |

**Indexed token overhead** (eligible tables): FEUs 78 → 84; YADA's counter 35,789 → 39,017 (+9.0%); Ollama 82,945 →
87,384 (+5.4%). Largest per-table overhead: t08 DOCX, 17 → 21 FEUs, +20.7% by the counter.

**Observations (not decisions):**
- Semantic: no gain. Two questions got worse (D1-P4 1 → 3, I10 1 → 2); crowding by one table rose slightly.
- Lexical: mixed, with a net gain concentrated in the Privacy Act credit-reporting tables (D2-PCU.2 not in top 50 → 1;
  D2-PCU.1 10 → 3; P-06 8 → 2), where the repeated header holds query terms. Five questions got worse, by 1–4 places,
  and one (I12) fell out of the top 50 (49 → none). Crowding rose (0.17 → 0.24 of the top 5).
- "Distinct canonical blocks" is dominated by packed text FEUs, which span many blocks; it moves with crowding but
  says little on its own.
- The population is small (10 tables, 31 questions) and two-thirds Privacy Act. These results do not support a
  general conclusion.

Production does not repeat headers (Q9); nothing here changes that.

## Table retrieval baseline (`retrieval_baseline.py`; `retrieval-baseline.json`, `retrieval-baseline-summary.json`)

Production libraries of run-001; the expansion study's 183 questions, labels and measures, unchanged (Corpus A 131,
Corpus B 52 in each of three formats). **259 question instances have a gold table** (115 Corpus A, 48 × 3 Corpus B);
the others are no-table or unanswerable controls. No table-specific retrieval of any kind.

**Canonical table** (rank of the gold table's best FEU) and **answer-bearing FEU** (every required table item in a gold
table FEU within k):

| | Semantic | Lexical `any` |
|---|---|---|
| Top-1 / top-5 / top-10 | 148 / 236 / 247 of 259 | 96 / 162 / 194 |
| Reciprocal rank (mean) | 0.723 | 0.503 |
| Not retrieved at all (lexical: no matching term) | 0 | 9 |
| Answer-bearing FEU(s) in top 5 / top 10 | 220 / 235 of 254 | 158 / 189 |
| Largest share of top 5 / top 10 held by one table | 0.24 / 0.20 | 0.17 / 0.11 |
| Distinct tables in top 10 (mean) | 3.2 | 2.2 |

By format (table top-5; MRR): Markdown semantic 67/70, 0.70, lexical 44/70, 0.53; **DOCX** semantic 77/91, 0.70,
**lexical 38/91, 0.32**; PDF semantic 92/98, 0.76, lexical 80/98, 0.65.
By shape: whole-table FEU (206) semantic top-5 187, MRR 0.70; multi-FEU tables (53) semantic top-5 49, MRR 0.81, but
the answer-bearing FEU is in the top 5 for only 37 of 51, and crowding is higher (0.40 of the top 5 held by one table).

**Comparisons** (paired on the same questions; table top-5, MRR):

| | Then | Now | Better / worse |
|---|---|---|---|
| Semantic vs Base (no table units) | 0 / 0.000 | 236 / 0.723 | 259 / 0 |
| Semantic vs Raw (expansion-001) | 229 / 0.699 | 236 / 0.723 | 30 / 10 |
| Semantic vs Docling HTML, generic splitting (docling-exports-001, DOCX, 91) | 78 / 0.695 | 77 / 0.702 | 8 / 8 |
| Lexical `any` vs Raw | 135 / 0.400 | 162 / 0.503 | 113 / 6 |
| Lexical `any` vs Docling HTML, generic splitting | 40 / 0.330 | 38 / 0.322 | 10 / 17 |

Valid comparisons: text FEUs, model, questions and measures are the same; Raw differs in representation (DOCX raw
XML) and splitting (generic), and in placing table units after the text (no effect on scores). The HTML comparison
isolates the row-aware splitting (same representation): semantic unchanged, lexical slightly worse (−2 top-5).

**Failures** (gold table outside the top 10 by both semantic and lexical): 9 of 259 (DOCX 5, Markdown 2, PDF 2), all
Corpus A; in 8 a text FEU ranked first semantically. When semantic search misses the gold table at rank 1, the first
result is usually a text FEU (101 of 111), rarely another table (10).

Observations only; no retrieval change follows from them without review.

## Milestone 1: the established baseline and its known limitations (2026-12-16)

**Baseline of record** for table discoverability, against which any later table change is measured:
`runs/run-001/retrieval-baseline.json` and `retrieval-baseline-summary.json` (the table above), produced by
`retrieval_baseline.py` on run-001's production libraries, with `qwen3-embedding:0.6b`, the 512-token unit budget,
exact cosine and FTS5 search, and no table-specific retrieval.

Regression of record: the main evaluation's seven configurations show no regression attributable to table indexing
(`eval/corpus/benchmark/evaluations/regression-2026-12-16/REPORT.md`).

Known limitations, recorded and not acted on:
- DOCX lexical retrieval is the weakest cell (top-5 38 of 91, MRR 0.32), and row-aware splitting did not improve it
  over generic splitting of the same HTML (−2 top-5).
- In multi-FEU tables the answer-bearing FEU is in the top 5 for 37 of 51, with more crowding of the results by one
  table.
- 9 failures, all Corpus A; semantic misses at rank 1 are mostly lost to text FEUs.
- Table FEUs displace text FEUs on RFC 9110's redirect question (H3: 11 displaced in the replay, 4 holding ground
  truth), without a score change in either regression sample.
- Measured at retrieval only: how the investigator reads and reasons over table FEUs is not yet measured (the table
  investigation baseline, `PROPOSALS.md` A, not run). The main evaluation has few tables, so it shows no harm rather
  than benefit.
- Header repetition is off in production; its S4 evidence (lexical gain, semantic none, +9% tokens) is kept.
