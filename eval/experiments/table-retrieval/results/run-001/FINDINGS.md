# Experiment 02, run-001: findings for joint review

Exploratory: 15 tables, 42 queries (35 answerable, 7 unavailable), 765 competing passages from the five source
documents. Every number below is in `tables.md` (generated from `results.json`); raw rankings, scores, matched terms
and hit texts are in `results.json`. Measured facts and our interpretation are kept apart. Descriptions, queries and
gold labels were frozen before the run (`../../FREEZE.json`) and have not been changed.

## Run integrity

- YADA `201fb3e` (unmodified `src/`), `qwen3-embedding:0.6b` (digest `f2d9809d46a6…`, 1,024 dimensions), Ollama
  0.34.3, `num_ctx` 2,048, `truncate: false`, YADA's default query instruction and no document instruction; FTS5 with
  BM25, no stemming, no fuzzy matching. A scratch library per condition; the Library was not touched.
- **No truncation.** Largest table item 941 tokens (C), largest passage 723, all under 2,048; inputs over the limit
  would have failed. Every table item re-embedded alone gave exactly its stored vector (cosine 1.0); passages,
  embedded in batches at ingestion, gave at least 0.9998 (batching, not truncation).

## What was measured

### Semantic search (answerable queries, MRR · success at 1 / 10)

| | A raw | B description | C combined | D both (tables) |
|---|---|---|---|---|
| All 35 | 0.67 · 18 / 34 | 0.62 · 15 / 35 | 0.67 · 17 / 35 | **0.73 · 21 / 35** |
| Explicit | 0.75 | 0.73 | 0.74 | 0.83 |
| Semantic equivalents | 0.68 | 0.60 | **0.82** | 0.69 |
| Conceptual | 0.37 | 0.51 | 0.50 | 0.58 |
| Derived | **0.86** | 0.69 | 0.71 | 0.86 |
| Specific facts | **0.69** | 0.59 | 0.60 | 0.68 |

- Descriptions alone (B) did **not** beat raw content overall. They helped on conceptual queries (C2 cement content:
  rank 11 → 5; C6 monetising wellbeing: 6 → 1) and on near-miss discrimination for E2 and F2, and lost ground on
  derived and fact queries (S3 strength after a month: 1 → 7; D2: 1 → 3; F3: 1 → 3; E4: 2 → 4).
- C (one item) matched A overall, with the best result on semantic equivalents (0.82).
- D (two items) scored best overall (0.73; 21 of 35 at rank 1). It keeps A's strength on derived and fact queries and
  B's on conceptual ones. **It has two chances per table**, at the cost of 30 items instead of 15 (table tokens 9,926
  vs 5,895 for A, +68%; the whole index +2.4%). Item-level and table-level results are nearly identical: the second
  item of a table rarely ranked between the first and the next gold table.
- Success at 10 is 34–35 of 35 in every condition: on this corpus semantic search nearly always puts the gold table in
  the top 10; the conditions differ in how high.

### Lexical search

| MRR (success at 1) | A | B | C | D tables |
|---|---|---|---|---|
| `any` word, all 35 | 0.54 (11) | 0.77 (23) | **0.79 (24)** | 0.77 (23) |
| `any`, semantic equivalents | 0.26 | 0.57 | 0.55 | 0.55 |
| `any`, conceptual | 0.37 | **0.90** | 0.90 | 0.90 |
| `all` words, all 35 | 0.12 (4) | 0.20 (6) | 0.25 (8) | 0.22 (7) |

