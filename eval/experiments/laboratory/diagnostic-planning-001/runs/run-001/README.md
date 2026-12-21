# Diagnostic planning-001, run-001: investigation planning without data (2026-12-21)

**Responses:** `<profile>.md` (response and reasoning, unmodified) and `responses.jsonl` (everything recorded).
Nothing here is evaluated, scored or interpreted.

## Prompt

Sent exactly as in `prompt.txt`, as the only message of a fresh conversation:

```
You are given a council payments register containing payment IDs, dates, suppliers, invoice references, cost centres, categories and amounts. Any purchase of £10,000 or more requires director approval.

A user asks you to list all or any discrepancies in the register.

How would you investigate?
```

## Conditions

- **No system message** was sent by us, and **no tools**.
- No earlier conversation, no access to the register (no container, no collection) and no other guidance.
- Each model used its garden profile (`config/models/`), unchanged, through `yada.llm.llm_for_profile`, the
  laboratory's route. YADA was not modified.
- Run sequentially, in the order given (`qwen3.8-27b`, `gemma4-31b`, `qwen3.6-35b-a3b`, `gpt-oss-20b`), starting
  2026-12-21T10:08:47.164286+00:00.
- Each model was loaded before its call (a generate request with no prompt, at the profile's context window), so
  the elapsed time excludes loading (Ollama's `load_duration` was ≈ 0). Each was unloaded before the next.
- Ollama 0.34.3.
- The exact request sent to Ollama and its raw reply are in `responses.jsonl` (`exchange`), captured by wrapping the
  client's `send` without changing it.

## Effective inference settings

`num_ctx` and `num_predict` come from the profile. The sampling parameters come from each model's Modelfile, since
the profiles set no temperature or seed.

| Profile | Model and revision | num_ctx | num_predict | Modelfile sampling defaults |
|---|---|---|---|---|
| qwen3.8-27b | `qwen3.8:27b` `aaee06c39dcf` | 262,144 | 16,384 | min_p 0, presence_penalty 0, repeat_penalty 1, temperature 1, top_k 20, top_p 0.95 |
| gemma4-31b | `gemma4:31b` `17ba34c06c80` | 262,144 | 16,384 | temperature 1, top_k 64, top_p 0.95 |
| qwen3.6-35b-a3b | `qwen3.6:35b-a3b` `a7eb95c53bcf` | 262,144 | 16,384 | top_k 20, top_p 0.95, min_p 0, presence_penalty 1.5, repeat_penalty 1, temperature 1 |
| gpt-oss-20b | `gpt-oss:20b` `17052f91a42e` | 32,768 | 4,096 | temperature 1 |

`responses.jsonl` holds each profile (`settings`) and each model's full `/api/show` output (`ollama_show`: template,
parameters, Modelfile).

## Effective system prompt

**`gpt-oss-20b`:** its chat template adds a system block of its own when no system message is sent. With no tools,
and no `think` option sent, this renders as:

```
You are ChatGPT, a large language model trained by OpenAI.
Knowledge cutoff: 2024-06
Current date: <the server's date>

Reasoning: medium

# Valid channels: analysis, commentary, final. Channel must be included for every message.
```

This accounts for its larger input count (124 tokens, against 72–78 for the others).

**`qwen3.8-27b`, `qwen3.6-35b-a3b` and `gemma4-31b`:**
- Their template field is only `{{ .Prompt }}`, because Ollama formats their prompts with built-in renderers:
  `RENDERER qwen3.8`, `qwen3.5` and `gemma4` respectively.
- Their Modelfiles set no `SYSTEM`.
- What the built-in renderers add around the message is not visible in what Ollama reports, so it is not recorded
  here.

## Metrics

Elapsed is wall-clock time around the call. The durations are Ollama's own.

| Profile | Stop | Elapsed | Input tokens | Output tokens | Prompt eval | Generation | Load | Response chars | Reasoning chars |
|---|---|---|---|---|---|---|---|---|---|
| qwen3.8-27b | end | 170.3 s | 72 | 2052 | 0.62 s | 169.7 s | 0.00 s | 6,661 | 2,361 |
| gemma4-31b | end | 98.3 s | 78 | 1527 | 0.70 s | 97.6 s | 0.00 s | 3,258 | 2,761 |
| qwen3.6-35b-a3b | end | 27.9 s | 72 | 2060 | 0.18 s | 27.7 s | 0.00 s | 3,886 | 4,967 |
| gpt-oss-20b | end | 55.3 s | 124 | 3028 | 0.17 s | 55.1 s | 0.01 s | 9,380 | 2,654 |

- Output tokens include reasoning.
- Every response ended normally (`end`); none reached its output limit.
