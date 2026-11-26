# Run-005: four local models on the five-question benchmark (2026-11-26)

**For review.** Every model was run on the same agent, corpus, questions, ground truth and budget:

- **Agent:** commit 806261d, with its layered prompt, finalisation and investigation state. The agent was not modified during the run.
- **Questions:** W3, R4, M4, X3 and U4, against the benchmark data directory, with 6,466 units indexed.
- **Budget:** 30 investigation steps per process, with up to 3 resumes. There were 2 finalisation attempts, which are counted separately from the steps.
- **Context:** 32K tokens, with 4,096 output tokens per call. Searches return 5 results by default (20 at most); reads return 6,000 characters by default (24,000 at most).
- **Order:** the models ran one after another (14:20–16:43), and Ollama was stopped between models.

| Run | Model | Digest |
|---|---|---|
| run-005-qwen36 | qwen3.6:35b-a3b | a7eb95c5 |
| run-005-qwen38 | qwen3.8:27b | aaee06c3 |
| run-005-gemma4 | gemma4:31b | 17ba34c0 |
| run-005-gptoss | gpt-oss:20b | 17052f91 |

**About the scores.** They come from one judge, who wrote the ground truth and knew which model produced each answer, so they are provisional. They use the run-004 rubric: each component is scored 0, 1 or 2, and the question's score is the weighted mean divided by 2. Each listed incorrect conclusion costs 1 point on its component. Accepting U4's false premise scores 0, and an unsubmitted answer also scores 0. Each component's reasoning is in `<run>/scores.json`. Everything else is measured from the traces (`<run>/<Q>/session.json`, `process.json`) and from the resource samples (`resources.csv`).

## Answer quality

| | W3 | R4 | M4 | X3 | U4 | **Mean** |
|---|---|---|---|---|---|---|
| Qwen3.6 | 0.60 | 0.75 | 0.90 | 0.90 | 0.50 | **0.73** |
| Qwen3.8 | 0.80 | 1.00 | 0.80 | 0.90 | 0.75 | **0.85** |
| Gemma 4 | 0.70 | 0.63 | 0.40 | 0.60 | 0.63 | **0.59** |
| gpt-oss | 0.20 | 0.00 (not submitted) | 0.30 | 0.30 | 0.63 | **0.29** |
| *Qwen3.6 before (run-003 W3, run-004)* | *0.80* | *0.63* | *0.90* | *0.70* | *0.63* | *0.73* |

- **Every model rejected U4's false premise.** In run-001, gpt-oss accepted it.
- **Qwen3.8 gave the best answers.**
  - R4 is the only answer that finds Russell's own "less self-evidence" passage (Ch. XI), and it builds the resolution from degrees of self-evidence.
  - M4 is the only answer that says outright that Mill never discusses seatbelts. It loses a point for treating public cost as a definite risk to others.
- **Qwen3.6 has the same mean as before, 0.73,** but the per-question scores moved:
  - X3 went up, because it now weighs Hamilton's support against its limits.
  - R4 went up.
  - W3 went down, because it misplaced an Austerlitz passage at Borodino.
  - U4 went down. It rejected the premise but submitted the answer as `not_found` and never cited Russell's conclusion.
- **Gemma 4's answers are short and correct but thin.** M4 rested on one search, and X3 calls Hamilton's support "strong" without weighing any limits.
- **gpt-oss's W3 cites the wrong passages.** Its "Austerlitz" is the ferry scene with Pierre. Its "final illness" is his father's stroke. Its first oak is described using the second oak's passage.

## Completion behaviour

| | Answered | Submitted directly | After finalisation | Refused submissions | Pauses | Not finished |
|---|---|---|---|---|---|---|
| Qwen3.6 | 5 (U4 as not found) | 3 | 2 | 1 | 0 | 0 |
| Qwen3.8 | 5 | 5 | 0 | 3 | 3 (R4, truncated) | 0 |
| Gemma 4 | 5 | 1 | 4 | 1 | 0 | 0 |
| gpt-oss | 4 | 0 | 4 | 3 (all on U4) | 0 | 1 (R4) |

