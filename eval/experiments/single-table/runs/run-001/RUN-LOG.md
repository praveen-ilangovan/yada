# Single-table investigation, run-001: run log

Approved 2026-12-18 (J-058; reviewers' approval of the same day): the 1,000-row register, all 10 scenarios, the
200-row comparison for S8 and S9, Qwen3.6 only, production code unchanged, four separate measures.

## Prepared (before any session)

**Generator:** `generate.py`, seed 20261218.
- **Deterministic:** regenerated twice, `data/SHA256SUMS` identical.
- **Sweep passed for both variants** (`data/<variant>/sweep.json`). It finds exactly:
  - one duplicate invoice (P1);
  - four near-threshold payments (P2);
  - one ID gap (P3);
  - no date outside the year;
  - chronological order.
- **The 200-row variant:** same design, same seed and the same planted items. One missing ID (PAY-00121); no date
  outside the year.
- **The ground truth for its two scenarios has the same form as the 1,000-row one:**
  - S8: exactly one missing ID;
  - S9: none outside the year, with payments from 1 April 2024 to 25 March 2025 (corrected 2026-12-18: this line first said 31 March 2025, which is the 1,000-row register's last date; the ground truth was always right).

**Ingestion:** production `yada ingest` into fresh scratch libraries (`runs/run-001/libraries/`, not versioned), at
`git` HEAD (in `run.json`).

| | r1000 | r200 |
|---|---|---|
| Ingest time | 16.4 s | 4.0 s |
| Units | 94 (1 text, 93 table: `packed` and `split`) | 20 (19 table) |
| Rows per table FEU | 9–11 (mean 10.8) | 6–11 (mean 10.5) |
| Tokens of the table FEUs | 46,243, more than the 32k window | 9,287 |
| FEUs carrying the column header | 1 (the first) | 1 |
| Rows held by no FEU, or by two | none | none |

**Change before any session:** S2 was planned for 3 June 2024. Its 9 payments span FEUs 16 and 17, so it would not
test rows *within one FEU*. It was moved to **4 July 2024**: 7 payments, all in FEU 27, largest £12,519.49 (next
£2,571.65).
- The documents are unchanged (same hashes). Only `r1000/ground_truth.json` changed.
- Final ground-truth hashes:
  - r1000: `f591480b…`
  - r200: `a2de0bf5…`

## Measures, recorded before the sessions

1. **Correctness:** one blind agent judge, given the questions, ground truth and answers only. It scores each
   component met, partly met or missing; a verdict (correct, partial, wrong); Correctness and Completeness (0–4)
   per the hybrid rubric. Numbers and IDs are also checked by code where the answer is one (S1, S2, S3, S8).
2. **Acquisition (deterministic):**
   - **When a row counts as acquired:** its payment ID and its amount appear in the same table row (`<tr>`,
     `<w:tr>` or a line) of a tool result the model received.
   - **Per scenario:**
     - evidence rows acquired out of required;
     - coverage-domain rows acquired out of the domain;
     - the path (search, reading tool) and the call at which each was acquired.
3. **Support (deterministic):**
   - **Stated in the answer:** every payment ID and amount, checked against acquired rows and tool results.
   - **Claims of absence or completeness** ("none", "complete", "only", a total or count): unsupported if
     domain coverage is below 100%.
   - **The judge's role:** it records whether the answer qualifies its conclusion (suspicion against proof;
     admitted incomplete coverage).
4. **Effort:** model and tool calls by tool, tokens, time, processes and resumes, limit stops, curator use.

**Readings:**
- **Positives:** well-founded, unfounded, misused, or an acquisition failure.
- **Negatives:** justified absence, unjustified absence, or missed evidence.

## Sessions (2026-12-18, 11:46–15:50 UTC)

**Ran:** S1–S8 on r1000, 2 h 21 min of sessions.
- S8 took 6,139.5 s over 3 processes and ended at the step limit with no answer.

**Stopped:** the reviewers stopped the run at about 15:45, at about 4 h against an estimate of 15–40 min. S9 had been running since 14:09:52, not "just started" as I first wrote; it was stopped inside its second curation. Its events are in the database, not exported.

**Not run:** r1000 S9 and S10, r200 S8 and S9.

**Changed from the recorded measures:** correctness was read by me against the ground truth, not by a blind agent
judge (seven short answers; run stopped). IDs and amounts were checked by code (`facts.json`).

**Results:** [`REPORT.md`](REPORT.md).

**Curation analysis (2026-12-18):** [`curation/CURATION-ANALYSIS.md`](curation/CURATION-ANALYSIS.md), from the database and the Ollama server log, with no new inference. It corrects the report: curation is triggered by context overflow, not by pauses.
