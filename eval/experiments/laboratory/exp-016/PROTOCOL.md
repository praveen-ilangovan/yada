# Experiment 016 protocol: the paper-era RLM methodology (rlm-minimal), exploratory

Written before the W3 session (2026-12-23).

**Direction (reviewers, 2026-12-23):** evaluate RLM itself.
- **The reference:** `rlm-minimal`, commit `973f8d4`, the public stand-in for the paper's prompt and loop
  (`docs/research/investigator-laboratory/RLM-PROPOSAL.md`).
- **Reused from Experiment 015:** the persistent kernel, the `llm_query` bridge and the observability.
- **The plan:** implementation validation, then **one exploratory session**. Further runs or ablations are decided
  after inspection.

## What is preserved from the reference

**Vendored, unchanged:**
- **`laboratory/rlm/reference.py`:**
  - `rlm/utils/prompts.py`, whole: `REPL_SYSTEM_PROMPT`, `build_system_prompt`, `USER_PROMPT` and
    `next_action_prompt`;
  - from `rlm/utils/utils.py`: `find_code_blocks`, `find_final_answer`, `add_execution_result_to_messages`,
    `format_execution_result` and `convert_context_for_repl`.
- **`laboratory/rlm/repl_env.py`:** `REPLResult` and `REPLEnv` from `rlm/repl.py` (restricted builtins, imports
  first, last-expression printing, a separate locals dict, `llm_query`, `FINAL_VAR`, context loaded from a file in a
  temporary directory), with `format_execution_result`.

**Tests confirm it** (`laboratory/tests/test_rlm.py`): the vendored functions give identical results to the preserved
reference files, and the vendored classes have identical source text. The only change is marked `LABORATORY:`,
`Sub_RLM` below.

**The loop (`laboratory/rlm/loop.py`) follows `RLM_REPL.completion` statement by statement, including its quirks:**
- the per-turn prompt (`next_action_prompt`) is sent but not kept;
- the root's own responses are never kept in the messages. Only "Code executed: … REPL output: …" user messages are
  added, cut at 100,000 characters;
- a response without code adds nothing: `find_code_blocks` returns a list, so the "You responded with:" branch is
  unreachable;
- `FINAL(...)` and `FINAL_VAR(name)` are looked for anywhere in the response, code included. `FINAL`'s match is
  non-greedy, so an answer is cut at its first `)`;
- a missing `FINAL_VAR` variable, or an empty answer, continues the loop;
- at the iteration cap, `next_action_prompt(final_answer=True)` is appended, and one more call is the answer;
- a root-model error ends the run, as the reference's client raises.

**Context representation:**
- **`context`:** one string; the reference's `REPLEnv(context_str=...)` writes it to `context.txt` in its temporary
  directory and reads it into `context`.
- **What it holds:** every page's `get_text()`, in order, concatenated (PyMuPDF 2.1).
- **Who builds it:** the host, from the benchmark PDF (checked against the manifest). Validation confirms that the
  same extraction inside image 003 gives identical text.
- **The collection is not mounted:** the RLM sees only `context`, as in the reference.

**Query:** W3, verbatim, passed as `query`. As in the reference, it appears only in the per-turn prompt.

## Deviations from the reference

| # | Reference (`rlm-minimal`) | Here | Why |
|---|---|---|---|
| 1 | Root `gpt-5`, sub-model `gpt-5` by default; the paper used GPT-5 with GPT-5-mini | qwen3.8-27b for both | The laboratory's model; one model loaded at a time |
| 2 | OpenAI chat completions, no output limit set | Ollama through the laboratory's client: `num_ctx` 262,144, `num_predict` 16,384, the model's default sampling; the response's content is used, and its reasoning is recorded, not fed back | The laboratory's serving; GPT-5's reasoning is likewise not part of `message.content` |
| 3 | `Sub_RLM.completion` calls the OpenAI client in-process | `Sub_RLM.completion` calls the kernel's `llm_query`, which reaches the harness's broker over the kernel's stdio; one user message, no system prompt (as the reference's client does with a string); errors are returned as `"Error making LLM query: ..."` (as in the reference) | Isolation: no network in the container (Experiment 015's bridge) |
| 4 | Sub-call timeout 300 s | **3,600 s** | Experiment 015's measurement: about 200 tokens/s reading and 12–15 tokens/s writing, so a long prompt takes far longer than 300 s |
| 5 | The REPL is an `exec` namespace in the host process | The same `REPLEnv` class, held in the session's persistent Python kernel inside the isolated container (1 CPU, 1 GB, no network, read-only root; its temporary directory is in `/tmp`) | The laboratory's isolation |
| 6 | No time limit on a code block | **7,200 s** per block, 8 hours of code execution per session. A stopped block's result is `"Error executing code: the code was stopped after N seconds"` (the namespace is kept). After a kernel restart, `REPLEnv` is re-created with `context` and its variables are lost, which is reported in the same form | Resource safety, sized from Experiment 015's timings |
| 7 | `max_iterations=20` by default | **100** | Parity with the 100-response baseline (`RLM-PROPOSAL.md`, D5) |
| 8 | No cap on sub-calls | **400** per session; beyond that, `llm_query` returns `"Error making LLM query: ..."` | Experiment 015's broker limit |
| 9 | Over-window prompts would be an API error, returned as error text | The broker refuses them (`truncate: false`) with their size, returned as error text | Never silently truncate |
| 10 | Logging with `rich` | The laboratory's records: every iteration, block, formatted result, sub-call and root occupancy, with replay verification | Observability |
| 11 | `context` passed by the caller | The PDF's extracted text | The task |

**Not changed:**
- the prompts;
- the termination parsing;
- the message construction;
- the 100,000-character feedback cut;
- the REPL's builtins;
- the code-execution semantics.

## The exploratory session

**Setup:** qwen3.8-27b; W3; the `context` above; the limits above.

**Recorded:**
- **Kept locally:** every root response (content and reasoning), its blocks and their formatted results, and every
  sub-call (prompt, reply, reasoning, tokens, time).
- **Committed:** root occupancy (`context.jsonl`), the summary and the report.

**Assessed as in Experiments 014 and 015:**
- **Answer quality** on the W3 rubric (one judge, unblinded).
- **Evidence acquisition, by reader:**
  - passages in the REPL feedback the root saw;
  - passages in sub-call prompts (read by the sub-model);
  - passages in sub-call replies (relayed).
- **Grounding:** whether each core claim rests on any of them.
- **RLM-specific behaviour:**
  - chunking;
  - coverage of `context` by sub-calls;
  - sub-call count and size;
  - code errors;
  - `FINAL` misuse;
  - a plan returned as the answer.
- **Cost:** root and sub-call tokens, and time.

**The comparison:** against the bash investigator at 100 responses (Experiment 014 C: answered, 14 of 14 passages,
0.79), and Experiment 015's arms. It is descriptive only.

## Limitations

- **One exploratory session.**
- **One model, much smaller than the paper's GPT-5 root.** The paper reports weak results for small open models
  without tuning.
- **The judge:** one, and unblinded.
- **The `context` is one representation choice** among several.
