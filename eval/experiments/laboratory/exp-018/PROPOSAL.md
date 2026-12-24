# Experiment 018: Sol and Luna under Experiment 017's condition C, through our OpenAI API account

**Status (2026-12-24):** stages A and B are accepted, and the eight-session run is approved with the final
configuration below and the $25 ceiling. The implementation is committed as the run's baseline.

**On web-use classification** (the reviewers' clarification): the automated purposes are kept, but they are
provisional. Methodological research can name question-specific terms, so every web query is read in its context
(`analyse.py` writes `web-review.md`) before any conclusion is drawn.

**The reviewers' decisions (2026-12-24):**
- `gpt-6.2-sol` and `gpt-6-luna`, at `high` effort for both, subject to the API accepting it;
- the common bounds, 262,144 tokens and 16,384 output, with the context limit enforced before each request;
- a $25 run-level ceiling, recursive calls included;
- prices rechecked before execution;
- the answers pooled with Experiment 017's condition C answers for blind judging;
- condition C's instructions, tools and environment unchanged, with no added methodological guidance.

Production YADA is not changed. No model has been called. The one call made was a metadata request listing the
account's models, which costs no tokens.

## The request

- **Models:** Sol and Luna, through our OpenAI API account and credits.
- **The loop:** our own investigator loop (`laboratory/agent.py`), the same as Experiment 017's condition C.
- **Unchanged from condition C:** tools, instructions, environment and budgets.
- **Sessions:** the four questions (S10, S3, W3, C8) per model, eight sessions in all.
- **Examined beyond answer quality:**
  - investigation strategy and decomposition;
  - whether the web is used to find methods rather than answers;
  - recursive inference (`llm_query`);
  - evidence verification and the judgement that the work is complete;
  - time, tokens and cost.

## 1. Model identifiers available to the API account (checked today)

`GET /v1/models` with the account's key (`YADA_LLM_API_KEY` in `.env`; never printed or recorded) lists 95 models.
Among them:

| Family | Identifiers |
|---|---|
| **Sol** | `gpt-6.2-sol`, `gpt-6.1-sol`, `gpt-6-sol`, `gpt-5.6-sol` (plus `-healthcare` variants of 6.1 and 6.2) |
| **Luna** | `gpt-6-luna`, `gpt-5.6-luna` (plus `gpt-6-luna-healthcare`) |

**Proposed:** `gpt-6.2-sol` and `gpt-6-luna`, the current model of each family. Both already have YADA profiles
(`config/models/gpt-6.2-sol.toml`, `gpt-6-luna.toml`), used in benchmark run-006 (2026-11-26).

## 2. Reasoning effort and context window

**Reasoning effort.**
- YADA's Responses client accepts `none`, `minimal`, `low`, `medium`, `high`, `xhigh` and `max`. Which levels a model
  accepts varies.
- **What is verified:**
  - `gpt-6.2-sol` refuses `none` (2026-11-26) and ran run-006 at `high`;
  - `gpt-6-luna` ran run-006 at `none`;
  - `gpt-5.6-luna` ran at `high`.
- **What is not verified:** `gpt-6-luna` with reasoning on, over the Responses API. The probe in section 6 would
  check it.

| | Existing profile | Proposed for Experiment 018 |
|---|---|---|
| `gpt-6.2-sol` | `high` | `high` (unchanged) |
| `gpt-6-luna` | `none` (no reasoning) | **`high`.** Condition C's local models all reason (Ollama's thinking), and Luna at `none` would be the only investigator that does not. This is for you to decide. |

**Context window.**
- **Documented capacity:** 1,050,000 tokens of window and 128,000 of output for both models (OpenAI's model
  documentation, read 2026-11-26 and recorded in the profiles).
- **Proposal:** keep the evaluation's common bounds, which the existing profiles already use: a 262,144-token
  window and 16,384 output tokens per response. These are exactly qwen3.8-27b's bounds in Experiment 017.
- **Effect on the environment description:** it would state these limits, and the rendered text differs from
  condition C's only in the model's name. The full capacity would be a different condition.

## 3. Changes the investigator harness needs (laboratory only; production YADA unchanged)

