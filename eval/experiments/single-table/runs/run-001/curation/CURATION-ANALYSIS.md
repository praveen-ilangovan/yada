# Why curation takes 15–40 minutes: analysis of run-001

Requested by the reviewers on 2026-12-18. No inference was run, nothing was resumed, and no code, prompt or model
was changed.

**Sources:**
- **Curation code:** `src/yada/agent/curation.py`, `harness.py`, `eventlog.py`, `settings.py`, `units.py`.
- **Session events with timestamps:** from `runs/run-001/libraries/r1000/yada.db`, including S9, which was never
  exported.
- **The session exports:** `sessions/r1000/*/session.json`.
- **The Ollama server log for the run window** (Homebrew `ollama serve` 0.34.3, `/opt/homebrew/var/log/ollama.log`,
  11:46:46–15:45:12 UTC):
  - per-request timings from llama.cpp (`prompt eval time`, `eval time`);
  - request durations from Ollama's own HTTP log (lines tagged `[GIN]`);
  - model loads, evictions, memory and GPU offload.

  Parsed by [`parse_ollama_log.py`](parse_ollama_log.py) into [`ollama-timings.json`](ollama-timings.json); load
  and memory lines are in [`ollama-loads.log`](ollama-loads.log).

**Labels:** **[M]** measured; **[H]** hypothesis, not yet tested.

## Corrections to my run-001 report

1. **Pauses do not cause curation.** In the report I said each pause triggered a curation; that was wrong. **[M]**
   - **What triggers it:** curation runs when the next model call's input does not fit its budget (27,648 tokens).
     That happened at step 7 or 8, just before the 8-step limit, so a pause followed each time.
2. **S9 did not "just start".** S8 ended at 14:09:51; S9 ran from 14:09:52 until I stopped it at about 15:45, so
   1 h 35 min, almost all of it in two curations. **[M]**
3. **S8 was shown the answer and still did not answer.** Two of S8's curated histories consisted of the conclusion
   alone. **[M]**
   - At 12:57: "The sequence of payment IDs in the register is not complete. Payment ID PAY-00601 is missing."
   - At 14:08: the same conclusion in other words.

   The condenser stated the conclusion in place of the evidence. The investigator then went on searching and
   reading. My report's account of S8 ("it never committed to an answer") is incomplete without this.

## 1. What one curation does

**[M] from code:**
1. **Trigger:** the harness assembles the next call. If its estimated tokens exceed the call's budget, it asks the
   curator (`harness.curate`).
   - **The estimate:** characters ÷ 4 × calibration (`units.approximate_tokens`).
   - **Revision check:** `curator.revision()` asks Ollama for the curator model's digest, which does not load the
     model.
