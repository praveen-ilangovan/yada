# How open-source agent frameworks handle context exhaustion and keep progress across long runs

Research date 2026-11-27. Most findings come from the current `main`/`master` source of each repository, read through the GitHub API on that date, plus the official docs. File links point to `main` and may move. Where a claim comes only from docs or a search snippet and not from code, the bullet says so.

## 1. OpenHands: the condenser system, condensation events in the event stream, and published results

### Takeaway
The maintained OpenHands condenser now lives in the separate `software-agent-sdk` repository and offers one main strategy: `LLMSummarizingCondenser`. Once the view passes 240 events, or a token cap, or on an explicit request, it replaces roughly the older half of the view with one structured summary. Forgetting is recorded as a tombstone-style `Condensation` event in the append-only log, so the raw events are never deleted. The older strategies (observation masking, recent-events, amortized forgetting, LLM attention, structured summary) existed only in the V0 `openhands/memory/condenser/impl` package, which was removed on 2026-04-24. The published evidence is small: on an unstated subset of SWE-bench Verified, the blog reports 54% solved with the condenser against 53% without, and up to 2x lower cost per turn.

### Cited Findings
- **Where it lives and what it does now.** The SDK README describes the default: "At regular intervals, or when requested by the agent or a user, the context window is condensed by replacing the first half of all events with a single summary event." The stated rationale has four parts:
  - It bounds the cost of each completion.
  - Condensing regularly keeps the cost of rebuilding the prompt cache low.
  - Summaries are themselves re-summarized later, so early information carries forward.
  - The back half of the context is left untouched.
  — [condenser/README.md](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/README.md)
- **Shipped condensers.** The SDK's condenser package contains only `llm_summarizing_condenser.py`, `no_op_condenser.py`, `pipeline_condenser.py` (which chains condensers in order), `base.py` and `utils.py`. — [SDK condenser directory](https://github.com/OpenHands/software-agent-sdk/tree/main/openhands-sdk/openhands/sdk/context/condenser)
- **`LLMSummarizingCondenser` defaults:**
  - `max_size=240` events; `max_tokens=None`, which when set is capped by the agent LLM's effective input limit.
  - `keep_first=2`: the first events are never condensed.
  - `minimum_progress=0.1`: if less than 10% of events would be forgotten, condensation is treated as an error.
  - `hard_context_reset_max_retries=5` and `hard_context_reset_context_scaling=0.8`.
  - A validator requires `keep_first < max_size // 2`.
  — [llm_summarizing_condenser.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/llm_summarizing_condenser.py)
- **Trigger reasons.** There are three: `REQUEST` (an unhandled condensation request), `TOKENS` (the total exceeds the effective max tokens) and `EVENTS` (the view is longer than `max_size`). For `EVENTS`, the target size is `max_size // 2`. Each forgotten event is passed through `maybe_truncate(...)` before it goes to the summarizer. — [llm_summarizing_condenser.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/llm_summarizing_condenser.py)
- **Soft and hard triggers.** Size-based triggers are "soft": if condensing would break the message structure the LLM expects, the condenser returns the view unchanged and tries again on the next step. Explicit requests (for example, after a context-window exception, detected by `is_context_window_exceeded`) are "hard". When balanced condensation is impossible, a hard request forgets and summarizes the entire view (`hard_context_reset`). — [condenser/README.md](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/README.md)
- **How condensation is recorded in the event log.** The log is append-only, so a `Condensation` event acts as a tombstone. It holds:
  - `forgotten_event_ids: set[EventID]`
  - `summary: str | None`
  - `summary_offset: int | None`
  - `llm_response_id`

  `Condensation.apply(events)` filters out the forgotten IDs and inserts a `CondensationSummaryEvent` at `summary_offset`. That summary event is generated on the fly with the ID `"{condensation.id}-summary"` and is "not part of the main event store". A separate `CondensationRequest` event records an explicit request. A `View` class applies condensations to produce "all events currently relevant to the LLM". — [event/condenser.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/event/condenser.py); [README](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/README.md)
- **The README on why the log stays whole.** The append-only log gives "an almost perfect record of what transpired… even if we lose the environment". — [README](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/README.md)
- **What the summary must contain.** The summarizer system prompt asks for:
  - `USER_CONTEXT`, `TASK_TRACKING` ("PRESERVE TASK IDs"), `COMPLETED`, `PENDING` and `CURRENT_STATE`.
  - For code tasks, also `CODE_STATE`, `TESTS`, `CHANGES`, `DEPS` and `VERSION_CONTROL_STATUS`.
  - Previous summaries are included among the events to summarize, so summaries are rolling.
  — [prompts/summarizing_system.j2](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/prompts/summarizing_system.j2)