The loop itself needs none: `investigate()` already takes any `yada.llm` client, including OpenAI Responses, and the
tools are unchanged:
- bash and python in the same Docker session;
- the persistent kernel;
- `web_search` and `web_read` through the same host-side broker, with Tavily.

What is Ollama-specific today:

1. **`llm_query` (`laboratory/llm_query.py`).**
   - **Today:** the broker posts to Ollama's `/api/chat`.
   - **Needed:** an OpenAI backend behind the same `Broker` interface. Each call goes to the same model with the same
     profile (effort, window, output limit), as one user message with no system prompt, no tools and no memory. Its
     tokens, cost and time are recorded, and the 3,600-second and 400-call limits are kept.
   - **Unchanged:** the Ollama path.
2. **Window parity.**
   - **The local behaviour:** Ollama runs with `truncate: false`, so a prompt over the window is refused, not
     shortened. OpenAI would accept the same prompt up to the model's real window, about four times larger.
   - **To keep the same budget,** the harness must refuse any root call or sub-call whose prompt exceeds 245,760
     tokens (the window less the output limit).
   - **Proposal:** count the prompt before sending, with OpenAI's input-token counting endpoint if it works for these
     models (the probe checks). Otherwise, check the reported input tokens after the reply and treat an over-budget
     reply as refused, which costs that one response.
3. **Context observability (`laboratory/context.py`).** The `verify()` replay against Ollama is skipped. Occupancy is
   computed from the reported usage, as it is already.
