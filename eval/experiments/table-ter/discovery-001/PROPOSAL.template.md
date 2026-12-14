# TER discovery 001: proposed tables and questions (for review, not approved)

This proposes the tables and discovery questions for the first comparison of D and E, each embedded whole. **No
retrieval has been run.** F has not been designed. The question set and the three decision points in §8 need
Harvey's and Donna's approval before anything is generated for the run.

Built by `build.py` from `PROPOSAL.template.md`, `questions.json`, `tokens.json` and the generated representations
(`../representations/<ID>/`). Tables, structural facts, token counts and word overlaps are copied or computed, not
typed.

## 1. Selection at a glance

| ID | Table | Source | Semantic organisation | Natural fit |
|---|---|---|---|---|
| PGS | Permitted general situations (Privacy Act 1988, s16A) | Real: `eval/corpus/docx/files/document-004.docx` (CC-BY-4.0) | Row-oriented records. Three attributes jointly state one legal provision | D |
| T03 | Heat pumps installed by region and quarter, 2025 and 2026 | Synthetic: Experiment 01 `t03_hierarchical_quarters` | Multidimensional matrix: region × year × quarter, plus one per-region attribute | E |
| T05 | Line 4 shuttle winter timetable (no caption) | Synthetic: Experiment 01 `t05_timetable_merged_nocaption` | Column-oriented records: each column is one journey, each row a stop; cells merged down and across | Neither |

**Why two synthetic tables.** I searched the real Markdown and DOCX corpus for the other two organisations:
- The 8 Markdown files hold 8 tables, all simple row lists (fs constants, glob patterns, formatting syntax).
- The DOCX files hold no multidimensional matrix and no column-oriented table whose headers are marked:
  - document-002's questionnaire grids and document-006's lab tables have no marked header rows. They would repeat
    CB8's header-detection failure, which you asked to avoid.
  - document-005's deliverable metadata (a key-value list) and its sign-off matrix (role × name/partner/date) are
    unmarked and tiny, and the matrix holds personal names.
- The PDF tables (BERT results) are real matrices, but PDF is out of scope for now.

Experiment 01's tables were built to have these structures. Their logical model states the header rows
(`role: header`) and every span, so no header detection is involved. They are frozen, and only read.

## 2. The tables, in full

Rebuilt from the table model D and E are generated from (header rows as `th`, spans kept, one line per paragraph).

### PGS

{{TABLE_PGS}}

{{FACTS_PGS}}
- Topic carried inside the table: the label row "Permitted general situations", merged across all four columns.

### T03

{{TABLE_T03}}

{{FACTS_T03}}
- Caption, outside the table: "Table 3. Heat pumps installed by region and quarter, 2025 and 2026 (number of
  installations)". Footnote: "[p] Provisional: Q4 2026 figures will be revised when late returns arrive."
  **"Heat pump" appears only in the caption** (decision 1, §8).

### T05

{{TABLE_T05}}

{{FACTS_T05}}
- No caption and no footnotes. "Line 4 shuttle", the dates of validity and "On public holidays the Sunday service
  runs" are surrounding prose, so they are excluded as document-level context.

## 3. Why each table was selected

- **PGS: knowledge naturally expressed as coherent records.**
  - Each item is one provision, and its three columns hold together by a conjunction: kind of entity, information,
    conditions.
  - It is real, text-heavy and multi-paragraph, and it carries its topic inside the table.
  - It is the table we already know best (inventory, D/E review).
- **T03: knowledge naturally expressed as individual value relationships.**
  - Every number is an observation located by three dimensions (region, year, quarter). A two-level column header
    carries two of them.
  - Questions can cut along either axis: a region across time, or a quarter across regions.
  - One column ("Change, 2025 to 2026 (%)") is a per-region attribute, not an observation, so it mixes both kinds of
    knowledge in one table.
- **T05: organisation that fits neither assumption.**
  - A journey, which is a natural record, runs down a column, but D makes one record per row (a stop).
  - The second header row names journeys by their departure time from the first stop. So in D, "Monday to Friday ›
    06:40: 06:48" says the 06:40 journey calls at Market Square at 06:48. The header and value are both times, and
    only the table's layout says how they relate.
  - Two merged cells hold exceptions that apply to a region of the table, not to one cell: a replacement bus all
    Sunday at every stop, and Saturday journeys that do not call at College Road.
  - It challenges D's row orientation and E's single-cell statements at once, which is the case that could motivate F.

## 4. How each table challenges D, E or both

| | D: header-bound records | E: value statements | Shared assumptions |
|---|---|---|---|
| **PGS** | Fits: a record holds the whole provision | Splits a provision into three statements linked only by `[Item: n]` (see the D/E review) | Row orientation holds; header rows are marked; Item is a valid identifier |
| **T03** | One record per region holds 9 numbers under year › quarter keys. A question about "Q3 2026 across regions" cuts across all six records | Fits: each statement is one observation with its full dimensions. The percentage change becomes one more "dimension" of the region | The two-level header must bind correctly ("2026 › Q3"). The note marker [p] is in the header path; its meaning needs the footnote |
| **T05** | Records are stops, not journeys. Each record mixes seven journeys, and its keys are departure times that differ from its values | Each statement binds a stop to one journey, but a journey's sequence of stops is scattered across six statements. Merged exceptions are repeated (Sunday ×6) or joined ("08:15 + 14:15") | Row orientation is wrong. The real identifier of a journey (its column) is only a header label |

None of the questions was written to make D or E fail. Each table has topical, attribute, relationship,
multidimensional and conceptual questions. Either representation might fail on some of them.

