# Curation failures: findings from existing traces

For discussion, 2026-12-19. No new evaluation, no prompt or code change.

**Labels:**
- **[O]** observed in a trace or measured;
- **[I]** interpretation;
- **[H]** hypothesis to test.

## What was examined

Every recorded curation in the repository: **42 curations in 15 sessions**.

| Source | Investigator | Curator | Curations |
|---|---|---|---|
| Single-table run-001 (S5, S7, S8) | qwen3.6 32k | gemma4:31b | 10 (5 failed) |
| Single-table run-002, Astra (S8, S10, r200 S8) | gpt-6.2-astra | gpt-6-luna | 10 (2 failed) |
| Single-table run-002, Sol (S7, S8, S9, S10, r200 S9) | gpt-6.2-sol | gpt-6-luna | 16 (4 failed) |
| Text: ctx-workflow W3 and multi-turn (War and Peace, Andrei) | qwen3.6 32k | gemma4:31b | 4 |
| Table-raw baseline: BERT R01 (MNLI size), expansion C-01 (slump) | qwen3.6 32k | gemma4:31b | 2 |

**Not covered:**
- **Run-001 S9** is in its database only; its numbers are in `single-table/runs/run-001/curation/`.
- **Text questions with paid models never curated:** run-006 used a 244k budget.

**Method:** scripts over the exported `session.json` events, run-002's per-call curator logs
(`curator-calls.jsonl`) and run-001's curation analysis.

## The two observations

### Observation 1: "each curation starts from scratch". Confirmed; its effect is mainly on cost.

- **[O] By design.** `curation.py`: each curation selects from the original event log and never sees an earlier
  curation.
