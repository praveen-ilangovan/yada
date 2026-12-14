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

<table>
<tr><th colspan="4">Permitted general situations</th></tr>
<tr><th>Item</th><th>Column 1<br>Kind of entity</th><th>Column 2<br>Item applies to</th><th>Column 3<br>Condition(s)</th></tr>
<tr><td>1</td><td>APP entity</td><td>(a) personal information; or<br>(b) a government related identifier.</td><td>(a) it is unreasonable or impracticable to obtain the individual’s consent to the collection, use or disclosure; and<br>(b) the entity reasonably believes that the collection, use or disclosure is necessary to lessen or prevent a serious threat to the life, health or safety of any individual, or to public health or safety.</td></tr>
<tr><td>2</td><td>APP entity</td><td>(a) personal information; or<br>(b) a government related identifier.</td><td>(a) the entity has reason to suspect that unlawful activity, or misconduct of a serious nature, that relates to the entity’s functions or activities has been, is being or may be engaged in; and<br>(b) the entity reasonably believes that the collection, use or disclosure is necessary in order for the entity to take appropriate action in relation to the matter.</td></tr>
<tr><td>3</td><td>APP entity</td><td>Personal information</td><td>(a) the entity reasonably believes that the collection, use or disclosure is reasonably necessary to assist any APP entity, body or person to locate a person who has been reported as missing; and<br>(b) the collection, use or disclosure complies with the rules made under subsection (2).</td></tr>
<tr><td>4</td><td>APP entity</td><td>Personal information</td><td>The collection, use or disclosure is reasonably necessary for the establishment, exercise or defence of a legal or equitable claim.</td></tr>
<tr><td>5</td><td>APP entity</td><td>Personal information</td><td>The collection, use or disclosure is reasonably necessary for the purposes of a confidential alternative dispute resolution process.</td></tr>
<tr><td>6</td><td>Agency</td><td>Personal information</td><td>The entity reasonably believes that the collection, use or disclosure is necessary for the entity’s diplomatic or consular functions or activities.</td></tr>
<tr><td>7</td><td>Defence Force</td><td>Personal information</td><td>The entity reasonably believes that the collection, use or disclosure is necessary for any of the following occurring outside Australia and the external Territories:<br>(a) war or warlike operations;<br>(b) peacekeeping or peace enforcement;<br>(c) civil aid, humanitarian assistance, medical or civil emergency or disaster relief.</td></tr>
</table>

- Grid: 9 rows × 4 columns, 33 cells; header rows [0, 1].
- Column spans (row, column, span): [[0, 0, 4]]; row spans: none.
- Multi-paragraph cells: 9; empty cells: 0.
- Header paths: Permitted general situations › Item; Permitted general situations › Column 1 / Kind of entity; Permitted general situations › Column 2 / Item applies to; Permitted general situations › Column 3 / Condition(s).
- E's identifier column: 0 (Permitted general situations › Item).
- Topic carried inside the table: the label row "Permitted general situations", merged across all four columns.

### T03

<table>
<tr><th rowspan="2">Region</th><th colspan="4">2025</th><th colspan="4">2026</th><th rowspan="2">Change, 2025 to 2026 (%)</th></tr>
<tr><th>Q1</th><th>Q2</th><th>Q3</th><th>Q4</th><th>Q1</th><th>Q2</th><th>Q3</th><th>Q4 [p]</th></tr>
<tr><td>North Coast</td><td>250</td><td>269</td><td>302</td><td>388</td><td>342</td><td>408</td><td>442</td><td>596</td><td>47.9</td></tr>
<tr><td>Upland</td><td>435</td><td>512</td><td>555</td><td>716</td><td>556</td><td>614</td><td>677</td><td>867</td><td>22.4</td></tr>
<tr><td>Central Plain</td><td>587</td><td>679</td><td>787</td><td>1,005</td><td>672</td><td>764</td><td>873</td><td>1,116</td><td>12.0</td></tr>
<tr><td>River Delta</td><td>567</td><td>663</td><td>698</td><td>924</td><td>640</td><td>678</td><td>755</td><td>1,029</td><td>8.8</td></tr>
<tr><td>Southern Hills</td><td>223</td><td>240</td><td>267</td><td>354</td><td>289</td><td>330</td><td>347</td><td>464</td><td>31.9</td></tr>
<tr><td>Capital District</td><td>271</td><td>301</td><td>341</td><td>454</td><td>253</td><td>281</td><td>296</td><td>385</td><td>-11.1</td></tr>
</table>

