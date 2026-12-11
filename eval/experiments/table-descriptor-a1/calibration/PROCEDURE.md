# A1 judge calibration: procedure (for review)

Reviewers: **Harvey** (human reviewer) and **Donna** (independent AI reviewer). Their verdicts are kept in separate
folders and never pooled or shown to each other.

1. After the primary run is generated and judged: `calibration.py select --run <run>` writes `sample.json`, 17 items:
   each table × I1, I3, I6 (description view), the description with the most investigation claims among the rest, and
   the fields view of each table's I3 output.
2. `calibration.py sheets --run <run>` writes, for each reviewer and item, `<item>.md` (everything the judge was given,
   and the judge's claim list without labels) and `<item>.template.json`.
3. Each reviewer copies the template to `<item>.json` and fills, blind to the arm and to the judge's labels:
   - `targets`: each rubric target `conveyed`, `partial`, `missing` or `contradicted`, crediting only the text judged;
   - `claims`: each of the judge's claims (by index) `supported`, `not_in_input`, `unsupported` or `contradicted`;
   - `missed`: claims the judge's list left out; `notes`: anything else.
   For image items, Harvey also opens the page images (`inputs/<T>/page*.png`) and notes in `notes` whatever the
   descriptor could not have read at 150 dpi; Donna is given what the judge is given.
4. `calibration.py plant --run <run>` makes the 4 planted-error items; `judge.py --run <run> --planted --execute` judges
   them.
5. `score.py --run <run>` reports agreement for Harvey and the judge, Donna and the judge, and Harvey and Donna, each
   separately (targets and claims: percentage agreement and Cohen's κ), and whether each planted error was caught.
6. Gate: if Harvey-judge target agreement is below about 80%, or a planted error is missed, the judge prompt is revised
   and the judging re-run before any result is read. 10% of judged items are judged twice for self-consistency.