- **[O] The input grows with the turn.**
  - Selected content, Astra S10: 54k, 101k, 127k, 107k, 150k tokens (harness estimate).
  - Sol S10: 51k, 68k, 103k, 124k, 154k.
  - Run-001 S8 (Gemma's own count): 30k, 67k, 157k.
- **[O] Cost depends on the curator.**
  - **Gemma** (run-001): growth cost minutes to tens of minutes per curation; prefill fell from 125 to 62 tokens/s.
  - **Luna** (run-002): a curation took a median 17.5 s, so growth cost little.
- **[I] Correctness:** no trace shows a wrong or missing answer caused by re-curating from the original log as such.
  Its harm is cost and repeated condensation of the same material.

### Observation 2: "curation compresses to the bare minimum". Confirmed, and it is the main failure.

- **[O] Condensation uses a tiny share of its budget.**
  - 28 condensations kept a median of about 520 tokens, against budgets of 16.7k–21.1k: about 3%.
  - Only 3 kept more than 1,000 tokens: run-001 S5 (4,357), Astra r200 S8 (5,934), run-001 S9 (8,189).
  - 8 kept under 100 tokens.
- **[O] Condensation removes the citation keys.**
  - None of the 19 Luna condensations kept a `[S#]` key.
  - Of the Gemma condensations, only those that kept events in JSON form kept keys: run-001 S5 (6 keys) and S8 #1
    (18).
  - Keys survive whenever there was no condensation (Sol r200 S9 #1; multi-turn #2 and #3).
- **[O] The condenser answers the question instead of condensing the evidence.**
  - Run-001 S8: "The sequence of payment IDs in the register is not complete. Payment ID PAY-00601 is missing."
    (33 tokens, from 49,750).
  - Sol r1000 S8: "No. **PAY-00601** is missing; the register jumps from PAY-00600 to PAY-00602." (27, from
    79,500).
  - Sol r200 S9: "No. All listed payment dates fall within 1 April 2024–31 March 2025…" (33, from 24,828).
  - BERT R01: "…it does not explicitly state the exact number of training examples in the dataset." (63, from
    27,621). An interim conclusion, later shown wrong (see below).
- **[O] Why, from the prompt:** `CONDENSE_SYSTEM_PROMPT` asks only that the content fit the budget, "losing as
  little information as possible".
  - It does not say to keep the keys that citations need.
  - It does not say to use the budget rather than the minimum.
  - It does not say to keep evidence rather than conclusions.

  The condenser is not given the question, but it reads it in the first event, `turn_started`.
- **[O] The investigator must cite.** Its prompt: "Cite the FEUs and blocks your answer rests on by their keys
  … Only keys of FEUs and blocks the tools have shown are citations."

## The failure mechanism, traced

**[O] What happens after a curation that keeps no keys:**
1. **The investigator's next call is small:** about 5.5k input tokens (prompt, tools, the curated text).
2. **Within one to three calls it re-acquires evidence:** `list_events`, then `read_event` of the original tool
   results (up to 24,000 characters each), or the same searches again.
3. **Its input is back at 20–25k tokens**, so the next call does not fit and the log is curated again, from
   scratch and larger.

**Two traces:**
- **Sol r200 S9** (`run-002/sol/sessions/r200/S9`):
  - After the 33-token curation, the next inputs were 5,575, 5,952, then 22,730.
  - It called `list_blocks`, `list_events`, `read_document_info`, `list_feus`, `read_event E42`, `read_coverage`,
    `read_document` …
  - The same happened after the next two curations (47 and 68 tokens).
- **Astra r1000 S8:** inputs 5,530, 6,301, then 24,182, after `list_events` and `list_feus`.

**[O] Re-curation is common.** Of 31 successful curations:
- 14 were followed by another curation before any answer;
- 12 by an answer;
- 5 by the session's end, at the step limit.

Counting failed curations too, 25 of 42 curations were followed by another.

**[O] Sessions spend most of their tokens after their first curation:**

| Session | Curations | Input tokens after the first curation | Outcome |
|---|---|---|---|
| Astra r1000 S10 | 7 | 92% | no answer |
| Sol r200 S9 | 6 | 90% | no answer |
| Sol r1000 S10 | 5 | 80% | no answer |
| Run-001 S8 | 8 | 79% | no answer |
| Sol S7, S8, S9; Astra S8, r200 S8 | 1–2 | 55–71% | answered |
| Run-001 S5, S7 | 1 | 20–39% | answered |

## The concrete failures, case by case

### F1. Run-001 r1000 S8 (Gemma curator)
- **Acquired:** IDs PAY-00001–00052 and 00539–00648, which includes the gap 00600→00602 (row ranges, `[S16]`), and
  0 hits for `PAY-00601`.
- **Supplied to the curator:** 19 events, 22,754 tokens.
- **Kept:** #1 kept 813 tokens, with keys and the gap's row range. #2 kept only the conclusion (33 tokens, no keys).
  Then 5 failed selections, then #8 kept the conclusion again (21 tokens).
- **Investigator afterwards:** after #2 it restarted: `list_documents`, `read_document` part 1 and part 2.
- **Effect:** no answer. 79% of input tokens came after the first curation; 1 h 42 min, almost all of it curation.
- **Table-specific?** No: the prompt and the mechanism are generic. Table rows inflate the volume.

### F2. Sol r200 S9 (Luna curator)
- **Acquired:** all 200 rows, eventually.
- **Kept:**
  - #1 had no condensation: 14,475 tokens kept, 20 keys.
  - Then 2 failed selections (8 steps of reading each).
  - Then #4, #5 and #6 kept only conclusions: 33, 47 and 68 tokens, no keys.
- **Investigator afterwards:** re-read events and the document each time (14, 8 and 4 calls).
- **Effect:** no answer. 90% of input tokens after the first curation; correctness lost.
- **Table-specific?** Generic mechanism.

### F3. S10, the open review (Astra and Sol)
- **Kept:** 5–7 curations, each keeping 500–970 tokens of narrative summary with no keys, from 51k–154k tokens.
- **Investigator afterwards:** each curation was followed by event reads and new reads.
- **Effect:** no answer from either model. 80–92% of input tokens after the first curation.
- **Caveat [I]:** an open review may also be too large for 24 steps regardless of curation; the curation loop is
  one cause, not shown to be the only one.

### F4. Text and table-raw cases (Gemma curator)
- **W3, Andrei (text):** 32,670 → 561 tokens of narrative with quotations and no keys. Answered after 5 calls. The
  narrative suited the question.
- **BERT R01:** the curated history kept an interim conclusion that turned out wrong ("does not explicitly state").
  The investigator went on, found "392k" in Table 1 (`[S41]`) and answered correctly. Its answer still opens with
  the curated claim.
- **C-01 (slump):** 25,468 → 454 tokens of step narrative with no keys. The session ended at the step limit 2
  calls later. The trace is too late in the session to attribute the outcome to curation.

### Successful cases
- **Run-001 S5:** the condensation kept JSON events, 4,357 tokens with 6 keys. Answered after 1 call, citing
  `[S1]`.
- **Astra r200 S8:** kept 5,934 tokens. Answered after 2 calls.
- **Multi-turn #2 and #3:** no condensation; keys kept; answered.
- **Sol and Astra S8:** a bare conclusion, then 3–6 calls of re-verification, then a correct, cited answer.
  - Here curation cost tokens and calls, not correctness.
  - The citations in those answers are to FEUs re-acquired after curation: Sol `[S4, S59, S96]`, Astra `[S57]`.

**[I] What separates success from failure:** whether the investigator gets citable evidence back.
- **Large, key-bearing histories:** finished in 1–2 calls.
- **Bare conclusions:** forced re-acquisition. That converged when the evidence was a single small fact (S8), and
  looped when it was spread across many rows (r200 S9, S10).

### A secondary failure: selection that never submits
- **[O] Luna, 6 of 26 curations:** 8 calls of `list_events` and `read_event`, one event per call, then "no selection
  submitted within 8 steps".
- **[O] Gemma, 5:** "replied without calling a tool".
- **What follows:** each failure falls back to compaction and is retried at the next call that does not fit.
- **[I]** This adds curations but did not by itself decide an outcome in any trace.

## Is it table-specific?

**[I] No.** The condensation prompt, the loss of keys and the re-acquisition loop are generic. They appear in text
and table-raw sessions too: no keys after condensation in W3, R01 and C-01.

**[I] Tables make it worse** in two ways:
- **Coverage:** exhaustive questions need evidence spread over many rows, which a conclusion cannot carry and a
  citation needs.
- **Volume:** table tool results are large (HTML rows, Word XML), so re-acquiring them refills the context within
  one to three calls.

## Hypotheses

| | Hypothesis | Prediction |
|---|---|---|
| **H1** | Condensation that keeps the evidence it condenses, with its `[S#]`/`[D#]`/`[H#]` keys verbatim, and uses the budget instead of the minimum, will remove most post-curation re-acquisition. | Fewer calls after curation; fewer re-curations; F2 answered. |
| H2 | The investigator does not answer from a curated conclusion because it cannot cite it, not because it distrusts it. | Answers will follow curations that keep keyed evidence, and will cite those keys. Tested by H1. |
| H3 | Incremental curation (curating only what is new, on top of the last curated view) will cut curation cost roughly in proportion to the turn's length, without changing outcomes. | Matters most for local curators. |
| H4 | Letting selection submit within its steps (several reads per call, or a submit reminder near the limit) will remove failed selections. | — |
| H5 | The condenser's interim conclusions bias the answer (R01). | Keeping evidence rather than conclusions removes the bias. |

## The smallest, best-supported first improvement

**Change the condensation instruction (H1).** It is the best supported:
- it explains F1, F2 and part of F3;
- it is visible in every condensation;
- it is a change to one prompt (`CONDENSE_SYSTEM_PROMPT`, and perhaps `CONDENSE_USER_TEMPLATE`), with no change to
  the architecture.

**What the change says:**
- keep every key `[S#]`, `[D#]`, `[H#]` and `[N#]` verbatim with the evidence it labels;
- keep tool results' evidence (values, IDs, quotations), not conclusions about the task;
- use the budget, up to it, rather than the minimum.

**Measured in two steps**, both from existing material:
1. **Offline replay, cheap and deterministic to score.** Replay the recorded inputs of the 19 Luna condensations
   (the selected events are in the logs) through the curator, with the current prompt and the changed one. Score
   each by code:
   - history tokens against the budget;
   - keys kept, out of the keys in the input;
   - the scenario's evidence IDs and amounts kept;
   - whether the output states a conclusion.

   About $0.10, no investigator.
2. **End to end on one existing scenario: Sol r200 S9** (run-002 configuration, the current failure). Run it 3
   times with each prompt and compare:
   - correctness;
   - calls and input tokens after the first curation;
   - curations;
   - time.

   About $0.50 per session.

   **Secondary scenarios:** Sol and Astra r1000 S8, which succeed today but re-acquire, to measure the saving.
   S10 later, once the loop is gone.

**Not first:**
- **H3 (incremental curation):** an architectural change, and its benefit is mainly cost on local curators.
- **H4 (selection that never submits):** a secondary failure.

Both are next candidates once H1 has been measured.

## Limits of this analysis

- **Small sample:** 42 curations, single sessions per scenario; three curators and model mixes.
- **Content re-read by `read_event` is not stored in the log** (only which event and characters were shown). The
  investigator's input tokens are used here to measure re-acquisition instead.
- **Investigator and curator are not isolated.** Run-001 (Qwen, Gemma) and run-002 (GPT-6.2, Luna) differ in both.
- **Text curation with paid models is untested.** Their text runs never needed curation, at a 244k budget.
