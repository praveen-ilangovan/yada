# Curation e2e-001: condensation (A) against deterministic assembly (B)

**Hypothesis:** an investigator given verbatim relevant evidence and actionable references to omitted events (B)
investigates better than one given a condensed history (A).
**Result:** not supported here. In the sessions that curated, A answered 4 of 4 correctly and B 1 of 5. Every B
failure is the same loop: the directory invited the investigator to read back events too large to stay in view.

## Setup

- **Code:** b526ad9, clean source tree. A: `YADA_CURATION_METHOD=condensation`; B: `assembly`.
- **Models:** run-002's Sol configuration unchanged.
  - **Investigator:** `gpt-6.2-sol`, reasoning high, 16,384 output tokens.
  - **Curator:** `gpt-6-luna`, reasoning low.
- **Limits:**
  - prompt budget 27,648 tokens, 8 steps per process, 2 resumes, 180 s per call;
  - 20 min and $1 per session, $20 overall;
  - no retries.
- **Scenarios:** r200 S9, r1000 S8, r1000 S7 (Jessop). Three repetitions per condition: 18 sessions.
  - Each repetition ran on its own copy of run-001's libraries.
  - A and B ran in parallel, each running its repetitions one after another.
- **Runner and analysis:** `../../run_e2e.py`, which uses run-002's guarded runner; `../../analyse_e2e.py`
  (writes `facts.json`).
- **Judging:** one blind agent judge, with run-002's instructions and all 18 answers shuffled
  (`judging/packet.json`, `verdicts.json`, `key.json`).
- **Credit:** $75.15 balance checked on the OpenAI billing page before launch. Estimate $7–8, worst case $18 at the
  per-session caps.

## Results

**Verdicts** (blind judge): 14 correct, 4 not_found, none partial or wrong. Every not_found answer is empty: the
session reached the step limit on its last resume without answering.

| Scenario | A: condensation | B: assembly |
|---|---|---|
| S7, Jessop (control) | 3/3 correct; never curated | 3/3 correct; never curated |
| S8, 1,000 rows | **3/3 correct** (1–2 curations) | **0/3**: step limit (12–15 curations each) |
| S9, 200 rows | 3/3 correct (1 of 3 curated) | 2/3 correct (2 of 3 curated: 1 correct, 1 step limit) |

**Uncurated sessions:** 9 of 18 never curated (all six S7s, A S9 reps 1 and 3, B S9 rep 2). There the conditions
are identical by construction, and every one of them answered correctly.

**Curated sessions only:**

| | A (4 sessions) | B (5 sessions) |
|---|---|---|
| Correct | 4 | 1 |
| Curations / selection failures | 8 / 0 | 62 / 4 |
| Investigator calls after the first curation | 36 | 97 |
| Domain tool calls / event-tool calls after it | 31 / 26 | 62 / 180 |
| Input tokens after the first curation | 523k | 2,256k |
| Rows shown before the first curation and shown again after it: re-fetched from the document / read back from history | 153 / 278 | 2,290 / 2,521 |
| Wall clock | 166 s | 658 s |
| Cost | $0.91 | $3.89 |

**Totals, all 18 sessions:** $5.90.

| | Investigator | Curator | Total | Wall clock (curator part) |
|---|---|---|---|---|
| A | $1.51 | $0.05 | $1.56 | 250 s (33 s) |
| B | $4.25 | $0.09 | $4.34 | 727 s (299 s) |

No time or cost limit was reached, and there were no kills or timeouts.

**Citations and support:**
- Every answer's citations validated.
- Every S8 and S9 session in both conditions acquired every row of its table, including the rows on either side of
  the gap.
- The correct answers therefore rest on evidence the investigator saw. B's failures were not for lack of evidence:
  they never reached a conclusion.

## Directory use (B)

**Use:** the investigator used the directory constantly. It made 166 `read_event` calls on events listed in it,
across all 5 curated sessions.
- None failed, and every one was followed by further investigation.
- They were the most common action after a curation (180 event-tool calls against 62 domain-tool calls).

