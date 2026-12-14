# Analyser evaluation: stopped at reviewers' request

The analyser evaluation was stopped on 2026-12-14 at 13:31 UTC, at the reviewers' request, to reassess objectives and
scope. It is not to be resumed without a new decision.

## Stopping point

- **Completed:** 15 of 574 planned sessions, all in Corpus A, asked in Base and then Raw per question:
  - Base, 8 sessions: C-01 (the pilot) and B-R01 to B-R07;
  - Raw, 7 sessions: C-01 (the pilot) and B-R01 to B-R06.
- **Interrupted:** Raw B-R07, killed mid-session. The folder `analyser/A/raw/B-R07/` is empty: there is no
  `process.json` or `session.json`. Its partial session remains in `A/raw/yada.db` (`sessions`, `session_events`).
- **Not started:** the rest of Corpus A, and all of Corpus B (`B-md`, `B-docx`, `B-pdf`).

## Index integrity

- The index hashes (units, unit embeddings, FTS content) of `A/base` and `A/raw` were re-checked after the stop, and
  match the hashes taken before the first session. The Corpus B libraries were not touched.
- Sessions add rows only to the session tables.

## Preserved

- Completed sessions: `analyser/A/{base,raw}/<question>/` (`process.json`, `answer.md`, `session.json`).
- `analyser.json`: per-session record and index hashes.
- `analyser.log`: the console log, which ends inside Raw B-R07.
- Unchanged: the frozen inputs (`../../expansion/inputs.json`), the libraries and the retrieval results (`run.json`,
  `retrieval.full.json`, `results.json`, `RESULTS.md`, `FINDINGS.md`).

## Scripts written for this phase (not frozen)

- `../../expansion/analyser_expansion.py`: the runner.
- `../../expansion/analyse_sessions.py`: session facts and blind judging packets. Only its `facts` step was run, on the
  pilot sessions, to test it; it wrote `sessions.json`.
- No packets were built, no answers were judged, and no findings were drawn.

## Observation from the pilot (recorded, not analysed)

The C-01 pilot (concrete, DOCX) used all 24 steps (8 × 3 processes) without an answer, in both conditions:

- **Base:** 98 s.
- **Raw:** 1,076 s, about 1,000 s of it in YADA's context curator (`gemma4:31b`, 262k context). Run-001's 60 sessions
  never triggered it.
