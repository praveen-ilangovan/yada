# Evaluation of 2026-11-29: plan

Ten questions, seven configurations, one sample each: 70 investigations. Launched with `run.sh` (this folder).

## Configurations

Every investigator runs within the same bounds: a 262,144-token window and a 16,384-token output limit, so every
call's budget is 244,736 tokens of prompt and 16,384 of output (set 2026-11-29; the frontier profiles had run-006's
45,056-token window, the local ones a 4,096-token output limit). Models and reasoning settings are run-006's and the
overnight run's, unchanged.

| Configuration | Profile (`config/models/`) | Provider | Reasoning |
|---|---|---|---|
| Qwen3.6 35B-A3B | `qwen3.6-35b-a3b` | Ollama | model default |
| Gemma 4 31B | `gemma4-31b` | Ollama | model default |
| Qwen3.8 27B | `qwen3.8-27b` | Ollama | model default |
| GPT-6.2 Astra | `gpt-6.2-astra` | OpenAI Responses API | high |
| GPT-6.2 Sol | `gpt-6.2-sol` | OpenAI Responses API | high |
| GPT-5.6 Luna, with reasoning | `gpt-5.6-luna` | OpenAI Responses API | high |
| GPT-6 Luna, without reasoning | `gpt-6-luna` | OpenAI Responses API | none |

For every configuration: the context curator `gemma4:31b` at 262,144 tokens (local, through Ollama), 8 steps per run,
up to 3 resumes of a paused or interrupted investigation. The data is a fresh copy of the benchmark data
(`~/.local/share/yada-benchmark-eval-20261129`); the original is never written.

## Questions

W3, R4, M4, X3, U4 (the diagnostic five), N1, H3, X2, C8, U2. Ground truth for all ten in `ground_truth/`
(`verify_ground_truth.py` passes), every component weighted 1; criteria in `hybrid-rubric.md` section 3. The five
added on 2026-11-29 are drafts for review.

## Commands

From the repository root, on main:

```
eval/corpus/benchmark/evaluations/eval-2026-11-29/run.sh smoke     # C8 on each frontier configuration (N5)
eval/corpus/benchmark/evaluations/eval-2026-11-29/run.sh local     # the three local configurations
eval/corpus/benchmark/evaluations/eval-2026-11-29/run.sh frontier  # the four frontier configurations
```

Frontier modes need `YADA_LLM_API_KEY` (the environment or `.env`). Results go to `results/eval-20261129-<profile>/` (smoke:
`results/smoke-20261129-<profile>/`, removed from the tree on 2026-11-30 (v0.1.0 release cleanup); in Git history at `389a2a7`); progress to `~/.local/share/yada-benchmark-eval-20261129/logs/progress.log`.
Each question's folder also holds `ollama_parser_failures.json` (N3). Scoring afterwards: `build_evaluation_package.py`
over the seven runs, then judging under the hybrid rubric and `analyse_hybrid_evaluation.py`.

## Spending limit

Frontier runs stop at **$50 of API spending, across all four configurations** (`run.sh frontier`: the runner's
`--spend-limit`, one ledger, `frontier-spending.json` in the logs). Each question's cost is priced from the model calls
its session recorded (`results/run-006-prices.json`). No question starts, and no investigation is resumed, once the
ledger reaches the limit; a running investigation is checked every 15 seconds and stopped with Ctrl-C (its log kept,
resumable) as soon as the ledger and its own cost so far reach it. A model call in progress at that moment completes,
so the total can exceed $50 by about one call. Questions not run are recorded as such (`run.json`).

## Estimates

**Local runtime: about 3 to 5 hours** for the three configurations (one at a time; Ollama swaps models between them).
From the 256K runs of 2026-11-29, per question: Qwen3.6 2–4 min, Gemma 4 4–8 min, Qwen3.8 6–20 min (its R4 timed out
at Ollama's 600 seconds overnight; now resumed). N1 reads the longest document. At 244,736 tokens of prompt curation is
rare.

**Frontier API cost: expected about $25, plausible range $12–70.** At 244,736 tokens of prompt nothing is reduced
before a context reaches it, so a long investigation re-sends a growing history with every call, where run-006 capped
each call at 27,648 tokens. The basis, OpenAI's prices in `results/run-006-prices.json` (USD per 1M tokens, input /
cached / output: Astra 8 / 0.40 / 40, Sol 2 / 0.10 / 10, GPT-5.6 Luna 0.20 / 0.02 / 1.20, GPT-6 Luna 0.10 / 0.01 / 0.50):

| | Run-006 (5 questions, 27,648 cap) | Expected input per question here | Expected cost (10 questions) |
|---|---|---|---|
| GPT-6.2 Astra | $1.42 (204K input) | 80–200K | $7–16 |
| GPT-6.2 Sol | $4.19 (2,389K input) | 0.5–1.5M | $10–30 |
| GPT-5.6 Luna | $0.05 (252K input) | 100–300K | $0.20–0.60 |
| GPT-6 Luna | $0.01 (109K input) | 30–80K | $0.03–0.08 |

The expected inputs scale run-006's per-question inputs by two to four (no cap), consistent with the local models'
256K runs (about 130–370K input per question for Qwen3.6). Prompt caching (15–42% in run-006) lowers these. The
ceiling, every question using all 32 calls at a full 244,736-token prompt: about 7.8M input tokens per question,
roughly $630 for Astra, $160 for Sol, $16 for GPT-5.6 Luna and $8 for GPT-6 Luna, about $810 in all; nothing in YADA
limits it (AL-04). Whether OpenAI prices prompts this long at its short-context rates is not verified here. Curation
runs locally and costs no API tokens. The smoke tests (C8 on each) should cost about $1.

**Frontier wall time: about 1 to 2 hours.** The API calls take minutes (run-006: 9.3 minutes for all four, at smaller
contexts); with 244,736 tokens of prompt, curation (about 9 minutes each) should be rare.

## Known limitations to report with the results

- One sample per question and configuration; temperature and seed are not set.
- The curator is the same local model for every configuration; with every investigator at 244,736 tokens of prompt it
  should rarely run, and where it does the run says so (its curation events).
- No limit on an investigation's tokens or cost (AL-04): a frontier investigation that keeps reading re-sends its whole
  history on every call.
- Citation validity is a check that keys were shown, not that they support claims or were still in view; content
  coverage is recorded at tool time. Neither is a quality measure here.
- Gemma 4 through Ollama 0.34.3: tool calls its parser drops become empty replies; recorded per investigation.
- Compaction, and a round larger than the context, have not run with a model.
