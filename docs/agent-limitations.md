# Known agent and harness limitations

Known limitations of YADA's investigation agent and harness, recorded 2026-11-27 from the evaluation phase
(`eval/corpus/benchmark/EVALUATION-PHASE-2026-11.md`) and the code as of 93f4127; reviewed on 2026-11-28 against
harness-dev after the tool refactor (ADR 0003, tool reviews 1 to 15, f6cdc5a). Each has a stable ID; its status
changes when it is resolved (with the commit and the evidence that it is), and IDs are never reused. A session being
bound to one collection is not a limitation: it is an intentional architectural decision (`product-decisions.md`).

This document records the limitations only; it proposes no solutions.

Evidence cited here from runs and experiments other than run-005, run-006 and the evaluation of 2026-11-29
(`experiments/`, the overnight, 32K and 256K runs of 2026-11-28 and 2026-11-29) was removed from the tree on 2026-11-30 (v0.1.0 release cleanup); in Git history at `389a2a7`.

Tool names are those of the code at the time each limitation was recorded. ADR 0003 has since renamed and revised the
tools (`docs/tool-review/`): `search_passages` and `search_text` are `search_collection`, `list_passages` is
`list_feus`, `reading_coverage` is `read_coverage` (content coverage), and `investigation_history` and `read_result`
are `list_events`, `read_event` and `search_events`. Result keys are `E#` (ADR 0001 removed `R#`).

## Tracking

| ID | Limitation | Area | Status |
|---|---|---|---|
| AL-01 | One round of tool results can exceed the context, and nothing recovers from it | Context and budgets | Resolved |
| AL-02 | Search results are capped by passage count, not by size | Context and budgets | Resolved |
| AL-03 | The prompt budget depends on the output limit, not on the model | Context and budgets | Resolved |
| AL-04 | Budgets are counted in steps only, with no limit on tokens or cost | Context and budgets | Deferred |
| AL-05 | Each call re-sends the whole context, and caching is weak | Context and budgets | Open |
| AL-06 | A reply cut off at the output limit pauses rather than being finalised | Completion and failures | Resolved |
| AL-07 | A provider error ends the process | Completion and failures | Resolved |
| AL-08 | A submission's declared status is not checked against what it says | Completion and failures | Resolved |
| AL-09 | How deep an investigation goes is entirely up to the model | Investigation behaviour | Open |
| AL-10 | The notebook and investigation-tracking tools go unused | Investigation behaviour | Open |
| AL-11 | Earlier reasoning is dropped, and reasoning is the weakest dimension | Investigation behaviour | Resolved |
| AL-12 | Reasoning with tools needs the Responses provider, and loses continuity on resume | Providers and records | Open |
| AL-13 | Little of the model's reasoning reaches the record | Providers and records | Open |
| AL-14 | Hosted models cannot be identified exactly or checked in advance | Providers and records | Open |
| AL-15 | Finalisation can repeat without end when the model never emits the submission | Completion and failures | Resolved |
| AL-16 | An answer can state what the model knows instead of what it found, and nothing detects it | Completion and failures | Open |
| AL-17 | Unproductive searches are repeated until the steps run out | Investigation behaviour | Open |
| AL-18 | Semantic search can rank a key passage below unrelated ones | Retrieval and corpus | Open |
| AL-19 | PDF text keeps legacy private-use glyph codes (dashes, bullets) that display as nothing | Retrieval and corpus | Deferred |
| AL-20 | Section labels do not identify the part of the document they belong to | Retrieval and corpus | Deferred |
| AL-22 | PDF text keeps line-break hyphenation, splitting words | Retrieval and corpus | Open |
| AL-23 | A passage or block can be a fragment too small to stand as evidence | Retrieval and corpus | Open |
| AL-24 | Words set apart in a sentence become blocks of their own, leaving gaps | Retrieval and corpus | Open |
| AL-21 | A citation group containing a range is dropped whole, without a warning | Completion and failures | Resolved |
| AL-25 | Square-bracket citations inside a parenthetical clause are not extracted | Completion and failures | Open |
| AL-26 | A local model's call can go unanswered within the timeout at a large context | Providers and records | Open |
| AL-27 | Content already read in a turn is read again after its context is curated | Investigation behaviour | Open |

## Order of work (agreed 2026-11-27)

Each limitation is discussed, implemented and reviewed on its own before the next.

1. **Context management:** AL-03 → AL-02 → AL-01 → AL-05. The prompt budget first, then result sizes against it, then
   recovery from a round that still does not fit; AL-05 last, as it changes the same context-building code and sets the
   per-call cost that AL-04's limits are measured against.
2. **Completion and failure recovery:** AL-06 → AL-07.
3. **Cost control:** AL-04.
4. **Investigation depth, knowledge retention and reasoning:** AL-09 → AL-10 → AL-11.
5. **Answer status semantics:** AL-08.
6. **Provider capabilities, reasoning continuity and reproducibility:** AL-12 → AL-13 → AL-14.

AL-15 to AL-20 were recorded on 2026-11-28 from the W3 trace analysis
(`experiments/context_windows/quality-w3-32k-256k/ANALYSIS.md`) and are not yet ordered; AL-21 on 2026-11-29 from the
evaluation of that day, and AL-22 to AL-24 from its judges' reports and the stored passages.

