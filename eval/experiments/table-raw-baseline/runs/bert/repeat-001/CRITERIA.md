# BERT Base vs Raw, repeat-001: evaluation criteria (recorded before any new session ran)

Recorded 2026-12-17, before the first new investigation started and before any new answer was seen. Its SHA-256 is
written to `RUN-LOG.md` at the start of execution; any later change to this file is listed there with its reason.

## Objectives (reviewers, 2026-12-17)

1. Does the original Base vs Raw answer-quality degradation (run-001: Base 24 correct; Raw 18 correct, 6 partial, on
   the 24 table-dependent questions) recur with `qwen3.6:35b-a3b`?
2. Does `gemma4:31b` show a similar degradation under the same conditions?

## Runs

| Label | Model | Source |
|---|---|---|
| Q-orig | qwen3.6:35b-a3b | run-001's 48 answers (existing; re-judged) |
| Q-new | qwen3.6:35b-a3b | `runs/bert/run-002-qwen3.6` (48 new sessions) |
| G-new | gemma4:31b | `runs/bert/run-002-gemma4` (48 new sessions) |

The 24 questions are run-001's questions with a gold table (R01–R13, N01–N11), in Base and Raw, one session each.

## Judging (fixed before the new answers exist)

- **One judge for all 144 answers:** one fresh independent agent, with run-001's judge prompt (Task 1 unchanged; Task 2,
  sufficiency, dropped because run-001 already recorded it).
- **Blind:**
  - The packet holds the 24 questions (expected answer, evidence, need), the parsed tables, and 144 answers with fresh
    random IDs, shuffled.
  - It holds no model, condition, run, session or previous verdict; the key is kept outside the judge's reach until
    it finishes.
  - Answers are given verbatim from `answer.md`, as in run-001.
- **Verdicts:** `correct`, `partial`, `wrong`, `not_found`, plus `evidence_ok` and a reason, as defined in run-001's prompt.
- **Score per answer:** correct 1, partial 0.5, wrong 0, not_found 0. The mean of these is the "answer-quality
  score". run-001 reported verdicts only; this mapping is defined here, before the results.

## Measures, per model and condition

1. Correct, partial and wrong (including not_found) counts, of 24.
2. Mean score, and the Raw − Base difference.
3. **Per question:** Raw − Base for each run, and new vs original for Qwen3.6 per condition.
   - Paired summary: the number of questions where Raw < Base, Raw = Base and Raw > Base.
   - An exact two-sided sign test over the unequal pairs is reported as descriptive only.
4. **Process,** from `session.json` and `process.json`:
   - duration (the sum of process seconds);
   - model input, cached and output tokens;
   - model calls and tool calls, and failed tool calls;
   - resumes;
   - curator activity.
5. **Reading behaviour,** using run-001's "shown" rule: a table is shown when its caption line `Table N:` occurs in a
   tool result.
   - Gold table first shown: call number and tool.
   - **Read:** a reading tool (`read_section`, `read_page`, `read_document`, `read_event`, `list_blocks`) returned the
     gold table's caption line.
   - **Answered from search results only:** the gold table was shown only by `search_collection` and never by a
     reading tool. This is the operational definition of "answering directly from search results".
   - Whether the session read the gold table's surrounding prose: a reading tool's result held the gold table's
     caption and at least one body block of its section. Reported as recorded, since `read_section` returns both.
6. **Failure patterns,** for every non-correct answer, coded after unblinding from the judge's reason and the trace,
   in run-001's classes:
   - **row/column misassociation:** values given to the wrong row, column or setting;
   - **wrong table or section attribution;**
   - **invention:** content not in the source;
   - **omission:** a material part of the expected answer missing;
   - **not found;**
   - **other.**

   **Premature termination:** a non-correct answer given from search results only (measure 5).

## How reproduction is assessed (decided before results)

- **Direction and magnitude:**
  - Raw − Base mean score in Q-new and G-new, against Q-orig re-judged by the same judge (not run-001's own judgement).
  - Also the counts of non-correct answers per condition.
- **Recurrence of the original failure pattern:** Raw answers that are non-correct with a row/column misassociation,
  given from search results only. run-001 had 3 such answers (R08, R09, R10), possibly 4 (R05).
- **Labels per model:**
  - **Recurs:** Raw < Base in mean score, and at least 2 Raw answers show the original pattern (misassociation from
    search results only).
  - **Not observed:** Raw ≥ Base, and no Raw answer shows the pattern.
  - **Inconclusive:** anything else (for example, a lower Raw mean without the pattern, or the pattern with equal
    means).
  - A difference of one or two partial answers is treated as within single-sample variance, whatever its direction.
    Labels describe these samples; they are not causal claims.
- **Judge stability:** the re-judged Q-orig verdicts are compared with run-001's verdicts, as agreement per answer. A
  large disagreement would limit comparison with run-001's published counts, not the within-judge comparisons above.

## Reported separately

- **Measured:** counts, scores, process figures, read/search-only classification, failure codes.
- **Interpretation:** any statement about why (representation, missing context, stopping behaviour, model). The
  failure codes are one coder's reading, recorded per answer with the judge's reason.

## Known limitations (in advance)

- One sample per question, condition and model; the profiles set no temperature or seed.
- The judge is a new agent, not run-001's; hence Q-orig is re-judged.
- The preserved libraries already hold run-001's 60 sessions (session tables only; the index is unchanged). New
  sessions are added to copies.
- The runner's file differs from the one run-001 recorded (hash). It is verified against run-001's records before
  execution (`RUN-LOG.md`).
