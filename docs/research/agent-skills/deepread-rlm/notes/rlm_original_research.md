# Recursive Language Models (RLM): original research, reference implementation and evidence

Retrieved 2026-12-22. Primary sources only: the arXiv paper (v1, v2, v3), the authors' blog post, the two official GitHub repositories, plus one independent replication. Community "skill" adaptations are out of scope here; another note covers them.

Verbatim copies of the key files (both repositories are MIT-licensed) are in `docs/research/agent-skills/deepread-rlm/sources/rlm-original/`:
- `rlm/`: alexzhang13/rlm at commit `11bca9a755ab7ec62fde89481ca118d3046cea56` (committed 2026-12-06). Files: LICENSE, README.md, docs_architecture.md, rlm_utils_prompts.py, rlm_core_rlm.py, rlm_utils_parsing.py, rlm_core_lm_handler.py, rlm_environments_base_env.py, rlm_environments_local_repl.py, rlm_environments_docker_repl.py.
- `rlm-minimal/`: alexzhang13/rlm-minimal at commit `973f8d4acf3af2c86dc170af91607bf8b0c4d0ea` (committed 2026-01-07). Files: LICENSE, README.md, main.py, rlm_utils_prompts.py, rlm_rlm_repl.py, rlm_repl.py, rlm_utils_utils.py.
- Each file starts with one header line giving its raw.githubusercontent.com URL, the commit SHA, the retrieval date and the licence. Repository paths are flattened, so `rlm/utils/prompts.py` is saved as `rlm_utils_prompts.py`.
- The paper PDF was not copied.

---

## 1. Origin, authors, versions and venues

### Takeaway
Alex L. Zhang (first author) and Omar Khattab, both at MIT CSAIL, proposed RLM in a blog post on 15 October 2025. The arXiv paper followed on 31 December 2025, with Tim Kraska added as an author. There are three arXiv versions: v1 (2025-12-31), v2 (2026-01-28) and v3 (2026-05-11). The paper was accepted as a NeurIPS 2026 poster.