**Verification:** each fix primarily with local models (whose exact revisions are recorded, unlike hosted aliases,
AL-14) and targeted tests; a full benchmark rerun once every limitation is addressed.

## Context and budgets

### AL-01: One round of tool results can exceed the context, and nothing recovers from it

- **Current behaviour:** under context pressure the harness compacts older tool results to stubs and leaves out
  earlier turns, but never the latest round. If that round alone does not fit, the turn pauses (`context_limit`);
  resuming rebuilds the same round and pauses again.
- **Problem:** an investigation can be stuck permanently, and every resume is wasted.
- **Evidence:** run-006, gpt-5.6-luna W3 and R4. On W3, four parallel `search_text` calls returned about 29K tokens
  together, over the 27,648-token prompt budget. Both questions paused four times (the run and three resumes) and were
  never submitted; its end-to-end quality fell to 0.578 against 0.964 for its submitted answers.
- **Seen since AL-02 (2026-11-27):** a round no longer overflows on its own (its results are cut to the room left),
  but a long investigation still loses its progress. Beyond the stub bound the earliest steps are left out entirely,
  and in a small context the room for results is a few thousand characters: on W3 with a 12,288-token window,
  gpt-oss:20b re-ran the same searches ("sky at Austerlitz" five times, "oak Prince Andrei" four) once its earlier
  steps were out of view, and used all four runs' steps without submitting. When there is no room at all, a round
  is given none and the turn pauses `context_limit`; nothing recovers from that yet.
- **Since (2026-11-28, harness-dev):** with a context curator configured (ADR 0002), a call whose complete input does
  not fit has its earlier history curated from the session's original events instead of compacted; a curation that
  fails falls back to compaction. The `context_limit` pause when a round gets no room remains. Whether curation stops
  the loss of progress is not yet measured.
- **Since (2026-11-29, ADR 0004):** the complete history, earlier turns whole, is given unchanged while it fits;
  curation always runs first when it does not, compaction only if curating fails. Results are no longer cut to a
  share (AL-02). The same day the latest round lost its exemption: the curator's scope and the compactor's include
  it, so a round larger than the context is reduced (curated, or stubbed by the compactor) instead of pausing; the
  turn pauses only when not even the compactor's view fits. Whether a model shown stubs of the results it just asked
  for asks for them again is not yet measured.
- **Measured (2026-11-29, Qwen3.6 at 32K):** in W3 and a three-turn session (`eval/corpus/benchmark/evaluations/
  context-workflow-2026-11-29.md`), curation ran only on overflow (four times), every investigation continued after it
  and answered with valid citations. Condensing curations took about 9 minutes each and kept about 550 of 30,000
  tokens; on follow-up turns the curator kept only earlier questions and answers, and the investigator searched again
  rather than reading earlier evidence back. Compaction and a round larger than the context were not exercised.
- **Resolved (2026-11-29):** nothing is stuck by a round larger than the context: the whole history, the latest round
  included, is curated, or compacted if curating fails (ADR 0004). In the evaluation of 2026-11-29 (70 investigations,
  every investigator at a 244,736-token prompt budget) no call came near the budget (the largest prompt 64,075 tokens):
  no curation, compaction or `context_limit` pause. **Remaining, not measured:** compaction has never run with a
  model; and when not even the compactor's view fits the turn pauses `context_limit`, and since compaction is
  deterministic a resume with the same history and budget pauses again. That needs the fixed parts and the model's own
  messages alone to exceed the budget, which no run has come near.

### AL-02: Search results are capped by passage count, not by size

- **Current behaviour:** `search_text` and `search_passages` return up to 20 passages (`agent_search_results_max`),
  whatever their length; nothing limits what one round of parallel calls returns in total.
- **Problem:** a few broad queries can fill the context, which triggers AL-01.
- **Evidence:** the same W3 round: `"illness"`, `"sick"` and `"Prince Andrew"` at `limit: 20` returned 29,848, 31,639
  and 34,164 characters.
- **Resolved (2026-11-27):** every tool result is kept whole in the event log (`ToolFinished.content`) and has a key,
  `R1`, `R2`..., numbered across the session (`yada.agent.results`). Each model call's budget is decided once,
  recorded (`CallBudgeted`) and used both for the room its preceding round of results is given and for the call
  itself, also by a resumed run; steps are counted across the turn (`BudgetRequest.step`), per-run limits unchanged.
  A round's room, in tokens, is that budget less the smallest context compaction can make (system message, tools,
  question, state, the model's messages, earlier results as stubs within the stub bound, earlier turns left out),
  divided equally among its calls, never more than there is (no minimum; an unused share is not given to another).
  A result larger than its share is shown in part, cut at a line end, ending with how much is unseen and the call
  that reads on; how much was shown is recorded. `read_result {"result": "R#"}` reads a result from its beginning,
  and `{"result": "R#", "next": true}` continues from where the last part shown of it ended (the harness derives the
  positions from the log, so they survive resumes); a read records only the result's key and the characters read
  (`ToolFinished.read`), takes no key, repeats nothing, and each part read is shown on its own. Compaction runs only
  when the calibrated context does not fit, oldest results first, stopping when it does; a stub is the result's key
  and the start of its first line; at most `max_stubs` (10) are kept, the earliest steps whose results are all stubs
  being left out entirely beyond them; a note in the investigation state says that results left out are kept and
  how to find (`investigation_history`) and read (`read_result`) them. The notebook is unchanged.