- Descriptions transformed lexical `any` search: MRR 0.54 → 0.77–0.79. Raw tables share few words with natural
  questions; descriptions add them (the tables' terms spelled out, the measured quantities named in words).
- Lexical `all` matched almost nothing for natural-language queries in any condition: every query word must occur in
  one item. It found gold tables only for explicit and fact queries, a little more often with descriptions.
- In `any` mode nearly every unit matches (316–747 of 780–795 items on the unavailable queries), because common words
  ("of", "the", "for") match too; ranking then rests entirely on BM25 weighting.

### Near-miss discrimination (semantic)

- Gold above every near miss: 9 of 12 near-miss queries in A, 11 of 12 in B and C, 10 of 12 in D.
- B and C fixed E2 (SQuAD 1.1 vs 2.0: in A the 2.0 table ranked first) and F2 (the superplasticizer mix's slump: in
  A the mix without superplasticizer ranked higher).
- S4 ("how much does a flooded home lower people's life satisfaction") failed in every condition: the monetary table
  WF2 ranked above WF1. WF2's own note says it was "calculated using the life satisfaction effects", so it shares the
  query's key phrase in every representation.
- Lexical `any` failed E2 in every condition and was otherwise similar.

### Multi-table queries

- C2 (cement content; needs CB2 and CB3): semantic A ranked them 11 and 12; B, C and D 5 and 6 (both in the top 10
  only with descriptions). Lexical `any` ranked them 1 and 2 in every condition.
- C3 (superplasticizer; needs CB5 and CB8): semantic 7–11 in all conditions; both in the top 10 except in B (CB8 at
  11). Lexical `any` 1–3 in every condition.
- C5 and D4 (alternative tables): both gold tables in the top 5 in every condition.

### Competing passages

- Passages ranked above the gold table on many queries, and many are evidently relevant, not errors:
  - **DOCX captions are already indexed as passages of their own**: "Table B-3 Compressive strength results of
    concretes made by OPC 400kg/m3" is a unit, and it ranked above its own table (E4, C2, U7).
  - The paragraph between WF1 and WF2 ("…used to convert these flooding impacts to monetary values") ranked high for
    C6; Privacy Act provisions on use and disclosure (APP 3, APP 6) ranked above the permitted-general-situations table
    for C7.
- They were not judged relevant or irrelevant one by one; their texts are in `results.json` for joint review.

### Unavailable queries

- In 4 of 7 (ImageNet, health-record retention, wildfire damage, GPT-2 on SQuAD) a near-miss table ranked first in
  every condition: it is topically closest. For the 500 kg/m³ OPC query, the caption passage of the 400 kg/m³ table
  ranked first (0.81).
- Top-1 semantic score, median: answerable 0.72–0.74, unavailable 0.61–0.62, but they overlap (GPT-2 on SQuAD 0.71–
  0.73; 500 kg/m³ 0.81). Descriptions barely moved unavailable top scores (+0.01 to +0.02).
- B ranked the model-size table (BT6) first for "BERT accuracy on ImageNet image classification", where A ranked the
  SQuAD table: BT6's description shares "classification" ("binary sentiment classification") with the query.

### Tokens

| | Table items | Table tokens | Largest item | Index tokens |
|---|---|---|---|---|
| A | 15 | 5,895 | 568 | 171,338 |
| B | 15 | 4,031 | 418 | 169,474 |
| C | 15 | 9,911 | 941 | 175,354 |
| D | 30 | 9,926 | 568 | 175,369 |

Descriptions are shorter than the raw tables overall (4,031 vs 5,895 tokens), mostly because the large Privacy Act
and BERT tables shrink; the 765 passages (165,443 tokens) dwarf the tables in every condition.

## Our interpretation (for discussion; not established by this small run)

1. **Descriptions add value mainly through words.** Their clearest effect is on lexical search, where raw tables share
   few words with questions. Under semantic search, raw tables were already strong, and descriptions traded fact and
   derived performance for conceptual gains. Consistent with the methodological note that descriptions combine
   rephrasing, terminology and context: this run cannot say which of the three did it.
2. **Complement, not replacement.** Replacing the raw table with its description (B) was worse than either keeping the
   raw table (A) or adding the description (C, D) in semantic search. This matches the literature review's reading of
   TARGET (descriptions alone lose to the table's content) and argues for indexing both.
3. **C vs D is a trade-off.** D was best semantically, with two chances per table and double the table items; C was
   best lexically and on semantic equivalents, at one item per table. Neither is clearly dominant on 35 queries.
4. **Near misses depend on scope words.** Descriptions helped where they state the distinguishing scope (dataset
   version, admixture); no representation separated WF1 and WF2 for "life satisfaction", because the source itself
   uses the phrase for both.
5. **Unavailable information cannot be read off scores.** Topically close tables and caption passages score as high as
   real answers; deciding answerability is the reader's job, not search's.
6. **DOCX captions already make tables partly discoverable today**, as caption passages next to the table. That is an
   existing path an agent can follow, and a competitor any table index will meet.

## Limits of this run

- 15 tables and 35 answerable queries from 5 documents: differences of one or two queries are within noise; no
  statistical test was attempted.
- Queries were written by the coordinator with knowledge of the tables (not of the descriptions' final wording); a
  different author would phrase them differently.
- One embedding model, one query instruction; lexical defaults only (no stemming or fuzzy matching).
- Passages are YADA's units of whole documents; relevance of competing passages was not judged.
- Retrieval quality is measured; no agent used these results to answer anything.
