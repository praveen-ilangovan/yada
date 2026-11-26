# W3 model comparison: gpt-oss:20b vs Qwen3.6-35B-A3B, Qwen3.8-27B, Gemma 4 31B (2026-11-25)

**For review.** One question (W3), one run per model: the differences are indicative, not statistically established.
Scores come from one judge who wrote the ground truth and knew which model produced each answer, so they are
provisional (`<run>/scores.json`). Everything else is measured from the stored traces (`<run>/W3/session.json`,
`process.json`), the resource samples (`<run>/resources.csv`, every 5 s) and `model-comparison-w3-stats.json`.

## Setup (identical for every model)

- **Data:** the benchmark corpus, the `literature` collection, and question W3.
- **Agent:** the current agent, unchanged during the evaluations:
  - tools: search (with document and section scope), outline, find, navigate, two read tools, notes, coverage, `submit_answer`;
  - budget: 30 model calls per run, resumed up to 3 times (at most 120 calls);
  - context: 32K tokens, with 4,096 output tokens per call;
  - search: 5 results by default, 20 at most;
  - reads: 6,000 characters by default, 24,000 at most.
- **Models:** Ollama 0.34.3. Each model was pinned by digest and run with its own Ollama defaults for sampling and thinking. YADA sends no temperature, seed or think option.
- **Quantisation:** Q4_K_M for every candidate (the Ollama library defaults); gpt-oss in its MXFP4.
- **Hardware:** MacBook Pro, M4 Max, 64 GB. Models were run one at a time, each unloaded afterwards.

| Model | Ollama tag (digest) | Architecture | Weights |
|---|---|---|---|
| gpt-oss:20b | `gpt-oss:20b` (17052f91) | MoE 21B, 3.6B active | 13 GB |
| Qwen3.6-35B-A3B | `qwen3.6:35b-a3b` (a7eb95c5) | MoE 35.5B, 3B active | 22 GB |
| Qwen3.8-27B | `qwen3.8:27b` (aaee06c3) | dense 27.3B | 17 GB |
| Gemma 4 31B | `gemma4:31b` (17ba34c0) | dense 30.7B | 20 GB |

## Results

| | gpt-oss:20b | Qwen3.6-35B-A3B | Qwen3.8-27B | Gemma 4 31B |
|---|---|---|---|---|
| **Score** (run-001: 0.10) | **0.00** | **0.80** | **0.80** | **0.60** |
| Outcome | answered | answered | answered | answered |
| Wall time | 131 s | 181 s | 951 s | 690 s |
| Model calls / time per call | 7 / 19 s | 10 / 18 s | 5 / 190 s | 8 / 86 s |
| Tool calls | 6 | 13 | 7 (+1 refused submission) | 6 |
| Tools used | search 3, read_section 3 | search 7, read_section 4, find_section 2 | search 6, read_from 1 | search 6 |
| Scoped searches | 3 of 3 | 7 of 7 | 6 of 6 | 6 of 6 |
| Read size chosen | default | 8,000 once | 9,000 once | (no reads) |
| Notes, coverage tools | none | none | none | none |
| Tokens in / out | 104.5K / 1.4K | 162.7K / 2.8K | 95.6K / 5.1K | 74.2K / 3.7K |
| Peak resident memory (Ollama, incl. 0.6B embedder) | 14.8 GB | 24.2 GB | 23.7 GB | 24.7 GB |
| Lowest free system memory | 55% | 39% | 44% | 39% |
| Ground-truth passages read in full / shown at all (of 14) | 5 / 7 | 7 / 9 | 1 / 9 | 0 / 8 |

### Evidence by passage

"read" means shown by `read_section` or `read_from`; "glimpsed" means seen only in search results.

| | gpt-oss | Qwen3.6 | Qwen3.8 | Gemma 4 |
|---|---|---|---|---|
| E1-E2 Austerlitz sky (pp. 466-467) | glimpsed | **read** | glimpsed | glimpsed |
| E3 sky recalled (p. 483) | - | - | glimpsed | - |
| E4 Napoleon small (p. 484) | - | - | - (p. 486 instead) | - (p. 486 instead) |
| E5-E6 first oak (p. 697) | read | read | glimpsed | glimpsed |
| E7 Natasha's night (p. 701) | - | - | - | - |
| E8-E10 second oak (pp. 703-704) | read | read | glimpsed | glimpsed |
| E11 love of enemies, Anatole (p. 1362) | - | glimpsed | - | - |
| E12-E13 love is life / "only thoughts" (p. 1640) | - | - | - | - |
| E14 death an awakening (p. 1641) | - | glimpsed | read | glimpsed |

