# Experiment 016, evaluation eval-001: the paper-era RLM methodology on W3, exploratory (2026-12-23)

## Setup

**The protocol was written before the session:** `../../PROTOCOL.md`. It covers what is preserved from `rlm-minimal`
and the eleven recorded deviations.

**The session:**
- **Method:** `RLM_REPL.completion(context, query)` (`laboratory/rlm/`).
- **`context`:** the War and Peace PDF's text, 3,302,715 characters.
- **`query`:** W3, verbatim.
- **Model:** qwen3.8-27b as both the root and the sub-model.
- **Limits:** 100 iterations; 3,600 s per sub-call and 400 sub-calls; 7,200 s per block.
- **Time:** run 15:56–16:55 UTC. No container was left.

**Files:**
- **Committed:** `context.jsonl` (root occupancy), `summary.json`, `assessment.json`, `image.json`,
  `ollama-version.txt` and this report.
- **Kept locally:** `runs.jsonl` (every iteration, block and result), `subcalls.jsonl` and `transcript.md`.

## Implementation validation (`../validation/`)

**Tests:** 6 in `laboratory/tests/test_rlm.py`, all passing.
- **The vendored prompts and functions** give the same results as the preserved reference.
- **The vendored `REPLResult` and `REPLEnv`** have identical source text.
- **The loop reproduces the reference's control flow,** including its quirks:
  - root responses are never kept;
  - a response without code adds nothing;
  - `FINAL`'s non-greedy match;
  - a missing `FINAL_VAR` continues the loop;
  - the iteration cap ends in one fallback call;
  - a root error ends the run.

**Validated with the real model:**
- **The context string:** host and image extraction give identical text (SHA-256 `1c8d1d95…`).
- **A sub-call:** a block's `llm_query` went through the vendored `REPLEnv`, the kernel bridge and the broker, to
  qwen3.8-27b and back ("pong"). `FINAL_VAR` retrieved it.
- **`rlm-minimal`'s own example, scaled from 1,000,000 lines to 20,000:** solved with `FINAL(1298418)` in 4
  iterations, by regular expression, with no sub-call.
- **Observability:** every root request was replayed and fitted.

**The first validation run is kept** as `../validation-superseded-1`. Its extraction-identity check had a
shell-quoting fault, which was fixed.

## What happened

| | |
|---|---|
| Outcome | **`FINAL_VAR(answer)`** at iteration 38 (39 root responses) |
| Code blocks | 38, all `ok`; no code errors, interruptions or restarts |
| `llm_query` calls | **1**, at iteration 37: a 5,313-character prompt, 207 s, 1,325 in / 2,181 out |
| Coverage of `context` by sub-calls | **0%**: no part of the book was passed to a sub-model |
| Root tokens | 1,112,519 in / 19,521 out; peak prompt 63,660 (24%); no truncation |
| Time | 2,845 s (47 minutes) |

**The trajectory:**
- **Iterations 0–36:** the root explored `context` with code, as the `bash` investigator explores a text file:
  - `re.finditer` over words and phrases;
  - printing slices of `context` around the hits;
  - reading ranges by character index.

  Each response was a single code block, with no prose; the reference keeps only the execution results.
- **Iteration 37:** the root wrote one `llm_query`. It held the passages the root had found, copied from its earlier
  output, with headings and an instruction to "write a detailed literary analysis… about 800-1000 words".
- **Iteration 38:** `FINAL_VAR(answer)`.
  - That response took 506 s: the sub-call had evicted the root's cached 63K-token prompt, which had to be processed
    again.

**The paper's strategy was not followed.** The system prompt's suggested strategy is: look at the context, chunk it,
`llm_query` per chunk into buffers, then aggregate. Its instruction "Make sure to explicitly look through the entire
context" was not followed either.

**The sub-model was used once, as a writer:** it composed the final essay from the root's selection. It never acted
as a reader of the book.

**Memory-led searching, as in Experiments 013–015:** the code comments show searches built on remembered or confused
details:
- a "young oak with sky visible through branches";
- "the second oak encounter – Prince Andrei's death scene";
- "he sees a cloud at death";
- "Book 12, Chapter IX".

The root found the final illness only at iteration 33, from its own recollection that "Prince Andrei died at the
Rostovs' house at Yaroslavl".

