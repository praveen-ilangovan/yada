# Track B, stage B1: fidelity audit of YADA's table extraction — findings

Run: `results/run-003` (2026-12-11), measured over the extractions saved by `results/run-002`. YADA `201fb3e`, `src/`
unmodified; production parsers and content readers used read-only (nothing stored). No model called except YADA's own
local PDF layout model, as ingestion runs it. Detailed results: `results/run-003/results.json`, summary tables:
`results/run-003/tables.md`, every extraction: `results/run-002/extractions/`.

**What was measured:** for each table with ground truth, what the content an agent's reading tools receive today keeps
of the table: cells, headers, rows, notation, header levels and spans, empty cells, note markers, captions, notes, and
continuation across pages.

> **Qualification (2026-12-11, reviewers' review of B1; first report kept in `history/FINDINGS-first-report.md`).** The
> cell measures are normalised substring tests: a cell counts as found if its text occurs anywhere in the table's
> content. They establish that cell **text is present and discoverable**; they do not establish that each cell
> occurrence is preserved as a distinct cell, how many times it occurs (multiplicity), or which cell it is (identity and
> position). "100% of body cells found" below means 100% of body cell texts were found, not that every cell was preserved.
> Complete cell-level preservation has not been established in any format. The measured results are unchanged.

## 1. Ground truth and what it can establish

| Set | Tables | Level | Structural measures it supports |
|---|---|---|---|
| Experiment 01 | 12 synthetic tables × MD, DOCX, PDF (36 documents) | Constructed: every cell, span, header path, row role, marker, note and caption known | All |
| Experiment 02, PDF | BT1, BT2, BT3, BT6, BT8, WF1, WF2, WA1 | Reference, transcribed: numbers verified against the text layer; structure read by one transcriber | Cell text, words, rows, captions, notes. **Not** header levels, spans or row roles: the references flatten them |
| Experiment 02, DOCX | CB2, CB3, CB5, CB8, PGS, PRP | Reference, converted from XML deterministically | Cell text; structure only as the XML encodes it (circular for DOCX structure, so not used) |
| Experiment 02, MD | MDS | Reference, verbatim | Cell text |

Experiment 01's tables were generated, rendered with invented vocabulary and laid out simply. Its results show what
the pipeline does with clean, born-digital tables; they say little about real-world layout variety. Experiment 02's 8
PDF tables are the only real PDF evidence, and they come from two documents.

## 2. Findings by format

### Markdown (12 synthetic, 1 real)

The table block is the source text: the text of every cell, header and notation value is found (100%), note markers
stay separate ("WQ-07 [a]"), and empty cells stay empty. Captions and notes are separate body blocks, never in the table
block.

**Structural limits are Markdown's, not the extraction's:** pipe tables cannot express header levels or spans. The
synthetic documents flatten two-level headers into one row ("2025 Q1"), and merged cells into repeated or single
cells, as any Markdown author must. What a reader gets is whatever the author wrote.

### DOCX (12 synthetic, 6 real)

The table block is the table's XML (`<w:tbl>`): the text of every cell and header is found (100%), and the parsed XML
has every row; spans kept as
`gridSpan` and `vMerge` in every table that has them (T03, T04, T05, T07, T10, T12); repeated header rows kept as
`tblHeader` (T08); note markers kept as superscript runs.

What the XML does not make easy:
- **Size:** the XML is 19–27 times larger than the same table as Markdown in the four tables checked (T09: about 63K tokens of XML for 180 rows; about 2.6K as
  Markdown).
- **Markers fuse when read as text:** a consumer that reads cell text without run formatting gets "Q4p", "2025p",
  ">400b" (all 7 markers in the synthetic set). The XML keeps them apart; plain-text reading does not.
- **Header levels are implicit:** `vMerge` and `gridSpan` say which cells are merged, not which rows are headers;
  `tblHeader` was set only where the author marked repeating headers (1 of 12 synthetic tables, 2 of 6 real ones).
- **Captions and notes are separate body blocks** (11 of 11 synthetic captions; 4 of 6 real). In the Privacy Act tables
  (PGS, PRP) the title is a row inside the table, so it travels with the table.

### PDF (12 synthetic, 8 real)

The table block is flat text: one line per visual line, cells separated by spaces. No cell boundaries, no columns, no
spans.

| Feature | Synthetic (12) | Real (8) |
|---|---|---|
| Cell text found (substring) | 100% | 97% (the gaps are subscripts run together: "BERTBASE" for BERT<sub>BASE</sub>; and a marker fused: "surplus1") |
| Rows on a line of their own | 88% (T05: a cell spanning all rows joins two rows; T06: wrapped free-text cells split rows over 24 lines; T11's one miss is a measurement artefact, a trailing marker) | **12%**: BERT's tables run whole row groups onto one line (BT1: 6 rows on 2 lines; BT6: 6 rows on 4); the wellbeing tables wrap cells over several lines (WF1: 1 row over 11 lines) |
| Notation verbatim | 14/14 | 26/28 (WF1's "-0.273 (3 months duration)" broken over lines; whole with whitespace normalised) |
| Header levels | Lost: levels become separate lines with no alignment ("Stop Monday to Friday Saturday Sunday" / "06:40 07:40 …") | Same (BT6, BT8: "Hyperparams Dev Set Accuracy" / "#L #H #A …") |
| Spans | Lost (no structure to carry them) | Lost |
| Note markers on cells | Kept, separated by a space ("Q4 p") | WF2's marker fused ("surplus1") |
| Caption | Inside the table block (9 of 11); a separate section block (T02); **in no block** (T09) | Inside the table block (7 of 8; BT1's full text differs by one stretch); a separate section block (WA1) |
| Notes | **In no block in 11 of 14 notes**, though every one is in the PDF's text layer (only T02's three notes survive, as body blocks) | **In no block: 2 of 4** (WF1's "From Table 5, page 21."; WA1's source line); WF2's two notes are body blocks |
| Continuation across pages | T08: 6 blocks, header repeated on each; T09: 4 blocks, header on the first only, **caption and both notes lost**, the paragraph before the table pulled into the first block | WA1: the last row's continuation is a separate table block on the next page holding only the end of one cell |

### Across formats

- **Cell text is discoverable; organisation is what varies.** In every format, the text of (almost) every body cell
  occurs in the extracted content (100% synthetic; 97% of real PDF cells); complete cell-level preservation (each
  occurrence, its multiplicity and identity) has not been established. What clearly differs is whether a reader can
  tell where a cell, a row, a header level or a note begins and ends.
- **Notes are the most fragile element.** Kept as separate blocks in MD and DOCX; in PDF, lost from every block for most
  synthetic tables and for half the real ones, while still present in the text layer. A note that defines ">400", "LOQ"
  or "p" is what makes the cell interpretable.
- **Captions never travel with the table in MD and DOCX** (separate blocks), usually do in PDF (inside the table block),
  and are occasionally lost.
- **Context leaks into the table block** once (T09, PDF): a paragraph before the table becomes part of it.

## 3. What this means for the track plans (interpretation, for review)

- **I1, grid recovery:** MD and DOCX need parsing, not recovery: their structure is in the content YADA already returns
  (pipe tables; `w:tbl` with spans and superscript runs). PDF needs recovery: today's flat text loses columns, spans and
  header levels, and on real tables, row boundaries.
- **B4, multi-page:** the two synthetic cases behave differently (header repeated versus not), and T09 shows that
  losing a header repetition coincides with losing the caption and notes; real continuation (WA1) splits a cell.
- **B5, canonical representation:** note linkage needs its own handling in every format (markers as runs in DOCX,
  brackets in MD, spaced letters in PDF; notes as separate blocks or lost).
- **Track A, input fidelity:** what an "observed" PDF input carries is now measured; A1's input-fidelity table can use
  these results instead of assumptions.

## 4. Limitations

- **Synthetic layouts are clean.** Experiment 01's PDFs have ruled, regular tables; 100% cell recall there is a ceiling,
  not an expectation for real documents.
- **Real ground truth is small and narrow:** 8 PDF tables from 2 documents; 6 DOCX tables from 2; 1 Markdown table.
- **Structural features of reference tables are not verified** (J-013): header levels, spans and row roles are not
  measured against Experiment 02.
- **Cell recall is a substring test:** a cell is "found" if its text occurs anywhere in the table content after
  normalisation (case, whitespace, quotes, dashes). It shows textual presence only: not that each occurrence survives as
  a distinct cell, not multiplicity (a value repeated in several cells is found once), not identity or position. Short
  cells ("-", "0") can be found by coincidence; position is measured only through the row checks (PDF) and, for DOCX,
  the parsed rows.
- **Row checks apply to PDF only**, and depend on line breaks; they cannot tell a wrapped cell from a broken row.
- **Matching tolerances recorded per result:** hyphenation at line ends is joined before comparing; a caption counts
  as found by its opening 40 characters where the full text differs (BT1 only, labelled so).
- **Block selection:** a table's blocks are chosen by how many of its cells they contain; for reference PDF tables, only
  blocks on the source pages are candidates, plus continuation fragments of its cells on later pages.
- **The audit script was corrected twice** before its results were interpreted (see `results/run-001/SUPERSEDED.md`;
  run-002 kept its extractions, run-003 re-measured them). Every correction removed an artefact of the measurement; none
  changed what YADA extracted.
- **Not measured:** table detection (tables missed or false positives) and layout or form tables (B2); performance
  and scale (B8).