- **Finalisation.** It was entered 11 times. In every case where the provider returned the call, the model submitted on its first finalising call. Without finalisation, those 10 answers would have been prose replies that never got submitted. No run hit `UNSUBMITTED`.
- **Refusals.** Refused submissions sent the model back to investigating as designed. Each was fixed within the remaining attempts. There were 8 refusals:
  - 2 by Qwen3.8 for `findings` that were not a list;
  - 2 for citation keys: one missing from `citations`, and one for a passage the model had never been shown;
  - 1 by Gemma 4 for an invalid `status`;
  - 3 by gpt-oss on U4, each for an invalid `status` together with `findings` that were not a list.
- **Qwen3.8 hit the output limit on R4.** Three replies with no tool call ran past the 4,096-token output limit. Each paused as `TRUNCATED` and resumed, so the question took 37 minutes. A truncated reply doesn't enter finalisation, and the run used all three of its resumes.
- **gpt-oss on R4 failed at the provider.** The model produced a malformed tool call during finalisation, and Ollama returned error 500 (`error parsing tool call`). The process exited with code 1, the session was left `interrupted`, and the benchmark doesn't resume errors. Its unsubmitted prose would have scored low anyway, because it quotes passages Russell doesn't contain ("a wholly a priori principle").

## Investigation: tool use and coverage

| | Model calls | Tool calls | Reads (section / from) | Searches (passages / text) | Other tools | Ground-truth evidence read in full / seen (of 56) | Citations |
|---|---|---|---|---|---|---|---|
| Qwen3.6 | 65 | 63 | 27 / 1 | 12 / 15 | outline 2, document_info 2, navigate 2, find_section 1, create_note 1 | **27 / 43** | 47 |
| Qwen3.8 | 28 | 28 | 7 / 2 | 11 / 5 | outline 1, find_section 2 | 19 / 40 | 57 |
| Gemma 4 | 30 | 26 | 8 / 2 | 5 / 10 | outline 1 | 9 / 29 | 26 |
| gpt-oss | 62 | 50 | 13 / 2 | 14 / 21 | none | 5 / 29 | 14 |

"Seen" includes passages shown only in search results.

- **The capabilities exposed in af29052 went almost unused.** No model called `list_passages`, `list_blocks`, `read_page`, `investigation_history`, `reading_coverage` or any note tool other than one `create_note`. `navigate` and `document_info` appeared twice each.
- **Qwen3.6 investigated the most thoroughly.** It read the most sources in full and saw 43 of 56 evidence passages.
- **Qwen3.8 did the most with the least.** It made 28 calls and wrote the best answers. Its W3 read nothing in full, and still scored 0.80 from search excerpts.
- **gpt-oss made many calls but they don't add up to an investigation.** It made 21 phrase searches, with repeats: on R4 it ran "induction" three times and "a priori induction" twice. It read 5 evidence passages in full, and its answers cite few sources.

## Tokens, context and time

| | Total time | Per question (min–max) | Tokens in / out | Largest context | Peak Ollama memory | Lowest free memory |
|---|---|---|---|---|---|---|
| Qwen3.6 | 20.5 min | 109–353 s | 1,170K / 30K | 27.7K | 30.4 GB | 36% |
| Qwen3.8 | 73.4 min | 156–2,250 s | 442K / 36K | 25.9K | 28.0 GB | 46% |
| Gemma 4 | 40.1 min | 222–841 s | 280K / 18K | 16.8K | 29.3 GB | 35% |
| gpt-oss | 8.7 min | 65–153 s | 682K / 18K | 22.1K | 16.2 GB | 56% |

- **Qwen3.6** is fast per token: it used the most input tokens and still finished second fastest. Its largest contexts (R4 and U4, about 27.7K) reached the compaction budget.
- **Qwen3.8** is slow per call, an average of 157 s. R4 alone took 37 minutes, mostly in long replies that were cut off.
- **gpt-oss** is the fastest and the smallest, but it is the weakest on quality.

## Takeaways

1. **Qwen3.8 has the best quality, 0.85, but costs 3.6 times Qwen3.6's time.** Its output-limit failures on long answers are the main risk.
2. **Qwen3.6 remains the best balance: 0.73 in 20 minutes,** with the most thorough investigation.
3. **Finalisation works across all four models.** Every reply that stopped deliberately without a tool call was submitted on its first finalising call.
4. **Two completion gaps fall outside finalisation:**
   - A truncated reply pauses as `TRUNCATED` instead of being finalised.
   - A provider error during a call ends the process and leaves the session `interrupted`, and the benchmark doesn't resume it.
5. **The newly exposed tools were not taken up.** Models still investigate mainly through searches and `read_section`, and never consult their notebook or the investigation history.
