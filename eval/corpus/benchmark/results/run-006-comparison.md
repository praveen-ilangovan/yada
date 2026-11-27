# Run-006: four OpenAI models on the five-question benchmark (2026-11-26)

**For review.** Same agent, corpus, questions, ground truth, tools, step budget and rubric as run-005; only the model
(and what a hosted model needs) changed.

- **Agent:** unchanged since run-005 (806261d: prompt, tools, finalisation, investigation state); not modified during
  the run. Source changes since then are the LLM providers and settings only (`git diff 806261d -- src/`).
- **Provider:** OpenAI's Responses API (`openai_responses`, 12cf204), stateless (`store: false`): the harness builds
  every context as before. Chat Completions refuses function tools with reasoning on these models.
- **Questions:** W3, R4, M4, X3, U4, benchmark data directory as in run-005.
- **Budget:** 30 investigation steps per process, up to 3 resumes, 2 finalisation attempts; tool limits at their
  defaults (searches 5 / 20, reads 6,000 / 24,000 characters). Recorded in each `run.json` (`agent`).
- **Output limit 16,384 tokens** (run-005: 4,096). The harness reserves the output limit plus 1,024 tokens from the
  context, so the context was raised to **45,056** to keep the prompt budget at run-005's **27,648** tokens: the
  agent saw exactly as much as before. All four models take 1.05M tokens; prices are the same below 272K.
- **Order:** one after another, 22:32–22:42 UTC.

| Run | Model | Reasoning effort | Snapshot answering |
|---|---|---|---|
| run-006-gpt6luna | gpt-6-luna | none | gpt-6-luna |
| run-006-gpt56luna | gpt-5.6-luna | high | gpt-5.6-luna |
| run-006-gpt62sol | gpt-6.2-sol | high | gpt-6.2-sol |
| run-006-gpt62astra | gpt-6.2-astra | high | gpt-6.2-astra |

**About the scores.** As in run-005: one judge (Claude, who wrote the ground truth), not blind to the model, so
provisional. Run-004 rubric: components 0/1/2, a question's score the weighted mean / 2, listed incorrect conclusions
cost 1 point, accepting U4's false premise or not submitting scores 0. Reasons per component in `<run>/scores.json`;
everything else is measured from the traces by `eval/benchmark_metrics.py` (`run-006-metrics.json`), which reproduces
`run-005-metrics.json` exactly from run-005's traces.

## Answer quality

| | W3 | R4 | M4 | X3 | U4 | **Mean** |
|---|---|---|---|---|---|---|
| gpt-6.2-astra (high) | 0.90 | 1.00 | 0.90 | 0.90 | 0.63 | **0.87** |
| gpt-6.2-sol (high) | 0.90 | 1.00 | 0.90 | 0.90 | 0.63 | **0.87** |
| gpt-6-luna (none) | 0.60 | 0.75 | 0.70 | 0.70 | 0.63 | **0.68** |
| gpt-5.6-luna (high) | 0.00 (not submitted) | 0.00 (not submitted) | 0.70 | 0.90 | 0.63 | **0.45** |
| *run-005 best: Qwen3.8* | *0.80* | *1.00* | *0.80* | *0.90* | *0.75* | *0.85* |
| *run-005: Qwen3.6* | *0.60* | *0.75* | *0.90* | *0.90* | *0.50* | *0.73* |
| *run-005: gpt-oss:20b* | *0.20* | *0.00* | *0.30* | *0.30* | *0.63* | *0.29* |

- **Astra and Sol tie at 0.87**, just above run-005's best (Qwen3.8, 0.85): the strongest answers on W3 (both find
  Natasha's night, Anatole, love as God and "death is an awakening", and catch the narrator's reservation) and R4
  (both resolve the tension from Russell's own text: induction as a principle about probability, asserting no
  existence, with lower self-evidence).
