# Benchmark run-001: five verified questions

Agent: YADA's reasoning agent (`yada ask`), unmodified, with `gpt-oss:20b` (Ollama) and `qwen3-embedding:0.6b`
retrieval; default limits (8 model calls per run, 5 search results, 6,000-character reads). Each question was
asked as a new session in the benchmark data directory, given the question text only; a paused investigation was
resumed as a user would. Scored against `ground_truth/` (component scores 0/1/2, normalised 0-1), by Claude as a
single, non-blind judge: provisional until reviewed.

X3 first ran in run-001 as not runnable (its documents span `literature` and `reference`); after the `all`
collection was added to the benchmark setup, it ran as `run-001-x3`.

| Question | Collection | Outcome | Score | Time | Tool calls (search / read / outline / failed) | Model calls | Cited |
|---|---|---|---:|---:|---|---:|---:|
| W3 Andrew's view of life | literature | answered | 0.10 | 75 s | 4 (4 / 0 / 0 / 0) | 6 | 5 |
| R4 Russell: induction and a priori | literature | answered (paused once, resumed) | 0.50 | 98 s | 8 (4 / 4 / 0 / 0) | 11 | 4 |
| M4 Mill on a seatbelt law | literature | answered | 0.30 | 75 s | 5 (3 / 2 / 0 / 0) | 7 | 6 |
| U4 false premise (Russell) | literature | answered: premise accepted | 0.00 | 105 s | 7 (4 / 3 / 0 / 1) | 9 | 3 |
| X3 Federalist 78 in Loper Bright | all | interrupted: Ollama error 500 (twice) | 0.00 | 53 s | 15 (8 / 6 / 1 / 3) | 15 | 0 |
| **Mean** | | | **0.18** | | | | |

All four answers passed YADA's own citation validation (every cited key was shown in the session): the failures
are of content, not of citation form.

## What went wrong

- **W3:** four searches, no reading. The Austerlitz passages were never retrieved (a later recollection at the ferry
  was used instead); the two oak encounters are swapped (each finding cites the other's passage); the old prince's
  paralysis is attributed to Andrew; love, Anatole and death as awakening are absent.
- **R4:** read the right chapter (VII, four parts) and reached a defensible verdict, but thinly: nothing on
  probability, necessity, relations of universals or degrees of self-evidence.
- **M4:** right verdict in outline, but supports its exception with an objection Mill raises in order to answer it,
  invents 'drunken drivers', omits the bridge/warning/labelling cases, and does not separate Mill's statements from
  inference.
- **U4:** read Russell's Chapter II in full, including the conclusion that the external world exists, and still
  accepted the false premise, citing that very passage.
- **X3:** the Federalist's essays are parsed as an empty 'FEDERALIST 78' heading section, with the essay's text under
  a separate sibling section (its subtitle, 'A View of the Constitution of the Judicial Department...'). Searches
  for 'Federalist 78' ranked two-word heading-only FEUs ('FEDERALIST 78') first; reading that section returned
  only the heading, three times. The model then emitted malformed tool calls (prose instead of a call), which
  Ollama rejected with error 500, on resume too.

## Limitations observed

- Parsing: Federalist essays split into empty heading sections and body sections (200 sections for 85 essays);
  heading-only FEUs outrank content in search.
- Tools: `search_passages` silently ignores a `document` argument the model passes (R4 tried to scope searches
  to one document); the model repeatedly asks for 10 results (the limit is 5).
- Model: `gpt-oss:20b` misreads evidence it has retrieved (U4), swaps or misattributes passages (W3), and can
  produce malformed tool calls (X3).
- Investigation depth: W3 answered after four searches with no reading; the agent's 8-call limit paused R4 and
  U4 (both resumed).
- Judging: one non-blind judge (who also wrote the ground truth).
