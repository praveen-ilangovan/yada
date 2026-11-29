# Evaluation of 2026-11-29: plan

Ten questions, seven configurations, one sample each: 70 investigations. Launched with `run.sh` (this folder).

## Configurations

| Configuration | Profile (`config/models/`) | Window / prompt budget | Output | Reasoning |
|---|---|---|---|---|
| Qwen3.6 35B-A3B | `qwen3.6-35b-a3b` (Ollama) | 262,144 / 257,024 | 4,096 | model default |
| Gemma 4 31B | `gemma4-31b` (Ollama) | 262,144 / 257,024 | 4,096 | model default |
| Qwen3.8 27B | `qwen3.8-27b` (Ollama) | 262,144 / 257,024 | 4,096 | model default |
| GPT-6.2 Astra | `gpt-6.2-astra` (Responses API) | 45,056 / 27,648 | 16,384 | high |
| GPT-6.2 Sol | `gpt-6.2-sol` (Responses API) | 45,056 / 27,648 | 16,384 | high |
| GPT-5.6 Luna, with reasoning | `gpt-5.6-luna` (Responses API) | 45,056 / 27,648 | 16,384 | high |
| GPT-6 Luna, without reasoning | `gpt-6-luna` (Responses API) | 45,056 / 27,648 | 16,384 | none |

The frontier profiles are run-006's, unchanged. For every configuration: the context curator `gemma4:31b` at 262,144
tokens (local, through Ollama), 8 steps per run, up to 3 resumes of a paused or interrupted investigation. The data
is a fresh copy of the benchmark data (`~/.local/share/yada-benchmark-eval-20261129`); the original is never written.

## Questions

W3, R4, M4, X3, U4 (the diagnostic five), N1, H3, X2, C8, U2. Ground truth for all ten in `ground_truth/`
(`verify_ground_truth.py` passes); criteria in `hybrid-rubric.md` section 3. The five added on 2026-11-29 are drafts
for review.

## Commands

From the repository root, on main:

```
eval/corpus/benchmark/evaluations/eval-2026-11-29/run.sh smoke     # C8 on each frontier configuration (N5)
eval/corpus/benchmark/evaluations/eval-2026-11-29/run.sh local     # the three local configurations
eval/corpus/benchmark/evaluations/eval-2026-11-29/run.sh frontier  # the four frontier configurations
```

Frontier modes need `YADA_LLM_API_KEY` in the environment. Results go to `results/eval-20261129-<profile>/` (smoke:
`results/smoke-20261129-<profile>/`); progress to `~/.local/share/yada-benchmark-eval-20261129/logs/progress.log`.
Each question's folder also holds `ollama_parser_failures.json` (N3). Scoring afterwards: `build_evaluation_package.py`
over the seven runs, then judging under the hybrid rubric and `analyse_hybrid_evaluation.py`.

## Estimates

**Local runtime: about 3 to 5 hours** for the three configurations (one at a time; Ollama swaps models between them).
From the 256K runs of 2026-11-29 (overnight and the reply-as-answer runs), per question: Qwen3.6 2–4 min, Gemma 4
4–8 min, Qwen3.8 6–20 min (its R4 timed out at Ollama's 600 seconds overnight; now resumed). N1 reads the longest
document. At 256K curation is rare.

**Frontier API cost: expected about $11, plausible range $6–30.** Run-006 asked the same four configurations the five
diagnostic questions for $5.67 (Astra $1.42, Sol $4.19, GPT-5.6 Luna $0.05, GPT-6 Luna $0.01), at OpenAI's prices in
`results/run-006-prices.json`. Ten questions roughly double it. Sol's cost is the most variable (its R4 alone was $3.10).
The ceiling, every question using all 32 calls at a full 27,648-token prompt: about 0.9M input tokens per question,
roughly $70 for Astra and $18 for Sol, about $90 in all. Curation runs locally and costs no API tokens. The smoke
tests (C8 on each) should cost well under $1.

**Frontier wall time: about 1.5 to 4 hours.** The API calls take minutes (run-006: 9.3 minutes for all four), but at a
27,648-token budget long investigations overflow and are curated locally, about 9 minutes per condensing curation.

## Known limitations to report with the results

- One sample per question and configuration; temperature and seed are not set.
- The curator is the same local model for every configuration; frontier runs at 45,056 tokens will be curated far more
  often than local runs at 256K, so part of any local-frontier difference is curation.
- Citation validity is a check that keys were shown, not that they support claims or were still in view; content
  coverage is recorded at tool time. Neither is a quality measure here.
- Gemma 4 through Ollama 0.34.3: tool calls its parser drops become empty replies; recorded per investigation.
- Compaction, and a round larger than the context, have not run with a model.
