# Context curation: Raven's Curator and IterResearch

*How Raven's Context Curator and IterResearch build a bounded context, checked against their code, and how close each comes to YADA's proposed curation call. No design decisions are made here.*

Verified 2026-11-27 against these sources:

- **Raven**
  - [EverMind-AI/Raven](https://github.com/EverMind-AI/Raven).
  - The Curator's code is read at `b73df6d4~1`: the last commit before it was retired.
  - Main files: `raven/context_engine/curator.py` (914 lines) and `raven/context_engine/segments/curator.py` (415 lines).
- **IterResearch**
  - The paper: [arXiv 2511.07327](https://arxiv.org/abs/2511.07327), HTML v2 of 31 Jan 2026.
  - Its code, [Chen-GX/IterResearch](https://github.com/Chen-GX/IterResearch), at `f84fdc7`.
  - The companion paper: [WebResearcher, arXiv 2509.13309](https://arxiv.org/abs/2509.13309).

A paper finding marked *(summary-only)* came from a tool's summary of the paper rather than its verbatim text. Everything else was read in the text or the code.

## 1. Which "Curator"

Raven uses the name for two different things. Mixing them up is easy, because secondary write-ups do.

- **The Context Curator** builds the main agent's next context window. This is the subject of this report.
  - It was the default history strategy until 26 Oct 2026, when `compacting` replaced it as the default (commit `dacfc64c`, v0.2.6).
  - It was retired entirely on 20 Nov 2026 (`b73df6d4`, PR #1366).
- **The Harness Curator** (`experimental/curator/`) rewrites an agent's Memory, Planning, Capability and Action strategies over rounds.
  - It is what the README and the paper ([arXiv 2609.33439](https://arxiv.org/pdf/2609.33439)) mean by "Curator". It has nothing to do with context exhaustion.

## 2. Raven's Context Curator, as implemented

### What it is

The Curator is a separate, bounded tool-calling loop. It runs before the main agent's model call and only selects history. CONTEXT.md describes it like this: it "never answers the user and never runs user-facing tools." Its output is a `ContextPlan`, which a deterministic assembler validates and applies.

### What information it receives

**The manifest.** The harness builds a manifest of the whole session (`build_manifest`). There is one item per message, with these fields:

- id, role, token count and turn number
- tool group
- a 240-character snippet and a 420-character "summary". The "summary" is just a longer prefix of the message, not a summary.
- up to 16 keywords, from a regex with a 10-word stoplist
- a relevance score
- the flags protected, pinned and archived, and an archive reference

The manifest is persisted between turns in `memory/.curator/manifest/`.

**The model's first message.** The Curator model's first message is a JSON payload (`_curator_input_payload`) holding:

- the current user message, cut to 1,200 characters
- the budget
- counts for the manifest
- the **last 12** manifest items
- the **top 40** items by relevance
- the stored working state

**Its tools.** Eight tools give it the rest:

- `curator_search_history`
- `curator_retrieve_archived`, which returns at most 12K tokens, as snippets or exact text
- `curator_read_memory`
- `curator_set_relevance`
- `curator_archive_messages`
- `curator_update_working_state`
- `curator_check_budget`
- `curator_build_context`, which submits the plan

### How it decides relevance

Relevance is a stored number between 0 and 1, plus heuristics. There is no semantic scoring.

**Default scores:**

| Message | Relevance |
|---|---|
| Any message, by default | 0.5 |
| The last 12 messages | at least 0.75 |
| The first `protect_first_n × 2` messages (6 by default) | at least 0.8 |
| Pinned skill fetches | at least 0.9 |
| An archived message | capped at 0.45 |

**How scores change:**

- The model can rewrite scores with `curator_set_relevance`.
- Search is the count of keywords a query shares with a message, plus its relevance, plus 0.25 if it is recent.
- `relevance_decay` (0.95) and `relevance_reference_boost` (0.15) are declared in the config, but no engine code reads them.

### Does it know the original question and the investigator's objective?

**Only partly.** It sees the **current user message**, cut to 1,200 characters, and nothing else about the task.

The turn's `task_brief` and `task_done_when` are passed to it. A comment at `segments/curator.py:173` says, in Raven's words, "the curator reads `current_message` off the turn it is handed and nothing else".

The original question survives only in two cases:

- it is among the first three exchanges, which are protected; or
- the Curator itself wrote it into the working state.

The main agent's current objective is not available at all. The Curator reconstructs it from snippets, if it does so at all.

### How it handles a history bigger than its own context

**It never loads the history.** It reads the 52-item manifest digest and searches or retrieves on demand. Its own conversation is bounded only indirectly:

- at most 12 steps
- 2,048 output tokens per step, at temperature 0.1
- 12K tokens per retrieval

There is no budget for its own context. A config key, `curator_timeout_seconds` (30), exists, but the engine code does not read it.

### When it runs, and how the result is bounded

**It runs once per user turn**, at context assembly (`turn_path.py:3320`). It does not run before each model call within a turn.

**The fast path.** If the history is under `fast_path_threshold` (0.60) of the room for history, the history passes through unchanged and no model call is made.

**The slow path.** Otherwise the slow path runs, and the deterministic assembler bounds the result:

- It takes the plan's message ids and adds the pinned ones.
- It keeps tool calls together with their results.
- It drops the lowest-priority groups that are not protected until the context fits (`HistoryTrimmer.trim`).
- It refuses a plan that breaks the tool-call structure.
- It returns errors so the Curator can retry.

**The fallback.** If the loop fails, ends without a plan, or runs 12 steps without an accepted one, a deterministic plan applies instead. It includes the protected messages, the top 12 by relevance and the last 16.

**How often it ran.** A comment in the code (`segments/curator.py:283`) gives the only usage evidence I found: "over a 3h20m, 114-call deck run this ran once, and zero times in another".

### How it preserves evidence references and progress

These are its weakest points.

**Archive references never reach the main agent.**

- "Archiving" writes a verbatim copy to disk, with a reference of the form `path#first-last`. The session log is not changed.
- The main agent gets no stub, no reference and no tool to retrieve an archive. A message that is not selected simply disappears from its window.
- Three plan fields are parsed but never applied by the assembler: `include_archive_refs`, `drop_message_ids` and `memory_sections`. An archive the Curator "includes" therefore never reaches the main agent.

**Progress reaches the main agent only as one string.**

- The working state holds goals (up to 8), open threads (up to 12) and decisions (up to 20), each cut to 400 characters. The Curator writes it, and only the Curator reads it.
- The main agent sees only the plan's `working_state_injection` string, which goes into the system prompt as "# Curator Working State".
- On the fallback path that string is the fixed sentence "Curator fallback selected protected, relevant, and recent messages." So progress is lost exactly when the Curator fails.

### Evaluation and why it was retired

- I found no published evaluation of the Context Curator.
- The retirement commit gives no reason beyond "`compacting` is now the only registered strategy".
- Its replacement, compacting (section 4), reverses several of the Curator's choices:
  - The main agent can read references back.
  - The summarising call is fixed and has a known structure, instead of an open-ended loop.
  - Every rung up to the summary is deterministic.

## 3. IterResearch, as published and implemented

### What the model receives in each round

Each round's state is:

- the **question**, always (the paper calls it "the constant objective", §3.1.2)
- the **previous report**
- the **last tool call and its response**

Nothing else is kept. §3.1.2 says: "The historical trajectory ... is deliberately discarded, with only the synthesized knowledge preserved in M_{t+1}."

The code confirms this. `run.py` replaces the messages with a single user message every round (`messages = [{"role": "user", "content": cur_turn}]`). The prompt is built from the question, the report, the action and the observation (`format_context`).

### Who curates

**The investigating model itself, in the same call as its action.** Each response must contain:

- `<report>`
- then either `<tool_call>` or `<answer>`

The format is checked and retried up to 5 times.

There is no separate curation call. The only separate model call is in the `Visit` tool, which needs a `goal`. A summary model (Qwen3-235B in the reproduction) extracts `rational`/`evidence`/`summary` from the page *for that goal* before the agent sees it. That is question-aware compression, but at the level of a single observation.

### How relevance is decided

The model decides what to carry forward, guided by the prompt (`prompts/prompts.py`). The prompt asks it to:

- "compile a comprehensive and complete documentation of all currently collected information, conclusions, data, and findings ... capture ALL important information without any omissions ... with corresponding sources clearly annotated";
- "**directly record the actual information content rather than using referential markers or summaries**";
- separate confirmed facts, highly credible inferences and hypotheses;
- "never omit key actions and results, even if these actions or results do not meet expectations";
- end with a "Next Steps Plan".

### When it runs, and the bound

**Every round, unconditionally.** There is no pressure trigger.

**The bound.** The context is about the size of the prompt plus the report, the call and the observation:

- The observation is cut to 32K tokens (`MAX_OBSERVATION_TOKENS`).
- The paper describes "a constant 40K token workspace" (§4.4).
- The report has **no length limit** in the code. It is bounded only by the model's output.

### Evidence references and progress

- **Progress** is the report's "Progress Achieved" and "Next Steps Plan".
- **Evidence references:**
  - Sources are to be "annotated" in the text, as URLs.
  - The prompt explicitly forbids referential markers.
  - Once text leaves the report, the agent cannot recover it.
  - `records` keeps the full trajectory, but only for the output files.

### Evidence and limitations

- **The released code** is "a reproduction version"; the original "we are unable to release". It defaults to `MAX_TURN = 25`.
- **Results with training.** The headline results use a Qwen3-30B-A3B trained with rejection-sampling fine-tuning and then EAPO reinforcement learning (§3.2, §4.1).
- **Results from prompting alone** (§4.5), on o3 and DeepSeek-V3.1 against ReAct: BrowseComp +12.7 and +19.2 points. The absolute scores are only in a figure I could not read.
- **The 2048-interaction scaling claim** appears with two inconsistent sets of numbers: 5.5%→50.1% in §4.4, and 3.5%→42.5% in the abstract.
- **No limitations section**, and the paper does not analyse what is lost from the report or repeated searches.

## 4. A third data point: Raven's replacement, `compacting`

Raven replaced the Curator with `compacting`. It is the closest shipped analogue to what YADA already has.

**When it runs:**

- It runs at assembly, and again when a provider refuses a prompt as too long.
- It compacts above roughly 80–90% of the window, scaled to the window's size, down to 40%.

**What it does, step by step:**

1. Pass the history through unchanged.
2. Replace large tool results with a one-line record and a `[[ref session/...#n]]`. The main agent reads these back byte for byte, in pieces, with `context_retrieve`. This is very close to our `[R#]` and `read_result`.
3. Drop whole groups behind a deterministic fold.
4. Have a single summarising call on the turn's model write an **eight-section checkpoint**:
   - Goal
   - User Constraints (quoted)
   - Decisions
   - Artifacts
   - Findings
   - Open Threads
   - Next Step
   - Pointers

**Safeguards around the checkpoint:**

- The checkpoint must keep every reference with its fact.
- References the model invented are removed by validation.
- Each checkpoint folds in the previous one; checkpoints are chained (`supersedes`) and survive restarts.
- If the summariser could not be shown everything, it is told so and asked not to claim completeness.

**How it was verified:** live runs, including qwen3.6-27B at a 40K window, with planted facts recalled correctly. The commit message for `dacfc64c` reports these. I found no benchmark.

## 5. Side by side

| | Raven Context Curator (retired) | IterResearch | Raven compacting (current) | **YADA's emerging idea** |
|---|---|---|---|---|
| Separate curation call | Yes: a loop of up to 12 steps | No: the same call as the action | Yes: one summarising call | Yes |
| Trigger | Each user turn, if history ≥ 60% of room | Every round | Over about 80–90% of the window, or overflow | Context pressure |
| Sees the question | Current message only, 1,200 chars | Always, verbatim | Conversation; the turn's question is kept out of dropped ranges | Intended |
| Sees the agent's objective | No (`task_brief` passed but unread) | Its own previous report and plan | "Goal", "Next Step" sections | Intended |
| Input larger than its own window | Manifest of snippets and keywords, plus search | Never arises: previous report and last observation only | Replays what fits; told when it was shortened | To decide |
| Output | Message ids to keep, plus one working-state string | Free-text report and plan | Eight fixed sections, with references | Bounded context |
| Bound enforced by | Deterministic trimmer and validator | 32K observation cut; report unbounded | Trigger and target ratios, deterministic rungs | To decide |
| References reach the agent | **No** | **No (forbidden)**; URLs in prose | **Yes**, validated, retrievable | Required |
| Raw record recoverable | Session log, not by the agent | No | Yes (`context_retrieve`) | Yes (log, `read_result`) |
| Failure path | Deterministic fallback; progress lost | Format retries | Deterministic fold if summary fails | To decide |
| Evidence | None published; rarely ran; retired | Paper; mostly a trained model | Live smoke runs | — |

## 6. Does an existing approach cover YADA's idea?

**None covers it as stated:** a separate call, triggered by pressure, that builds a bounded context from the event log, knows the question and keeps evidence references.

- **Raven's Curator** comes closest in *form*: a separate call, triggered by pressure, over a manifest of the log, behind a deterministic validator. But it was weak where YADA needs strength:
  - It barely knew the question, and its keyword relevance had no idea of the question at all.
  - It could only keep or drop whole messages.
  - Its references never reached the agent.
  - Half its plan was ignored.
  - It rarely ran, and was retired without a published evaluation. That is a caution, not proof it fails: no reason was given.
- **IterResearch** comes closest in *effect* on progress. Its report knows the question and is rebuilt every round, with a next-step plan. But:
  - It is not a separate call and is not triggered by pressure.
  - It deliberately drops references and raw records.
  - Its strongest results depend on a trained model.
- **Raven compacting** comes closest to YADA's *infrastructure*: references that can be read back, checked in a structured summary that folds in the last one.

## 7. Limitations that remain open for YADA

None of the three sources resolves these questions.

1. **Curation within one long turn.**
   - Raven's Curator ran between user turns; YADA's problem is one long investigation turn.
   - IterResearch curates every round, but at the cost of its whole design.
   - Nobody shows a pressure-triggered curator running between steps of a single investigation.
2. **The curator's own input bound.**
   - The full log can outgrow the curator's own window.
   - The answers on record are a lossy manifest (Raven's Curator), an incremental fold of the previous state plus what is new (IterResearch, compacting), or a shortened replay with a warning (compacting).
   - Choosing between selecting from scratch and folding incrementally is the first decision.
3. **Selecting versus writing.**
   - Selecting keeps evidence verbatim, but it cannot shrink below the messages that matter, and it does not record progress.
   - Writing compresses, but it risks loss and invented references.
   - Raven ended up doing both: deterministic shrinking first, then a structured summary.
4. **Reference integrity.**
   - Only compacting checks references against the record.
   - YADA's `R#`/`S#` keys allow the same deterministic check.
   - No source measures how often a curator drops or misattributes evidence.
5. **What "aware of the question" means.**
   - Everyone passes the question. Nobody evaluates whether the curated context serves it better than recency.
   - The investigator's *current* objective is not visible to a separate curator unless it is recorded somewhere: a plan, the notebook, or the last model message.
6. **Small models.**
   - IterResearch's prompting gains were measured on o3 and DeepSeek-V3.1; its main results are from a trained model.
   - Raven's Curator kept its output small and fell back deterministically, which suggests its authors expected failures.
   - No source tests gpt-oss-class models on a closed corpus.
7. **Repeated calls.**
   - None of the three detects repeated tool calls (AL-10 territory).
   - Only compacting's "Findings"/"Open Threads" and IterResearch's "never omit key actions … even if [they] do not meet expectations" address them indirectly.
8. **Cost and when to curate.**
   - Each curation adds model calls: up to 12 for the Curator, or a report on every round for IterResearch.
   - Raven's thresholds meant the Curator rarely ran. Compacting runs late (80–90%) and stops at 40%, so it runs seldom.
9. **What happens when curation fails.**
   - Raven's fallback kept the context valid but lost progress.
   - A design for YADA needs a failure path that still keeps progress visible.

This report builds on *Agent context exhaustion and continuity* (`reports/`), where these systems belong to the "workspace reconstruction" and "model-written summaries" families.