- **Who can trigger condensation.** A user can call `Conversation.condense`, and the agent requests condensation when it detects context-window errors. The OpenHands web app has a "compact context" button and condenser settings (`src/hooks/use-compact-context-action.ts`, `src/routes/condenser-settings.tsx`). — [README](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/README.md); [OpenHands repo tree](https://github.com/OpenHands/OpenHands)
- **Legacy V0 condensers (removed).** The last V0 tree held `amortized_forgetting`, `browser_output`, `conversation_window`, `llm_attention`, `llm_summarizing`, `no_op`, `observation_masking`, `recent_events`, `structured_summary` and `pipeline`. Commit `7498353ed5` ("Removed V0 memory package", 2026-04-24) deleted them. — [V0 commit history](https://github.com/OpenHands/OpenHands/commits/main/openhands/memory/condenser/impl)
  - `ObservationMaskingCondenser(attention_window=5)` replaced observations outside the window with `AgentCondensationObservation('<MASKED>')`.
  - `RecentEventsCondenser(keep_first=1, max_events=10)` kept the head plus the most recent events.
  - `AmortizedForgettingCondenser(max_size=100, keep_first=0)` forgot old events once the history grew too large, without summarizing.
  - `LLMAttentionCondenser(max_size=100, keep_first=1)` asked an LLM to return a list of the most important event IDs (`ImportantEventSelection`).
  — V0 source at the parent of `7498353ed5`, `openhands/memory/condenser/impl/*.py`
- **Published benchmark (blog, 9 April 2025, Calvin Smith).** On a subset of SWE-bench Verified (size not stated), the condensed agent solved 54% against 53% for the baseline. Cost per turn was "up to 2x" lower and settled below half of baseline once condensation began. The blog says context cost grows quadratically without condensation and linearly with it, assuming events of similar size. It admits the agent sometimes spends extra turns because of condensation. — [OpenHands blog](https://openhands.dev/blog/openhands-context-condensensation-for-more-efficient-ai-agents)
- **Independent replication.** Lindenbauer et al. (v3) ran an OpenHands slice of SWE-bench Verified-50 with Gemini 2.5 Flash. Reusing SWE-agent's masking window "degraded results drastically". After tuning the window, masking matched LLM summarization on cost and solve rate. The authors attribute the tuning need to OpenHands keeping retry turns that SWE-agent elides. — [arXiv 2508.21433v3](https://arxiv.org/html/2508.21433v3)

### Inferences
- OpenHands is the closest analogue to YADA's design: an append-only log, a derived view, and condensation stored as data. Its key difference is that the dropped span is replaced by a structured progress summary (completed, pending, current state) instead of stubs plus a pointer.
- The consolidation onto a single summarizing condenser suggests the maintainers found the simpler or LLM-selection variants not worth maintaining. No source states this reasoning.

### Gaps
- Is there a maintained tool that lets the agent re-read forgotten raw events? None was found in the SDK condenser code. The events persist in the store, but no "recall" tool is exposed in what I read.
- No published comparison of the V0 condensers against each other was found. The OpenHands blog does not mention them.

## 2. SWE-agent, mini-swe-agent, and "The Complexity Trap"

### Takeaway
SWE-agent manages context with deterministic history processors, mainly `LastNObservations`, which replaces all but the last *n* observations with "Old environment output: (N lines omitted)". mini-swe-agent does no compaction at all: its history is linear and runs are bounded by step and cost limits. The JetBrains/TUM "Complexity Trap" paper found that this kind of masking (window 10) roughly halves cost and matches or beats LLM summarization on SWE-bench Verified. It also found that summarization makes trajectories longer and that a hybrid approach saves a further 7–11%.

### Cited Findings
- **`LastNObservations` history processor:**
  - "Elide all but the last n observations or remove tagged observations." Elided content becomes `"Old environment output: ({num_text_lines} lines omitted)"`, plus an images-omitted note when relevant.
  - `polling` keeps between *n* and *n+polling* observations, to reduce prompt-cache invalidation.
  - Tags `keep_output` and `remove_output` force keep or force elide per observation.
  — [sweagent/agent/history_processors.py](https://github.com/SWE-agent/SWE-agent/blob/main/sweagent/agent/history_processors.py)
- **Other SWE-agent processors:**
  - `TagToolCallObservations`: tags observations by tool name.
  - `ClosedWindowHistoryProcessor`: replaces outdated file-viewer windows with "Outdated window with N lines omitted".
  - `CacheControlHistoryProcessor`, `RemoveRegex` (keeps the last *n* items unchanged) and `ImageParsingHistoryProcessor`.
  — [history_processors.py](https://github.com/SWE-agent/SWE-agent/blob/main/sweagent/agent/history_processors.py); [config reference](https://github.com/SWE-agent/SWE-agent/blob/main/docs/reference/history_processor_config.md)
- **mini-swe-agent.** `DefaultAgent` keeps `self.messages` and appends every message. Each query sends the full list (`self.model.query(self.messages)`). Limits are `step_limit` (default 0, meaning none) and `cost_limit` (default 3.0). There is no history processor or summarizer in the source tree. — [src/minisweagent/agents/default.py](https://github.com/SWE-agent/mini-swe-agent/blob/main/src/minisweagent/agents/default.py)
- **"The Complexity Trap" (Lindenbauer et al., arXiv 2508.21433; v3 October 2025, NeurIPS 2025 workshop).** The paper compares the two approaches in SWE-agent on all 500 SWE-bench Verified instances, with a 250-turn limit:
  - Masking used a window of M=10.
  - LLM-Summary summarized N=21 turns at a time and kept the M=10 tail turns, so the first summary came at turn 31.
  - Masked observations get placeholder text such as "Previous 8 lines omitted for brevity".
  — [arXiv html v3](https://arxiv.org/html/2508.21433v3); [abstract](https://arxiv.org/abs/2508.21433)
- **Results (solve rate and cost per instance, Raw / Masking / Summary):**

  | Model | Raw | Masking | Summary |
  |---|---|---|---|
  | Qwen3-Coder 480B | 53.4%, $1.29 | 54.8%, $0.61 | 53.8%, $0.64 |
  | Gemini 2.5 Flash | 32.8%, $0.41 | 35.6%, $0.18 | 36.0%, $0.24 |
  | Gemini 2.5 Flash (thinking) | 40.4%, $0.56 | 36.4%, $0.24 | 31.4%, $0.25 |
  | Qwen3-32B | 17.0%, $1.12 | 15.0%, $0.55 | 16.0%, $0.50 |
  | Qwen3-32B (thinking) | 23.0%, $0.51 | 24.6%, $0.46 | 24.8%, $0.51 |

  Masking was the cheapest option in 4 of 5 configurations. Observation tokens are about 84% of an average SWE-agent turn. — [arXiv html v3](https://arxiv.org/html/2508.21433v3)
- **Trajectory elongation under summarization.** With Gemini 2.5 Flash, mean turns were 52 for Summary, 44 for Masking and 50 for Raw. With Qwen3-Coder, Summary ran about 15% longer than Raw. The authors suggest summaries "encourage the agent to continue". Summary API calls cost up to 7.2% of instance cost. — [arXiv html v3](https://arxiv.org/html/2508.21433v3)
- **Hybrid.** Masking (W=10) runs first; LLM summarization (N=43, M=10) takes over for long trajectories, and summaries see the unmasked context. With Qwen3-Coder on Verified-50, the solve rate rose 2.6 points over Raw, at 7% lower cost than masking and 11% lower than summary. Reusing N=21 in the hybrid hurt cost because of KV-cache and summary overhead. — [arXiv html v3](https://arxiv.org/html/2508.21433v3)
- **Stated limitations.** The study covers SWE only, where observations are verbose. Both triggers are fixed and non-adaptive. Masking ignores relevance. Evidence across scaffolds is preliminary. — [arXiv html v3](https://arxiv.org/html/2508.21433v3)

### Inferences
- The thinking-model rows are the closest to a "small model" signal. There, Summary lost 9 points against Raw for Gemini Flash (thinking) and Masking lost 4. This suggests both techniques can hurt some models, and that windows need tuning per model or per scaffold, as the OpenHands replication also showed.
- SWE-agent's masking keeps the action, meaning the model's own tool call and reasoning, verbatim and blanks only the observation. YADA instead drops whole early steps, model message included, once there are more than 10 stubs. That removes the record of what was searched, which is plausibly what drives the repeated searches YADA sees.

### Gaps
- The paper is limited to SWE-bench. No masking-versus-summary study for document or research QA agents was found.

## 3. LangGraph / LangChain: checkpointers, store, trimming and summarization, langmem, deep agents, open deep research

### Takeaway
LangGraph's checkpointers persist full graph state per thread at every step, which gives resume, replay and fault tolerance. Checkpointing is separate from what the model sees. Context reduction in LangChain v1 is done by agent middleware:
- `SummarizationMiddleware` replaces older messages with a "Here is a summary of the conversation to date" message.
- `ContextEditingMiddleware`/`ClearToolUsesEdit` replaces old tool results with "[cleared]".

Deep agents add the most retrieval-friendly design. Large tool results are evicted to files with a head/tail preview and a `read_file` pointer. Summarized history is offloaded to `/conversation_history/{id}.md`, and the agent can call a `compact_conversation` tool. Open Deep Research compresses each sub-researcher's findings and recovers from token-limit errors by pruning or truncating.

### Cited Findings
- **Checkpointers (persistence).**
  - Checkpointers persist graph state as checkpoints per `thread_id`. They support conversation continuity, human-in-the-loop, time travel and fault tolerance.
  - Implementations: `InMemorySaver`, `SqliteSaver`, `PostgresSaver`/`AsyncPostgresSaver` (`setup()` required).
  - Checkpoints accumulate, so the docs recommend pruning or retention policies.
  - Stores (for example `InMemoryStore`) hold cross-thread long-term key-value memory. The usual pattern is a checkpointer plus a store.
  — [LangGraph persistence docs](https://docs.langchain.com/oss/python/langgraph/persistence); code in [libs/checkpoint/langgraph/checkpoint/base](https://github.com/langchain-ai/langgraph/tree/main/libs/checkpoint/langgraph/checkpoint/base) and [store/base](https://github.com/langchain-ai/langgraph/tree/main/libs/checkpoint/langgraph/store/base)
- **`SummarizationMiddleware` (LangChain v1).**
  - `trigger` accepts `("tokens", n)`, `("messages", n)` or `("fraction", f)` of the model's max input tokens, with AND/OR clause lists.
  - `keep` defaults to 20 messages. The token counter defaults to `count_tokens_approximately`. Input to the summarizer is trimmed to 4,000 tokens by default (`trim_tokens_to_summarize`).
  - It removes the history with `RemoveMessage(id=REMOVE_ALL_MESSAGES)` and inserts a `HumanMessage("Here is a summary of the conversation to date:\n\n{summary}")`.
  - `max_tokens_before_summary` and `messages_to_keep` are deprecated in favour of `trigger` and `keep`.
  — [langchain_v1/.../middleware/summarization.py](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/middleware/summarization.py)
- **The default summary prompt.** It says "you must extract the highest quality/most relevant pieces… This context will then overwrite the conversation history" and "ensure that you don't repeat any actions you've already completed". It requires the sections `SESSION INTENT`, `SUMMARY` (including the reasoning behind decisions), `ARTIFACTS` (files or resources accessed or modified) and `NEXT STEPS`. — [summarization.py](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/middleware/summarization.py)
- **`ContextEditingMiddleware` with `ClearToolUsesEdit`.** Defaults: `trigger=100_000` tokens, `keep=3` most recent tool results, `clear_at_least=0`, `clear_tool_inputs=False`, `exclude_tools=()`, and placeholder `"[cleared]"`. — [context_editing.py](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/middleware/context_editing.py)
- **Deep agents: tool-result eviction.** `FilesystemMiddleware` evicts a tool result larger than `tool_token_limit_before_evict=20000` tokens to `<artifacts_root>/large_tool_results/`. It also evicts human messages over 50,000 tokens. The model receives this message:

  > "Tool result too large, the result of this tool call {id} was saved in the filesystem at this path: {file_path}. You can read the result… using the read_file tool, but make sure to only read part of the result at a time… specifying an offset and limit"

  The message comes with a head/tail preview and line-omission markers. The grep tool's description tells the model to search `/large_tool_results/`. — [deepagents middleware/_message_eviction.py](https://github.com/langchain-ai/deepagents/blob/main/libs/deepagents/deepagents/middleware/_message_eviction.py); [filesystem.py](https://github.com/langchain-ai/deepagents/blob/main/libs/deepagents/deepagents/middleware/filesystem.py)
- **Deep agents: summarization middleware.**
  - Example defaults are `trigger=("fraction", 0.85)` and `keep=("fraction", 0.10)`.
  - "Older messages are summarized via an LLM call and the full history is offloaded to a backend for later retrieval". Offloads are appended as markdown sections to `/conversation_history/{session_id}.md`, so the file is a running log of all evicted messages. Media is offloaded separately.
  - A `SummarizationEvent` in state records the cutoff index and message ID, the summary message, and the file path.
  - `SummarizationToolMiddleware` exposes a `compact_conversation` tool for on-demand compaction by the agent or a human-in-the-loop flow.
  - Large arguments to older tool calls are truncated (`TruncateArgsSettings`).
  - The fallback path clips the tail after a `ContextOverflowError`.
  - `history_path_prefix` was removed in deepagents 0.7.
  — [deepagents middleware/summarization.py](https://github.com/langchain-ai/deepagents/blob/main/libs/deepagents/deepagents/middleware/summarization.py)
- **langmem.** `langmem.short_term.summarize_messages(...)` and `SummarizationNode` take `max_tokens`, `max_tokens_before_summary` and `max_summary_tokens`, and keep a `RunningSummary` in graph state so the same messages are not re-summarized. The repo was last pushed 2026-11-16, and the GitHub releases API returned no releases. — [langmem summarization guide](https://github.com/langchain-ai/langmem/blob/main/docs/docs/guides/summarization.md)
- **Open Deep Research.**
  - Each sub-researcher runs a ReAct loop bounded by `max_react_tool_calls`. The supervisor is bounded by `max_researcher_iterations`.
  - At the end, `compress_research` asks an LLM to compress the researcher's messages, and keeps both `compressed_research` and `raw_notes` (all tool and AI content concatenated).
  - On a token-limit error during compression, `remove_up_to_last_ai_message` prunes and retries.
  - Final report generation retries with progressive truncation of `findings` once `is_token_limit_exceeded` fires, using `get_model_token_limit`.
  - Web pages are summarized per page (`summarize_webpage`) and capped by `max_content_length`.
  — [deep_researcher.py](https://github.com/langchain-ai/open_deep_research/blob/main/src/open_deep_research/deep_researcher.py); [utils.py](https://github.com/langchain-ai/open_deep_research/blob/main/src/open_deep_research/utils.py)
- **Deprecated APIs.**
  - The classic memory classes (`ConversationBufferMemory`, `ConversationSummaryMemory`, and so on) now live in `langchain_classic`.
  - In deep agents, `history_path_prefix` was removed in 0.7.
  — [langchain repo libs/langchain/langchain_classic/memory](https://github.com/langchain-ai/langchain/tree/master/libs/langchain/langchain_classic/memory)

### Inferences
- Deep agents' "evict to a file, leave a path and a preview, tell the model to read with offset and limit" pattern is essentially YADA's `read_result` design. Its summarization tier adds what YADA lacks: an LLM-written progress digest (intent, artifacts, next steps) that replaces dropped steps, with the raw log kept and addressable.
- Open Deep Research's per-subtask compression ("compress research when the sub-loop ends") is a natural fit for investigations that have phases.

### Gaps
- I did not fetch dedicated docs for `trim_messages` or `pre_model_hook` in `langgraph.prebuilt.create_react_agent`, or the current deprecation status of `langgraph.prebuilt`. Verify these before relying on them.
- No published benchmarks for LangChain's summarization or context-editing middleware were found.

## 4. Letta (MemGPT): memory tiers, summarization on overflow, sleep-time agents

### Takeaway
Letta keeps every message in a database. When the context overflows, it compacts (summarizes) older messages. The default `sliding_window` mode summarizes about 30% of messages and keeps 70%, escalating in roughly 10% steps until the context fits. Evicted messages stay searchable through retrieval tools and the API. The agent also curates its own in-context memory blocks with tools, and uses archival memory for deliberate long-term storage. Sleep-time agents, documented as experimental, edit the primary agent's memory blocks in the background.

### Cited Findings
- **Compaction modes.**
  - `sliding_window` (default): keeps recent messages and summarizes older ones in a separate call.
  - `all`: summarizes everything.
  - `self_compact_sliding_window` and `self_compact_all`: include the agent's system prompt and tools so the request prefix matches normal calls and hits the prompt cache.
- **Compaction settings.**
  - `sliding_window_percentage=0.3`. If the context is still too large, Letta raises the summarized fraction in roughly 10% steps.
  - The default summarizer model depends on the provider (`claude-haiku-4-5`, `gpt-5-mini`, `gemini-2.5-flash`), falling back to the agent's own model.
  - `clip_chars` defaults to a 50,000-character summary.
  - Other `compaction_settings` fields: `model`, `model_settings`, `prompt`, `prompt_acknowledgement`, `mode`.
  — [Letta compaction docs](https://docs.letta.com/guides/core-concepts/messages/compaction)
- **Persistence.** "All state, including memories, user messages, reasoning, and tool calls" is stored in a database and "never lost, even once evicted from the context window". Old messages remain retrievable through the API, and through retrieval tools for agents. — [Letta memory docs](https://docs.letta.com/guides/agents/memory)
- **Memory blocks (core memory).** Blocks are strings pinned in the system prompt. Agents edit them with memory tools and developers through the API. Blocks can be shared across agents. — [Letta memory docs](https://docs.letta.com/guides/agents/memory); [memory blocks blog](https://www.letta.com/blog/memory-blocks)
- **Archival and recall memory.** `archival_memory_insert` and `archival_memory_search` are for deliberate storage. `conversation_search` lets the agent find original messages. The legacy MemGPT page mentions a unified recall tool that replaces the conversation and archival tools in newer architectures. These details come from search snippets of docs pages; I did not fetch those pages in full. — [archival memory docs](https://docs.letta.com/guides/core-concepts/memory/archival-memory/index.md); [MemGPT agents (legacy)](https://docs.letta.com/guides/legacy/memgpt-agents-legacy)
- **Sleep-time agents.** The primary agent has `conversation_search` and `archival_memory_search`. A separate sleep-time agent manages the primary agent's memory blocks asynchronously, and the docs suggest giving it a stronger model. The docs mark the feature experimental. This also comes from search snippets of the docs pages. — [sleep-time docs](https://docs.letta.com/guides/agents/architectures/sleeptime/index.md); [sleep-time compute blog, 21 Apr 2025](https://letta.com/blog/sleep-time-compute)

### Inferences
- Letta's split between "agent-curated working memory (blocks) that is always in context" and "everything else, searchable" maps onto YADA's notebook plus `investigation_history`. Letta's difference is that blocks sit in the system prompt every turn, so the model cannot forget to read them. YADA's notebook has to be read deliberately, and small models rarely do so.

### Gaps
- I could not read Letta's summarizer source: `letta/services/summarizer/summarizer.py` returned 404, and the recursive tree listing returned nothing. Exact token-counting and trigger code is therefore unverified.
- I found no current page confirming a `letta_v1_agent` architecture name or the deprecation status of MemGPT-style heartbeats.
- No published Letta benchmarks on long-horizon task completion under compaction were found.

## 5. Other frameworks: LlamaIndex, AutoGen/AG2, CrewAI, smolagents, Pydantic AI, Google ADK, OpenAI Agents SDK

### Takeaway
Mechanisms range from none (smolagents, mini-swe-agent), through deterministic windows (AutoGen's buffered, head-and-tail and token-limited contexts) and FIFO-to-SQL archives (LlamaIndex `Memory`), to rich tiered compaction (Pydantic AI harness). Event-log summarization appears in Google ADK, and provider-side compaction in OpenAI Agents SDK sessions. CrewAI pairs whole-history summarization on overflow with event-driven checkpoints and a repeated-tool-call breaker.

### Cited Findings

**LlamaIndex**
- `Memory` keeps a FIFO chat queue in an SQLAlchemy chat store (default table `llama_index_memory`).
  - Defaults: `chat_history_token_ratio=0.7` and `token_flush_size` of 10% of `token_limit`.
  - Past `token_limit × ratio`, the oldest messages are flushed in whole turns: they are marked archived in SQL and passed to memory blocks (`StaticMemoryBlock`, `FactExtractionMemoryBlock`, `VectorMemoryBlock`).
  - Each block has a `priority`, where 0 means never truncate. Lower-priority blocks are truncated first when the total exceeds the limit.
  — [llama_index/core/memory/memory.py](https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/memory/memory.py); [memory_blocks/](https://github.com/run-llama/llama_index/tree/main/llama-index-core/llama_index/core/memory/memory_blocks)

**Microsoft AutoGen**
- Model contexts in `autogen_core.model_context`:
  - `BufferedChatCompletionContext(buffer_size)` keeps the last *n* messages.
  - `HeadAndTailChatCompletionContext(head_size, tail_size)` keeps the first *n* and last *m* messages and inserts `UserMessage("Skipped {num_skipped} messages.")`. It avoids splitting a function call from its result at the boundaries.
  - `TokenLimitedChatCompletionContext`, marked "(Experimental)", drops from the front until `model_client.count_tokens(...)` is within `token_limit`.
  - `UnboundedChatCompletionContext` keeps everything.
  — [autogen_core/model_context/](https://github.com/microsoft/autogen/tree/main/python/packages/autogen-core/src/autogen_core/model_context)
- `task_centric_memory` lives under `autogen_ext.experimental`. — [task_centric_memory](https://github.com/microsoft/autogen/tree/main/python/packages/autogen-ext/src/autogen_ext/experimental/task_centric_memory)
- AutoGen's last push was 2026-11-12. I did not verify the project's maintenance status (Microsoft has steered users toward the Microsoft Agent Framework).

**CrewAI**
- With `respect_context_window`, a context-length error triggers `summarize_messages`:
  - System messages are kept and the other messages are split into chunks sized to the window.
  - Chunks are summarized concurrently, each between `<summary>` tags.
  - The whole history is replaced by system messages plus one merged summary message. Attached files are preserved.
- Without `respect_context_window`, the run stops and suggests RAG tools.
- `crewai.utilities.agent_utils.summarize_messages` is deprecated in favour of `crewai.llms.context_window.summarize_messages`.
— [agent_utils.py](https://github.com/crewAIInc/crewAI/blob/main/lib/crewai/src/crewai/utilities/agent_utils.py); [llms/context_window.py](https://github.com/crewAIInc/crewAI/blob/main/lib/crewai/src/crewai/llms/context_window.py)
- **Repeated-call breaker.** `MAX_REPEATED_TOOL_CALLS = 5`. A streak counts only identical tool, arguments *and* result. At 4, the agent sees: "You have called '{tool}' with the same arguments {n} times in a row and got the same result. Calling it again will not change it: use what you have and give your final answer." At 5, a `REPEATED_CALL` tool failure is raised under the failure policy. — [agent_utils.py](https://github.com/crewAIInc/crewAI/blob/main/lib/crewai/src/crewai/utilities/agent_utils.py)
- **Checkpointing.** Checkpoints are event-driven and written on selected events (default `task_completed`). They capture full crew, flow or agent state, including task progress. Runs resume with `kickoff(from_checkpoint=CheckpointConfig(...))` or `Crew.from_checkpoint()`. Automatic writes are best-effort; manual `state.checkpoint()` calls raise on failure. Callbacks are not restored. — [checkpointing docs (edge)](https://github.com/crewAIInc/crewAI/blob/main/docs/edge/en/concepts/checkpointing.mdx)
- **Memory.** CrewAI memory is a unified LanceDB/Qdrant-backed store with encoding and recall flows. It is cross-run memory, not in-run compaction. — [crewai/memory/](https://github.com/crewAIInc/crewAI/tree/main/lib/crewai/src/crewai/memory)

**Hugging Face smolagents**
- `AgentMemory` holds typed steps: `SystemPromptStep`, `TaskStep`, `PlanningStep`, `ActionStep` and `FinalAnswerStep`.
- `to_messages(summary_mode=...)` omits model output and planning text in summary mode, which is used for planning prompts.
- No automatic context compaction was found. The docs show users trimming memory in `step_callbacks`, for example nulling `observations_images` older than two steps.
- `replay()`, `get_full_steps()` and `get_succinct_steps()` give access to history.
— [src/smolagents/memory.py](https://github.com/huggingface/smolagents/blob/main/src/smolagents/memory.py); [memory tutorial](https://github.com/huggingface/smolagents/blob/main/docs/source/en/tutorials/memory.md)

**Pydantic AI (pydantic-ai-harness compaction)**
Strategies are capabilities that edit the persisted run history before each model request.

| Strategy | What it does |
|---|---|
| `ClampOversizedMessages` | Head/tail-truncates a single oversized part. |
| `SlidingWindowCompaction` | Drops the oldest whole messages. |
| `ClearToolResults` | Replaces old results with `'[tool result cleared]'`, keeping `keep_pairs`/`keep_turns`; can be scoped per tool. |
| `DeduplicateFileReads` | Blanks reads superseded by a newer read of the same file. |
| `SummarizingCompaction` | Summarizes older messages and keeps a tail. |
| `RelevanceCompaction` | A judge model decides keep / reduce / drop per older *step*, where a step is a response plus its tool results. The last `keep_tokens` (default 8,000) are never judged. |
| `TieredCompaction` | Runs cheap tiers first, summarizes only if still over `target_tokens`. |
| `FallbackCompaction` | Tries the next strategy when one raises. |
| `CompactOnRequest` | Gives the model a `compact_context(focus)` tool; guarded by `min_tokens` and `max_per_run`. |
| `PruneToolResults` | Gives the model a `prune_tool_result(id, summary)` tool to replace a result it just read with its own summary. |
| `WarnNearLimits` | Injects URGENT/CRITICAL warnings as limits approach. |
| `ReportContextUsage` | Reports context usage to the application; never edits history. |

— [compaction README](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/README.md); [_clear_tool_results.py](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/_clear_tool_results.py)
- **Token counting.**
  - Counts anchor on the provider-reported `input_tokens` of the latest response; only messages added since are estimated.
  - The estimate uses a `tokenizer` callable or a per-script character heuristic, roughly 4 characters per token for English prose, deliberately overestimating dense JSON and base64.
  - `max_fraction` resolves against the model's real context window (from the model profile or genai-prices), falling back to 200K when the window is unknown.
  — [README](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/README.md)
- **Telling the model what was dropped.**
  - **Receipts** (opt-in) are deterministic notes appended after a boundary-crossing compaction. The README motivates them with "resumption drift", where the model "confabulates continuity with history it no longer has". A receipt states how much was compacted and that what survives is secondhand, and can include a "Persisted run handle". The docs warn that the handle points to the compacted run, so it may not recover dropped content unless per-step snapshots are kept.
  - **`pin()`** content is never summarized or dropped and is re-injected verbatim near the top.
  - **Incremental summarization** (default `incremental=True`) updates a `<previous-summary>` block rather than re-summarizing summaries, because "summaries of summaries decay".
  — [README](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/README.md)
- **Experimental features.** "Background compaction (experimental)", and an `experimental/compaction` package. Large outputs that must stay queryable are explicitly out of scope for compaction ("tool output limits" capability). — [README](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/README.md)
- **Provider-native compaction.** Core Pydantic AI also ships provider-native compaction for OpenAI and Anthropic. — [docs/capabilities/compaction.md](https://github.com/pydantic/pydantic-ai/blob/main/docs/capabilities/compaction.md)

**Google ADK**
- `EventsCompactionConfig` (since Python v1.16.0) supports two modes:
  - Sliding-window: `compaction_interval` user invocations, with `overlap_size` invocations carried over.
  - Token-threshold: `token_threshold`, keeping `event_retention_size` raw recent events.
  - Token compaction is checked before model calls and after each invocation, and takes priority over sliding-window.
  — [ADK compaction docs](https://adk.dev/context/compaction/)
- **Summarizer and failure handling.** `LlmEventSummarizer`'s default prompt says to "reiterate the user request, summarize… key decisions made and information obtained… unresolved questions", state the conversation language, and "accurately list the exact tool names used to maintain tool grounding". Tool args and responses are capped at 2,000 characters in the summarizer input. If compaction fails, ADK logs "continuing with the uncompacted history". The compaction module estimates prompt size from the latest reported prompt token count "plus an estimate for what it misses". — [llm_event_summarizer.py](https://github.com/google/adk-python/blob/main/src/google/adk/apps/llm_event_summarizer.py); [apps/compaction.py](https://github.com/google/adk-python/blob/main/src/google/adk/apps/compaction.py)
- ADK also has context caching (`context_cache_config.py`, `gemini_context_cache_manager.py`) and samples for session rewind and checkpoint/resume. — [adk-python tree](https://github.com/google/adk-python/tree/main/src/google/adk)

**OpenAI Agents SDK (open source, MIT)**
- **Sessions** (SQLite, SQLAlchemy, Redis, MongoDB, Dapr, encrypted, advanced SQLite) store run items. `SessionSettings(limit=N)` fetches only the last N items. Interrupted runs resume with the same session.
- **`OpenAIResponsesCompactionSession`** wraps a session and calls the Responses API `responses.compact` after a turn when `should_trigger_compaction` is met. It clears and rewrites session history, restoring the previous history if the rewrite fails. It is OpenAI-only, and the docs warn that it can block streaming.
- **`ToolOutputTrimmer`** is a `call_model_input_filter` that replaces older tool outputs larger than `max_output_chars` with a preview (`preview_chars`). The last `recent_turns` turns are never modified, and it can be limited to `trimmable_tools`.
— [docs/sessions/index.md](https://github.com/openai/openai-agents-python/blob/main/docs/sessions/index.md); [extensions/tool_output_trimmer.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/extensions/tool_output_trimmer.py)

### Inferences
- The frameworks that make dropped content *recoverable* (deep agents, Letta, OpenHands' log, LlamaIndex's archive, Pydantic's per-step snapshots) all also do something to keep *progress* in view: a summary, pinned blocks or a receipt. Recoverability alone does not stop re-work, because the model must know to look.

### Gaps
- I did not verify AG2's (the AutoGen fork's) current context-handling transforms such as `MessageHistoryLimiter` and `TransformMessages`, and did not check CrewAI's legacy short-term/long-term/entity memory deprecations in detail.
- No published benchmarks were found for LlamaIndex, AutoGen, CrewAI, ADK or OpenAI context strategies on long-horizon tasks.

## 6. Common patterns: what stays verbatim, retrievability, notifying the model, token counting

### Takeaway
Across frameworks, four things are kept verbatim: the system prompt, the first user message or task, a recent tail, and tool-call/result pairing at boundaries. Tool *observations* are cleared first, then whole steps are summarized. Raw outputs stay retrievable only in designs that write them somewhere addressable (files, a DB log or archive) and tell the model the path or tool. Most frameworks tell the model little beyond a placeholder. Token thresholds are increasingly a fraction of the model's real window, anchored on provider-reported usage.

### Cited Findings
- **Kept verbatim.**
  - OpenHands keeps `keep_first` events and the back half. — [OpenHands README](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/README.md)
  - LangChain keeps the last 20 messages by default. — [summarization.py](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/middleware/summarization.py)
  - ADK keeps `event_retention_size` raw events. — [ADK](https://adk.dev/context/compaction/)
  - Pydantic keeps the system prompt, the first user message, the current turn, pinned parts and receipts. — [Pydantic README](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/README.md)
  - AutoGen head-and-tail keeps head and tail and avoids orphaned function calls. — [AutoGen](https://github.com/microsoft/autogen/blob/main/python/packages/autogen-core/src/autogen_core/model_context/_head_and_tail_chat_completion_context.py)
- **Observations first.**
  - SWE-agent elides observations only. — [SWE-agent](https://github.com/SWE-agent/SWE-agent/blob/main/sweagent/agent/history_processors.py)
  - LangChain `ClearToolUsesEdit`, Pydantic `ClearToolResults` and OpenAI `ToolOutputTrimmer` clear results but keep the calls. — sources in §3 and §5
  - Observations are about 84% of SWE-agent turn tokens. — [arXiv 2508.21433](https://arxiv.org/html/2508.21433v3)
- **Retrievability after dropping.**
  - Deep agents: a file path plus `read_file` with offset and limit, and the `/conversation_history/*.md` log. — [deepagents](https://github.com/langchain-ai/deepagents/blob/main/libs/deepagents/deepagents/middleware/_message_eviction.py)
  - Letta: the DB plus `conversation_search`. — [Letta](https://docs.letta.com/guides/agents/memory)
  - OpenHands: append-only event store (no agent-facing recall tool found). — [OpenHands](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/event/condenser.py)
  - LlamaIndex: archived SQL rows. — [LlamaIndex](https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/memory/memory.py)
  - Not recoverable: Pydantic `ClearToolResults` and `PruneToolResults` ("The original result is not kept in the history"). — [Pydantic](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/README.md)
- **How the model is told.** Messages range from bare placeholders to receipts with a pointer:
  - `<MASKED>` (OpenHands V0)
  - "Old environment output: (N lines omitted)" (SWE-agent)
  - `[cleared]` (LangChain)
  - `[tool result cleared]` (Pydantic)
  - "Skipped N messages." (AutoGen)
  - "Here is a summary of the conversation to date" (LangChain)
  - The deep-agents file-path message
  - Pydantic receipts, which say what survives is secondhand and give the persisted handle
  — sources above
- **Agent-initiated compaction.** OpenHands `CondensationRequest`, deep agents `compact_conversation`, and Pydantic `CompactOnRequest`/`PruneToolResults`. — sources above
- **Anti-repetition guard.** CrewAI's identical-call streak breaker. — [CrewAI](https://github.com/crewAIInc/crewAI/blob/main/lib/crewai/src/crewai/utilities/agent_utils.py)
- **Token counting.**
  - LangChain `count_tokens_approximately` with fraction-of-window triggers. — [LangChain](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/middleware/summarization.py)
  - Pydantic anchors on provider `input_tokens` plus an estimate for new messages. — [Pydantic](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/README.md)
  - ADK uses the latest prompt token count plus an estimate. — [ADK compaction.py](https://github.com/google/adk-python/blob/main/src/google/adk/apps/compaction.py)
  - AutoGen calls `count_tokens` repeatedly. — [AutoGen](https://github.com/microsoft/autogen/blob/main/python/packages/autogen-core/src/autogen_core/model_context/_token_limited_chat_completion_context.py)
  - LlamaIndex uses `_estimate_token_count`. — [LlamaIndex](https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/memory/memory.py)
  - OpenHands uses event counts (240) or a token cap bounded by the LLM's input limit. — [OpenHands](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/llm_summarizing_condenser.py)
- **Prompt cache trade-off.** SWE-agent's `polling` parameter; OpenHands' "condense regularly, half at a time"; Letta's `self_compact_*`; Pydantic's `min_clear_tokens`. — sources above

### Inferences
- The best-supported cheap default is to mask old observations while keeping the actions. Summarization should be a later tier, run incrementally, with a structured progress schema (completed, pending, current state, artifacts).
- No framework found here shows the model a deterministic, harness-generated list of "queries already run" or "tool calls already made". CrewAI's breaker is the nearest, and it only catches *consecutive identical* calls.

### Gaps
- No quantitative cross-framework study measures how often agents re-issue already-completed actions after compaction. The Complexity Trap's turn-elongation data is the nearest proxy.

## 7. Which mechanisms look applicable to YADA's architecture, and why

### Takeaway
YADA already has the hardest parts: an append-only log, rebuilt views, keyed and re-readable results, and resumable pauses. What it lacks is something that keeps the *record of progress* in context after raw steps leave. The best-evidenced additions, in priority order, are listed below.

### Cited Findings
- **Keep the actions; mask only results.** SWE-agent and the Complexity Trap keep every action and reasoning message and elide only observations, and this matched or beat summarization at about half the cost. — [arXiv 2508.21433](https://arxiv.org/html/2508.21433v3); [SWE-agent](https://github.com/SWE-agent/SWE-agent/blob/main/sweagent/agent/history_processors.py)
  - For YADA: before dropping whole early steps, collapse each old step to a one-line action record, for example `step 3: search("X", filters) -> R7 (12 hits)`. Keep those lines far longer than the 10-stub limit. This directly addresses repeated searches, because the queries stay visible.
- **A structured, incremental progress summary of dropped steps.**
  - OpenHands writes `Condensation` events (forgotten IDs plus summary) into the log, with a COMPLETED/PENDING/CURRENT_STATE schema. — [OpenHands](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/event/condenser.py)
  - LangChain's prompt includes "don't repeat any actions you've already completed" and an ARTIFACTS section. — [LangChain](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/middleware/summarization.py)
  - Pydantic's incremental `<previous-summary>` update avoids summary decay. — [Pydantic](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/README.md)
  - For YADA: this fits naturally as a new event type in its log. Generating it with a cheaper model fits YADA's model-agnostic design (Letta uses a small summarizer). Caveat: summaries lengthened trajectories and hurt one thinking-model configuration — [arXiv](https://arxiv.org/html/2508.21433v3).
- **Always-in-context working memory instead of an opt-in notebook.** Letta pins memory blocks in the system prompt every turn — [Letta](https://docs.letta.com/guides/agents/memory). Pydantic `pin()` re-injects pinned content verbatim — [Pydantic](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/README.md). For YADA, because small models rarely open the notebook, the harness should render a short "findings so far" block (from notes or from the summary) into every rebuilt context.
- **Receipts that say what was dropped and how to get it back.** Pydantic receipts address "resumption drift" — [Pydantic](https://github.com/pydantic/pydantic-ai/blob/main/src/pydantic_ai_harness/pydantic_ai_harness/compaction/README.md). The deep-agents eviction message names the exact tool and offset/limit usage — [deepagents](https://github.com/langchain-ai/deepagents/blob/main/libs/deepagents/deepagents/middleware/_message_eviction.py). YADA already has a drop note; making it enumerate the dropped keys and queries is low-cost.
- **A repeat-call guard.** CrewAI warns at 4 identical calls and stops at 5 — [CrewAI](https://github.com/crewAIInc/crewAI/blob/main/lib/crewai/src/crewai/utilities/agent_utils.py). For YADA, a version that compares the new search against *all* prior searches in the log (not only consecutive ones) and returns "already run as step N → R12; use read_result R12" fits the keyed-result design.
- **Model-initiated compaction at phase boundaries.** OpenHands `CondensationRequest`, deep agents `compact_conversation`, and Pydantic `CompactOnRequest` (with a `focus`) let the model compact when a sub-question is done; Open Deep Research compresses at the end of each sub-researcher loop. — sources in §1, §3, §5. This could replace some `context_limit` pauses for YADA.
- **Thresholds as a fraction of the model's window, anchored on reported usage.** Pydantic and LangChain do this — sources in §6. It suits YADA's per-model budgets (Local, Standard and Pro modes).

### Inferences
- YADA drops whole steps, including the model's own messages, once there are more than 10 stubs. This is more aggressive than any maintained framework examined: all of them keep at least actions or a summary of the dropped span. That fits the observed failure of repeating searches.
- The cheapest experiment with the strongest evidence is to keep action lines (masking) plus a harness-generated, deterministic ledger of queries and keys. An LLM progress summary is the second tier. Both are measurable against YADA's existing benchmark (baseline 0.18).

### Gaps
- No evidence was found on how small or local models specifically use recall tools such as `read_result` or `conversation_search` after compaction. This needs YADA's own evaluation.