**Effect:** it did not lead anywhere. The events the investigator retrieved were the table pages:
- r1000: `list_feus` pages of 20 units, about 43,000 characters each, about 11–12k tokens, against a room of
  about 18k tokens;
- r200: the one page holding the whole table, about 40,000 characters.

**The loop:**
1. **Assembly.** Assembly keeps the most recent events, so an older page is skipped whole and listed.
2. **Retrieval.** The investigator reads it back with `read_event`, often all listed pages in one step: 8 reads of
   about 21,000 characters each in B rep1 S8 (E37).
3. **Overflow.** The read results overflow the context, so it is curated again.
4. **Repeat.** The new view keeps the newest reads and lists the original page again. Back to step 2.

**B rep3 S9 shows it in its purest form.** One event, E13 (the whole 200-row table), was listed as "not shown above"
in all 14 of its curations.
- It was read back 21 times, in parts.
- Many parts were kept in the views as `read_event` results, yet the directory still listed E13 as a whole.
- The investigator never treated the table as seen. It reached the step limit, having acquired all 200 rows.

**B rep1 S9 (the one curated B success)** followed the same loop on its table page, E17, for 3 processes. It
answered only after a selection failure, when the context was compacted instead of curated (E118 → E119).

## What A did instead

A's condensations reduced the same pages to a few tokens stating the conclusion, without keys:
- "No. **PAY-00601** is missing: the register jumps from PAY-00600 to PAY-00602." (20 tokens, A rep1 S8);
- "The supplied register shows payment dates from 1 April 2024 through 25 March 2025…" (63 tokens, A rep2 S9).

The investigator answered within one or two steps, with valid citations (keys assigned earlier in the turn).

These are the "condenses to the conclusion" histories that `FINDINGS.md` criticised. On these whole-table
questions, that lossy conclusion is what let the investigation finish.

## Attribution

| Failure | Sessions | Attributable to |
|---|---|---|
| Re-retrieval loop on oversized table pages | B: all 4 not_found | **Assembly:** an event larger than the room left after recent events is listed whole, and the directory invites reading it back. A partly re-read event stays listed as not shown. |
| Selection failures (8 steps, no submission) | B: 4 (rep1 S9 ×2, rep2 S8, rep3 S8); A: 0 | **Selection:** unchanged. B's logs are longer (more curations, more read results), so there are more chances to fail. |
| A whole-table question that exceeds the room | A and B, S8/S9 | **An existing investigative limitation** (out of scope): no working memory is used; no session wrote a note (`create_note` was never called; `list_notes` was). |

## Limitations

- **Repetitions:** three per scenario, one register, one investigator and curator pair.
- **Power:** half the sessions never curated, so the comparison rests on 4 against 5 curated sessions.
- **Scenario type:** whole-table scenarios dominate the curated sessions, which is where oversized events arise. A
  focused question that curates (S7 never did) was not observed.
- **Run order:** A and B ran at the same time on separate libraries. Provider latency affects only time, not
  outcomes.
- **Re-acquisition measure:** rows shown again counts a payment ID with its amount in one row. It does not separate
  a deliberate re-check from a loop.
- **Whether a fix would work:** not tested. For example, the directory acknowledging parts already read, or reads
  of listed events that fit the room. Both would be new mechanisms, which this evaluation was not to introduce.

## Representative traces

- **B rep1 r1000 S8** (`B/rep1/r1000/S8/session.json`): E17–E36 page the table; E37 and E57 read back all listed
  pages; it reaches the step limit three times.
- **B rep3 r200 S9:** E13 is read back 21 times (E20–E133).
- **A rep1 r1000 S8:** a 20-token condensed history, then the answer.
- **A rep2 r200 S9:** the first two condensations fitted unchanged (stored JSON, about 15k tokens each); the third
  condensed to 63 tokens; then the answer.
