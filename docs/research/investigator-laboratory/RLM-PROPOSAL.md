# Evaluating RLM faithfully in the investigator laboratory: requirements and proposed approach

*2026-12-23. For review before any implementation or evaluation.*

> **Status (reviewers, 2026-12-23):** preserved for possible future evaluation of RLM itself, and not being
> implemented now. The laboratory is first being extended with persistent Python and programmatic model invocation,
> an RLM-inspired extension, not a reproduction: `CAPABILITIES-PROPOSAL.md`.
>
> If this proposal is taken up later, its image numbering ("image 003") will need revisiting.
>
> **Update (2026-12-26):** the paper-era RLM methodology was later evaluated in a smaller, exploratory form:
> - **Experiment 016:** `rlm-minimal` vendored at `973f8d4` in `laboratory/rlm/`, on W3 with qwen3.8-27b;
> - **Experiment 017,** condition B: four local models, four questions.
>
> See `EXPERIMENTS.md`. This proposal's fuller evaluation design (the paper's benchmarks, aggregation tasks,
> repetitions) has not been carried out and remains preserved.

**Sources:**
- the RLM research of 2026-12-22 (`docs/research/agent-skills/deepread-rlm/FINDINGS.md`,
  `notes/rlm_original_research.md`, `notes/rlm_skill_adaptations.md`);
- the preserved reference code:
  - `sources/rlm-original/rlm-minimal/`, commit `973f8d4`, MIT, the paper-era implementation;
  - `sources/rlm-original/rlm/`, commit `11bca9a`, MIT, the maintained library.

**How claims are marked:** observations about the method and code are cited to those sources. Interpretations and
recommendations are marked.

**Aim (reviewers, 2026-12-23):** evaluate RLM itself, not a bespoke skill inspired by it. Add the capabilities the
method needs, and nothing it does not need.

## 1. What RLM is, in the form that was evaluated

An RLM replaces `llm.completion(prompt)`:
1. **Load:** the long input is loaded as a variable, `context`, in a persistent Python REPL.
2. **Act through code:** the root model never sees the input whole. Each turn it writes code that peeks at, slices,
   searches and chunks `context`, and that calls a sub-model, `llm_query(prompt)`, over pieces, including inside
   loops.
3. **Keep results in variables:** intermediate results stay in REPL variables.
4. **Finish:** the root ends with `FINAL(answer)` or `FINAL_VAR(variable)`.

**The configuration behind the paper's main results:**
- **Depth 1:** the sub-model is a plain model call, with no REPL and no system prompt.
- **Models:** GPT-5 as the root, with GPT-5-mini for sub-calls. The Qwen3 experiments used the Qwen models.
- **The public stand-in for the paper's prompt and loop:** `rlm-minimal`.
  - The paper's appendix prompts are only partly readable.
  - The maintained `rlm` library has since changed:
    - the termination protocol, to an `answer` dict;
    - the feedback length;
    - the iteration default;
    - and it adds an unevaluated "orchestrator" addendum.

### 1.1 The paper-era loop, as `rlm-minimal` implements it