- **Since (2026-11-28, harness-dev):** results are keyed `E#`, their event's key (ADR 0001). `read_result` and its
  `next` are replaced by `read_event` (tool review 14), which reads any event from a character `offset`; a result shown
  in part ends with the character it continues at, as a fact, and a part read continues with the same arguments and
  the next offset. The `next` behaviour verified below is not yet re-verified with `offset`.
- **Reopened (2026-11-29, ADR 0004):** equal shares and results shown in part are removed; every result is shown
  whole, and only a context that does not fit is reduced (curation, then compaction). Nothing limits what one round
  returns in total again; `read_event` and the stub bound are unchanged.
- **Resolved, superseded by ADR 0004 (2026-11-29):** a round's size is no longer a failure: a context that does not fit
  is reduced (curation, then compaction), the latest round included (AL-01). What large rounds cost, re-sent on every
  later call, is AL-05's. Evaluation of 2026-11-29: no round brought a call near its budget.
- **Verification (2026-11-27):** unit and harness tests (shares, cuts, stub bound, budgets recorded once and kept
  across resumes, reads taking no key and continuing across resumes). Local gpt-oss:20b, W3: with its profile
  (27,648-token prompt budget), answered; with a 12,288-token window (to force cutting), shares stayed at about
  1,350-1,500 tokens through 26 results with no `context_limit` pause, where before the stub bound they fell to
  nothing. With the earlier `start` parameter the model's 6 reads all re-read from character 0 or passed passage
  keys; with `next`, all 4 of its reads continued exactly where the result's shown part ended. Neither 12K run
  answered (see AL-01 and AL-10).

### AL-03: The prompt budget depends on the output limit, not on the model

- **Current behaviour:** the harness reserves the output limit plus 1,024 tokens from the configured context
  (`llm_context_tokens`, 32K by default) to get the prompt budget. The context is a setting, not the model's capacity.
- **Problem:** raising the output limit silently shrinks what the agent can see; models that take 1.05M tokens are run
  as if they took 32K.
- **Evidence:** run-006 used a 16,384-token output limit, so the context had to be raised to 45,056 to keep run-005's
  27,648-token budget; left at 32K, the budget would have been 15,360.
- **Resolved (2026-11-27):** a model's configuration and operating bounds (`context_window`,
  `max_output_tokens`) are a model profile (`yada.model_profile`, `config/models/<name>.toml`, selected by
  `YADA_LLM_PROFILE`), replacing the separate `YADA_LLM_*` settings; the API key stays a setting and is refused in a
  profile. Selecting a profile sets the budget, with no other setting. The harness asks a budget policy
  (`yada.agent.budget`) for every call and enforces its `CallBudget`; `FixedBudget`, the only policy so far, gives
  every call the profile's `max_output_tokens` as its output limit and the rest of its `context_window`, less a
  1,024-token margin, as its prompt budget. Its own output limit (4,096) is a fallback for a model that states none,
  never a restriction. A read is held to half the call's prompt budget. The shipped profiles' bounds reproduce the
  benchmarks' budgets (local: 32,768 / 4,096, as run-005; hosted: 45,056 / 16,384, as run-006, below the models'
  documented 1.05M / 128K), so every one gives a 27,648-token prompt budget. Verified by unit and harness tests and on
  local gpt-oss:20b (smoke test; one benchmark question end to end). The shipped profiles' conservative bounds are
  kept until context management and cost control are addressed, then revisited by experiment.

### AL-04: Budgets are counted in steps only, with no limit on tokens or cost

- **Current behaviour:** a process has a fixed number of investigation steps (model calls; 30 in the benchmark), and
  each resume grants the allowance again.
- **Problem:** with paid models the cost of one investigation is unbounded and unpredictable.
- **Evidence:** run-006, gpt-6.2-sol R4: 70 model calls over 3 processes, 1.77M input tokens, $3.10, three quarters of
  its whole five-question benchmark ($4.19).
- **Decision (2026-11-28): token usage tracking is sufficient for v1; enforcement is deferred.**
  - **Done:** the tokens of every model call, the investigator's and the curator's, are tracked (input, output and
    cached input, as the providers report them). They are summed per run, per turn across all its runs, and per
    session, and the CLI shows the question's and the session's totals (`751df6a`, harness-dev).
  - **Kept:** the existing limits:
    - each call's token budget (the profile's output limit, and its prompt budget);
    - the per-run investigation steps;
    - the single retries of AL-06 and AL-07;
    - `max_steps` for each curation.
  - **Deferred until hosted models are rolled out:**
    - limits on tokens, or on model calls, across a turn's resumes or a session;
    - limits on curations per turn and on time;
    - monetary budgets and cost calculation.

### AL-05: Each call re-sends the whole context, and caching is weak

- **Current behaviour:** every model call sends the full context. The investigation state comes last and changes every
  call, and compaction rewrites earlier parts of the context.
- **Problem:** cost and time scale with context size times the number of calls, and the provider's prompt cache helps
  little.
- **Evidence:** run-006: re-sent input was 97–99% of all tokens; 15–42% of input was served from cache.

## Completion and failures

### AL-06: A reply cut off at the output limit pauses rather than being finalised

