# Cross-document Raw baseline: prepared inputs, for review before freezing

Status: **prepared, not frozen; nothing embedded or searched.** The full tables of questions, labels and integrity
records are in `REVIEW.md`, which `review.py` generates. This note says how the inputs were made and what to look at.

## Files

| File | What | Made by |
|---|---|---|
| `questions/corpusA.json`, `questions/corpusB.json` | 131 and 52 questions, each with required evidence items | `questions/build_questions.py` (the questions as data) |
| `questions/independent.raw.json` | the independent agent's 28 questions, exactly as written | the agent (blind) |
| `labels.json` | extraction, co-location and spread labels, per evidence item and per question (Corpus B per format) | `label.py` |
| `integrity.json` | one record per table block: 70 in Corpus A, 44 in Corpus B | `integrity.py` |
| `work/` | each document as YADA parses it, with each table's units (9.6 MB, regenerable; not for the repository) | `prepare.py` |

Everything comes from YADA's existing parsers, content readers and unit builder, used read-only. No other parser,
OCR, vision extraction or manual reconstruction was used, and nothing was stored or embedded.

## Questions

| | Total | Reused verbatim | New (Mike) | Independent (blind) |
|---|---|---|---|---|
| Corpus A | 131 | 75 | 34 | 22 |
| Corpus B | 52 | 34 | 12 | 6 |

**Reused questions.**
- **Sources:** BERT run-001 (30), Experiment 02 (26), discovery-001 (6, plus 12 for Corpus B) and the discovery-002
  draft (13, plus 22 for Corpus B).
- **The discovery-002 drafts were never reviewed before:** PIR, XR, PCU, FSC, MDS, N3–N5, and T01–T12 in Corpus B.
- **Needs re-mapped:** derived became comparison, conceptual became paraphrase, and fact or notation became lookup.
  Questions whose gold table has a near miss in the same document became `distinguish`, keeping their original need
  in `need_detail`.
- **N2 is a positive here**, since the retention table PRP is present. N1, N3 and N4 moved to Corpus B, where their
  near-miss tables are.

**The independent agent.**
- **What it saw.** It had only the source files: PDF and Markdown read directly, and DOCX through macOS `textutil`.
  It never saw an experiment folder, a Raw unit or any result. Its 28 questions are all used, with text verbatim.
- **Evidence items.** I converted its verbatim quotes into evidence items and located them in YADA's blocks; the
  table each one names was checked.
- **Its notes:**
  - I05's confidence interval is printed with minus signs around a +0.7 effect.
  - I11 needs s 20F(2), which is prose.
  - I12 joins two endnote tables.
  - I24 carries an age band down from a blank cell.
  - It could not find the agencies table, which exists (privacy:T6).

**New questions (mine)** cover:
- Annex 2's multi-page table (rows on pp. 64, 65, 66, 68, 69 and 72);
- WA1's split cell;
- the flooding trio's third table;
- the history and abbreviation tables;
- the B-table family;
- the Node.js and GitHub tables, including near misses;
- T07, T08, T09 and T11 in Corpus B;
- nine gap-fillers, added to reach at least 4 questions per need per format.

**Coverage (`REVIEW.md` §1.1).** At least 4 per need per format, except in two places:
- **Prose-only controls:** 3 in Corpus A, 0 in Corpus B.
- **`distinguish` in Corpus B:** 1, because Experiment 01's tables have unrelated topics by design. Corpus A has 26
  `distinguish` questions.

## Labels: method and limits

**How an item is matched.** It is searched for, as text, in the gold table's units.
- **Caption items:** a caption may sit in a paragraph or heading outside the block. That counts as present, outside
  the block.
- **Prose items:** searched for in body blocks.
- **Normalisation:** matching ignores case, whitespace, markup (DOCX and Markdown tags, Markdown pipes, escapes, code
  ticks and asterisks), note-marker brackets, typographic quotes, dashes and ligatures. So "WQ-07 [a]" (Markdown),
  "WQ-07a" (DOCX) and "WQ-07 a" (PDF) match alike.
- **Values chosen to be unique.** Short numbers carry their row context, such as "3 days 75". Values found more than
  once in a block are flagged in `labels.json` (`occurrences_in_block`). The remaining cases are header words and
  times that recur legitimately.

**What the labels already show, before any search:**

| | Co-located with identifiers | Separated | Split across units or outside the block |
|---|---|---|---|
| Corpus A, PDF | 47 of 49 | 2 | 1 |
| Corpus A, DOCX | 19 | **23** | 13 |
| Corpus A, MD | 22 of 22 | 0 | 0 |
| Corpus B, MD | 44 | 3 | 2 (captions outside the block) |
| Corpus B, DOCX | 15 | **32** | 4 |
| Corpus B, PDF | 45 | 2 | 4 absent: the notes PDF extraction loses (S-03, S-08, S-10, I25) |

The DOCX pattern is the one the DOCX investigation predicted: values without their headers, and captions outside the
block.

## Integrity records: points to review

- **Wellbeing PDF.** Its 33 table blocks are 17 tables or table starts, 13 continuations of 6 tables, and 3 layout
  boxes (Boxes 10, 11 and A1.2). Classified by reading the pages; all stay in Raw.
- **Node.js fs.** Five more tables are written as HTML `<table>` under "FS constants". YADA parses them as **body**
  blocks, so their markup is in text FEUs in both conditions and they have no table units. This is an extraction
  finding, recorded; question I16's near miss is one of them.
- **Section alignment (Corpus A).**
  - Yes: 47.
  - Partly: 5. These are BERT T5 and wellbeing Tables 1, 2 and Figure 5. The wellbeing ones sit inside a box whose
    heading precedes them.
  - No: 3 (BERT T3, T4, T6).
  - Not identifiable: 12 (the concrete document has no headings).
  - Not applicable: 3 (the layout boxes).
- **Captions.** For each block, the record says whether the caption is inside it, outside it, absent or not
  applicable. The detector reads "Table N" and "Figure N" patterns. Untitled tables, such as WF1's title row, show
  "none found", and their titles are noted in the characteristics.

## After approval

1. Hash and freeze the inputs (`inputs.json`).
2. Build Corpus A's Base and Raw libraries and Corpus B's three pairs.
3. Run the stop-rule checks.
4. Run semantic and lexical retrieval.
5. Report every measure, at table and evidence level, in aggregate and stratified, with each failure classified.
6. Stop for review before any analyser session.