- **The ceiling is the rubric's long tail, not the model.** No model, local or hosted, mentions Mill's labelling of
  poisons (M4-b), early-Republic respect for executive interpretation (X3-d), Russell's rejection of idealism or
  "less strong than we could wish" (U4-b, U4-c). U4 is 0.63 for every OpenAI model: each rejects the false premise and
  cites the p. 11 conclusion, none brings in Berkeley.
- **gpt-6-luna without reasoning (0.68)** answers correctly but thinly, from search excerpts: 2–4 model calls per
  question, 3 of 56 evidence passages read in full. It is still well above gpt-oss:20b (0.29).
- **gpt-5.6-luna's mean (0.45) is two unsubmitted answers**, lost to a harness limit (below), not to its answers:
  M4 0.70 and X3 0.90 are good.

## Completion behaviour

| | Answered | Submitted directly | After finalisation | Refused submissions | Pauses | Not finished |
|---|---|---|---|---|---|---|
| gpt-6.2-astra | 5 | 5 | 0 | 0 | 0 | 0 |
| gpt-6.2-sol | 5 | 5 | 0 | 0 | 2 (R4, step limit) | 0 |
| gpt-6-luna | 5 | 5 | 0 | 0 | 0 | 0 |
| gpt-5.6-luna | 3 | 3 | 0 | 1 (U4) | 8 (W3, R4: context limit) | 2 (W3, R4) |

- **Every answer was submitted through `submit_answer` directly**; finalisation was never needed (run-005: 11 times).
- **gpt-5.6-luna hit the context limit on W3 and R4.** In one round it made four `search_text` calls in parallel
  whose results came to ~29K tokens (19–34K characters each), more than the 27,648-token prompt budget. The harness
  never compacts the latest round, so the turn paused (`context_limit`); every resume rebuilt the same round and
  paused again, until the 3 resumes were spent. R4 failed the same way (four reads and searches, ~22K tokens of
  results on top of 23K of context). Two harness gaps, recorded, not fixed (no harness changes during evaluation):
  `search_text` results have no size cap, and an oversized latest round can never fit, so resuming cannot help.
- **gpt-6.2-sol used its whole step budget on R4** twice (30 steps, paused, resumed) and answered in the third
  process: 70 model calls and 78 tool calls, reading most of the book's relevant chapters.

## Investigation: tool use and coverage

| | Model calls | Tool calls | Reads (section / from / page) | Searches (passages / text) | Other tools | Evidence read in full / seen (of 56) | Citations |
|---|---|---|---|---|---|---|---|
| gpt-6.2-astra | 17 | 35 | 6 / 2 / 0 | 16 / 9 | outline 1, find_section 1 | 23 / 51 | 51 |
| gpt-6.2-sol | 103 | 145 | 60 / 14 / 2 | 31 / 32 | outline 3, navigate 2, find_section 1 | **36 / 51** | 56 |
| gpt-6-luna | 14 | 14 | 1 / 1 / 0 | 9 / 3 | none | 3 / 33 | 29 |
| gpt-5.6-luna | 19 | 51 | 15 / 1 / 0 | 8 / 24 | find_section 2, navigate 1 | 28 / 44 | 23 |
| *run-005 Qwen3.6* | *65* | *63* | *27 / 1 / 0* | *12 / 15* | | *27 / 43* | *47* |
| *run-005 Qwen3.8* | *28* | *28* | *7 / 2 / 0* | *11 / 5* | | *19 / 40* | *57* |

- **Parallel tool calls change the shape of an investigation.** The OpenAI models ask for several tools per model
  call (astra 2.1 per call, gpt-5.6-luna 2.7); run-005's models made about one. Astra covered 51 of 56 evidence
  passages in 17 calls; Qwen3.6 needed 65 calls for 43.
- **Sol is the most thorough investigator measured so far**: 36 passages read in full, all 14 of W3's and 12 of R4's.
  Astra reached the same scores reading fewer (23) and relying more on search excerpts.
- **The af29052 capabilities are still almost unused**: `read_page` twice (Sol), no notes, no `list_passages`,
  `list_blocks`, `investigation_history` or `reading_coverage`, as in run-005.