- Grid: 8 rows × 10 columns, 72 cells; header rows [0, 1].
- Column spans (row, column, span): [[0, 1, 4], [0, 5, 4]]; row spans: [[0, 0, 2], [0, 9, 2]].
- Multi-paragraph cells: 0; empty cells: 0.
- Header paths: Region; 2025 › Q1; 2025 › Q2; 2025 › Q3; 2025 › Q4; 2026 › Q1; 2026 › Q2; 2026 › Q3; 2026 › Q4 [p]; Change, 2025 to 2026 (%).
- E's identifier column: 0 (Region).
- Caption, outside the table: "Table 3. Heat pumps installed by region and quarter, 2025 and 2026 (number of
  installations)". Footnote: "[p] Provisional: Q4 2026 figures will be revised when late returns arrive."
  **"Heat pump" appears only in the caption** (decision 1, §8).

### T05

<table>
<tr><th rowspan="2">Stop</th><th colspan="4">Monday to Friday</th><th colspan="2">Saturday</th><th>Sunday</th></tr>
<tr><th>06:40</th><th>07:40</th><th>12:10</th><th>17:25</th><th>08:15</th><th>14:15</th><th>All day</th></tr>
<tr><td>Harbour Gate</td><td>06:40</td><td>07:40</td><td>12:10</td><td>17:25</td><td>08:15</td><td>14:15</td><td rowspan="6">Replacement bus every 30 minutes, 09:00 to 18:00</td></tr>
<tr><td>Market Square</td><td>06:48</td><td>07:48</td><td>12:18</td><td>17:33</td><td>08:23</td><td>14:23</td></tr>
<tr><td>Infirmary</td><td>06:54</td><td>07:54</td><td>12:24</td><td>17:39</td><td>08:29</td><td>14:29</td></tr>
<tr><td>College Road</td><td>06:59</td><td>07:59</td><td>12:29</td><td>17:44</td><td colspan="2">Does not call (road closure)</td></tr>
<tr><td>Westfield Park</td><td>07:02</td><td>08:02</td><td>12:32</td><td>17:47</td><td>08:37</td><td>14:37</td></tr>
<tr><td>Airport Terminal</td><td>07:11</td><td>08:11</td><td>12:41</td><td>17:56</td><td>08:46</td><td>14:46</td></tr>
</table>