## Evidence

| | Seen by the root (REPL feedback) | Read by the sub-model (its prompt) | Relayed (its reply) |
|---|---|---|---|
| Passages (of 14) | **10**: E3–E6, E8–E10, E12–E14 | 6: E3, E4, E6, E8, E9, E14 | 3: E3, E4, E14 |
| Not seen | E1, E2 (the sky on the battlefield; the root used the later chapter, XIX), E7, E11 | | |

- **Every core claim in the answer rests on passages the root saw,** relayed through its own compilation.
- **The love passages (E12, "Love is life… Love is God")** were seen by the root at iteration 35, but not put into
  the sub-call's prompt, so they are absent from the answer.

## The answer (`assessment.json`)

**An essay of about 1,300 words, written by the sub-model and returned by `FINAL_VAR`.**
- It traces all four stages as one arc ("disillusionment → cynicism → renewed hope → transcendent acceptance").
- **Quotations:** 27; every one is in the REPL output the root saw, and none is invented. One is altered ("to be
  brought back to life"), and one splices the oak's speech.
- **It gives no book or chapter locations.**
- **It adds extra-textual material** on Tolstoy's biography.

**Scores (one judge, unblinded):**
- correctness 3 (it reads the death dream as "death does not break through", where the text has death "breaking
  in");
- completeness 4;
- grounding 3 (no locations, one altered quotation);
- reasoning 4;
- clarity 3.
- **Quality 0.85.**
- **Sensitivity:** if Core 4 is judged only partly met for lacking love, quality is 0.79.

## Against the earlier W3 sessions (qwen3.8-27b, 100 responses)

| | Exp 014 C (`bash`) | Exp 015 B | Exp 015 C | **Exp 016 (RLM)** |
|---|---|---|---|---|
| Answered | yes, response 35 | yes, 17 | yes, 31 | **yes, iteration 38** |
| Sub-model calls | – | 0 | 0 | **1 (writer)** |
| Passages seen by the investigator | 14 | 10 | 12 | **10** |
| Answer quality | 0.79 | 0.79 | 0.79 | **0.85** (0.79 if Core 4 is partly met) |
| Locations given | yes | yes | yes | **no** |
| Time | 2,265 s | 1,143 s | 1,755 s | **2,845 s** |
| Root input tokens | 1.05M | 257K | 971K | **1.11M** |

**Interpretation, with the single-session caveat:**
- **Under RLM's prompt and protocol, the model did the same thing it does with `bash`:** search the text with code,
  driven partly by memory. The REPL replaced `grep` and `sed`; the method's distinctive part, programmatic sub-model
  reading over chunks, did not appear.
- **The one difference is that it delegated the writing.** That produced a more essayistic answer, without locations.
- **The quality figure** is within the judgement noise of the earlier 0.79s. It rests mainly on fewer peripheral
  errors, and is not a measured improvement.
- **This is consistent with the paper's own observations:**
  - the REPL without sub-calls carries most of the gain on retrieval-like tasks;
  - small open models follow the decomposition prompts poorly.

  W3 is retrieval-like here: once found, four sets of passages are enough.

## What this shows, and what it does not

**Shown, in one session:**
- **The paper-era RLM runs faithfully in the laboratory:** the reference prompt, loop, REPL and termination, with
  isolation and observability.
- **qwen3.8-27b, as RLM root on W3,** completed and answered.
- **It used the REPL for search,** and the sub-model only once, to write the answer, covering none of the book by
  sub-calls.

**Not shown:**
- **RLM's behaviour on a task that needs aggregation over the whole text,** where the paper places sub-calls' value.
- **The variation of this behaviour** across sessions.
- **The effect of the reference's model-specific prompt variants:** the Qwen3-Coder caution about sub-calls, and the
  Qwen3-8B small-window variant. They were not used, since only the base prompt is public in full.
- **Whether a stronger root would decompose as the prompt suggests.**

## Recorded deviations

See the protocol's table (11 items): models, client, the sub-call transport, the sub-call timeout (3,600 s), the REPL
location, block limits, the iteration cap (100), the sub-call cap, the over-window refusal, the records, and the
context source.

**None arose during the run:** no limit was reached, and no restart, refusal or timeout occurred.