| Element | `rlm-minimal` |
|---|---|
| Root input | A system prompt (`REPL_SYSTEM_PROMPT`). Each turn it gets a non-persisted user prompt ("Think step-by-step… Your next action:"), with a turn-0 safeguard against answering before looking. |
| Root action | Prose containing ```` ```repl ```` code blocks. Blocks are found by regex and run in order. There are no tool calls. |
| REPL | An `exec` namespace that persists across turns, with restricted builtins (`eval`, `exec`, `compile` and `input` blocked; `__import__` and `open` allowed). It provides `context`, `llm_query` and `FINAL_VAR`, and a last bare expression is printed. |
| Feedback | One user message per block: "Code executed: … REPL output: …", with stdout, stderr and the variable names. It is cut at **100,000 characters**. A reply with no code is stored as "You responded with: …". |
| Sub-call | `llm_query(prompt) -> str`, one blocking call to the sub-model, with a 300 s timeout. Errors are returned as text. |
| Termination | `FINAL(…)` or `FINAL_VAR(name)` at the start of a line, in prose, not in code. |
| Limit | `max_iterations=20` by default. On exhaustion, one more call: "provide a final answer…". |

## 2. Requirements: essential and incidental

**Essential:** without these, it is not RLM as evaluated.

| # | Requirement | Why essential |
|---|---|---|
| E1 | **The input offloaded:** `context` holds the whole input as data in the REPL; the root sees only its own code's printed output | The paper's first defining choice ("symbolic, not in the window") |
| E2 | **A persistent REPL:** variables survive across turns | Results live in variables; buffers are built over turns |
| E3 | **Code as the action:** the root acts by writing code blocks, executed in the REPL | The interaction model; RLM has no tool-call protocol |
| E4 | **Programmatic sub-calls:** `llm_query` is callable from code, returns a string into a variable, and can be called in loops over chunks | The paper's second defining choice. Its ablation shows sub-calls matter most on aggregation tasks |
| E5 | **Truncated feedback:** the root is shown truncated REPL output | Keeps the root's window small; the prompt tells the model so |
| E6 | **Answer from a variable:** `FINAL(…)` and `FINAL_VAR(name)` | Output built in variables, not generated token by token |
| E7 | **The RLM prompt, verbatim:** the system prompt and per-turn prompts | v3 reports that the prompt's decomposition examples strongly affect results |
| E8 | **An iteration-capped loop** with the final-answer fallback | Part of the loop as evaluated |

**Incidental:** implementation details we may choose differently without changing the method.

| Detail | In the references | Why incidental |
|---|---|---|
| Where code runs | In-process `exec` (`rlm-minimal`, `LocalREPL`) or a Docker container (`DockerREPL`) | The authors ship both |
| How state persists | A live namespace (`LocalREPL`), or a `dill` pickle reloaded around each execution (`DockerREPL`) | The authors ship both |
| How code reaches the model | A TCP handler (`LMHandler`), or an HTTP proxy via `host.docker.internal` (`DockerREPL`) | Transport only |
| Provider client | OpenAI SDK | Any chat endpoint |
| Feedback length | 100,000 characters (`rlm-minimal`), 20,000 (`rlm`); the paper text says "a prefix and the length" | The exact cut is not established; a value must be chosen and recorded |
| Iteration cap | 20 (`rlm-minimal`), 30 (`rlm`); not stated for the main experiments | A budget, not the method |
| Logging, cost tracking, visualiser | Various | Instrumentation |
| `llm_query_batched`, `SHOW_VARS`, the `answer` dict, the orchestrator addendum, compaction, `rlm_query` (depth > 1) | Library-era additions, or v3 only | Not part of the main evaluated configuration. Depth > 1 is optional, and the replication found depth 2 degraded every condition |

## 3. What the laboratory already provides, and what is missing

| Need | The laboratory today | Gap |
|---|---|---|
| An isolated, session-scoped execution environment | A Docker session container: no network, a read-only root, an unprivileged user, tmpfs `/workspace` and `/tmp`, limits | none |
| Python with document libraries | Image 002: Python 3.12, PyMuPDF, pandas and the rest | none |
| E1: `context` loaded from the collection | Documents mounted read-only at `/documents` | **Missing:** something must build `context` (text) from the documents at session start |
| E2: a persistent REPL | Files persist in `/workspace`, but every process is killed after each command | **Missing:** a persistence mechanism. The authors' own `DockerREPL` pattern (a pickle reloaded around each execution) fits the existing session unchanged. `dill` is not installed; their code falls back to `pickle` |
| E3: code blocks as the action | A tool-calling loop with one `bash` tool (`laboratory/agent.py`) | **Missing:** an RLM loop: text responses, ```` ```repl ```` extraction, `FINAL` and `FINAL_VAR`. Our loop is not RLM's |
| E4: `llm_query` from code | `--network none`; no model access from the container (by design, so far) | **Missing:** a bridge from code in the container to the host's model, mediated and limited by the harness |
| E5: truncated feedback | A 16,384-byte bound per stream in `bash` results | **Replace:** RLM's own truncation applies to REPL output |
| E6–E8: termination, prompt, loop | – | **Missing:** part of the RLM loop |
| Time limits | 30 s per command | **Insufficient:** a block that loops over sub-calls runs for minutes. Separate per-block and per-sub-call limits are needed |
| Observability | Root occupancy, remaining capacity, suspected and confirmed truncation (`laboratory/context.py`) | **Reusable for the root.** Sub-calls need their own records: prompt size, output, tokens, time, and whether each fitted |
| Model serving | Ollama 0.34.3 on the host; one model loaded at a time in practice; `OLLAMA_NUM_PARALLEL=1` | **Resource questions,** in §4.4 |