- Grid: 8 rows × 8 columns, 53 cells; header rows [0, 1].
- Column spans (row, column, span): [[0, 1, 4], [0, 5, 2], [5, 5, 2]]; row spans: [[0, 0, 2], [2, 7, 6]].
- Multi-paragraph cells: 0; empty cells: 0.
- Header paths: Stop; Monday to Friday › 06:40; Monday to Friday › 07:40; Monday to Friday › 12:10; Monday to Friday › 17:25; Saturday › 08:15; Saturday › 14:15; Sunday › All day.
- E's identifier column: 0 (Stop).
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
| P1 | topical | Where can I find the circumstances in which organisations may collect, use or disclose personal information without the usual privacy restrictions? | PGS | rows: all<br>columns: all | The table lists every permitted general situation: who may rely on it, for what information, and under which conditions. | PGS: information, may, personal, use; T03: —; T05: — |
| P2 | attribute-specific | Is there information about which types of organisation a privacy exception can apply to? | PGS | rows: all<br>columns: Column 1 / Kind of entity | Column 1 names the kind of entity for each situation: APP entity, agency, Defence Force. | PGS: information; T03: —; T05: — |
| P3 | relationship-specific | Can the Defence Force share personal information for peacekeeping operations abroad? | PGS | rows: Item 7<br>columns: all | Item 7 binds the Defence Force (column 1) and personal information (column 2) to conditions that include peacekeeping outside Australia (column 3). | PGS: defence, force, information, operations, peacekeeping, personal; T03: —; T05: — |
| P4 | conceptual (different terminology) | Is there anything about passing on someone's details to help find a missing person? | PGS | rows: Item 3<br>columns: all | Item 3's conditions cover collection, use or disclosure to help locate a person reported as missing; 'passing on details' is not the Act's wording. | PGS: missing, person; T03: —; T05: — |
| P5 | conceptual, spanning several records | Can personal data be used when bringing or defending a lawsuit, or in mediation? | PGS | rows: Item 4, Item 5<br>columns: Column 3 / Condition(s) | Item 4 covers legal or equitable claims and item 5 confidential alternative dispute resolution; 'lawsuit' and 'mediation' appear nowhere in the table. | PGS: personal; T03: —; T05: — |
| H1 | topical | Is there data on heat pump installations across different regions? | T03 | rows: all<br>columns: all | The whole table counts heat pumps installed by region and quarter. 'Heat pump' appears only in the caption, so this question depends on the caption decision. | PGS: —; T03: —; T05: — |
| H2 | attribute-specific | Where can I find how much each region's installations changed from one year to the next? | T03 | rows: all<br>columns: Change, 2025 to 2026 (%) | The last column gives each region's percentage change between 2025 and 2026. | PGS: —; T03: region; T05: — |
| H3 | multidimensional | Are there regional installation figures for the third quarter of 2026? | T03 | rows: all<br>columns: 2026 › Q3 | One column at the intersection of the year and quarter dimensions, across every region. | PGS: —; T03: 2026; T05: — |
| H4 | relationship-specific, spanning several values | How many installations were there in the River Delta during 2025? | T03 | rows: River Delta<br>columns: 2025 › Q1, 2025 › Q2, 2025 › Q3, 2025 › Q4 | Four quarterly values of one region in one year; the table has no annual total, so the knowledge spans four cells. | PGS: —; T03: 2025, delta, river; T05: — |
| H5 | conceptual (different terminology) | Is there information on the uptake of low-carbon home heating in the Capital District? | T03 | rows: Capital District<br>columns: all | The Capital District row; 'uptake' and 'low-carbon home heating' are not in the table, and its subject (heat pumps) is only in the caption. | PGS: information; T03: capital, district; T05: — |
| H6 | attribute-specific (qualification of values) | Are any of the late-2026 regional figures provisional or likely to be revised? | T03 | rows: all<br>columns: 2026 › Q4 [p] | The 2026 Q4 column carries note [p]; the note says those figures are provisional. Without the footnote only the marker [p] remains. | PGS: —; T03: 2026; T05: — |
| S1 | topical | Is there a timetable for getting to the airport by public transport? | T05 | rows: all<br>columns: all | The table is a stop-by-stop timetable ending at the Airport Terminal. The table has no caption; 'shuttle' and 'Line 4' are only in the surrounding prose, which is excluded. | PGS: public; T03: —; T05: airport |
| S2 | relationship-specific, spanning a column | If I catch the 17:25 weekday departure from Harbour Gate, when does it reach the airport? | T05 | rows: Harbour Gate, Airport Terminal<br>columns: Monday to Friday › 17:25 | One journey is one column: its departure from Harbour Gate (17:25) and its arrival at the Airport Terminal (17:56) are in different rows of the same column. | PGS: —; T03: —; T05: 17, 25, airport, gate, harbour |
| S3 | attribute-specific (merged cell, exception) | Does the Saturday service stop at College Road? | T05 | rows: College Road<br>columns: Saturday › 08:15, Saturday › 14:15 | One cell merged across both Saturday journeys says the service does not call at College Road (road closure). | PGS: —; T03: —; T05: college, road, saturday, stop |
| S4 | multidimensional (one value applying to a whole column) | What kind of service runs on Sundays? | T05 | rows: all<br>columns: Sunday › All day | One cell merged down every stop says a replacement bus runs every 30 minutes, 09:00 to 18:00. | PGS: kind; T03: —; T05: — |
| S5 | conceptual (different terminology), spanning a column | How early can I get from the harbour to the hospital on a weekday? | T05 | rows: Harbour Gate, Infirmary<br>columns: Monday to Friday › 06:40 | The first weekday journey leaves Harbour Gate at 06:40 and calls at the Infirmary at 06:54; 'hospital' is not the table's word. | PGS: —; T03: —; T05: harbour |