## 5. Proposed questions and expected relevance

Every question has exactly one expected table. The expected regions are ground truth for review and for later
segmentation work; this whole-table run scores only the table. The last column lists the question's content words
(after removing common function words) that appear in each table's D text. It is a measure of lexical overlap, our
known main bias.

| ID | Intention | Question | Table | Expected region | Why relevant | Words shared with D text |
|---|---|---|---|---|---|---|
{{QUESTIONS}}

**Optional negative controls** (no relevant table; decision 3):

| ID | Intention | Question | Why |
|---|---|---|---|
{{NEGATIVE}}

## 6. Biases, confounds and limitations

1. **Three topically distinct tables make the top-1 ranking easy.**
   - A privacy law, an energy statistic and a bus timetable should separate whatever the representation, so
     first-place accuracy and MRR may not tell D from E.
   - Score margins and absolute similarity are likely to be the informative measures.
   - Decision 2 offers distractors that would keep the representation the only variable.
2. **Topic carried unequally.**
   - PGS carries its topic inside the table (the label row), T03 only in its caption, T05 nowhere (stop names and
     times only).
   - The effect falls equally on D and E, but it can hide a difference between them: with no caption, T03's topical
     questions may fail under both.
3. **Sighted questions.**
   - I wrote the questions after reading the tables, so they may share more words with the tables than a real
     user's would (the overlap column).
   - The conceptual questions (P4, P5, H5, S5) avoid the tables' terms on purpose.
   - A few questions written blind by Donna, from a one-line topic per table, would test this.
4. **The author of D and E wrote the questions.** I tried not to favour either representation, but the review should
   check this, especially S2, S5 (columns as journeys) and H3 (a column across records).
5. **Real against synthetic.**
   - The synthetic tables use invented places, so the embedding model has no prior knowledge of them, unlike the
     Privacy Act.
   - Their values are numbers and times, which carry little meaning for an embedder; PGS is long legal prose.
   - Any difference between tables mixes content type with organisation.
6. **Representation length differs.** E is 26–45% longer than D in tokens (§7). Length is part of what each
   representation is, so it is reported, not controlled.
7. **Structure from different sources.** PGS's headers come from the DOCX (`w:tblHeader`), T03's and T05's from
   Experiment 01's logical model. Both are "structure available to the representation", but the routes differ.
8. **E's identifier rule is not challenged.** Item, Region and Stop are each unique, so no table here has a composite
   key. Experiment 01's `t10_survey_three_level_header` (age band × tenure, row-spanning stub, total row) would
   challenge it, and is the reserve if you want that tested now.
9. **Analyser discovery depends on what else is in the library** (decision 2). If the source documents are present,
   the analyser can find PGS through the prose of s16A rather than through the table's representation.
10. **Merged cells are filled down by D's and E's rules** (T05's Sunday cell, six times). That is a property of the
    representations, but it gives T05's E extra weight on one phrase.
11. **Scale.** 16 questions on three tables is diagnostic only. No result will be statistically conclusive, and none
    will say anything about long, wide or sibling tables.

## 7. Embedding without truncation

Each complete representation was sent to the embedding endpoint exactly as YADA's provider sends it, and its token
count read back. The vectors were discarded and nothing was searched: {{TOKEN_SETUP}}.

| Representation | Characters | Tokens | Share of `num_ctx` |
|---|---|---|---|
{{TOKENS}}

The largest is 59% of the context, so every representation, captioned or not, embeds whole without truncation.
YADA's unit budget (512) does not apply because each representation is embedded as one unit, as Experiment 02 did
for its whole-table items.

## 8. Decisions needed before the run

1. **T03's caption and footnote.** D and E as defined contain the table's cells only. Should T03's caption and
   footnote be included, identically in D and E, as `captioned/`? The first lines and last line look like this:

   ```text
{{T03_CAPTIONED_D_HEAD}}
   …
{{T03_CAPTIONED_TAIL}}
   ```

   - **With them:** the topic (H1, H5) and the provisional note (H6) are discoverable.
   - **Without them:** we test the representations on cells alone, and T03's topical questions probably fail for
     both.
   - PGS needs no decision (its label is a cell), and T05 has neither a caption nor footnotes.
2. **What the tables compete with.**
   - **(a) Only the three tables** in each configuration: purest, but likely saturated at rank 1.
   - **(b) Add distractors** represented in the same way (D in configuration D, E in configuration E), such as the
     other Experiment 01 tables or PRP from the same Act. The representation stays the only variable and the ranking
     becomes harder.
   - **For the analyser:** a library holding only the representations, with no source documents, so it cannot reach
     a table through its surrounding prose.
3. **Negative controls N1 and N2.** Include them to see the scores and the analyser's behaviour when no table is
   relevant?

## 9. Reproduce

From the repository root, run `uv run python eval/experiments/table-ter/extract.py`; this writes `source/T03` and
`source/T05` beside PGS. Then:
- in `eval/experiments/table-ter`, run `uv run python generate.py PGS T03 T05`;
- in `discovery-001`, run `python3 count_tokens.py`, then `python3 build.py`.

<details><summary>The complete D and E texts of the three tables (as generated; not yet approved for the run)</summary>

PGS D

```text
{{D_PGS}}```

PGS E

```text
{{E_PGS}}```

T03 D

```text
{{D_T03}}```

T03 E

```text
{{E_T03}}```

T05 D

```text
{{D_T05}}```

T05 E

```text
{{E_T05}}```

</details>