- **Current behaviour:** a response that reaches the output limit pauses the turn (`TRUNCATED`); resuming asks again.
  Finalisation is not entered.
- **Problem:** a model that writes long prose replies can spend every resume without submitting.
- **Evidence:** run-005, Qwen3.8 R4: three replies ran past the 4,096-token output limit; each paused and was resumed,
  the question took 37 minutes and used all three resumes.
- **Resolved (2026-11-28):** a response cut off at the output limit is recorded as it came (its text, reasoning and
  tool calls) but never shown to the model again, and its tool calls are never run. The harness tells the model
  (`Retrying`: the response reached the output limit, with the call's limit, reasoning included, and was discarded with
  none of its calls run) and asks it once more in the same run, a call that counts toward the run's steps. If that response is cut off too, or no step is left, the turn pauses
  (`TRUNCATED`, or the step limit) and the user is told; a resumed run tells the model and asks once more in the same
  way. Nothing is continued from a partial response (neither OpenAI's Responses API nor Ollama supports continuing
  reasoning or an incomplete tool call), and the output limit is never raised. The CLI shows each retry. Verified by
  harness tests (calls of a cut-off response not run, the response not shown again, one retry counted as a step, a
  second cut-off pausing, a resumed run retrying, no steps left pausing); not yet measured with models.

### AL-07: A provider error ends the process

- **Current behaviour:** an `LlmError` ends the process and leaves the session `interrupted`; the benchmark runner does
  not resume errors.
- **Problem:** one malformed reply from a model loses the question.
- **Evidence:** run-005, gpt-oss:20b R4: Ollama returned error 500 (`error parsing tool call`) during finalisation; the
  answer was never submitted.
- **Resolved (2026-11-28):** providers still retry network errors and rate limits themselves (the OpenAI providers
  429, 5xx, timeouts and dropped connections, up to the profile's `max_retries`; Ollama none). A response the model
  generated that cannot be used is an `LlmGenerationError`: a tool call without a name or with arguments that are not a
  JSON object (all providers), Ollama's 500 `error parsing tool call`, a stop for tool calls with none (Chat
  Completions), a generation the Responses API reports `failed`. The harness records it (`ModelFailed`) and asks once
  more in the same run, a call that counts toward the run's steps; if that fails too, or no
  step is left, the turn pauses (`MODEL_FAILED`, or the step limit) and the user is told, and a resumed run asks once
  more in the same way. Any other error is not recoverable and is raised at once, as before: the log is left for a
  later run to resume (`yada ask -s`). A pause exits normally, so the benchmark runner resumes it. Verified by harness
  and provider tests (a failure retried once and counted as a step, a second failure pausing, a resumed run answering,
  no step left pausing, other errors raised without a retry, which errors are generation failures); not yet measured
  with models.

### AL-08: A submission's declared status is not checked against what it says

- **Current behaviour:** `submit_answer` validates an answer's form (status, findings, citations), and accepts any valid
  status.
- **Problem:** `not_found` can label a full answer, misleading anything that relies on the status.
- **Evidence:** two Qwen3.6 U4 answers (run-005 and run-006) declared `not_found` while rejecting the false premise and
  answering it; gpt-oss's U4 had three submissions refused for an invalid status.
- **Resolved (2026-11-29):** the final answer has no status (ADR 0001, amendment): `answered` and `not_found` are no
  longer distinguished, and a run ends `answered` with its citations validated apart.

### AL-15: Finalisation can repeat without end when the model never emits the submission

- **Current behaviour:** a reply without a tool call starts finalisation: the model is told to submit and offered only
  `submit_answer`, for `finalisation_attempts` calls, then the turn pauses `UNSUBMITTED`; each resume finalises
  afresh with the same instruction. A reply with no text and no tool call is neither an error (AL-07) nor cut off
  (AL-06), so it is simply asked again.
- **Problem:** a model that does not emit the call never submits, however many times it is resumed, and its answer is
  lost even when the investigation found the evidence.
- **Evidence:** 2026-11-28, Gemma 4 W3 at 32K: after writing its answer as prose, it replied eight times across four
  processes with reasoning ending "I will now call `submit_answer`", then no text and no tool call; its peak prompt
  was 39% of the budget. The same model at 256K submitted. Whether the model ends its turn without the call or the
  runtime drops it is not established; finalisation's instruction is a user message, and Gemma 4's renderer does not
  show reasoning from before the last user message.