2. **Selection** (`OllamaCurator.select`), at most `max_steps` (8) model calls.
   - **Input:** a system prompt, the question and the event-log tools (`list_events`, `search_events`,
     `read_event`, `submit_selection`).
   - **Loop:** each call is a `/api/chat` request with `think: true`; tool calls are run and their results appended.
   - **End:** at `submit_selection`. A reply without a tool call fails the curation ("replied without calling a
     tool").
3. **Retrieval:** the stored form of every selected event is joined, whole. That is JSON
   (`json.dumps(to_json(event))`), including tool results.
4. **Condensation:** only if the retrieved content exceeds the budget. One `/api/chat` request (`think: true`, no
   tools) is given the whole content and the budget. It is repeated on its own output while that still exceeds the
   budget, at most `max_steps` times.
5. **Afterwards:**
   - **Success:** the view is validated and recorded (`Curated`); the investigator's next call uses it.
   - **Failure:** `CurationFailed` is recorded and the call is compacted instead.

   The harness tries curation again at the next call that does not fit.
6. **Every curation starts again from the original log**, never from an earlier curation's output (module
   docstring; `event_log` leaves out the curator's records).

**Calls per curation:** 2–3 selection calls, plus 0–2 condensation calls in this run. **[M]**

## 2. Model and configuration

**[M]** from the `session_runs` snapshot and `settings.py`:

| | Investigator | Curator |
|---|---|---|
| Model | qwen3.6:35b-a3b (MoE, 35.5B total, about 3B active), Q4_K_M | gemma4:31b (dense, 30.7B), Q4_K_M |
| Configured by | profile `eval/profiles/qwen3.6-35b-a3b-32k.toml` | settings defaults (`YADA_CURATOR_*`) |
| `num_ctx` | 32,768 | **262,144** |
| `num_predict` | 4,096 | **24,000** (thinking included) |
| Thinking | on (model default) | `think: true` |
| Sampling | defaults | temperature 0.6, top_p 0.95, top_k 20, seed 0 |
| Timeout per call | 600 s | 3,600 s |
| Weights on GPU | 20.4 GiB, 42/42 layers | 17.8 GiB, 61/61 layers |
| KV cache | 0.4 GiB | **11.5 GiB** (10.9 + 0.6) |
| Ollama's predicted footprint | 21.5 GiB | **56.8 GiB** |

**Machine:** Apple M4 Max, 64 GiB. Ollama sees 48 GiB for Metal.

## 3. Measured throughput on this machine

From llama.cpp's timings in the Ollama log. **[M]**

| | Prefill (tokens/s) | Decode (tokens/s) |
|---|---|---|
| qwen3.6:35b-a3b | 700–1,330 (mostly about 1,000) | 56–92 (mostly 70–85) |
| gemma4:31b at prompts ≤ 6.5k | 121–170 | 13–18 |
| gemma4:31b at 30k | about 125 | 12–13 |
| gemma4:31b at 67k | 84 | 8.7 |
| gemma4:31b at 157k | **62** | **5.8** |

**What the numbers say:**
- On this machine the curator is about 8× slower to read input than the investigator, and about 5× slower to
  write output.
- Both rates fall as the prompt grows.

## 4. Where the time went

### The whole run

| | Seconds | Share |
|---|---|---|
| Run window (first chat 11:48:29 to stop 15:45:12) | 14,203 | 100% |
| **All curator requests** | **13,294** | **93.6%** |
| Investigator requests, tools, reloads, everything else | about 909 | 6.4% |

### Curator time by component

All curations, in seconds:

| Component | Seconds | Share of curator time |
|---|---|---|
| Condensation decode (output, thinking included) | 5,621 | 42% |
| Condensation prefill (reading the content) | 4,644 | 35%; 2,513 of it in one 157k-token call |
| Selection decode | 1,667 | 13% |
| Selection prefill | 316 | 2% |
| Curator model loads (12 × 9.8–13.3 s) | 137 | 1% |
| Aborted condensation at the stop (S9) | 909 | 7% |

**Swapping models costs little.** Reloading the investigator after each curation took 7.0–19.3 s per reload, about
170 s in all (inside the "everything else" above). Swapping both ways cost about 25 s per curation: about 300 s of
the 14,203 s, or 2%. **[M]**

### Each curation

Times in seconds; tokens are the curator's own count from the Ollama log. "Out" includes thinking.

| Session | At | Outcome | Selection: calls, prefill, decode | Condensation: in → out tokens, prefill, decode | Curator total |
|---|---|---|---|---|---|
| S5 | 12:11 | curated → 4,357 tokens | 3, 18, 89 | 30,443 → 10,989, 240, 829 | 1,190 |
| S7 | 12:26 | curated → 517 | 3, 17, 101 | 30,312 → 4,741, 243, 373 | 747 |
| S8 #1 | 12:39 | curated → 813 | 2, 16, 86 | 29,610 → 3,896, 237, 327 | 676 |
| S8 #2 | 12:57 | curated → **33** (the conclusion only) | 2, 26, 155 | 67,277 → 29, 800, 3 | 996 |
| S8 #3–#7 | 13:02–13:21 | **5 failures**: "replied without calling a tool" | 2–3 each, 30–42, 169–248 | – | 213–290 each, 1,243 in all |
| S8 #8 | 14:08 | curated → **21** (the conclusion only) | 2, 35, 110 | **156,729** → 730, **2,513**, 126 | **2,794** |
| S9 #1 | 14:48 | curated → 8,189 | 2, 14, 44 | 33,726 → **24,000 (cap)**, 278, 1,922 | 2,270 |
| S9 #2 | 15:30–15:45 | stopped during a second condensation | 3, 17, 66 | 37,929 → **24,000 (cap)**, 333, 2,041; then a second pass, aborted after 909 s | 3,378 |

The S8 #8 load (9.8 s) and condensation prefill are measured; the 156,729 is the prefill count llama.cpp reported.

### Each session

| Session | Wall clock (s) | Curator | Of which | Investigator and the rest |
|---|---|---|---|---|
| S5 | 1,288 | 1,190 (92%) | condensation decode 829, prefill 240 | about 98 (with a 16 s reload) |
| S7 | 882 | 747 (85%) | condensation decode 373, prefill 243 | about 135 |
| S8 | 6,140 | 5,709 (93%) | condensation prefill 3,550; selection decode 1,367; 5 failed curations 1,243 | about 431 (8 reloads, 108 s) |
| S9 (stopped) | about 5,720 | 5,648 (99%) | condensation decode 3,963 (two calls at the 24k cap) | about 70 |

S1–S4 and S6 never curated and took 22–52 s each.

## 5. Answers to the questions asked

**1. Sequence of operations:** see §1. **[M]**

**2. Model, configuration and window:** see §2. Notably, the curator runs with a 262,144-token window and a
24,000-token output limit, with thinking on. **[M]**

**3. Inference calls per curation:** 2–3 selection calls and 0–2 condensation calls. Across the run there were 12
curator episodes and 36 curator requests. **[M]**

**4. Token counts:**
- **Per curation:** in §4. **[M]**
- **Reasoning tokens:** YADA records input, output and cached counts per curation (`usage`), not per call, and does
  not separate thinking from output. Ollama does not count thinking separately either. **[M]**
- **What the outputs imply:** condensation outputs of 3,896–10,989 tokens produced histories of 517–4,357 tokens,
  and two reached the 24,000 cap. Most condensation output is therefore thinking; the share can't be measured with
  what is recorded. **[H]**

**5. Ollama's durations and counts:**
- **What YADA records:** neither path, curator or investigator, records `load_duration`, `prompt_eval_duration`,
  `eval_duration` or `total_duration` (none appear anywhere in `src/`). `prompt_eval_count` and `eval_count` are
  recorded only as sums per curation. **[M]**
- **What the log gives instead:**
  - prefill tokens and time (≈ `prompt_eval_count` and `prompt_eval_duration`);
  - decode tokens and time (≈ `eval_count` and `eval_duration`);
  - load time ("llama-server started in …", ≈ `load_duration`);
  - total request time.

**6. Does switching models unload and reload?** Yes, at every switch, in both directions. **[M]**
- **What happens:** Ollama logs "model predicted to exceed available memory, evicting" each time.
  - **Loading the curator:** predicted 56.8 GiB against 9.3–23.7 GiB available, `system_limited=true`.
  - **Loading the investigator:** predicted 21.5 GiB against 4.1–18.0 GiB available.
- **Count:** 12 loads of the curator and 12 of the investigator.
- **Side effect:** each reload starts with an empty prompt cache. The curator's `cached` counts are about 1,152 per
  curation, the shared system prompt reused only within that curation. The investigator's first call after each
  curation had `cached: 0`.
- **Cost:** about 25 s per curation, 2% of the run. Real, but not the bottleneck.

**7. Are verbose tool results, particularly DOCX XML, in the curator's input?** Yes, whole and JSON-encoded. **[M]**
- **Most of the bulk is not XML.** Most is `search_collection` results (Docling HTML table rows, up to 20 FEUs per
  part).

  | Curation | Selected content (characters) | `search_collection` | `read_document` (Word XML) |
  |---|---|---|---|
  | S5 | 62,842 | 61% | 22% |
  | S7 | 62,498 | 70% | 12% |
  | S8 #1 | 63,438 | 67% | 12% |
  | S8 #2 | 142,972 | 70% | 10% |
  | S8 #8 | 315,860 | 89% | 9% |
  | S9 #1 | 68,509 | 68% | 21% |
- **Identical repeated results are included each time** (S5: 16% of its content, the same Larchmont search three
  times).
- **The token estimate is short for this content:**
  - the harness estimated S8 #8 at 78,984 tokens (characters ÷ 4); Gemma's tokenizer counted 156,729, 2.0×;
  - S8 #2: 49,750 estimated, 67,277 counted;
  - S5: 24,439 estimated, about 30,000 counted.
- **Selection hardly reduces it.** The curator selected 16–39 events, nearly every tool result. It did this from
  listing previews; its selection prompts were 1.1k–6.6k tokens. Condensation then had to read everything.

**8. Do repeated curations process earlier content again?** Yes, by design: each curation starts from the original
log. **[M]**
- **S8's three successful curations each re-selected E1–E25**, and the condensation input grew: 29,610, then
  67,277, then 156,729 tokens.
- **Prefill slows as the input grows** (125, then 84, then 62 tokens/s), so cost grows faster than size.
- **The five failed curations each started again from scratch.** The harness re-attempted at every call that did
  not fit, about 4.5 minutes per attempt.

**9. Memory pressure or CPU fallback?**
- **No CPU fallback. [M]** Every load put all layers on Metal (61/61, 42/42, 5/5), and decode rates are steady
  within each model.
- **Memory is tight. [M]**
  - Ollama reports system free memory of 4.1–23.7 GiB at the evictions, and `system_limited=true` throughout.
  - At 11:46, with only the 0.6B embedding model loaded, only 20.9 GiB was free.
  - The YADA app was running against the real Library throughout (background task `bra0k7btx`).
  - `vm.swapusage` now shows 11.5 of 12 GiB swap used. Ollama's own `free_swap` reading is "0 B".
- **Whether paging slowed inference: unknown. [H]** No memory or swap figures were recorded during the run, so I
  can't tell. The one log line that might suggest otherwise is "disabling mmap … reason=metal_partial_offload". It
  sits beside full offload, which suggests the flag concerns mmap behaviour, not layer placement. **[H]**

## 6. What the evidence says about the bottleneck

**Measured:**
1. **The cost is the curator model's own inference, not swapping.**
   - Gemma 4 31B dense runs at 120–170 tokens/s prefill and 12–17 tokens/s decode here; the investigator at about
     1,000 and 80.
   - Curation is 94% of the run, of which 77% is condensation.
2. **Condensation reads everything and thinks at length.**
   - **Input:** each condensation takes the whole selected history: about 30k tokens at first, up to 157k later.
   - **Output:** it writes 4k–24k tokens, mostly thinking, to produce 21–8,189 tokens of history.
3. **Selection removes almost nothing**, so condensation always runs and always on nearly the whole log.
4. **Repeated curations get worse, not cheaper.** Each starts from the original log and its input grows with the
   turn.
5. **Failed selections cost minutes and are retried at every step.** Each failure ("replied without calling a
   tool") spent 2.6k–4k output tokens. The harness re-attempted at every subsequent call.
6. **The token estimate (characters ÷ 4) is up to 2× short** for HTML and JSON table content. Budgets and the
   decision to condense rest on it.

**Hypotheses, not yet tested:**
- **H1. Thinking dominates condensation decode.** Thinking off, or a thinking budget, would cut most of the 5,621 s.
  We can't verify this without recording the thinking text.
- **H2. The 262,144-token window costs time** beyond the eviction. It may also slow long prefills. Its 11.5 GiB of
  KV cache is what forces the eviction. Gemma at 262k against the same model at, say, 64k on the same prompt is
  untested.
- **H3. The model choice is most of the gap.** A dense 31B curator against a 3B-active investigator. A smaller or
  MoE curator, or the investigator's own model as curator, would avoid both the swap and the slow rates.
- **H4. Memory pressure from the concurrent app slowed things.** Untested: no memory or swap was recorded during
  the run.
- **H5. The condenser answering the question is a quality problem**, not only a time one (S8 #2 and #8). Condensing
  to a conclusion, without its evidence, may explain why S8 kept searching after being told the answer.

## 7. Missing instrumentation

| Missing | Where | Why it matters |
|---|---|---|
| Ollama's `total_duration`, `load_duration`, `prompt_eval_duration`, `eval_duration` per call | `curation._chat`, `providers/llm/ollama.py` (both discard them) | Time per call without the server log |
| Per-call records for the curator: messages, tool calls, thinking, content, counts, start time | `OllamaCurator` (only summed `usage` and two durations kept) | Why selections failed; what the curator read; the thinking share |
| Thinking length separate from output | both providers | H1 |
| The real tokenizer count of the condensation input before sending | `curate` (only ÷ 4 estimated) | Budget accuracy; cost forecasting |
| Model residency (`/api/ps`) and system memory/swap at each call | none | Evictions, memory pressure (H4) |
| Ollama server log preserved with the run | none (it lives outside the repo and rotates) | The only source of this analysis |
| Timestamps on curator steps, and on events in the session export (they exist only in the database) | the export (`run_benchmark.export`) | Wall-clock breakdown without the database |
