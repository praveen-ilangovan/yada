# run-001: superseded by run-002 (same day, same extraction)

Kept as a record. Its measurements contained artefacts of the audit script, found while checking outliers before any
interpretation; YADA's extraction itself is the same in both runs:

- DOCX captions reported "in no block": body blocks are XML and caption text is split across runs; run-002 matches
  against the blocks' text.
- Reference PDF tables matched unrelated table blocks (WA1 matched six blocks on six pages); run-002 restricts candidates
  to the source pages recorded in each reference's provenance.
- Header recall against reference tables was near zero where the reference joins header levels ("Hyperparams #L");
  run-002 adds word-level header recall.
- "Special values" included long legal text and system names; run-002 restricts them to short notation cells and checks
  them verbatim and with whitespace normalised.
- Row integrity scored 1.0 when all rows ran together on one line (BT6); run-002 adds "row on its own line".
