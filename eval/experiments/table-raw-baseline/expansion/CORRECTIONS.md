# Label spot-check and corrections (before freezing, 2026-12-14)

`spotcheck.py` printed, for 93 evidence items, each label and the unit text it rests on (`spotcheck.txt`). The items
were stratified as follows:
- 6 random table items in each of Corpus A's PDF, DOCX and Markdown, and Corpus B's three formats;
- every item whose value occurs more than once in its block;
- every item not plainly present (split across units, outside the block, or absent);
- every item of 6 random questions with more than two evidence items.

Each was read against the unit text and, for absences, against the PDF's text layer (PyMuPDF).

## Verified error, corrected

| Question | Item | Was | Now | Cause |
|---|---|---|---|---|
| D2-XR.2 | the title of the retention table (privacy:T3) | co-located with the column heading "If the credit information is" | **separated** | "Retention period" occurs twice: as the title (unit 1) and inside the heading "the retention period for the information is" (unit 2). The check matched the heading occurrence. The value is now "Retention period Item", which occurs once, in unit 1. |

**The same risk elsewhere.** Every other value that occurs more than once was checked. All other repeated values whose
table spans several units are already labelled separated (Corpus B DOCX: D1-H3, D1-S2, D2-T10.3). The rest are in
single-unit tables (PDF, Markdown), where the occurrence does not change the label.

## Confirmed, unchanged

- **Absent in PDF** (S-03, S-08, S-10 and I25). The notes and the legend are in each PDF's text layer but in no block
  YADA extracted. These are genuine extraction failures, consistent with Track B1.
- **Split across units** (X-S2, P-01, I12 ×2, I14, I21, I22). In each the value is in the canonical block, but a unit
  boundary falls inside it.
- **Outside the block** (captions of the concrete tables, Table A1.1, Experiment 01's MD and DOCX captions). The
  caption is a paragraph or heading YADA keeps as its own block.
- **Short numerics with row context** (concrete averages, slumps) occur once in their block.

## Other changes before freezing (requested)

- **Denominators.** `REVIEW.md` §2 now states the denominator of each column and includes Corpus B Markdown.
- **Table recognition limitations.** The five HTML tables in markdown/document-004 are now a separate class in
  `integrity.json`, outside the table records: they have no Raw unit, and their content is in ordinary text units
  in both conditions.
