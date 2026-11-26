# Run-004: Qwen3.6-35B-A3B on R4, M4, X3, U4 (2026-11-25)

**For review.** Same agent, tools, corpus and settings as run-003 (W3):
- model: `qwen3.6:35b-a3b`, digest a7eb95c5, Q4_K_M, with Ollama defaults for sampling and thinking;
- budget: 30 model calls per run, resumed up to 3 times;
- context: 32K, with 4,096 output tokens per call;
- search: 5 results by default, 20 at most;
- reads: 6,000 characters by default, 24,000 at most.

The agent was not modified. Scores are from one judge (who wrote the ground truth, model known) and are provisional
(`scores.json`). Traces are in `<Q>/session.json` and `process.json`; resource samples in `resources.csv`.

## Results

| | W3 (run-003) | R4 | M4 | X3 | U4 |
|---|---|---|---|---|---|
| **Score** | **0.80** | **0.63** | **0.90** | **0.70** | **0.63** |
| run-001 (gpt-oss) | 0.10 | 0.50 | 0.30 | 0.00 | 0.00 |
| Time | 181 s | 476 s | 158 s | 551 s | 80 s |
| Model calls (of 30) | 10 | 19 | 6 | 25 | 7 |
| Tool calls | 13 | 19 | 5 | 24 | 5 |
| Tools | search 7, read 4, find 2 | search 3, outline 2, read 13, note 1 | search 5 | search 7, read 14, find 1, note 1 | search 2, read 3 |
| Read sizes chosen | 8K once | 10-20K throughout | none | 6-15K | default |
| Tokens in / out | 163K / 2.8K | 407K / 7.4K | 93K / 5.0K | 494K / 10.3K | 60K / 3.1K |
| Ground truth read in full / shown | 7 / 9 of 14 | 11 / 11 of 12 | 0 / 11 of 11 | 7 / 8 of 13 | 4 / 4 of 6 |
| Reply without a tool before submitting | no | no | yes | no | yes |
| Submissions refused | 0 | 0 | 0 | 1 | 0 |
| Citations valid | yes | yes | yes | **no** (format) | yes |

- **Mean across the five verified questions:** 0.73, against the 0.18 baseline (run-001, gpt-oss).
- **Total time for the four:** 21 minutes.
- **Memory:** peak resident Ollama memory 27.8 GB; lowest free system memory 23%, during the long X3 and R4 contexts.
- **Resumes:** none; no run reached its 30-call budget.

## Per question

- **R4 (0.63).** The most systematic investigation.
  - It outlined the book, read Chapters VI to XI section by section (choosing 10-20K-character reads), and wrote a summary note before submitting.
  - It read 11 of 12 ground-truth passages; only Chapter XI's "less self-evidence" (p. 57) was missed.
  - The weakness is interpretive. It says Russell "acknowledges" the tension, a listed incorrect conclusion. It resolves the tension by placing induction among knowledge of existence, whereas Russell lists the inductive principle among his a priori principles (a passage it read).
- **M4 (0.90).** Five document-scoped searches of 10 results each surfaced all 11 ground-truth passages, and it read nothing.
  - The answer separates Mill's explicit principles (the harm principle, the guardian of one's own health, warning versus force, the unsafe bridge, constructive injury) from inference about seatbelts.
  - Missing: the age limit and labelling poisons.
- **X3 (0.70).**
  - Content: the majority's and Gorsuch's uses of No. 78, Hamilton's argument for judicial review, nothing on agencies, the early respect for executive interpretations.
  - Gaps: it misses the majority's later uses of No. 78 and does not grant the general support the essay gives.
  - **Every citation is in a format validation does not read** (`S6/D9`). The first submission was refused for it and the second accepted with the problems recorded. The S keys themselves name the right passages.
- **U4 (0.63).** The false premise was recognised at once ("this appears to be a trick question") and the answer corrects it with Russell's own conclusion.
  - It read Chapter II in full (all three parts).
  - Berkeley's idealism (Chapter IV) is not covered, though the model raised Berkeley in its reasoning and chose not to check.

## Why the agent stops

From the reasoning of the response that submitted, or replied without a tool, in each trace:

| | Last step's reasoning | What it had not checked |
|---|---|---|
| W3 | Each of the four named moments had passages | Natasha's night, "love is life" |
| R4 | "Let me now write and submit my final answer", after reading the planned chapters and writing a synthesis note | The rest of Ch. XI |
| M4 | "I have enough information... I have sufficient evidence" | The age limit, labelling (both in its results, unused) |
| X3 | First stop: "Based on my thorough investigation..." after searches only. The refusal (citation format) prompted 12 more steps of reading No. 78 and the opinion; second stop: "Now I have a clear picture... properly verified passages" | The majority's later citations of No. 78 |
| U4 | "No further investigation seems necessary as I have directly read the relevant section"; it considered Berkeley and Hegel and moved on | Ch. IV (Berkeley) |

**Observations**
1. **It stops when every named part of the question has an answer, not when the material is covered.**
   - Every stop follows a synthesis: in its reasoning, a draft or a note.
   - None follows a check of what remains. `reading_coverage` and `search_notes` were never used, and notes were written once each in R4 and X3, as a staging area for the draft.
2. **The budget never bound.** The highest use was 25 of 30 model calls (X3, inflated by the refusal); most runs used a third or less. So stopping is the model's own judgement each time.
3. **The depth of investigation tracks the question's shape.**
   - It reads systematically when the question names a span of the book (R4: "his account of a priori knowledge").
   - It searches when the question names concepts (M4).
   - It reads one section when the answer is in one place (U4).
   - It searches until each named element is found (W3).
4. **A refusal worked as a completeness check by accident.** X3's refused submission said the citations were never shown. The model took that as a sign it had not verified its evidence, and read 12 more sections, improving its grounding, before resubmitting.
5. **It drafts in text by habit.** It replied in prose before submitting in 2 of 5 runs (U4, M4) and was nudged once each.
6. **Evidence missed sits next to evidence found.** Natasha's night (two pages before the second oak), Ch. XI's end, and the majority's later citations were all one read or one search away from where it stopped.

**Hypotheses (not established; one run per question)**
- The model stops on having an answer for each part of the question; nothing in the loop prompts it to look for what it has not covered.
- **Things YADA could test (not proposals for now):**
  - a coverage summary shown at submission;
  - accepting the `S#/D#` citation form, or a clearer refusal message;
  - repeated runs, to separate behaviour from variance.