- **Cause (2026-11-29):** Ollama 0.34.3 could not parse Gemma 4's `submit_answer` calls, whose citation keys were
  unquoted (`citations:[S15]`); it logged `gemma4 tool call parsing failed` and returned an empty reply, without an
  error (69 of the overnight run's 70 empty replies).
- **Resolved (2026-11-29):** there is no submission tool and no finalisation (ADR 0001, amendment): a reply without
  tool calls that has text is the final answer. An empty reply is asked once more, then the turn pauses
  `model_failed`, resumable. Verified by harness tests; Gemma 4 at 256K re-run on W3, R4 and M4.

### AL-16: An answer can state what the model knows instead of what it found, and nothing detects it

- **Current behaviour:** validation checks that the answer's citation keys name FEUs or blocks shown in the session,
  not that they support it (`final.check`). Nothing compares what an answer says with what the
  investigation reached.
- **Problem:** when an investigation misses part of the evidence, the answer fills the gap from the model's own
  knowledge, and errors there carry the authority of a cited answer.
- **Evidence:** 2026-11-28, W3 at 256K. Gemma 4 never reached the Austerlitz or final-illness passages and grounded the
  Austerlitz stage in the ferry passage, placing the revelation of eternal love at Austerlitz instead of Borodino (a
  major error; quality 0.62 against 0.96 when it read that chapter). Qwen3.6 never read them either, placed the first
  oak before Austerlitz (a listed major error), invented a passage and moved the Austerlitz sky's lines to Borodino
  (0.40).

### AL-21: A citation group containing a range is dropped whole, without a warning

- **Current behaviour:** `final.citations` reads a bracketed group only when every member is a single key (`[S1, S3]`,
  `(S2)`, `【S4】`). A group with a range (`[S3-S5]`, `[S77, S79, S67–S68]`) does not match, so none of its keys,
  single ones included, is extracted. Keys of other kinds (`D3`, `H80`, `E9`) are not citations either.
- **Problem:** the answer's citations, sources and validation omit what it cited, and validation can still say `valid`
  (or `unverifiable` when nothing else is cited): nothing tells the user or the record that citations were lost.
- **Evidence:** 2026-11-29 evaluation (`eval/corpus/benchmark/evaluations/eval-2026-11-29/hybrid/README.md`): 17 of 70
  answers cite ranges; N1-02 cites about 99 keys and 4 were extracted. Qwen3.6's C8 (`[S3-S5]` only) was recorded
  `unverifiable`. All 7 configurations wrote ranges except Gemma 4. Judged on extracted citations only, these answers
  lost grounding; the sensitivity analysis without it moves configuration means by up to 0.04 and no ranking.
- **Resolution (2026-11-29):** ranges are read, of any size, recorded as one citation and checked against the keys
  shown; a group's members are read one by one; malformed `S#` members are reported; other kinds of keys are ignored
  (ADR 0001, amendment to decision 2; `final.citations`, `final.check`). Replayed on the evaluation's 70 answers: the
  17 gain their ranges (Sol's N1 4 → 99 keys, Astra's N1 4 → 48, Qwen3.6's C8 0 → 3); none has a malformed member.
  The recorded results are unchanged.

### AL-25: Square-bracket citations inside a parenthetical clause are not extracted

- **Current behaviour:** `final.citations` reads the first bracket pair that holds no other bracket of its own kind
  (`_GROUP`). When an answer writes square-bracket citations inside a parenthetical clause on one line, the round group
  is matched first and takes the square brackets in with it, so the square group is never read on its own. The group's
  members are then split at commas and semicolons:
  - `(… the inductive principle [S1, S26])`: the members `'… the inductive principle [S1'` and `'S26]'` are reported as
    malformed, and neither key is extracted;
  - `(see the principle [S1])`: the only member doesn't start with a key, so the group isn't treated as a citation.
    The key is neither extracted nor reported.
- **Problem:** what the answer cites at that point is missing from its citations and sources. With a comma, validation
  falls to `partially_valid` and the record carries misleading warnings, although the keys are well formed. Without
  one, the citation is lost silently, and validation can still say `valid`.
- **Evidence:** regression check of 2026-12-05 (`eval/corpus/benchmark/results/regression-20261205-gemma4-31b/`):
  Gemma 4's R4 wrote `(which is empirical and probabilistic because it relies on experience and the inductive principle
  [S1, S26])` and was recorded `partially_valid` with two warnings. Both keys are cited elsewhere in that answer, so no
  source was lost there. Both forms reproduce with `final.citations` directly. Not seen in the evaluation of 2026-11-29:
  its answers were replayed under AL-21, and none had a malformed member.

## Investigation behaviour

### AL-09: How deep an investigation goes is entirely up to the model

- **Current behaviour:** the harness sets an upper limit on steps but requires no coverage before submission; the
  completion criteria are prompt text only.
- **Problem:** with the same agent and questions, investigations range from cursory to exhaustive, and answers miss
  core points that the evidence holds.
- **Evidence:** across the same five questions, gpt-6-luna made 14 tool calls and read 3 of 56 evidence passages in
  full; gpt-6.2-sol made 145 and read 36. Run-005: Gemma 4's M4 rested on one search. Hybrid evaluation: core criteria
  missed despite available evidence (e.g. M4-05, warning rather than compelling; X3-06, the limits of No. 78).
- **Since (2026-11-28, harness-dev):** the investigation state ends each call with the turn's content coverage per
  document (how many content blocks have been presented completely, partially or not at all, and how many are
  unavailable), and `read_coverage` reports it by section or as stretches not covered (tool review 12). Nothing
  requires coverage before submission; the effect on depth is not yet measured.

### AL-10: The notebook and investigation-tracking tools go unused

- **Current behaviour:** notes, the investigation history, reading coverage, `list_passages`, `list_blocks` and
  `read_page` are available to the model. Since 2026-11-28 (harness-dev): `list_notes`, `search_notes`, `read_note`,
  `create_note`, `update_note` and `delete_note`; `read_coverage`; `list_events`, `read_event` and `search_events`;
  `list_feus`, `list_blocks` and `read_page`, all redefined under ADR 0003. Whether models use them is not yet
  measured.
- **Problem:** investigations rely on searches, `read_section` and context that compaction discards; nothing carries
  what was learnt across steps.
- **Evidence:** run-005: one `create_note` across four models; no `investigation_history`, `reading_coverage`,
  `list_passages` or `list_blocks`. Run-006: no notes at all; `read_page` twice (gpt-6.2-sol).
- **Seen since AL-02 (2026-11-27):** with results kept and readable (`read_result`, `investigation_history`) and a
  note in the investigation state saying so whenever anything is left out, gpt-oss:20b still did not use them to
  keep its progress: on W3 with a 12,288-token window it read on in 4 of 18 results shown in part, never read a
  second part of the same result, never called `investigation_history`, and repeated earlier searches instead.

### AL-11: Earlier reasoning is dropped, and reasoning is the weakest dimension

- **Current behaviour:** the context keeps reasoning only on the model's last message; with notes unused (AL-10),
  nothing else carries the model's reasoning from step to step.
- **Problem:** synthesis across steps depends on what the model rebuilds each time. The evidence shows a coincidence,
  not a demonstrated cause.
- **Evidence:** hybrid evaluation: reasoning is the lowest-scoring dimension for every model below the gpt-6.2 pair,
  and the dimension on which the judges disagreed most.
- **Seen since (2026-11-28):** reasoning errors occur with the evidence in hand. On W3 at 32K, Qwen3.6 read the
  evidence for every stage and still misdated the second oak and reversed the order of feelings in the final illness;
  overnight at 256K, with the final-illness passages read, it misplaced the "particle of love" thought. Every model
  message now keeps its reasoning (`5777ab3`, harness-dev); its effect is not yet measured.
- **Resolved (2026-11-29):** earlier reasoning is no longer dropped: every model message keeps its reasoning in the
  context (`5777ab3`). The evidence no longer holds: in the evaluation of 2026-11-29 (`eval/corpus/benchmark/
  evaluations/eval-2026-11-29/`, revised assessment) reasoning is not the weakest dimension for any configuration
  (Qwen3.6 3.5, Gemma 4 3.4, Qwen3.8 3.9, GPT-6 Luna 3.6, the others 4.0, against completeness 2.8 to 4.0 and
  grounding 2.1 to 4.0). Whether keeping reasoning caused this is not shown: the harness, bounds and judges changed too.

### AL-17: Unproductive searches are repeated until the steps run out

- **Current behaviour:** the model chooses every query; nothing shows it that a run of searches has returned nothing
  new, or that it is looking for something the documents may not contain.
- **Problem:** an investigation can spend its whole allowance, and its resumes', on near-identical searches,
  including searches for a scene the model misremembers, and never reach the evidence it needs.
- **Evidence:** 2026-11-28, W3 at 256K. Gemma 4 made 11 word searches for the Austerlitz sky ("Austerlitz sky",
  "Austerlitz lying sky", "Austerlitz sky lying"...), none of which could match: the passages do not contain
  "Austerlitz". Qwen3.6 spent about 30 calls over three step-limit pauses looking for a deathbed scene "with Pierre,
  Natasha and the moon at the window" that does not exist as it remembered it ("moon window dying", "night moon shining
  window room Pierre"...). Earlier: gpt-oss:20b re-ran the same searches on W3 at 12K (AL-01).
### AL-27: Content already read in a turn is read again after its context is curated

- **Current behaviour:** after the turn's history was curated to fit a smaller model's prompt budget, the model read
  again, from its first part, a section the turn had already read part by part.
- **Problem:** steps of a limited allowance go on content the turn already presented, and fewer remain for what it has
  not.
- **Evidence:** model-selection check of 2026-12-05 (step 9, scratch library, a turn asking for Chapter II of *On
  Liberty* and Books 4 and 5 of the *Meditations* in full). Gemma 4 read parts 1 to 7 of the chapter and paused at its
  step limit. The turn was resumed with gpt-oss:20b (a 32,768-token window); Gemma 4 curated its history twice, and
  gpt-oss:20b then spent 7 of its 8 steps reading parts 1 to 7 again (the same passages, S16 to S49) before reading
  part 8. The other runs of that turn continued from where the previous one stopped (Qwen3.8 read parts 11 to 16; GPT-6
  Luna read the *Meditations*, which no run had read). Seen once. AL-10 (context that compaction discards) and AL-17
  (repeated searches) do not cover a repeated read.

## Retrieval and corpus

### AL-18: Semantic search can rank a key passage below unrelated ones

- **Current behaviour:** `search_passages` returns the FEUs whose embeddings are nearest the query, in that order.
- **Problem:** a passage that answers the query can rank below unrelated ones, or outside the results, so finding it
  depends on the model reading past the top results.
- **Evidence:** 2026-11-28, W3: "Prince Andrew lying on the battlefield of Austerlitz looking at the sky" returns an
  unrelated Chapter XXIV passage (p. 1287, the magic lantern) first and Chapter XIX (p. 483, regaining consciousness
  under the sky) fourth; Book Three, Chapter XVI (the wounded Andrew looking at the sky, W3-E1) is not in the top
  five. Overnight Gemma 4 read the fourth result (0.96); today it did not (0.62), with identical results.

### AL-19: PDF text keeps legacy private-use glyph codes (dashes, bullets) that display as nothing

Recorded 2026-11-28 as "PDF text extraction drops em dashes, joining the words around them"; diagnosed 2026-11-29: no
character is lost. **Deferred: a text normalisation improvement**, not source character loss.

- **Current behaviour:** where a PDF's font has no `/ToUnicode` map and names a glyph outside the standard set, MuPDF
  maps the glyph name through the Adobe Glyph List to a Private Use Area code point, and YADA stores it as it comes:
  War and Peace's dashes are U+F6DE (`threequartersemdash`), Loper Bright's bullets U+F0B7 (SymbolMT). YADA does not
  normalise them.
- **Problem:** most fonts draw these code points as nothing (or a box), so the text people, judges and models see has
  no visible dash ("sky\uf6dethe lofty sky" reads "skythe lofty sky"), and quoted text differs from the source. Search
  is not affected, by design: lexical normalisation (`yada.lexical.normalise`) makes private-use characters separate
  words, so both full-text indexes split at U+F6DE (the phrase "nothing but the sky the lofty sky" finds the passage;
  the stemmed index stores "sky the lofti sky"). The effect on embeddings is not measured.
- **Diagnosis (2026-11-29), traced on W3-E1 (War and Peace, page 466):**
  1. *PDF* (pdfTeX 1.40.16; the stored copy is byte-identical to `eval/corpus/benchmark/files/`): the text fonts are
     Type1 Antykwa Półtawskiego subsets with no `/ToUnicode`; their encoding's `/Differences` give code 182 the name
     `/threequartersemdash`, a ¾-em dash (its glyph is 0.75 em wide).
  2. *MuPDF / PyMuPDF 2.1*: `get_text`, `rawdict` and `get_texttrace` all give U+F6DE, Adobe's legacy code for that
     glyph name.
  3. *YADA's extractor* (`extractor.page_blocks`) and the stored units: U+F6DE, unchanged.
- **Evidence:** benchmark corpus (`~/.local/share/yada-benchmark-eval-20261129`): War and Peace, 2,073 U+F6DE in 974
  of its 2,217 units, against one U+2014; Loper Bright, 5 U+F0B7 (page 86, "• Under the Public Health Service Act");
  the other seven documents have no private-use characters (the 9/11 Report, Mill, Marcus Aurelius and Loper Bright
  have proper dashes). In the evaluation of 2026-11-29 all seven configurations were shown U+F6DE in tool results (452
  times); no answer reproduced it. The evidence metric normalises U+2010 to U+2015, not U+F6DE; no W3 ground-truth
  quote contains a dash, so no measure is known to be affected. No answer's score is known to have depended on it.
- **What a fix involves (not done):** mapping the known legacy private-use glyph codes (Adobe's U+F6xx, Symbol's
  U+F0xx) to their standard characters in YADA's text processing after extraction; stored text changes, so documents
  must be re-ingested.

### AL-20: Section labels do not identify the part of the document they belong to

- **Current behaviour:** a section's key is shown with its own heading only (e.g. `[H20] Chapter XVI`), with pages; the
  book or part it is in appears only in an outline or a passage's path.
- **Problem:** in a document whose chapter titles repeat (War and Peace has a Chapter XVI in several books), a section
  key's label does not say which one it is.
- **Evidence:** 2026-11-28, W3 at 256K: both weak runs (Gemma 4, Qwen3.6) read a "Chapter XVI". Not shown to have
  changed an answer.
- **Deferred (2026-11-29):** a section's place in the document (book, part) is not given by the document; YADA infers
  the hierarchy from its visual structure (headings and their levels), so an ancestor path in a label would be inferred
  too, not read. Labels already distinguish identically named sections by their pages: in the evaluation of 2026-11-29,
  Sol's W3 sources list `Chapter XVI · p.466-467` and `Chapter XVI · p.1637-1638`, and tool results give each section
  key its pages (`[H15] Chapter XVI · p.1638-1639`).

### AL-22: PDF text keeps line-break hyphenation, splitting words

- **Current behaviour:** a word hyphenated across a line break is stored, and shown, as its two parts with a hyphen and
  a space ("suf- fering"): the PDF reader joins PyMuPDF's lines with spaces and repairs nothing, by design
  (`providers/parsers/pdf/content.py`, "no de-hyphenation or other repair"). Lexical search joins them again
  (`yada.lexical.normalise`: a lowercase letter, a hyphen, a space or line break, a lowercase letter), so "diplomacy"
  finds "diplo- macy". The same rule joins a dash printed as a hyphen and a space: Darwin's "origin of species- that
  mystery of mysteries" is indexed as "speciesthat".
- **Problem:** text shown to people, judges and models, and quoted from it, differs from the source; and where a
  document prints dashes as a hyphen and a space, lexical search loses the words on both sides ("species that" does
  not find that passage; nor would "species").
- **Evidence:** stored units of the benchmark corpus (2026-11-29), word-hyphen-space-word occurrences: the 9/11 Report
  3,044 in 1,060 of its 1,206 units ("suf- fering", "includ- ing", "diplo- macy"), War and Peace 1,445 in 907 ("some-
  thing"), Marcus Aurelius 705, Mill 693 (including dashes: "writings- the"), Darwin 264 (mostly dashes, Darwin having
  no dash characters: "species- that", "work- the"); 14 to 41 in the Federalist Papers, RFC 9110 and Loper Bright, none
  in Russell. A judge of the evaluation of 2026-11-29 checked quotations by hand because of it ("precau- tions"). The
  phrase "species that" does not find the Darwin passage. No score is known to have depended on it.

### AL-23: A passage or block can be a fragment too small to stand as evidence

- **Current behaviour:** blocks are the document's own (PyMuPDF's blocks, reconciled), whatever their size, and a block
  can be cited on its own; a passage can likewise hold only a heading or a number.
- **Problem:** a citation can point at a fragment that cannot support a claim by itself ("better!", "MAY",
  "[RFC2324]", a page's heading), so a reader or a judge must find the surrounding text elsewhere, and a citation's
  validity says nothing about it.
- **Evidence:** evaluation of 2026-11-29, judges' reports: W3-02's S101 is "better!" (of "So much the better!"),
  H3-01's S17 "MAY", C8-04's S5 "[RFC2324]", X3-04's S34 the heading "Opinion of the Court" alone; some passages are
  cut mid-sentence and continue in the next key (N1-01's S219). Stored units under 20 characters: 225 of 6,466 (the
  Federalist Papers 106, War and Peace 73: headings such as "CONTENTS", "Chapter 1", page numbers).

### AL-24: Words set apart in a sentence become blocks of their own, leaving gaps

- **Current behaviour:** in RFC 9110 the requirement keywords (MUST, MUST NOT, SHOULD, MAY) come out of extraction as
  one-word blocks of their own, after their paragraph, and the paragraph keeps an empty gap where each was. The cause
  (the PDF's layout of the keywords, PyMuPDF's block division, or YADA's reconciliation) is not established.
- **Problem:** the sentences shown lose their normative force ("recommended a maximum of five redirections ( )"), and
  a model or reader must reassemble them; the keyword alone is a fragment (AL-23).
- **Evidence:** evaluation of 2026-11-29, H3 (redirect status codes): the tool results shown to the seven
  configurations hold keyword-only blocks 48 times (SHOULD 29, MAY 9, MUST NOT 6, MUST 2, SHOULD NOT 2), e.g. page
  133, `[S45]` "…recommended a maximum of five redirections ( )…" followed by `[S46] MAY` and `[S47] SHOULD`. The
  question's criteria note the dropped keywords, and its judge did not count quotations missing them as misquotations.
  No stored unit consists of a keyword alone: the gaps are in the units too, the keywords only in blocks.

## Providers and records

### AL-12: Reasoning with tools needs the Responses provider, and loses continuity on resume

- **Current behaviour:** OpenAI's Chat Completions API refuses function tools with reasoning on its current models; the
  Responses provider keeps the model's encrypted reasoning in memory only, so a resumed process sends the conversation
  without it.
- **Problem:** reasoning models must use one particular provider, and long investigations that pause lose their own
  reasoning.
- **Evidence:** smoke tests (2026-11-26): every current reasoning model refused tools over Chat Completions, and
  gpt-6.2-astra and -sol refuse reasoning effort `none`. Run-006: gpt-6.2-sol's R4 was resumed twice, losing its
  reasoning continuity at each resume.

### AL-13: Little of the model's reasoning reaches the record

- **Current behaviour:** the trace keeps only the reasoning summaries the provider returns.
- **Problem:** for the strongest models the trace shows almost none of why they acted as they did.
- **Evidence:** run-006: gpt-6.2-astra reasoned in 6 of 17 responses and gpt-6.2-sol in 19 of 103, each returning
  summary text once; gpt-5.6-luna returned summaries for 11 of 19.

### AL-14: Hosted models cannot be identified exactly or checked in advance

- **Current behaviour:** OpenAI's model listing gives no capabilities, so the provider assumes tool support; a
  response's revision is whatever model name the service reports.
- **Problem:** unsupported settings surface only at the first call, and when the service reports an alias, the exact
  model version is not recorded, so a later run may silently use a different model.
- **Evidence:** gpt-6.2's refusal of reasoning effort `none` appeared only at the first chat. Run-006 responses named
  `gpt-6.2-astra` and `gpt-6.2-sol` with no dated snapshot, where gpt-4.1's named `gpt-4.1-2025-04-14`.

### AL-26: A local model's call can go unanswered within the timeout at a large context

- **Current behaviour:** an investigator's call to Ollama that is not answered within its profile's timeout fails the
  run, and the turn is interrupted; a resume makes the same call again. The shipped local profiles set no investigator
  timeout, so it is the default of 600 seconds (the 3,600 seconds in Gemma 4's profile are its curator's).
- **Problem:** a turn whose context had grown could not continue on either local model it was tried with; it continued
  only on a hosted one.
- **Evidence:** model-selection check of 2026-12-05 (step 9, scratch library, the M4 Max with 64 GB). In one turn,
  Qwen3.8's calls with 37,774 to 47,767 input tokens were each answered in under about a minute. Its next call, after a
  24,000-character section read, was not answered within 600 seconds twice (18:19 to 18:29 and 18:29 to 18:39), and
  Gemma 4 31B's call at the same step was not either (18:40 to 18:50): "Ollama at http://localhost:11434 did not answer
  within 600 seconds" each time. The size of the call that went unanswered is not recorded. GPT-6 Luna answered the
  same step in seconds (44,732 input tokens by its own count). Qwen3.8's first call of that run, the first after the
  switch to it, was answered about four minutes after the run began. The cause is not established.