## 4. How the missing capabilities could be supported

### 4.1 Implementation route

| Route | Description | Assessment |
|---|---|---|
| **A. Run the maintained library as is** (`rlm` at `11bca9a`, `DockerREPL`, backend Ollama's OpenAI-compatible endpoint) | The least code of our own | It is the *drifted* version: the `answer` dict, the orchestrator addendum, 20K feedback and 30 iterations, none of it evaluated. `DockerREPL` runs on the default bridge network, reaches the host through `host.docker.internal`, and `pip install`s `dill` and `requests` at start-up. That gives the container network access, including to Ollama directly, which breaks our isolation unless the library is modified, and then it is no longer "as is". Our observability does not attach. |
| **B. Port `rlm-minimal` into the laboratory** (recommended) | Vendor `rlm-minimal`'s prompt, block parsing, `FINAL` detection, feedback formatting and REPL execution semantics **verbatim** (MIT, attributed). Run its loop over the laboratory's model client. Execute each block in the session container, with state persisted the way the authors' `DockerREPL` does it. | Faithful to the paper-era method and prompt. Keeps our isolation, records and observability. Small. **Risk:** the port must be shown equivalent. Mitigated by vendoring the authors' functions unchanged and testing them against `rlm-minimal`'s behaviour. |

**Recommendation:** route B. Route A could be a later cross-check, if the reviewers want the maintained library's
variant evaluated as well.

### 4.2 The REPL in the session container (E1, E2, E5)

- **The runner:** a small script baked into a new image, 003 (image 002 plus `dill`, pinned and hash-checked, plus
  the runner).
- **Each code block** runs as one `docker exec python <runner>` (the `DockerREPL` pattern) with these steps:
  1. load the namespace from `/workspace/state.dill`;
  2. execute the block with `rlm-minimal`'s `code_execution` semantics: restricted builtins, imports first, a last
     expression printed, stdout and stderr captured;
  3. save the picklable namespace back;
  4. return stdout, stderr and the variable names.

  The harness formats the feedback exactly as `rlm-minimal` does, cut at its 100,000 characters.
- **No change to the session's process policy is needed:** the state is files, not a live process.
  - **The alternative,** a long-lived interpreter in the container, would match `LocalREPL` exactly.
  - **But it needs an exception** to "kill every process after each command".
  - **And it gains little:** both patterns are the authors' own.
- **`context` is built once, at session start, inside the container,** with the same PyMuPDF the baseline models
  used:
  - the text of every page, in order, saved to `/workspace/context.txt`;
  - loaded as `context`, as `rlm-minimal` does;
  - its SHA-256 recorded.

  **Open decisions:**
  - whether the documents also stay mounted at `/documents`. Pure RLM has only `context`;
  - whether `context` is one string or a list of pages. `rlm-minimal` accepts both; the paper's book-like tasks used
    a string.

### 4.3 The sub-call bridge (E4), keeping `--network none`

The method needs code in the container to reach a model. It does not need the container to have a network.

| Option | Description | Assessment |
|---|---|---|
| **Stdio bridge** (recommended) | The block runs under an interactive `docker exec`. Model code's prints are captured (as `rlm-minimal` already does), so the process's real stdin and stdout are free for framed JSON. `llm_query` writes a request frame and blocks; the harness reads it, calls the model under its own limits, records the call, and writes the reply frame. | No network, no mounts, no ports. Works on Docker Desktop for macOS. All model access goes through the harness, which enforces and records it. Needs an interactive `execute` variant in `Session`. |
| Unix socket in a bind-mounted directory | A harness socket mounted into the container | No network, but socket bind mounts from macOS into Docker Desktop's VM are unreliable (unverified). Adds a host mount. |
| Internal Docker network with a proxy container | The container reaches only a proxy | Network configuration and another container. More moving parts. |
| Host network / `host.docker.internal` (`DockerREPL`'s way) | Direct HTTP to the host | **Rejected:** it gives the container a network route to the host, including Ollama directly. |

**The broker on the host side:**
- **The call:** the same Ollama chat call the laboratory uses, with no system prompt, as in RLM.
- **Model and window:** the same model and the same `num_ctx` as the root, so Ollama does not reload the model.
- **Output:** the profile's output limit.
- **Recorded for each sub-call:** the prompt (size, hash, and full text locally), the reply, tokens, time, and
  whether it fitted the window (the same replay check as Experiment 013).

### 4.4 Model execution and resources

- **The sub-model:**
  - The paper's GPT-5 runs used a smaller sub-model, GPT-5-mini. For the Qwen3 runs, which model handled the
    sub-calls is to be confirmed from the paper.
  - **Recommended:** qwen3.8-27b for both root and sub-calls.
    - A second model would compete for the same 64 GB.
    - On an Ollama setup that keeps one model loaded at a time, it would reload on every switch.
    - The same model is also the cleanest comparison with the baseline.
- **Window:** qwen3.8-27b at 262,144 tokens holds about 1M characters. That is consistent with the prompt's
  statement that a sub-LLM "can handle around 500K chars". No prompt change is needed.
- **Concurrency:**
  - `OLLAMA_NUM_PARALLEL=1`, so sub-calls run one at a time. That matches the paper, whose sub-calls were blocking
    and sequential.
  - The root waits while a block runs, so root and sub-calls never compete.
- **The cost to watch:**
  - With one slot, each sub-call evicts the root's cached prompt, so the root's next turn re-processes its whole
    history.
    - The server log shows about 800–900 tokens/s of prompt processing for gpt-oss-20b.
    - qwen3.8-27b, a dense 27B, was not measured and is likely slower.
    - So expect at least a minute per 50K tokens of history, to be measured in the smoke session.
  - A second slot (`OLLAMA_NUM_PARALLEL=2`) would double the KV memory and change the global serving configuration.
    Not recommended at first; measured instead.
- **Rough scale of one pass:** War and Peace is about 826K tokens.
  - Chunked into about 125K-token sub-calls, one full pass is about 7 calls.
  - Each call would take roughly 2–3 minutes of prompt processing plus generation at gpt-oss-20b's rate, and
    probably longer for qwen3.8-27b.
  - One full pass is therefore roughly 15–25 minutes before any root turns.
  - **Estimate: 1–2 hours per session.** Unvalidated until a smoke run.
- **Limits (proposed, and recorded):**
  - root iterations: see decision D5;
  - **per code block:** 30 minutes of wall time, including its sub-calls;
  - **per sub-call:** 300 s, `rlm-minimal`'s own value;
  - **per session:** at most 300 sub-calls and 4 hours of wall time. Hitting either ends the session as
    "resource limit", recorded.

  These are safety limits, set well above expected use, and are not told to the model.
- **Unchanged:** CPU, memory and process limits for the container; no network; read-only documents.

### 4.5 What stays out

- **Excluded:**
  - depth > 1 (`rlm_query`);
  - batched calls;
  - the `answer` dict;
  - the orchestrator addendum;
  - compaction;
  - the `bash` tool.

  None of these is in the evaluated configuration. The broker would allow depth > 1 later, as a separate experiment.
- **No YADA production change.**
- **The baseline agent loop is not modified:** RLM is a separate loop beside it.

## 5. The smallest faithful implementation

1. **`laboratory/rlm/`:**
   - vendored `rlm-minimal` code (prompts, block and `FINAL` parsing, feedback formatting), unchanged, with its MIT
     notice and the commit;
   - the loop, as `RLM_REPL.completion`, over the laboratory's model client wrapped in `ObservedLlm`;
   - the sub-call broker.
2. **`laboratory/session.py`:** an interactive `execute` variant (stdin and stdout framed), with per-call time limits.
   The existing `execute` is unchanged.
3. **Image 003:** image 002, plus `dill` (hash-pinned), plus the runner, which implements `rlm-minimal`'s
   `REPLEnv.code_execution`. Built and validated like image 002, with a manifest.
4. **Records:**
   - root responses and occupancy (`context.jsonl`);
   - each block's code, feedback and time;
   - each sub-call;
   - the final answer and how it ended (`FINAL`, `FINAL_VAR`, the fallback, or a limit).

   Raw records stay local, under the existing exclusions.
5. **Tests:**
   - parsing and termination against `rlm-minimal`'s functions;
   - state persisting across blocks;
   - the bridge's round trip;
   - the limits;
   - the container still having no network.

**Estimated size:** a few hundred lines plus tests, most of it vendored.

## 6. Initial evaluation against the baseline

**The task:** W3 on the War and Peace PDF, with the existing ground truth and rubric. It sits squarely in RLM's
claimed domain: the input, about 826K tokens, is larger than the window, and the question needs evidence spread
across the book. The baseline is Experiment 014's 100-response, undisclosed session: answered, 14 of 14 passages,
0.79.

**Model:** qwen3.8-27b, as root and sub-model.

**Arms, interleaved in one sitting, 3 sessions each:**

| Arm | Description |
|---|---|
| **Baseline** | The current `bash` investigator, 100 responses, re-run so that it shares the sitting |
| **RLM** | Depth 1, as above |
| **RLM without sub-calls** | The paper's own ablation: the same loop and prompt, with `llm_query` unavailable |

The third arm separates offloading from sub-calls, which the paper reports matters by task type. Its prompt still
mentions `llm_query`, as in the paper's ablation; whether that ablation also changed the prompt is to be confirmed.

**Staging:**
1. **A smoke session first:** one RLM session, to validate the mechanics and measure time. Its result is not counted.
2. **Then the nine sessions.** Roughly 9–15 hours of model time in total, by estimate. Run unattended and
   sequentially.

**Measures:**
- **Outcome:** answered, how it ended, and answer quality on the rubric. Blinded judging is preferred; it was one
  judge until now.
- **Evidence, adapted to RLM's two readers:**
  - passages *read by a sub-model*: in a sub-call prompt;
  - passages *seen by the root*: in REPL feedback;
  - whether each core claim in the answer rests on one or the other, or on neither, meaning prior knowledge.

  Quotation accuracy matters more here: sub-models can paraphrase.
- **Method-specific measures:**
  - coverage: the share of `context` passed to any sub-call, against "look through the entire context";
  - sub-call count and size;
  - code errors;
  - `FINAL` misuse;
  - plans returned as answers, a failure the paper names.
- **Cost:** root and sub-call tokens kept separate; wall time; root occupancy and truncation; sub-call fit.

**What this can and cannot show:**
- **It compares methods, not single factors.** RLM changes the interface, the prompt and the way input is given,
  all at once. That is inherent in evaluating RLM as a whole.
- **Three sessions per arm** can show large effects only.
- **One model, one question.** Transfer would need further questions: the benchmark has ground truth for nine more.

## 7. Decisions for the reviewers

| # | Decision | Recommendation |
|---|---|---|
| D1 | Which RLM: paper-era (`rlm-minimal` prompt, `FINAL` tags) or the current library (`answer` dict, orchestrator addendum) | Paper-era. The current library as a possible later arm |
| D2 | Route: port `rlm-minimal` (B) or run the library (A) | B |
| D3 | Sub-call bridge | Stdio bridge; the network stays off |
| D4 | `context` as a string or a list of pages; whether `/documents` also stays mounted | One string; documents not mounted (pure RLM) |
| D5 | Root iteration cap: 100 (parity with the baseline) or 20 (`rlm-minimal`'s default) | 100, with the reference default recorded |
| D6 | Feedback cut | `rlm-minimal`'s 100,000 characters |
| D7 | Sub-model | qwen3.8-27b, the same as the root |
| D8 | Resource limits | As in §4.4 |
| D9 | Image 003 (002 plus `dill` and the runner) | Yes, built and validated like 002 |
| D10 | Evaluation arms and n | Baseline, RLM and RLM without sub-calls; n = 3 each, after one smoke session |