### Answers

- **gpt-oss:20b, 0.00:** worse than run-001 (0.10), with the same errors as before.
  - It presents the ferry scene (p. 639) as Austerlitz, although both Austerlitz passages were in its search results.
  - It swaps the oaks, so that the second encounter "confirms his despair" (a listed incorrect conclusion).
  - It again gives the old prince's paralysis to Andrew.
  - It read more than before (three sections) and scoped its searches, but misread what it saw.
- **Qwen3.6-35B-A3B, 0.80:** the most thorough investigator.
  - It read the battle scene, both oak chapters and searched the final illness repeatedly, reaching Anatole (p. 1362) and death as an awakening (p. 1641).
  - The answer is correct and well cited.
  - Faults: it dates the first oak "six weeks after Austerlitz", and it misses Natasha's night and "love is life".
- **Qwen3.8-27B, 0.80:** the most accurate answer.
  - Austerlitz, Napoleon, both oaks, the recollection of Austerlitz, Pierre and Natasha, and death as an awakening, with exact quotations.
  - It misses Anatole and "love is life".
  - It built the answer almost entirely from search results (one read), and its first submission was refused for a malformed `findings` field.
  - Its queries invented details not in the text ("the ant carrying a grain of corn", "the squirrel"), but its answer did not use them.
- **Gemma 4 31B, 0.60:** correct but thinner.
  - Six searches and no reads; a sound four-stage answer.
  - It misses "begin nothing new", Natasha and love of enemies, and presents the Borodino dressing-station passage as his final moments.
  - It was sent back once for replying without a tool call before it submitted.

## Observations

1. **The model, not only the tooling, limited run-001.**
   - With the same tools and budget, every candidate found the actual Austerlitz scene, both oaks in order, and death as an awakening. gpt-oss missed or misread all of these.
   - The candidates also searched with the text's own words ("Prince Andrew", the lofty sky) rather than only the question's.
   - gpt-oss's errors are misreadings of evidence it was shown, not missing evidence.
2. **Reading behaviour differs sharply.**
   - Qwen3.6 and gpt-oss read whole sections. Qwen3.8 and Gemma answered almost entirely from search snippets.
   - So "evidence shown" (8-9 of 14 for the candidates) is similar across them, while "read in full" ranges from 0 to 7.
   - Answers built from glimpsed passages were still accurate here, because the W3 passages fit within one search result each.
3. **Nobody used notes or coverage**, or a read size near the maximum. Nobody read beyond about 13 passages, and no run came close to the 30-call budget: the longest used 10 calls.
4. **All four investigations missed the same evidence:** Natasha's night (p. 701) and "love is life" (p. 1640). Each was found by none of the models; both need reading on from a found passage, which nobody did.
5. **Cost:**
   - The MoE models are fast: gpt-oss at 19 s per call, and Qwen3.6 at 18 s per call even with a third more input tokens.
   - The dense models are 5-10 times slower per call: Gemma at 86 s, Qwen3.8 at 190 s, with long reasoning (5K output tokens over 5 calls).
   - Peak memory was about 24 GB for each candidate, well within 64 GB.

## Hypotheses (not established: one question, one run each)

- **Qwen3.6-35B-A3B is the best balance on this machine:** top score, the most thorough investigation, near gpt-oss speed. Qwen3.8 matches its score at five times the time.
- **Prefer search to reading.** The candidates' tendency to answer from search results will cost more on questions whose evidence is spread across a chapter (R4, M4) or needs exhaustive reading (X3) than on W3.
- **Run-to-run variance is unmeasured**, and may be larger than the gap between Qwen3.6, Qwen3.8 and Gemma.

## Suggested next steps (not done)

1. Run Qwen3.6 (and Qwen3.8, if the time is acceptable) on the other four verified questions.
2. Repeat W3 two or three times per model, to estimate variance.
3. Add the OpenAI reference model, once the credits are available.