**Optional negative controls** (no relevant table; decision 3):

| ID | Intention | Question | Why |
|---|---|---|---|
| N1 | no relevant table (near miss to T05) | Where can I find hospital waiting times for outpatient appointments? | T05 has a stop called Infirmary but nothing about waiting times; shows how scores and the analyser behave when nothing is relevant. |
| N2 | no relevant table (near miss to PGS) | How long may a credit reporting body keep repayment history information? | A privacy question that PGS does not answer (the Act's retention table, PRP, does, but it is not in this experiment). |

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
count read back. The vectors were discarded and nothing was searched: qwen3-embedding:0.6b (digest f2d9809d46a6), Ollama 0.34.3, num_ctx 2048, truncate false.

| Representation | Characters | Tokens | Share of `num_ctx` |
|---|---|---|---|
| PGS/D.txt | 2,868 | 642 | 31% |
| PGS/E.txt | 3,505 | 810 | 40% |
| T03/D.txt | 1,066 | 799 | 39% |
| T03/E.txt | 2,276 | 1,155 | 56% |
| T03/captioned/D.txt | 1,236 | 848 | 41% |
| T03/captioned/E.txt | 2,446 | 1,204 | 59% |
| T05/D.txt | 1,599 | 812 | 40% |
| T05/E.txt | 2,446 | 1,040 | 51% |

The largest is 59% of the context, so every representation, captioned or not, embeds whole without truncation.
YADA's unit budget (512) does not apply because each representation is embedded as one unit, as Experiment 02 did
for its whole-table items.

## 8. Decisions needed before the run

1. **T03's caption and footnote.** D and E as defined contain the table's cells only. Should T03's caption and
   footnote be included, identically in D and E, as `captioned/`? The first lines and last line look like this:

   ```text
Table 3. Heat pumps installed by region and quarter, 2025 and 2026 (number of installations)

Region: North Coast
2025 › Q1: 250
   …
[p] Provisional: Q4 2026 figures will be revised when late returns arrive.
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
Permitted general situations
Item: 1
Column 1 / Kind of entity: APP entity
Column 2 / Item applies to:
  (a) personal information; or
  (b) a government related identifier.
Column 3 / Condition(s):
  (a) it is unreasonable or impracticable to obtain the individual’s consent to the collection, use or disclosure; and
  (b) the entity reasonably believes that the collection, use or disclosure is necessary to lessen or prevent a serious threat to the life, health or safety of any individual, or to public health or safety.

Permitted general situations
Item: 2
Column 1 / Kind of entity: APP entity
Column 2 / Item applies to:
  (a) personal information; or
  (b) a government related identifier.
Column 3 / Condition(s):
  (a) the entity has reason to suspect that unlawful activity, or misconduct of a serious nature, that relates to the entity’s functions or activities has been, is being or may be engaged in; and
  (b) the entity reasonably believes that the collection, use or disclosure is necessary in order for the entity to take appropriate action in relation to the matter.

Permitted general situations
Item: 3
Column 1 / Kind of entity: APP entity
Column 2 / Item applies to: Personal information
Column 3 / Condition(s):
  (a) the entity reasonably believes that the collection, use or disclosure is reasonably necessary to assist any APP entity, body or person to locate a person who has been reported as missing; and
  (b) the collection, use or disclosure complies with the rules made under subsection (2).

Permitted general situations
Item: 4
Column 1 / Kind of entity: APP entity
Column 2 / Item applies to: Personal information
Column 3 / Condition(s): The collection, use or disclosure is reasonably necessary for the establishment, exercise or defence of a legal or equitable claim.

Permitted general situations
Item: 5
Column 1 / Kind of entity: APP entity
Column 2 / Item applies to: Personal information
Column 3 / Condition(s): The collection, use or disclosure is reasonably necessary for the purposes of a confidential alternative dispute resolution process.

Permitted general situations
Item: 6
Column 1 / Kind of entity: Agency
Column 2 / Item applies to: Personal information
Column 3 / Condition(s): The entity reasonably believes that the collection, use or disclosure is necessary for the entity’s diplomatic or consular functions or activities.

Permitted general situations
Item: 7
Column 1 / Kind of entity: Defence Force
Column 2 / Item applies to: Personal information
Column 3 / Condition(s):
  The entity reasonably believes that the collection, use or disclosure is necessary for any of the following occurring outside Australia and the external Territories:
  (a) war or warlike operations;
  (b) peacekeeping or peace enforcement;
  (c) civil aid, humanitarian assistance, medical or civil emergency or disaster relief.
```

PGS E

```text
[Item: 1] Permitted general situations › Column 1 / Kind of entity = APP entity

[Item: 1] Permitted general situations › Column 2 / Item applies to =
  (a) personal information; or
  (b) a government related identifier.

[Item: 1] Permitted general situations › Column 3 / Condition(s) =
  (a) it is unreasonable or impracticable to obtain the individual’s consent to the collection, use or disclosure; and
  (b) the entity reasonably believes that the collection, use or disclosure is necessary to lessen or prevent a serious threat to the life, health or safety of any individual, or to public health or safety.

[Item: 2] Permitted general situations › Column 1 / Kind of entity = APP entity

[Item: 2] Permitted general situations › Column 2 / Item applies to =
  (a) personal information; or
  (b) a government related identifier.

[Item: 2] Permitted general situations › Column 3 / Condition(s) =
  (a) the entity has reason to suspect that unlawful activity, or misconduct of a serious nature, that relates to the entity’s functions or activities has been, is being or may be engaged in; and
  (b) the entity reasonably believes that the collection, use or disclosure is necessary in order for the entity to take appropriate action in relation to the matter.

[Item: 3] Permitted general situations › Column 1 / Kind of entity = APP entity

[Item: 3] Permitted general situations › Column 2 / Item applies to = Personal information

[Item: 3] Permitted general situations › Column 3 / Condition(s) =
  (a) the entity reasonably believes that the collection, use or disclosure is reasonably necessary to assist any APP entity, body or person to locate a person who has been reported as missing; and
  (b) the collection, use or disclosure complies with the rules made under subsection (2).

[Item: 4] Permitted general situations › Column 1 / Kind of entity = APP entity

[Item: 4] Permitted general situations › Column 2 / Item applies to = Personal information

[Item: 4] Permitted general situations › Column 3 / Condition(s) = The collection, use or disclosure is reasonably necessary for the establishment, exercise or defence of a legal or equitable claim.

[Item: 5] Permitted general situations › Column 1 / Kind of entity = APP entity

[Item: 5] Permitted general situations › Column 2 / Item applies to = Personal information

[Item: 5] Permitted general situations › Column 3 / Condition(s) = The collection, use or disclosure is reasonably necessary for the purposes of a confidential alternative dispute resolution process.

[Item: 6] Permitted general situations › Column 1 / Kind of entity = Agency

[Item: 6] Permitted general situations › Column 2 / Item applies to = Personal information

[Item: 6] Permitted general situations › Column 3 / Condition(s) = The entity reasonably believes that the collection, use or disclosure is necessary for the entity’s diplomatic or consular functions or activities.

[Item: 7] Permitted general situations › Column 1 / Kind of entity = Defence Force

[Item: 7] Permitted general situations › Column 2 / Item applies to = Personal information

[Item: 7] Permitted general situations › Column 3 / Condition(s) =
  The entity reasonably believes that the collection, use or disclosure is necessary for any of the following occurring outside Australia and the external Territories:
  (a) war or warlike operations;
  (b) peacekeeping or peace enforcement;
  (c) civil aid, humanitarian assistance, medical or civil emergency or disaster relief.
```

T03 D

```text
Region: North Coast
2025 › Q1: 250
2025 › Q2: 269
2025 › Q3: 302
2025 › Q4: 388
2026 › Q1: 342
2026 › Q2: 408
2026 › Q3: 442
2026 › Q4 [p]: 596
Change, 2025 to 2026 (%): 47.9

Region: Upland
2025 › Q1: 435
2025 › Q2: 512
2025 › Q3: 555
2025 › Q4: 716
2026 › Q1: 556
2026 › Q2: 614
2026 › Q3: 677
2026 › Q4 [p]: 867
Change, 2025 to 2026 (%): 22.4

Region: Central Plain
2025 › Q1: 587
2025 › Q2: 679
2025 › Q3: 787
2025 › Q4: 1,005
2026 › Q1: 672
2026 › Q2: 764
2026 › Q3: 873
2026 › Q4 [p]: 1,116
Change, 2025 to 2026 (%): 12.0

Region: River Delta
2025 › Q1: 567
2025 › Q2: 663
2025 › Q3: 698
2025 › Q4: 924
2026 › Q1: 640
2026 › Q2: 678
2026 › Q3: 755
2026 › Q4 [p]: 1,029
Change, 2025 to 2026 (%): 8.8

Region: Southern Hills
2025 › Q1: 223
2025 › Q2: 240
2025 › Q3: 267
2025 › Q4: 354
2026 › Q1: 289
2026 › Q2: 330
2026 › Q3: 347
2026 › Q4 [p]: 464
Change, 2025 to 2026 (%): 31.9

Region: Capital District
2025 › Q1: 271
2025 › Q2: 301
2025 › Q3: 341
2025 › Q4: 454
2026 › Q1: 253
2026 › Q2: 281
2026 › Q3: 296
2026 › Q4 [p]: 385
Change, 2025 to 2026 (%): -11.1
```

T03 E

```text
[Region: North Coast] 2025 › Q1 = 250

[Region: North Coast] 2025 › Q2 = 269

[Region: North Coast] 2025 › Q3 = 302

[Region: North Coast] 2025 › Q4 = 388

[Region: North Coast] 2026 › Q1 = 342

[Region: North Coast] 2026 › Q2 = 408

[Region: North Coast] 2026 › Q3 = 442

[Region: North Coast] 2026 › Q4 [p] = 596

[Region: North Coast] Change, 2025 to 2026 (%) = 47.9

[Region: Upland] 2025 › Q1 = 435

[Region: Upland] 2025 › Q2 = 512

[Region: Upland] 2025 › Q3 = 555

[Region: Upland] 2025 › Q4 = 716

[Region: Upland] 2026 › Q1 = 556

[Region: Upland] 2026 › Q2 = 614

[Region: Upland] 2026 › Q3 = 677

[Region: Upland] 2026 › Q4 [p] = 867

[Region: Upland] Change, 2025 to 2026 (%) = 22.4

[Region: Central Plain] 2025 › Q1 = 587

[Region: Central Plain] 2025 › Q2 = 679

[Region: Central Plain] 2025 › Q3 = 787

[Region: Central Plain] 2025 › Q4 = 1,005

[Region: Central Plain] 2026 › Q1 = 672

[Region: Central Plain] 2026 › Q2 = 764

[Region: Central Plain] 2026 › Q3 = 873

[Region: Central Plain] 2026 › Q4 [p] = 1,116

[Region: Central Plain] Change, 2025 to 2026 (%) = 12.0

[Region: River Delta] 2025 › Q1 = 567

[Region: River Delta] 2025 › Q2 = 663

[Region: River Delta] 2025 › Q3 = 698

[Region: River Delta] 2025 › Q4 = 924

[Region: River Delta] 2026 › Q1 = 640

[Region: River Delta] 2026 › Q2 = 678

[Region: River Delta] 2026 › Q3 = 755

[Region: River Delta] 2026 › Q4 [p] = 1,029

[Region: River Delta] Change, 2025 to 2026 (%) = 8.8

[Region: Southern Hills] 2025 › Q1 = 223

[Region: Southern Hills] 2025 › Q2 = 240

[Region: Southern Hills] 2025 › Q3 = 267

[Region: Southern Hills] 2025 › Q4 = 354

[Region: Southern Hills] 2026 › Q1 = 289

[Region: Southern Hills] 2026 › Q2 = 330

[Region: Southern Hills] 2026 › Q3 = 347

[Region: Southern Hills] 2026 › Q4 [p] = 464

[Region: Southern Hills] Change, 2025 to 2026 (%) = 31.9

[Region: Capital District] 2025 › Q1 = 271

[Region: Capital District] 2025 › Q2 = 301

[Region: Capital District] 2025 › Q3 = 341

[Region: Capital District] 2025 › Q4 = 454

[Region: Capital District] 2026 › Q1 = 253

[Region: Capital District] 2026 › Q2 = 281

[Region: Capital District] 2026 › Q3 = 296

[Region: Capital District] 2026 › Q4 [p] = 385

[Region: Capital District] Change, 2025 to 2026 (%) = -11.1
```

T05 D

```text
Stop: Harbour Gate
Monday to Friday › 06:40: 06:40
Monday to Friday › 07:40: 07:40
Monday to Friday › 12:10: 12:10
Monday to Friday › 17:25: 17:25
Saturday › 08:15: 08:15
Saturday › 14:15: 14:15
Sunday › All day: Replacement bus every 30 minutes, 09:00 to 18:00

Stop: Market Square
Monday to Friday › 06:40: 06:48
Monday to Friday › 07:40: 07:48
Monday to Friday › 12:10: 12:18
Monday to Friday › 17:25: 17:33
Saturday › 08:15: 08:23
Saturday › 14:15: 14:23
Sunday › All day: Replacement bus every 30 minutes, 09:00 to 18:00

Stop: Infirmary
Monday to Friday › 06:40: 06:54
Monday to Friday › 07:40: 07:54
Monday to Friday › 12:10: 12:24
Monday to Friday › 17:25: 17:39
Saturday › 08:15: 08:29
Saturday › 14:15: 14:29
Sunday › All day: Replacement bus every 30 minutes, 09:00 to 18:00

Stop: College Road
Monday to Friday › 06:40: 06:59
Monday to Friday › 07:40: 07:59
Monday to Friday › 12:10: 12:29
Monday to Friday › 17:25: 17:44
Saturday › 08:15 + Saturday › 14:15: Does not call (road closure)
Sunday › All day: Replacement bus every 30 minutes, 09:00 to 18:00

Stop: Westfield Park
Monday to Friday › 06:40: 07:02
Monday to Friday › 07:40: 08:02
Monday to Friday › 12:10: 12:32
Monday to Friday › 17:25: 17:47
Saturday › 08:15: 08:37
Saturday › 14:15: 14:37
Sunday › All day: Replacement bus every 30 minutes, 09:00 to 18:00

Stop: Airport Terminal
Monday to Friday › 06:40: 07:11
Monday to Friday › 07:40: 08:11
Monday to Friday › 12:10: 12:41
Monday to Friday › 17:25: 17:56
Saturday › 08:15: 08:46
Saturday › 14:15: 14:46
Sunday › All day: Replacement bus every 30 minutes, 09:00 to 18:00
```

T05 E

```text
[Stop: Harbour Gate] Monday to Friday › 06:40 = 06:40

[Stop: Harbour Gate] Monday to Friday › 07:40 = 07:40

[Stop: Harbour Gate] Monday to Friday › 12:10 = 12:10

[Stop: Harbour Gate] Monday to Friday › 17:25 = 17:25

[Stop: Harbour Gate] Saturday › 08:15 = 08:15

[Stop: Harbour Gate] Saturday › 14:15 = 14:15

[Stop: Harbour Gate] Sunday › All day = Replacement bus every 30 minutes, 09:00 to 18:00

[Stop: Market Square] Monday to Friday › 06:40 = 06:48

[Stop: Market Square] Monday to Friday › 07:40 = 07:48

[Stop: Market Square] Monday to Friday › 12:10 = 12:18

[Stop: Market Square] Monday to Friday › 17:25 = 17:33

[Stop: Market Square] Saturday › 08:15 = 08:23

[Stop: Market Square] Saturday › 14:15 = 14:23

[Stop: Market Square] Sunday › All day = Replacement bus every 30 minutes, 09:00 to 18:00

[Stop: Infirmary] Monday to Friday › 06:40 = 06:54

[Stop: Infirmary] Monday to Friday › 07:40 = 07:54

[Stop: Infirmary] Monday to Friday › 12:10 = 12:24

[Stop: Infirmary] Monday to Friday › 17:25 = 17:39

[Stop: Infirmary] Saturday › 08:15 = 08:29

[Stop: Infirmary] Saturday › 14:15 = 14:29

[Stop: Infirmary] Sunday › All day = Replacement bus every 30 minutes, 09:00 to 18:00

[Stop: College Road] Monday to Friday › 06:40 = 06:59

[Stop: College Road] Monday to Friday › 07:40 = 07:59

[Stop: College Road] Monday to Friday › 12:10 = 12:29

[Stop: College Road] Monday to Friday › 17:25 = 17:44

[Stop: College Road] Saturday › 08:15 + Saturday › 14:15 = Does not call (road closure)

[Stop: College Road] Sunday › All day = Replacement bus every 30 minutes, 09:00 to 18:00

[Stop: Westfield Park] Monday to Friday › 06:40 = 07:02

[Stop: Westfield Park] Monday to Friday › 07:40 = 08:02

[Stop: Westfield Park] Monday to Friday › 12:10 = 12:32

[Stop: Westfield Park] Monday to Friday › 17:25 = 17:47

[Stop: Westfield Park] Saturday › 08:15 = 08:37

[Stop: Westfield Park] Saturday › 14:15 = 14:37

[Stop: Westfield Park] Sunday › All day = Replacement bus every 30 minutes, 09:00 to 18:00

[Stop: Airport Terminal] Monday to Friday › 06:40 = 07:11

[Stop: Airport Terminal] Monday to Friday › 07:40 = 08:11

[Stop: Airport Terminal] Monday to Friday › 12:10 = 12:41

[Stop: Airport Terminal] Monday to Friday › 17:25 = 17:56

[Stop: Airport Terminal] Saturday › 08:15 = 08:46

[Stop: Airport Terminal] Saturday › 14:15 = 14:46

[Stop: Airport Terminal] Sunday › All day = Replacement bus every 30 minutes, 09:00 to 18:00
```

</details>