### Cited Findings
- The blog post "Recursive Language Models" by Alex Zhang and Omar Khattab (MIT CSAIL) is dated 15 October 2025. It is at https://alexzhang13.github.io/blog/2025/rlm/ — [Blog](https://alexzhang13.github.io/blog/2025/rlm/)
- The paper is arXiv:2512.24601, "Recursive Language Models", by Alex L. Zhang, Tim Kraska and Omar Khattab. Its subjects are cs.AI and cs.CL, its DOI is 10.48550/arXiv.2512.24601, and its comment line reads "9 pages, 43 with Appendix" — [arXiv abs](https://arxiv.org/abs/2512.24601)
- Version history: v1 Wed 31 Dec 2025 03:43:41 UTC (7,933 KB); v2 Wed 28 Jan 2026 18:59:39 UTC (7,976 KB); v3 Mon 11 May 2026 15:26:31 UTC (10,181 KB) — [arXiv abs](https://arxiv.org/abs/2512.24601)
- The v2 abstract adds the post-trained RLM-Qwen3-8B, reported as beating Qwen3-8B by 28.3% on average and approaching vanilla GPT-5 on three tasks — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2); [arXiv abs](https://arxiv.org/abs/2512.24601)
- The v3 abstract adds median GPT-5 RLM gains of 26% over compaction, 130% over CodeAct with sub-calls and 13% over Claude Code — [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)
- There are NeurIPS 2026 poster pages. The repository's BibTeX entry cites "The Fortieth Annual Conference on Neural Information Processing Systems" with OpenReview id ColZtoh6As — [NeurIPS poster](https://neurips.cc/virtual/2026/poster/154541); [rlm README](https://github.com/alexzhang13/rlm)
- The README says the repository "is maintained by the authors of the paper from the MIT OASYS lab" — [rlm README](https://github.com/alexzhang13/rlm)
- The blog cites a CodeAct-style harness as a lineage: the README argues for a CodeAct-style harness and for moving away from JSON tool-calling for sub-agents and tools — [rlm README](https://github.com/alexzhang13/rlm)

### Inferences
- Read the evidence in layers. The blog (Oct 2025) holds early GPT-5/GPT-5-mini experiments. v1/v2 hold the main four-benchmark table and the Qwen3-8B fine-tune. v3 (the NeurIPS-era version) adds depth 0–3 results, a Claude Code baseline, LongCoT-mini and MRCRv2.

### Gaps
- I did not open the OpenReview page, so reviewer comments are not covered. I did not diff v1 against v2 in detail; the v2 abstract's addition of RLM-Qwen3-8B is the visible change. Author affiliations are not shown on the arXiv abs page. MIT CSAIL comes from the blog and from search summaries.

---

## 2. Methodology as described in the paper and blog

### Takeaway
An RLM is meant as a drop-in replacement for `llm.completion(prompt)`. The long prompt is not placed in the root model's context window. Instead it is loaded as a variable (`context`) in a persistent Python REPL. The root model writes code, turn by turn, to peek at, slice, regex-search and chunk that variable. From inside the code it calls sub-LMs (`llm_query`) over pieces of the context, keeps intermediate results in variables, and finally returns an answer. The main experiments use recursion depth 1: the root can call plain LMs but not other RLMs. Deeper recursion first appears in v3.

### Cited Findings
- **Core mechanism.** The prompt P is stored as a string variable `context` in a persistent REPL. The root LLM sees only constant-size metadata (length, a short prefix, access instructions). Each REPL output is fed back only as a truncated prefix plus its length, and intermediate results live in REPL variables — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2); [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)
- **Sub-calls.** Code in the REPL can call `llm_query` programmatically, including inside loops. The paper frames this as enabling roughly Ω(|P|) or Ω(|P|²) semantic work over the input — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2)
- **Three stated design choices** distinguish RLM from a weaker scaffold (the paper's "Algorithm 2"): the prompt is symbolic rather than in the window; output can be built up in variables rather than generated autoregressively; and sub-calls are issued from code rather than one by one as tool calls — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2)
- **Termination.** The model signals completion with `FINAL(answer)` or with `FINAL_VAR(variable_name)`, which returns a REPL variable. The paper itself calls telling a final answer apart from a thought brittle — [arXiv HTML v3](https://arxiv.org/html/2512.24601v3); [Blog](https://alexzhang13.github.io/blog/2025/rlm/)
- **Depth.** The blog and v1/v2 use depth 1 only: the root (depth 0) can call LMs, not RLMs. v3 evaluates depths 0–3, where depth 0 means no sub-calls, depth 1 means sub-LLM calls and depth >1 means sub-RLM calls. Depth 1 stays the default — [Blog](https://alexzhang13.github.io/blog/2025/rlm/); [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)
- **Context-centric decomposition.** The blog says the LM, not the developer, should choose how to split the input. RLMs are framed as "neither agents nor simple summarization" — [Blog](https://alexzhang13.github.io/blog/2025/rlm/)
- **Motivation: context rot.** The blog cites Anthropic's definition (recall falls as tokens in the window increase) and says this doesn't fully capture the phenomenon. It notes that needle-in-a-haystack benchmarks such as RULER show 90%+ scores for frontier models, so context rot is hard to benchmark. Its hypothesis is that very long sequences are out of distribution for training — [Blog](https://alexzhang13.github.io/blog/2025/rlm/)
- **Task complexity framing.** The benchmarks are ordered by how the information needed grows with input length: S-NIAH needs O(1) information; OOLONG needs nearly all entries (linear); OOLONG-Pairs needs pairs of entries (quadratic) — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2)
- **Stated bets.** RLM capability should track base-model improvements, so a model that handles 10M tokens might let an RLM handle 100M. RLMs could become a new axis of inference-time scaling, after chain-of-thought and ReAct. Training native RLMs is proposed as a scaling direction. The author also writes that he personally has "no idea what will work in the end" — [Blog](https://alexzhang13.github.io/blog/2025/rlm/); [arXiv HTML v2](https://arxiv.org/html/2512.24601v2)
- **Emergent strategies seen in trajectories:**
  - regex and keyword filtering of the context (for example searching for "festival" or "La Union");
  - uniform chunking by newline for contexts of 1000+ lines;
  - line-by-line sub-calls on OOLONG (Qwen3-Coder);
  - storing sub-call outputs in variables and stitching them into long outputs (OOLONG-Pairs).

  — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2)
- The blog also describes LoCoDiff, where RLMs sometimes solved long git-diff tracking by processing the diffs programmatically. This is anecdotal, not a benchmark — [Blog](https://alexzhang13.github.io/blog/2025/rlm/)

### Inferences
- In the paper's sense, the method is two things: (1) **offloading the input** so that it is addressed by code rather than read into the window; and (2) **programmatic fan-out** of cheap sub-LM calls over chunks, with results aggregated in code. The v2/v3 ablation separates these two (see §6).
- The "recursion" in the main results is shallow: one level of plain sub-LM calls. The name reflects the design intent more than the configuration that was evaluated.

### Gaps
- Two descriptions of what returns to the root's history disagree. The paper says only a prefix and the length of the REPL output; the current code feeds back up to 20,000 characters per block (see §4). I could not confirm the exact truncation used in the paper's experiments.
- The iteration cap used in the main experiments is not stated in the parts I could read. Only the 20-iteration cap for fine-tuning and MRCRv2 RL is stated.

---

## 3. The actual prompts (reference implementation and paper)

### Takeaway
Three prompt generations exist, and the official repository has moved away from the paper's protocol:
- **(a)** The paper and `rlm-minimal` use a long, example-heavy system prompt with `context`, `llm_query` and `print()`, and end with `FINAL(...)` / `FINAL_VAR(...)` written in prose.
- **(b)** The current `rlm` main branch uses a short "You are a Recursive Language Model" prompt plus an on-by-default "orchestrator" addendum. Completion is signalled by setting `answer["ready"] = True` inside the REPL.
- **(c)** The paper's appendix holds model-specific variants: a GPT-5 base prompt, a Qwen3-Coder addition warning against excessive sub-calls, a Qwen3-8B variant for a ~32K window, and a depth>1 variant that adds `rlm_query`.

Sub-LMs get no system prompt. They receive only the prompt string the root's code builds.

### Cited Findings
**Paper-era prompt** (`rlm-minimal/rlm/utils/prompts.py`, `REPL_SYSTEM_PROMPT`; saved copy `sources/rlm-original/rlm-minimal/rlm_utils_prompts.py`) — [rlm-minimal prompts.py](https://raw.githubusercontent.com/alexzhang13/rlm-minimal/973f8d4acf3af2c86dc170af91607bf8b0c4d0ea/rlm/utils/prompts.py)
- It opens by saying the model can analyse the context in a REPL "that can recursively query sub-LLMs", which it is "strongly encouraged to use as much as possible".
- It lists three things the REPL provides: a `context` variable, an `llm_query` function (sub-LLM "can handle around 500K chars"), and `print()`.
- It warns that the model will see only "truncated outputs" and should use `llm_query` on variables to analyse semantics.
- It instructs: "Make sure to explicitly look through the entire context in REPL". It suggests a strategy of chunking, calling `llm_query` per chunk, saving results to buffers, then a final `llm_query` over the buffers. It encourages large sub-calls, for example "feed 10 documents per sub-LLM query".
- Code goes in ```` ```repl ```` fenced blocks. The examples include a magic-number chunk search and splitting on Markdown headers with `re.split`.
- Final answer: "you MUST provide a final answer inside a FINAL function". The two options are `FINAL(...)` or `FINAL_VAR(variable_name)`, given "NOT in code".
- Per-turn user prompt: think step by step about using the REPL to answer the original query; the history before is the previous REPL interactions; "Your next action:". On iteration 0 a safeguard adds that the model has not yet seen its context and should not answer yet. When iterations run out, a final user message asks it to "provide a final answer" from what it has.

**Current default prompt** (`rlm/rlm/utils/prompts.py`; saved copy `sources/rlm-original/rlm/rlm_utils_prompts.py`) — [rlm prompts.py](https://raw.githubusercontent.com/alexzhang13/rlm/11bca9a755ab7ec62fde89481ca118d3046cea56/rlm/utils/prompts.py)
- `RLM_SYSTEM_PROMPT` begins "You are a Recursive Language Model (RLM)". It lists these REPL tools:
  - `context`;
  - `llm_query` (sub-LLM window ≈500K chars);
  - `llm_query_batched`;
  - `rlm_query(instruction, context)` (a child RLM with its own REPL);
  - `rlm_query_batched`;
  - `SHOW_VARS()`;
  - an `answer` dict, initialised to `{"content": "", "ready": False}`.
- It warns that REPL outputs "over ~20K characters are truncated". It also says the REPL "is NOT a Jupyter cell": only `print` output is shown, so inspections must be wrapped in `print(...)`.
- Strategy: "start by probing your context". Then "Plan in prose, then execute one ```repl``` block every turn". Do not set ready on turn 1 without inspecting `context`.
- `ORCHESTRATOR_ADDENDUM` is appended by default (`orchestrator=True`):
  - "act as an orchestrator, not a solver";
  - after probing, plan the decomposition and sketch the sequence of turns before executing;
  - print a small sample after each step and verify it;
  - if turns are running out, submit the best inference;
  - "Your own context window is small": push long-context reading, summarising and verifying into `llm_query`;
  - conversely, if a regex or keyword search would pin the answer, read it directly;
  - per-prompt capacity is about 100K characters; batch fan-out is about 20 prompts per batch;
  - "Tiny-prompt mega-batches … are the anti-pattern";
  - if the work exceeds both budgets, filter in Python first or stage a coarse pass, then a targeted pass;
  - "Reserve your own tokens for high-level decisions".
- The first user message carries metadata: the context type and total characters, plus "Each sub-LLM call can handle roughly ~100k tokens". It is prefixed with "Answer the following: {root_prompt}" when a root prompt is given. Note the inconsistency: the system prompt says ≈500K chars, the addendum says ~100K chars and the metadata says ~100k tokens.
- Each turn's user prompt is `"Turn {i}/{max}:"`. Turn 1 carries the same "Look at the context first" safeguard.
- The file keeps the older long prompt as `RLM_SYSTEM_PROMPT_OLD`, marked "DEPRECATED: not used anywhere". It adds `llm_query_batched`, `rlm_query` and the `answer` dict, with worked examples: iterative book reading with a running buffer, batched chunk Q&A and then aggregation, and branching on an `rlm_query` result.

**Paper appendix variants** (v3, partly truncated and base64-encoded in the HTML) — [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)
- **GPT-5 base REPL prompt.** It has placeholders for context type, total length and chunk lengths. Its examples peek at the first 10,000 characters and use regex plus buffers. Answers end with FINAL / FINAL_VAR.
- **Qwen3-Coder-480B addition.** It asks the model to be "very careful" with `llm_query` because of runtime cost, aiming for about 200k characters per call. Its example splits 1,000 lines into chunks of 5, giving 200 calls. The paper says this one-line warning is the only prompt difference from GPT-5, and that without it Qwen made sub-calls on everything — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2)
- **Qwen3-8B variant (for a ~32K-token window).**
  - It warns that both the root and the sub-LLMs have about 32K tokens;
  - it peeks at `context[:1000]` instead of 10,000 characters;
  - it recommends batches of 50–100 lines;
  - it forbids FINAL tags inside code;
  - it is internally inconsistent about sub-LLM capacity, giving about 100k characters in one place and about 24k in another.
  - The paper says the prompts were written for GPT-5 and then adapted.
- **Depth>1 variant.** It adds `rlm_query(context, query)`, described as slower and costlier but more powerful, falling back to `llm_query` at the depth limit.
- **CodeAct+BM25 baseline prompt.** A THINK/ACT loop whose actions are Python or `SEARCH(query)`, ending with `ANSWER: [answer]`.

**Sub-LM prompts**
- In `rlm-minimal`, `Sub_RLM.completion` sends the prompt string directly to the OpenAI client (timeout 300 s), with no system prompt — [rlm-minimal repl.py](https://raw.githubusercontent.com/alexzhang13/rlm-minimal/973f8d4acf3af2c86dc170af91607bf8b0c4d0ea/rlm/repl.py)
- In `rlm`, `llm_query` sends an `LMRequest(prompt, model, depth)` to the host LM handler. At the depth limit, `rlm_query` sends `"{instruction}\n\nContext:\n{payload}"` (`format_rlm_query`) as a plain completion. A child RLM reuses the parent's system prompt and receives the instruction in its messages and the data as its own `context` — [rlm local_repl.py](https://raw.githubusercontent.com/alexzhang13/rlm/11bca9a755ab7ec62fde89481ca118d3046cea56/rlm/environments/local_repl.py); [rlm prompts.py](https://raw.githubusercontent.com/alexzhang13/rlm/11bca9a755ab7ec62fde89481ca118d3046cea56/rlm/utils/prompts.py); [rlm README](https://github.com/alexzhang13/rlm)

### Inferences
- The prompts carry a lot of the method's weight. v3 reports that in-context decomposition examples in the system prompt strongly affect OOLONG results, and that decomposition hints raise LongCoT-mini from 50.6 to 65.6. The newer orchestrator addendum reads like a list of lessons learned (avoid mega-batches, verify, submit before running out of turns), but I found no published evaluation of it.
- Moving from FINAL tags to `answer["ready"]` directly addresses the failure mode the paper names: answers in prose being confused with thoughts.

### Gaps
- The appendix prompts in the HTML are base64-encoded and truncated, so I could not obtain the paper's exact per-model prompt text. Use the rlm-minimal prompt as the closest public stand-in. I found no published evaluation of the orchestrator addendum or of the `answer`-dict protocol.

---

## 4. Reference implementations

### Takeaway
There are two official MIT-licensed Python repositories by Alex Zhang:
- **rlm-minimal** (created 2025-10-16; last push 2026-01-07; 875 stars): a gist-like, OpenAI-only implementation with `exec`, depth 1 and the paper-era prompt.
- **rlm** (created 2025-12-20; last push 2026-12-06; 5,837 stars when checked on 2026-12-22): an actively maintained library, also published on PyPI as `rlms`. It offers pluggable backends, seven REPL environments including Docker, recursion depth beyond 1, budget, timeout, token and error limits, compaction, persistent multi-turn sessions, a trajectory visualiser and an RL training harness.

### Cited Findings
- **Repository metadata** from the GitHub API on 2026-12-22. Both licences are MIT; the LICENSE file in rlm reads "Copyright (c) 2026 Alex Zhang". rlm's description is "General plug-and-play inference library for Recursive Language Models (RLMs), supporting various sandboxes". rlm-minimal's description is "Super basic implementation (gist-like) of RLMs with REPL environments". Neither is archived — [github.com/alexzhang13/rlm](https://github.com/alexzhang13/rlm); [github.com/alexzhang13/rlm-minimal](https://github.com/alexzhang13/rlm-minimal)
- **rlm-minimal loop** (`rlm/rlm_repl.py`, class `RLM_REPL`):
  - defaults: `model="gpt-5"`, `recursive_model="gpt-5"`, `max_iterations=20`; `depth` is "Unused in this version";
  - each iteration calls the root LM with history plus the next-action prompt, extracts ```` ```repl ```` blocks, runs them in `REPLEnv` and appends the results, then checks the response for a final answer;
  - after the iteration cap, it asks once more for a final answer;
  - `cost_summary` raises NotImplementedError.

  — [rlm_repl.py](https://raw.githubusercontent.com/alexzhang13/rlm-minimal/973f8d4acf3af2c86dc170af91607bf8b0c4d0ea/rlm/rlm_repl.py)
- **rlm-minimal REPL and parsing.** `REPLEnv` is `exec`-based with restricted globals, and injects `llm_query` and `FINAL_VAR`. Final answers are found by regexes `^\s*FINAL_VAR\((.*?)\)` and `^\s*FINAL\((.*?)\)`, which must sit at the start of a line — [repl.py](https://raw.githubusercontent.com/alexzhang13/rlm-minimal/973f8d4acf3af2c86dc170af91607bf8b0c4d0ea/rlm/repl.py); [utils.py](https://raw.githubusercontent.com/alexzhang13/rlm-minimal/973f8d4acf3af2c86dc170af91607bf8b0c4d0ea/rlm/utils/utils.py)
- **rlm-minimal README.** It implements only depth=1 sub-calls, "Like the blogpost". It leaves out logging, cost tracking and the prompting and REPL details of the original experiments. Its `main.py` is a NIAH example: a number hidden in about 1M lines of random words — [rlm-minimal README](https://github.com/alexzhang13/rlm-minimal)
- **rlm constructor** (`rlm/core/rlm.py`):
  - backend, environment and depth: `backend="openai"`, `environment="local"`, `max_depth=1`;
  - limits: `max_iterations=30`, plus `max_budget` (USD), `max_timeout`, `max_tokens`, `max_errors`;
  - prompts and tools: `custom_system_prompt`, `custom_tools`, `custom_sub_tools`, `orchestrator=True`;
  - sessions and memory: `persistent`, `compaction` (threshold 0.85 of the context limit);
  - sub-models and concurrency: `other_backends` (one extra backend, used for leaf calls), `max_concurrent_subcalls=4`, `sampling_args`, `sub_sampling_args`;
  - streaming: `stream`;
  - `experimental_spec_ptc`.

  — [rlm core/rlm.py](https://raw.githubusercontent.com/alexzhang13/rlm/11bca9a755ab7ec62fde89481ca118d3046cea56/rlm/core/rlm.py)
- **rlm loop** (`RLM.completion`):
  - If `depth >= max_depth`, it falls back to a plain LM completion.
  - Otherwise it builds the system and metadata messages. Each iteration it appends the `Turn i/N` user prompt, runs `_completion_turn` (LM response, then execution of the code blocks), checks the limits, and stops when any block's `REPLResult.final_answer` is set (that is, `answer["ready"]`). If not stopped, it appends the formatted iteration.
  - After `max_iterations` it calls `_default_answer`, which asks for a final answer from the history.
  - `_subcall` spawns a child RLM at `depth+1`, or makes a plain completion (through `other_backends` if set) when `next_depth >= max_depth`.

  — [rlm core/rlm.py](https://raw.githubusercontent.com/alexzhang13/rlm/11bca9a755ab7ec62fde89481ca118d3046cea56/rlm/core/rlm.py)
- **History format** (`rlm/utils/parsing.py`, `format_iteration`). Each turn adds one assistant message (the model's response, with its code) and one user message concatenating the REPL outputs. Each output is cut at `max_character_length=20000` characters with a "... + [N chars...]" marker, and a list of REPL variable names is appended — [rlm parsing.py](https://raw.githubusercontent.com/alexzhang13/rlm/11bca9a755ab7ec62fde89481ca118d3046cea56/rlm/utils/parsing.py)
- **Environments.** `local` (default; in-process `exec`), `ipython`, `docker`, `modal`, `prime`, `daytona` and `e2b`. The README says non-isolated environments are "pretty reasonable for some local low-risk tasks" but problematic with malicious inputs, and that `local` "should not be used for production settings" — [rlm README](https://github.com/alexzhang13/rlm)
- **LocalREPL is not a sandbox.** `_SAFE_BUILTINS` sets `eval`, `exec` and `input` to None but keeps `__import__` and `open`, and code runs through `exec(code, combined, combined)` — [rlm local_repl.py](https://raw.githubusercontent.com/alexzhang13/rlm/11bca9a755ab7ec62fde89481ca118d3046cea56/rlm/environments/local_repl.py)
- **DockerREPL.** It runs code in a container (default image `python:3.11-slim`; it needs `dill` and `requests`). A host-side HTTP proxy (`LLMProxyHandler`) lets code in the container call `llm_query`, `rlm_query` and `SHOW_VARS`, and set `answer`. Recursive sub-RLMs are spawned on the host. The container therefore needs a network route to the host proxy — [rlm docker_repl.py](https://raw.githubusercontent.com/alexzhang13/rlm/11bca9a755ab7ec62fde89481ca118d3046cea56/rlm/environments/docker_repl.py); [rlm README](https://github.com/alexzhang13/rlm)
- **Providers.** OpenAI, Anthropic, Azure OpenAI, Gemini and Portkey client files; the README also mentions OpenRouter. For local models it recommends vLLM through the OpenAI-compatible client — [rlm README](https://github.com/alexzhang13/rlm); [repo tree](https://github.com/alexzhang13/rlm/tree/main/rlm/clients)
- **Training.** `training/` exposes `rlm.RLM` as a `verifiers` Environment for `prime-rl`, using subprocess-isolated local REPL execution. It includes an OOLONG example environment and a `rlm-qwen3-30b-example.toml` config — [rlm README](https://github.com/alexzhang13/rlm); [repo tree](https://github.com/alexzhang13/rlm/tree/main/training)
- **Packaging.** `pip install rlms` requires Python 3.11+ — [rlm README](https://github.com/alexzhang13/rlm); [PyPI rlms](https://pypi.org/project/rlms/)

### Inferences
- What the code implements has drifted from the paper:
  - the termination protocol (FINAL tags → `answer` dict);
  - the default prompt (long and example-heavy → short, plus the orchestrator addendum);
  - feedback truncation (the paper says a prefix plus length; the code feeds back up to 20K characters per block);
  - the iteration default (20 in rlm-minimal → 30 in rlm);
  - new tools (`llm_query_batched`, `rlm_query`).
- Paper numbers should not be assumed to reproduce with current `main`. The rlm-minimal README says plainly that it is not the experiment code.
- The repository's `max_depth=1` corresponds to the paper's "depth=1": the root has a REPL, and sub-calls are plain LMs.

### Gaps
- The exact code used for the paper's experiments is not public as such. rlm-minimal is described as a simplified rewrite. I did not read `lm_handler.py`, `comms_utils.py` or the client files in detail, nor `docs/architecture.md` (it is saved locally). I did not verify the PyPI release history.

---

## 5. Dependencies and requirements

### Takeaway
RLM assumes a root model that writes correct Python reliably over many turns and follows a strict output protocol; small models without coding skill score near zero. It also needs a code-execution environment with an LM-call bridge, and many sub-LM calls, which in the paper were blocking and sequential. Cost is competitive at the median but heavy-tailed, and latency runs from seconds to many minutes.

### Cited Findings
- **Model capability.** Base Qwen3-8B as an RLM scored low (OOLONG 24.0, BrowseComp+ 2.0), and the paper notes that small models without coding skill struggled. Qwen3-Coder produced more syntax errors than GPT-5, which hurt deeper recursion — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2); [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)
- **Context length assumptions.** The GPT-5 prompts assume a 272K-token root window and sub-LLMs of about 500K characters. The Qwen3-8B prompt had to be rewritten for about 32K tokens, with smaller peeks and chunks — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2); [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)
- **Thinking models** sometimes ran out of output tokens — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2)
- **Latency.** Seconds to several minutes, depending on the partitioning strategy. Sub-LM calls are blocking and use no prefix caching. Iteration limits bound "thinking time", but there is no strong guarantee on cost or runtime — [Blog](https://alexzhang13.github.io/blog/2025/rlm/)
- **Cost.** The median RLM run is cheaper than the median base run, but the mean is higher because of outlier trajectories. RLM(GPT-5, depth 1) averaged $0.99 on BrowseComp+ (1K docs), against an estimated $1.50–$2.75 for GPT-5-mini to ingest the same input — [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)
- **Sandboxing and network.** The default is in-process `exec`. Isolated options include Docker or cloud sandboxes (Modal, Prime, Daytona, E2B). Sub-calls from isolated environments go back to the host process — through an HTTP proxy in the Docker case. Model calls use provider APIs or a vLLM OpenAI-compatible endpoint — [rlm README](https://github.com/alexzhang13/rlm); [rlm docker_repl.py](https://raw.githubusercontent.com/alexzhang13/rlm/11bca9a755ab7ec62fde89481ca118d3046cea56/rlm/environments/docker_repl.py)
- **Training compute** for RLM-Qwen3-8B: 48 H100-hours (300 steps, batch size 64, prime-rl) — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2)

### Inferences
- The REPL itself is cheap. The expensive and capability-dependent part is the number and quality of sub-LM calls, and the root model's discipline over many turns.

### Gaps
- I could not read the v3 appendix runtime figures (truncated); no wall-clock numbers for the main table were found.

---

## 6. Evidence: benchmarks, models, baselines, results and ablations

### Takeaway
With GPT-5 as root and GPT-5-mini for sub-calls, RLM beats the base model, compaction (summary agent) and CodeAct baselines on four long-context tasks, with the largest gains on information-dense tasks (OOLONG-Pairs: 0.1 → 58.0). The REPL alone (no sub-calls) captures most of the gain on retrieval-like tasks. For Qwen3-Coder-480B, the no-sub-call variant is sometimes better than full RLM. One small independent replication confirms the depth-1 gain for a model weak at long context, but finds RLM hurts simple retrieval and capable long-context models, and that depth 2 degrades accuracy.

### Cited Findings
**Benchmarks** — [arXiv HTML v2](https://arxiv.org/html/2512.24601v2); [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)
- **S-NIAH:** 50 single-needle tasks adapted from RULER.
- **BrowseComp-Plus (1K docs):** 150 multi-hop QA instances over 1,000 documents (about 6M–11M tokens); scored as % correct.
- **OOLONG trec_coarse:** 50 tasks, about 131K tokens. Numeric answers are scored as 0.75^|y−ŷ|.
- **OOLONG-Pairs:** 20 new quadratic queries, about 32K tokens; scored by F1.
- **LongBench-v2 CodeQA:** multiple-choice questions over code repositories, 23K–4.2M tokens.
- **Added in v3:** LongCoT-mini and MRCRv2. Context lengths span 2^13 to 2^20 tokens.

**Models**
- GPT-5 (medium reasoning) as root with GPT-5-mini sub-calls; GPT-5-nano was used for compaction summaries.
- Qwen3-Coder-480B-A35B; Qwen3-8B and the fine-tuned RLM-Qwen3-8B.
- In v3: Claude Opus 4.1 with Claude Code; Qwen3-4B-Instruct (MRCRv2); GPT-5.2 (LongCoT-mini); Gemini 3.1 Pro as a 1M-context reference.

— [arXiv HTML v2](https://arxiv.org/html/2512.24601v2); [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)

**Baselines**
- the base model;
- CodeAct + BM25;
- CodeAct + sub-calls (prompt placed in context rather than in the REPL);
- a summary/compaction agent;
- RLM without sub-calls (paper depth 0);
- in v3, Claude Code with offloading.

— [arXiv HTML v2](https://arxiv.org/html/2512.24601v2); [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)

**Table 1** (score, with mean cost per query in brackets; * = sometimes hit input limits)

GPT-5 rows:

| Method | CodeQA | BrowseComp+ (1K) | OOLONG | OOLONG-Pairs |
|---|---|---|---|---|
| Base | 24.0* ($0.13) | 0.0* | 44.0 ($0.14) | 0.1 ($0.16) |
| CodeAct+BM25 | 22.0* ($0.06) | 51.0 ($0.71) | 38.0 ($0.61) | 24.7 ($0.75) |
| CodeAct+sub-calls | 24.0* ($0.06) | 0.0* | 40.0 ($0.85) | 28.4 ($1.11) |
| Summary agent | 58.0 ($1.31) | 70.5 ($0.57) | 46.0 ($0.13) | 0.1 ($0.13) |
| RLM | 62.0 ($0.11) | 91.3 ($0.99) | 56.5 ($0.43) | 58.0 ($0.33) |
| RLM, no sub-calls | 58.0 ($0.18) | 88.0 ($0.44) | 36.0 ($0.37) | 43.9 ($0.69) |

Qwen3-Coder-480B rows:

| Method | CodeQA | BrowseComp+ (1K) | OOLONG | OOLONG-Pairs |
|---|---|---|---|---|
| Base | 20.0* | 0.0* | 36.0 | 0.1 |
| RLM | 56.0 ($0.92) | 44.7 ($0.84) | 48.0 ($0.61) | 23.1 ($1.02) |
| RLM, no sub-calls | 66.0 ($0.18) | 46.0 ($0.82) | 43.5 ($0.32) | 17.3 ($1.77) |

Qwen3-8B rows:

| Method | CodeQA | BrowseComp+ (1K) | OOLONG | OOLONG-Pairs |
|---|---|---|---|---|
| Base | 4.0* | 0.0* | 0.0* | 0.1 |
| RLM | 26.0 | 2.0 | 24.0 | 4.3 |
| RLM, fine-tuned | 32.0 | 14.0 | 32.0 | 5.2 |

— [arXiv HTML v2](https://arxiv.org/html/2512.24601v2)

**v3 additions**
- GPT-5 RLM at depth 3: CodeQA 58.0, BrowseComp+ 92.0, OOLONG 58.0, OOLONG-Pairs 76.0 (against depth 1's 62.0 / 91.3 / 56.0 / 58.0).
- Claude Code + offloading: 62.0 / 84.0 / 48.0 / 6.5, costing $0.98–$2.99 per query.
- In v3, GPT-5 RLM OOLONG is reported as 56.0; v2 has 56.5. This discrepancy is in the sources.

— [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)

**LongCoT-mini** (GPT-5.2): base 38.7; RLM at depth 1 50.6; RLM with decomposition hints 65.6 — [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)

**Ablations**
- The REPL without sub-calls still beats most baselines on long inputs. Sub-calls matter most on information-dense tasks, where full RLM beats the no-sub-call variant by 10%–59%.
- Base GPT-5 beats RLM on the smallest contexts, which suggests a crossover point.

— [arXiv HTML v2](https://arxiv.org/html/2512.24601v2)

**Blog results** (earlier and smaller)
- OOLONG at 132K tokens: RLM(GPT-5-mini) scored over 34 points above GPT-5 (about 114%) at roughly the same mean cost. Without sub-calls, performance fell by about 10%.
- OOLONG at 263K tokens: RLM beat GPT-5 by over 15 points (about 49%).
- BrowseComp-Plus (20 queries, 10–1000 documents): RLM(GPT-5) held perfect accuracy at 1000 documents; the no-recursion ablation reached about 90%.
- The blog claims no degradation at 10M+ tokens on its tests.

— [Blog](https://alexzhang13.github.io/blog/2025/rlm/)

**RLM-Qwen3-8B fine-tune**
- Trajectories from RLM(Qwen3-Coder-480B, with Qwen3-8B sub-calls) on LongBenchPro: 750 tasks gave 2,250 candidates, and about 1,000–1,072 remained after filtering.
- Each root turn became one SFT sample; turns over about 100K characters were dropped.
- Template errors were fixed programmatically: 16% of turns misused FINAL and 13% misused FINAL_VAR.
- Result: a median or average improvement of 28.3%.
- MRCRv2 RL run: 150 steps, batch 128, 4 rollouts, 4,096 max output tokens per turn, 20 max iterations.

— [arXiv HTML v2](https://arxiv.org/html/2512.24601v2); [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)

**Stated limitations**
- Sub-calls are synchronous and blocking; asynchronous calls and sandboxing are left for future work.
- The main results use depth 1.
- Harder, more natural long-context evaluations are under-explored.
- Guardrails against exploding sub-call costs are under-explored.
- Telling a final answer from a thought is brittle.
- Cost has a heavy tail.
- Qwen sometimes made thousands of sub-calls on simple tasks.
- Models sometimes returned a plan as the final answer.

— [arXiv HTML v2](https://arxiv.org/html/2512.24601v2); [arXiv HTML v3](https://arxiv.org/html/2512.24601v3)

**Independent replication.** Daren Wang, "Think, But Don't Overthink: Reproducing Recursive Language Models", arXiv:2603.02615v1 (2026). It is a student project and has not been peer reviewed. It used 20 samples per condition, one run, and DeepSeek v3.2 and Kimi K2 through APIs.

| Task | Model | Base LLM | RLM depth 1 | RLM depth 2 |
|---|---|---|---|---|
| S-NIAH | DeepSeek v3.2 | 100% | 85% | 70% |
| S-NIAH | Kimi K2 | 100% | 90% | — |
| OOLONG | DeepSeek v3.2 | 0.0% | 42.1% | 33.7% |
| OOLONG | Kimi K2 | 86.6% | 60.0% | 55.0% |

- Time per query (DeepSeek, S-NIAH): 3.6 s base, 89.3 s at depth 1, 344.5 s at depth 2.
- Failure modes reported:
  - parametric hallucination at depth 2;
  - formatting collapse: Kimi printed raw Python instead of the required answer format;
  - "performative" over-verification, for example 741.5 s of repeated tallying.
- Caveats: the DeepSeek OOLONG baseline is confounded by formatting failures, and `<thinking>` tags had to be stripped before parsing.

— [arXiv 2603.02615 HTML](https://arxiv.org/html/2603.02615v1)

### Inferences
- **(a) Claims vs (b) demonstrations.**
  - Demonstrated: large gains with GPT-5 on 4 benchmarks with small samples (20–150 tasks each), and a positive fine-tuning result at 8B.
  - Claimed or extrapolated: "near-infinite" context; inputs "two orders of magnitude" beyond the window; RLM as "the" new inference-time scaling axis; capability tracking base models.
  - The 10M+ token claim rests on BrowseComp-Plus with 1000 documents and on blog-scale tests.
- **Offloading vs recursion.** The Qwen3-Coder rows and the GPT-5 no-sub-call rows suggest that most of the benefit on retrieval-like tasks (CodeQA, BrowseComp+) comes from offloading the context into a code environment. Recursion pays off mainly on aggregation-heavy tasks (OOLONG, OOLONG-Pairs).
- **Small open models.** Results with small or open models are weak without task-specific prompt tuning or fine-tuning (Qwen3-8B RLM: 2.0–26.0). The replication suggests RLM can hurt models that already handle long contexts well.
- **Transferability to our laboratory** (secondary). Our setup is a single bash tool, read-only Docker, no network, a 20-response budget and 20–35B local models. It resembles the paper's **depth-0 ("REPL, no sub-calls") configuration** more than full RLM: there is no `llm_query` bridge, and the documents are files rather than one string variable.
  - The depth-0 evidence (GPT-5: 58.0 / 88.0 on CodeQA / BrowseComp+; Qwen3-Coder: 66.0 / 46.0) is the most relevant comparison.
  - Adding sub-calls would need a host-side LM proxy, as DockerREPL has, which breaks "no network" unless a local socket is allowed.
  - Each sub-call would also compete for the same local GPU.
  - The paper's 20-iteration cap in fine-tuning matches our 20-response budget.
  - The paper's ~32K-window Qwen3-8B prompt adaptations (peek 1,000 characters, small chunks, no answer tags inside code) are the closest documented guidance for small local models.

### Gaps
- S-NIAH numbers and the full v3 tables for Qwen3-8B, MRCRv2 and runtime were not readable, because the HTML was truncated. Per-task variance and confidence intervals are not reported in what I read. I found only one independent replication. I found no published RLM results for the specific models we use (Qwen3.x 27–35B, Gemma, gpt-oss-20b).