4. **The runner** (`exp-018/run.py`, reusing Experiment 017's `run_session` and its hooks).
   - **Removed:** the Ollama readiness wait, model unloading and the Ollama version record.
   - **Recorded instead:**
     - the requested identifier and the model snapshot each response names;
     - the request IDs;
     - a cost ledger, from each response's usage times a pinned price file.
5. **Profiles.** The lab uses its own copies of the two profiles (for example `laboratory/profiles/`), so that
   setting Luna's effort does not change `config/models/`, which production YADA reads.
6. **Rendering.** `render.py` renders the two models' environment descriptions and skill from their profiles, as in
   Experiment 017.
7. **Failures.**
   - **Transient API errors** (429, 5xx, timeouts) are retried by the existing client: the profile's `max_retries`,
     with `Retry-After` honoured.
   - **A session that still fails** falls under the existing harness-failure rule: it is recorded in `failures/` and
     tried at most twice.

Tests are added for each change: offline, with a fake transport and no API call.

## 4. Estimated expenditure

**Prices:** the pinned file `eval/corpus/benchmark/results/run-006-prices.json`. These are OpenAI's list prices read
on 2026-11-26, Standard tier, short context, in USD per million tokens. The file was noted as including one
promotional price, so the prices must be rechecked before the run.

| | Input | Cached input | Output (reasoning included) |
|---|---|---|---|
| `gpt-6.2-sol` | 2.00 | 0.10 | 10.00 |
| `gpt-6-luna` | 0.10 | 0.01 | 0.50 |

**Token basis:**
- Experiment 017's condition A and C sessions on the three working local models: per question, the input and output
  tokens of each session.
- Cache share: OpenAI's prompt cache reached 15–42% in run-006, below Ollama's near-total prefix reuse, so the
  estimate is given at 50% and at 0%.
- Cached input: Experiment 017's local sessions reused most of their prompt prefix.

| Question | Sol: typical (median) | Sol: high (largest session) | Sol: high, no cache | Luna: high, no cache |
|---|---|---|---|---|
| S10 | $0.39 | $0.57 | $0.94 | $0.05 |
| S3 | $0.04 | $0.06 | $0.10 | $0.01 |
| W3 | $1.92 | $3.67 | $6.81 | $0.34 |
| C8 | $0.05 | $0.19 | $0.33 | $0.02 |
| **Four sessions** | **≈ $2.40** | **≈ $4.50** | **≈ $8.20** | **≈ $0.42** |

**Eight sessions: about $2.50 typical, $5 high, $9 with no cache.**

**Recursive calls.** No condition A or C session in Experiment 017 called `llm_query`, so the figures above include
none. If a frontier model does use it:
- **One full pass over War and Peace** (about 800,000 tokens of text, in chunks) costs about $1.60 of input on Sol,
  plus about $1 of output for 100 chunk replies of 1,000 tokens. That is roughly **$3 per pass**, and about $0.10 on
  Luna.
- **S10 or S3 on the register** (about 60,000 tokens) costs a few cents per pass.

**The ceiling the budgets allow (not an estimate).** The theoretical maximum for one Sol session is:
- 100 root responses of 245,760 prompt tokens plus 16,384 output: **≈ $65**;
- plus 400 `llm_query` calls of the same size: **≈ $260**.

**Proposed safeguard:** a run-level spending ceiling, for example $25.
- The runner checks the ledger after every response and stops the run if the total passes it, recording the stop
  as such.
- Within a session, the budgets stay exactly as in Experiment 017. A per-session cost cap would be a budget
  condition C did not have.
- An OpenAI project budget alert is a second line of defence, but it is yours to set in the dashboard.

## 5. Differences from the local-model environment that cannot be removed

1. **Reasoning is not visible.** OpenAI returns reasoning summaries, which are often empty on gpt-6.2 (run-006).
   The full reasoning travels only as encrypted content, sent back within the session. Ollama returned the full
   thinking text, so any analysis of reasoning content will be thinner.
2. **Remote and unversioned.**
   - The identifier is fixed, but the snapshot behind it can change. Each response's reported model is recorded.
   - Generation is not reproducible.
   - Time includes the network and the provider's queues, so execution time is not comparable with the local
     models.
3. **Prompt caching differs.** OpenAI caches less than Ollama reuses, which affects cost, not behaviour.
4. **The window is held below the models' capacity** (262,144 of 1,050,000), deliberately, for parity. The
   instructions describe the bound the model actually has.
5. **Prior knowledge and contamination.** These models may know War and Peace, RFC 9110 and perhaps our public
   repository's ground truth. As in Experiment 017, this is recorded, not blocked.
6. **Data sent to OpenAI:**
   - the instructions;
   - all tool output (register rows, book and RFC text);
   - web results;
   - `llm_query` prompts.

   The provider sends `store: false`.

## 6. Measures

**Experiment 017's measures, unchanged:**
- outcome class;
- blind component scores, plus the hybrid rubric for W3 and C8;
- tools and Python reuse;
- `llm_query` sub-calls and decomposition coverage;
- evidence by reader;
- answer sources, including the web share;
- time and tokens.

**Added:**
- **Cost:** per session, per question and per sub-call.
- **Web use by purpose:** each query and page read is classified as method (for example "how auditors detect split
  purchases"), answer ("Prince Andrei oak meaning") or verification ("RFC 9110 418 text"). The classification is by
  rule, with every query listed for the reviewers.
- **Verification:** the steps that recheck a result before the answer, such as recomputing a total, re-reading a
  passage or cross-checking.
- **Completion judgement:** the response at which the model stopped, and what it had checked by then.

**Judging:** the same `judge.md`, rubric and ground truths, with two fresh-context judges per question.
- **Proposed:** the eight answers pooled with Experiment 017's condition C answers under new labels. Eight answers
  alone would be easy to tell apart.
- **Adjudication:** the Experiment 017 adjudications you are making now would apply to the pooled scores.

## 7. Steps, each needing your approval

1. **Build the changes in section 3,** with offline tests and the Docker-only smoke test. These make no API calls.
2. **A probe,** two or three tiny calls per model, under $0.05 in all. It would confirm:
   - each identifier and effort is accepted, including `gpt-6-luna` at `high`;
   - tool calling over Responses;
   - the token-counting endpoint;
   - the `llm_query` backend.
3. **The run:** eight sessions, sequential, question-first, Sol and Luna alternating within each question. No local
   model runs, but the Docker sessions do, so this would be on mains power as before.

## Decisions for you

1. **Models:** `gpt-6.2-sol` and `gpt-6-luna` (proposed), or another listed identifier.
2. **Effort:**
   - Sol: `high`, as its existing profile has it.
   - Luna: `high` (proposed, for parity with condition C's reasoning models), or `none`, as its existing profile has
     it.
3. **Window:** the common bounds, 262,144 tokens and 16,384 output (proposed), or the models' full capacity.
4. **Spending:** a run-level ceiling of $25 (proposed), or another figure. Also whether you will set an OpenAI
   project budget alert.
5. **Prices:** I recheck the list prices before the run and update the pinned file if they have changed.
6. **Blinding:** pooled with Experiment 017's condition C answers (proposed), or judged alone.
7. **Approval** to build, then for the probe, then for the run.

---

## Stage A: implemented and validated offline (2026-12-24)

### What was built

| File | What it is |
|---|---|
| `laboratory/openai_lab.py` (new) | **`GuardedResponsesLlm`:** production's Responses client, subclassed here, with the window enforced before each request.<br>- Each request is counted first through `POST /responses/input_tokens`, with exactly its input items (encrypted reasoning included), tools and reasoning setting.<br>- A prompt over 262,144 tokens is refused (`ContextWindowExceeded`) and nothing is sent.<br>- Otherwise the output limit is `min(16,384, window - prompt)`, so prompt and output never exceed the window, as with Ollama's `num_ctx`.<br>- If the count fails, an o200k estimate (+5% + 256 tokens) is used and recorded as an estimate.<br>- Every count is kept with the input tokens OpenAI then billed.<br><br>**`Ledger`:** each response charged at the pinned prices (cached input at the cached price, reasoning as output), appended to `ledger.jsonl`, which survives a resume. `check()` stops further requests once the total reaches the ceiling.<br>**`CostedLlm`:** checks the ceiling before each root call and charges each response.<br>**`OpenAiBroker`:** `llm_query` with the same model and profile, as one user message with no system prompt, tools or memory, and the same limits (3,600 s or the seconds left, 400 calls). The outcomes are `context_exceeded` (refused before sending), `spending_ceiling`, `timeout`, `budget_exhausted` and `model_error`, and each call's tokens, cost and snapshot are recorded. |
| `laboratory/llm_query.py` | A `QueryBroker` protocol, so the Python tool and the RLM loop accept either broker. `SubCall` gains four optional fields (`cached_input_tokens`, `reasoning_tokens`, `cost_usd`, `snapshot`), which stay empty for Ollama. The Ollama path is unchanged. |
| `laboratory/python_tool.py`, `laboratory/rlm/loop.py` | The broker annotation only: `Broker` becomes `QueryBroker`. |
| `laboratory/profiles/gpt-6.2-sol.toml`, `gpt-6-luna.toml` (new) | The laboratory's own profiles: copies of `config/models/`, which is not changed, with Luna at `high` (production's is `none`). The bounds are 262,144 and 16,384, with the timeout (600 s) and retries (2) at their defaults, as the local models had. |
| `exp-018/render.py`, `exp-018/rendered/` | Experiment 017's `render.py`, run unchanged for the two models. The output differs from qwen3.8-27b's texts only in the model's name (checked by `diff`). |
| `exp-018/run.py` | Reuses Experiment 017's `run_session` unchanged: the same loop, instructions, tools, Docker session, web broker, budgets and records. Plugged in are the OpenAI client, `OpenAiBroker`, the laboratory profiles and the rendered texts.<br>- Ollama's readiness wait and unloading are dropped, and its replay `verify` is replaced by "not applicable" (the window was enforced before each request).<br>- Each session adds `counts.json`, and `cost_usd` and `counted_by` in `done.json`; each run adds `ledger.jsonl` and `environment.json` (prices, profile digests, commit).<br>- The run stops at the ceiling (`--ceiling`, $25), and refuses to start until `prices.json` has `recheck_confirmed: true`.<br>- The plan: S10, S3, W3, C8, with Sol first for S10 and W3 and Luna first for S3 and C8. |
| `exp-018/prices.json` | The run-006 prices (2026-11-26), marked unconfirmed. |
| `exp-018/smoke.py` | The runner end to end in real image-003 sessions, with a scripted fake OpenAI and a fake web. |
| `laboratory/tests/test_openai_lab.py` (new) | 20 offline tests. |
| `.gitignore` | Experiment 018's raw run records, as for Experiment 017. |

### Test results

- **`laboratory/tests`: 181 passed,** including the 20 new tests:
  - each request is counted first with its exact input, tools and reasoning;
  - over the window, and exactly at it, the request is refused and nothing is sent;
  - the output limit is capped at window minus prompt, and a call's own lower limit is kept;
  - a failed count falls back to an overestimate, recorded, and without the fallback the call stops unsent;
  - an estimate over the window is refused too;
  - cost: cached input at the cached price, reasoning as output;
  - the ledger appends each charge and survives a new instance, and has per-session totals;
  - the ceiling: requests stop once it is reached, with at most one response's overshoot;
  - a model with no price is refused;
  - `llm_query`:
    - one user message, with no system prompt or tools, at `high` effort and the full output limit;
    - refused over the window before sending;
    - the seconds left are used when fewer than 3,600;
    - the call budget and the ceiling are enforced;
    - model errors and timeouts come back as errors, with nothing charged;
  - Ollama's sub-call records are unchanged apart from the new empty fields.
- **`exp-018/smoke.py` (Docker, no API): passed.** Two S3 sessions, one per model:
  - each got its own rendered condition C instructions (name, window, web line) and `high` effort;
  - search, read, then `python` with `llm_query` through `OpenAiBroker`, then the answer;
  - every root request and sub-call was counted before sending, 10 counts for 10 requests;
  - encrypted reasoning was sent back and counted in later requests;
  - counts, ledger, costs, snapshots and web records were all written;
  - **a prompt of 262,145 tokens:** refused, and the session ended `error: the prompt is 262145 tokens; ...`, with
    no request sent;
  - **a $3 ceiling with $2 responses:** the session ended with the ceiling error after $4 (one response over), the
    run stopped, and the next session was not started;
  - **the price gate:** the runner refused to start.
- **`exp-017/smoke.py`: passed.** The shared laboratory changes did not alter Experiment 017's runner.
- **ruff and format:** clean.
- **mypy:** the project's configured scope (`src`, `tests`) does not include the laboratory. Run strict on the new
  and changed modules (`openai_lab.py`, `llm_query.py`, `python_tool.py`, `test_openai_lab.py`, `exp-018/smoke.py`),
  it is clean. The experiment runners load Experiment 017's modules dynamically, which mypy cannot follow, the same
  as Experiment 017's own scripts. The one other strict error is in the vendored `rlm/loop.py`, and was there
  already.
- **Production YADA:** no file under `src/` or `config/` was changed. The `src/` modifications in the working tree
  are the earlier, uncommitted curation work.

### Remaining limitations (to settle in the probe, or to note in the report)

1. **The token count endpoint is unverified.** The guard assumes `POST /responses/input_tokens` returns
   `{"input_tokens": n}` for these models, with these items (encrypted reasoning included). The probe checks it.
   - **If it is unavailable,** the fallback estimate applies. It overestimates on purpose, so it could refuse a
     prompt that would have fitted, but only near the window: Experiment 017's largest prompt was 145,195 tokens.
   - **Cost and time:** whether the count is free is also to be confirmed. It adds one request per model call.
2. **The count and the bill can differ slightly.** Both are recorded (`counts.json`: `tokens` and
   `billed_input_tokens`). The guard acts on the count.
3. **A root prompt over the window is refused, which ends the session with an `error:` outcome.**
   - **Locally,** Ollama would have dropped the oldest part silently, and `verify` would have found it afterwards.
     It never happened in Experiment 017.
   - **Sub-calls** behave the same as locally: refused.
4. **The ceiling can be passed by one in-flight request.** The largest single Sol request is about $0.65 uncached.
5. **Untested against the real API:**
   - `gpt-6-luna` at `high`;
   - whether either model times out at 600 seconds on a long high-effort response. That timeout is the profile
     default, as the local models had, and it produced qwen3.8-27b's W3 error in Experiment 017.
6. **The prices are unconfirmed.** The runner will not start until `prices.json` is rechecked and
   `recheck_confirmed` is set.
7. **Experiment 017's module globals are patched.** `exp-018/run.py` points Experiment 017's committed runner at its
   own profiles and rendered texts by patching two module globals (`RENDERED`, `load_model_profile`), so that
   `run_session` is reused unchanged. This is documented and covered by the smoke test, but it depends on that file
   staying as committed.
8. **Not built yet:** Experiment 018's `analyse.py` and the pooled blinding. These are Experiment 017's scripts,
   extended for cost, web-purpose, verification and completion measures, and pooling with Experiment 017's condition
   C answers. They are needed after the run; the proposal is to build them before it.
9. **Tavily credits:** at most 240 for the run (8 sessions × 30). The account was at 7 of 1,000.

---

## Stage B: probes, prices and the analysis infrastructure (2026-12-24)

### Prices, rechecked

**Source:** https://developers.openai.com/api/docs/pricing and the two model pages, read 2026-12-24.

**Standard tier, short context, USD per million tokens. Unchanged from 2026-11-26.**

| | Input | Cached input | Output | Cache write (30 min / 12 h) | Long context (over 272K input) |
|---|---|---|---|---|---|
| `gpt-6.2-sol` | 2.00 | 0.10 | 10.00 | 2.50 / 5.00 | 4.00 / 0.20 / 15.00 |
| `gpt-6-luna` | 0.10 | 0.01 | 0.50 | 0.125 / 0.25 | 0.20 / 0.02 / 0.75 |

- **Long context never applies.** Its threshold is 272,000 input tokens, cached included, and every request in the
  experiment is under 262,144 by the guard.
- **Pinned** in `prices.json`, with the cache-write rates, and `recheck_confirmed: true`.
- **Not documented by OpenAI:** whether reasoning tokens are billed as output. The ledger charges them as output,
  which is the usual practice and the conservative choice.
- **Documented capacity, confirmed:** a 1,050,000-token window (922,000 input) and 128,000 output tokens for both
  models.

### The probes

Three probe scripts, 16 responses (the probe ledger), at a **total cost of $0.0164**, against the approved $0.05. The records are in
`probe/`: requests and responses with encrypted reasoning reduced to its length, and no key.

| Checked | gpt-6.2-sol | gpt-6-luna |
|---|---|---|
| **Model selection** (the `model` each response names) | `gpt-6.2-sol` | `gpt-6-luna` |
| **High effort** (the request's `reasoning.effort`, as the response reports it) | `high` accepted (`mode: standard`, `summary: detailed`) | `high` accepted |
| **Tool calling** (`bash`, then the result sent back and a final answer) | yes, correct arguments | yes |
| **The token count before the request** (`POST /responses/input_tokens`) | works: 8 recorded counts (80, 114, 13, 1,863, 1,910, 1,873, 1,873, 2,224), each exactly the input tokens then billed (a ninth, from the first Sol-only puzzle run, was in a record file the rerun overwrote; its ledger entry, 1,873 billed, remains) | works: 7 counts (80, 114, 13, 1,862, 1,928, 1,872, 2,228), each exactly the bill |
| **The count with condition C's real instructions and four tools** | 1,863 tokens, equal to the bill | 1,862, equal |
| **Encrypted reasoning sent back and counted** | yes: a 5,324-character reasoning item in the next request, accepted, count = bill (2,224) | yes: after a reasoned tool call, accepted, count = bill (2,228) |
| **`llm_query` through `OpenAiBroker`** | `pong`; 13 in, 5 out; counted first; cost and snapshot recorded | `pong`; the same |
| **Prompt caching** | the fixed prefix (condition C's instructions and tools) cached from the second request: 1,860 of 1,910 | 1,859 of 1,928 |

### API behaviour and limitations the probes found

1. **Cache writes are billed, and the client did not report them.**
   - **What happens:** each request's uncached input is written to the cache automatically and billed at the write
     rate, 1.25 times the input rate. Example: 1,860 of 1,863 tokens, reported under
     `input_tokens_details.cache_write_tokens`, in the 30-minute bucket.
   - **Fixed:** YADA's `Usage` does not carry these fields, so `GuardedResponsesLlm` now keeps each response's usage
     as reported (`last_usage`). The ledger charges cache writes at their retention's rate, and any write it cannot
     place at the highest listed rate. Each entry also keeps the usage as reported. Tests were added.
   - **Effect on the estimate:** it rises by about 20% (below).
2. **The API's default cache retention is 24 hours** (`prompt_cache_retention: "24h"` in every response). The price
   list gives no 24-hour write rate, and the probes' writes were all reported in the 30-minute bucket. The ledger
   would charge an unplaced write at the 12-hour rate.
3. **The models reason little at `high` on simple steps.**
   - Both models used **0 reasoning tokens** on trivial prompts and on a straightforward computing task: they
     called the tool directly, and no reasoning item was returned.
   - Only a task that needed thought produced reasoning: Sol 93–227 tokens, Luna 312–657.
   - So the reasoning summaries, which are visible to us, will be sparse. That matches run-006.
4. **Sol sometimes declines a tool it is offered.**
   - Twice it answered from its own reasoning instead of calling `bash` as asked.
   - Asked again, it replied "I can't call Bash for this", although `bash` was offered.
   - This is a behaviour to watch in the run (tool use is the investigation), not a harness fault.
5. **Parallel tool calls are on by default** (`parallel_tool_calls: true`). The loop already runs every call in a
   response, in order, as with the local models. A response with several calls counts as one of the 100.
6. **API settings the request does not set** (recorded; as they were in run-006):
   - `temperature: 1.0`, `top_p: 1.0`;
   - `text.verbosity: "medium"`;
   - `truncation: "disabled"`, so OpenAI never shortens a prompt itself; the guard keeps prompts within 262,144;
   - `service_tier: "default"`.
7. **Each count is one extra request,** about 0.5–1.3 seconds. Whether it is free is not documented. It cost
   nothing we could see, as the ledger charges only responses.

### Revised cost estimate (cache writes included)

The basis is the same as before: Experiment 017's condition A and C sessions on the three working local models.
Uncached input is now charged at the write rate.

| | Typical (50% cached) | High (50% cached) | High (none cached) |
|---|---|---|---|
| Sol, four sessions | $2.89 | $5.46 | $10.13 |
| Luna, four sessions | $0.15 | $0.28 | $0.51 |
| **Eight sessions** | **≈ $3.05** | **≈ $5.75** | **≈ $10.65** |

The $25 ceiling stands, recursive calls included. One full `llm_query` pass over War and Peace would add about
$3.50 on Sol.

### The analysis and blind-judging infrastructure (built and validated)

- **`indicators.py`** (new): the rules, fixed before the run.
  - **Web use by purpose:**
    - **answer discovery:** a search naming the question's own subject (topic terms per question, plus the
      register's supplier names for S3 and S10) before the documents had shown any of its evidence;
    - **verification:** the same kind of search after the documents had shown evidence, or one quoting text the
      documents had shown;
    - **method:** a search with no topic term that asks about technique (how to audit, detect, compute, parse or
      search);
    - **unclassified:** anything else, listed and never guessed.

    A page read inherits the purpose of the search result or page link that led to it. Links are re-extracted
    from the kept page body with the web broker's own extractor, so the harness is unchanged. Every call is
    listed with the inputs that decided it.
  - **Verification indicators:** check calls (assertions, recounts, cross-checks), checks the model announces,
    repeated commands, and the responses after the answer's evidence was complete.
  - **Completion judgement:** how and when the session ended, the last tool before the answer and whether it was a
    check, and the limitations the answer states.
- **`analyse.py`:** Experiment 017's measures unchanged, plus cost, tokens and counting from the ledger and
  `counts.json`, plus the above.
- **`blind.py`:** pooled packages, one per question, each with Experiment 018's 2 answers and Experiment 017's 4
  condition C answers, so 24 answers in all. They carry new random labels and nothing identifying.
  - **Judged afresh:** Experiment 017's answers, under the same judges.
  - **Unchanged:** Experiment 017's own scores.
  - **The key:** label to `017/<session>` or `018/<session>`, kept from the judges.
  - **The judges' brief:** Experiment 017's `judge.md`, rubric and ground truths, unchanged.
- **`score.py`:** unblinds and combines the two judges' scores per answer, by experiment, with agreement and every
  difference over 1 point flagged for adjudication.

**Validation:**
- **The classifier on the only real web calls recorded so far** (Experiment 017's condition C), by
  `analyse.py --validate`:
  - **W3, qwen3.8-27b:** three calls, all **verification**. Its two searches quoted Maude-translation sentences the
    documents had already shown (evidence first seen at response 3, searches at 33), and the page it read came from
    the first search's results.
  - **C8, qwen3.6-35b-a3b:** one call, **answer discovery**. "RFC 9110 status code 418" came at response 1,
    before any evidence was seen.
- **`test_indicators.py`:** 8 tests, one per rule:
  - answer discovery, and verification by evidence or by quotation;
  - method;
  - register names as topic terms;
  - unclassified;
  - inheritance by a page read through a result or a link;
  - verification and completion indicators.
- **`smoke.py`** (Docker, fake OpenAI and web) now also runs the whole analysis chain on the smoke sessions' real
  records:
  - `analyse.py`: cost, counts, web purposes (the scripted search "how to total payments to one supplier" is
    **method**, and its page inherits **method**), completion;
  - `blind.py`: pooled packages of 4, 6, 4 and 4 answers (S3 has the two smoke answers), with no model names;
  - `score.py`: on synthetic judgements, it unblinds every answer and flags the one planted disagreement.
- **A hazard found and removed:** with `prices.json` confirmed, the smoke test's price-gate check started the real
  runner as a subprocess.
  - **This time:** it stopped before any API call, because `TAVILY_API_KEY` was not set.
  - **The fix:** the gate is now a function (`require_rechecked_prices`), tested against temporary price files. The
    smoke test never starts the runner.
- **Totals:** 195 tests pass (`laboratory/tests`, with 26 in `test_openai_lab.py`, and `test_indicators.py`). Both
  smoke tests pass. ruff and format are clean, and strict mypy is clean on the new modules.

## Final experimental configuration (for approval)

| | |
|---|---|
| **Models** | `gpt-6.2-sol` and `gpt-6-luna`, OpenAI Responses API, our API account (`YADA_LLM_API_KEY`), Standard tier, `store: false` |
| **Reasoning** | `high` for both (accepted by the API; laboratory profiles in `laboratory/profiles/`), with summaries `auto` and encrypted reasoning carried within the session |
| **Bounds** | a 262,144-token window, enforced before each request by OpenAI's own count (refused if over, with no fallback needed in the probes); output `min(16,384, window − prompt)` per response; a 600 s per-response timeout and 2 retries (profile defaults, as for the local models) |
| **Condition C, unchanged** | Experiment 017's `run_session`, `investigate()`, `INSTRUCTIONS`, the rendered environment with the web line (differing from qwen3.8-27b's only in the name), the `persistent-python` skill, image `yada-laboratory:003` with the persistent kernel, `bash`, `python`, `llm_query` (same model and profile), and `web_search` and `web_read` (Tavily basic; 30 searches and 60 reads) |
| **Budgets** | 100 root responses; a 4-hour wall-clock limit; `llm_query` up to 3,600 s per call and 400 calls |
| **Questions and order** | S10, S3, W3, C8 (reused verbatim), one session per model per question, 8 in all, sequential: S10 Sol then Luna, S3 Luna then Sol, W3 Sol then Luna, C8 Luna then Sol |
| **Spending** | a $25 run-level ceiling, root and `llm_query` together, checked before every request; prices pinned in `prices.json` (rechecked 2026-12-24); estimate ≈ $3–6, at most ≈ $11 without caching |
| **Records** | per session: Experiment 017's records, plus `counts.json` and `cost_usd`; per run: `ledger.jsonl` and `environment.json` (prices, profile digests, commit); raw records gitignored |
| **Analysis and judging** | `analyse.py` (Experiment 017's measures, plus cost, web purpose, verification and completion); `blind.py`, the pooled packages (2 + 4 answers per question); two fresh-context judges per package with Experiment 017's `judge.md`; `score.py` |
| **Power** | the Docker sessions run locally, so the run would be on mains power; no local model runs |
| **Command** | `TAVILY_API_KEY="$(security find-generic-password -s yada-lab-tavily -w)" caffeinate -i uv run python eval/experiments/laboratory/exp-018/run.py --out runs/eval-001` |
| **Expected time** | the API is fast; most of the time is tool execution. Probably 1–3 hours, with W3 the longest |