## Tokens, time and cost

Prices: OpenAI's Standard tier, short context, USD per 1M tokens (`run-006-prices.json`, read 2026-11-26).

| | Time | Per question (min–max) | Tokens in (cached) / out | Reasoning tokens | Largest context | Cost | Per point of mean score |
|---|---|---|---|---|---|---|---|
| gpt-6.2-astra | 2.5 min | 14–45 s | 204K (26%) / 4.7K | 240 | 25.7K | **$1.42** | $1.64 |
| gpt-6.2-sol | 4.8 min | 11–148 s | 2,389K (15%) / 8.5K | 893 | 27.8K | **$4.19** | $4.84 |
| gpt-6-luna | 0.7 min | 5–13 s | 109K (42%) / 2.7K | 0 | 17.1K | **$0.01** | $0.01 |
| gpt-5.6-luna | 1.3 min | 10–25 s | 252K (24%) / 5.4K | 1,665 | 25.2K | **$0.05** | $0.10 |
| **Total** | 9.3 min | | 2,954K / 21K | | | **$5.67** | |

- **Sol cost three times Astra for the same scores.** Its R4 alone was $3.10 (1.77M input tokens over 70 calls, 14%
  cached). Astra's prices are four times Sol's but it made a sixth of the calls.
- **"High" reasoning effort produced little reasoning.** The two 6.2 models used 240 and 893 reasoning tokens across
  the whole benchmark; gpt-5.6-luna 1,665. Output is dominated by tool calls and answers, input by the context the
  harness re-sends each call. Input is 97–99% of every model's tokens.
- **Prompt caching was modest (15–42%)**: compaction and the investigation state at the end of each context change the
  prefix the cache keys on.
- **Time is not comparable with run-005** (a hosted service against local Ollama). All four models together took about as
  long as gpt-oss:20b alone (9.3 against 8.7 min).
- Estimated beforehand: ~$9 (range $4–26), Astra $7, Sol $1.70. Actual $5.67, with Sol and Astra the other way round.

## Corrections and incidents

- **Run-005 was wrong about "wholly a priori".** It said gpt-oss's unsubmitted R4 prose quoted a passage Russell
  does not contain ("a wholly a priori principle"). Russell writes (PDF p. 73): "rendered highly probable, by a
  combination of experience with some wholly *a priori* principle, such as the principle of induction." No score
  changes: that answer was unsubmitted and scored 0 either way.
- **An aborted run.** The first attempt at run-006 was started without `--questions`, and the runner (which then
  defaulted to all ~50 questions) asked 32 questions of gpt-6-luna before it was stopped ($0.17). Its traces are kept
  outside this comparison, in `aborted-run-006-gpt6luna-all-questions/` (committed for the audit trail on 2026-11-27). The runner now requires `--questions` or
  `--all-questions` (583fa16).
- **One score revised while scoring.** Sol's W3-d was first scored 1 ("only thoughts" missing), then 2: "that belief
  does not immediately quiet his fear" makes the narrator's point, and Astra's equivalent sentence was credited.

## Takeaways

1. **Hosted frontier models lift quality only slightly over the best local model**: 0.87 against Qwen3.8's 0.85.
   The remaining points are the same rubric details every model misses, which suggests the agent's investigation
   (what it looks for), not the model, is now the limit on these five questions.
2. **gpt-6.2-astra is the best value of the strong models** here: the top score at $1.42 and 2.5 minutes, because it
   investigates in few, parallel calls.
3. **gpt-6-luna without reasoning is a cheap baseline** ($0.01 for the benchmark) that beats gpt-oss:20b and Gemma 4.
4. **Two harness gaps to fix before the next run**: oversized `search_text` results, and a latest round that can never
   fit the context (it pauses forever instead of being cut or refused). Both cost gpt-5.6-luna two answers.
5. **Cost is driven by input re-sent each call.** Sol's R4 shows the risk of a long investigation at 27K tokens per
   call; better caching (a stable prefix) would cut it most.
