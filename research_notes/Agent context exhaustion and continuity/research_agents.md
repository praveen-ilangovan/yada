# How long-horizon research agents keep evidence and progress when context runs out

Scope: deep-research agents (proprietary and open-source) and how they keep evidence, citations and investigation progress when the context window fills. Research done 2026-11-27. Every claim has an inline citation. Claims taken from my prior knowledge that were not re-fetched this session are marked **[unverified this session]**.

Status legend: **SHIPPED** = a running product or open-source code; **PAPER** = an arXiv or conference paper, which may come with released weights or code; **BLOG** = a vendor description with no implementation details.

---

## Q1. Anthropic's multi-agent research system (lead agent, subagents, memory, citation agent)

### Takeaway
Anthropic's research feature is a shipped product, described only in a blog post. It does not keep evidence in one growing context. A lead agent writes its plan to an external Memory, and subagents spend their own context windows and send back condensed findings. They can also write their outputs to external storage and pass lightweight references. A separate CitationAgent adds citations after the report is written. Near the context limit, the agent summarises finished phases into memory and spawns fresh subagents. Cost is high: about 15x the tokens of a chat, and token spend explains most of the variance in performance.

### Cited Findings
- SHIPPED (Claude Research), described in a BLOG dated **2025-06-13**. It uses an orchestrator-worker design: a LeadResearcher (Claude Opus 4) plans and spawns parallel subagents (Claude Sonnet 4). Each subagent runs its own search loop and returns findings, acting as an "intelligent filter". The lead synthesises the results and decides whether to spawn more subagents. — [Anthropic, How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Plan in memory:** the lead first saves its plan to Memory, because "if the context window exceeds 200,000 tokens it will be truncated", and the plan must survive that. — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Phase summarisation and handoff:** in long conversations, agents summarise completed phases of work and store the essential information in external memory before moving on. Near the limit they spawn fresh subagents with clean contexts and hand off through memory, retrieving stored context such as the plan instead of losing earlier work. — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Outputs written to a filesystem or artifacts:** subagents can store outputs in external systems and pass lightweight references back to the coordinator. This avoids a "game of telephone" through the lead, which reduces information loss and token overhead. It is suited to structured outputs. — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- **The CitationAgent** runs after research is done. It processes the documents and the report and finds the source location for each claim, so citations are attached at the end rather than carried through every step. — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Costs and measurements:**
  - Agents use about 4x the tokens of chat; multi-agent systems use about 15x.
  - The multi-agent setup beat single-agent Opus 4 by **90.2%** on Anthropic's internal research eval.
  - On BrowseComp, token usage alone explained **80%** of performance variance. Token usage, number of tool calls and model choice together explained 95%.
  - Parallelism cut research time by up to 90% on complex queries.
  - [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Duplicated work came from vague delegation.** In one example, one subagent researched the 2021 automotive chip crisis while two others duplicated work on 2025 supply chains. The fix was detailed task descriptions: objective, output format, tool guidance and task boundaries. There are also explicit effort-scaling rules: 1 agent and 3–10 calls for simple facts, 2–4 subagents for comparisons, more than 10 for complex research. — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Recovery:** the system resumes from the point of failure instead of restarting. It combines retry logic and regular checkpoints with telling the model when a tool failed. Rainbow deployments keep long-running agents alive through deploys. — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Limitations Anthropic lists:**
  - Subagents run synchronously: the lead waits for each batch and cannot steer them, and subagents cannot coordinate with each other.
  - The token cost only pays off for high-value tasks.
  - It is a poor fit for tightly coupled work such as most coding.
  - Debugging non-deterministic runs needed full production tracing.
  - [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- Related general guidance (BLOG, 2025-09): "Effective context engineering for AI agents" names three techniques for long-horizon work: **compaction** (summarise and restart with the summary), **structured note-taking** (the agent keeps notes, such as a NOTES.md or to-do file, outside the context and reads them back), and **sub-agent architectures**. It also covers clearing old tool results as a light form of compaction. — [Anthropic, Effective context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) **[unverified this session]**

### Inferences
- Evidence survives truncation by living outside the context (the Memory plan and subagent artifacts). Citations stay checkable because they are resolved by a dedicated pass over the full documents, not by asking the writer to remember provenance.
- Avoiding repeated searches here is a planning and delegation problem: work is split into explicit, non-overlapping subtasks. The post does not describe a query log or query deduplication.

### Gaps
- No public details on the Memory format, what the phase summaries contain, or how the CitationAgent matches claims to spans.
- No ablation that isolates memory and handoff from parallelism.

---

## Q2. OpenAI, Google Gemini and Perplexity deep research: what is publicly documented

### Takeaway
All three are shipped products, but their public material says almost nothing about context handling. OpenAI documents only end-to-end RL training of an o3 variant for browsing. Google names an asynchronous task manager with shared state, plus a 1M-token context combined with RAG. Perplexity describes an iterative search, read and replan loop. None of them publishes a compaction or memory scheme, or explains how citations survive compression.

### Cited Findings
- **OpenAI deep research** (SHIPPED, launched **2025-02-02**):
  - It is powered by an early version of o3 optimised for web browsing. It was trained with end-to-end reinforcement learning on hard browsing and reasoning tasks, and learned to search, click, scroll and interpret files.
  - A second, custom-prompted o3-mini summarises the chains of thought shown in ChatGPT.
  - Mitigations include not letting the model navigate to or construct arbitrary URLs.
  - Sources: [OpenAI, Introducing deep research](https://openai.com/index/introducing-deep-research/); [OpenAI deep research system card](https://openai.com/index/deep-research-system-card/)
  - My search turned up no public description of its context window size, compaction or memory.
- **Google Gemini Deep Research** (SHIPPED, launched **December 2024** on Gemini 1.5 Pro, later 2.0 Flash Thinking and Gemini 3):
  - A "novel asynchronous task manager … maintains a shared state between the planner and task models, allowing for graceful error recovery without restarting the entire task". Users can close the app and are notified when the run finishes.
  - Context: "Gemini's … 1 million token context window complemented with a RAG setup", which lets the system "remember" what it learned in a session for follow-up questions.
  - It plans by breaking the query into sub-tasks that the user can edit, decides which sub-tasks run in parallel and which in sequence, and reasons over the available information at each step. The report goes through "multiple passes of self-critique".
  - The page does not describe a citation mechanism.
  - Source: [Google, Gemini Deep Research overview](https://gemini.google/overview/deep-research/)
- **Perplexity Deep Research** (SHIPPED, **2025-02-14**):
  - It "iteratively searches, reads documents, and reasons about what to do next, refining its research plan as it learns more". It performs dozens of searches, reads hundreds of sources, and most tasks finish in under 3 minutes.
  - Company-reported scores: 21.1% on HLE and 93.9% on SimpleQA.
  - A later post describes "Search as Code", where Perplexity's Computer product builds a custom search plan and runs thousands of steps in parallel.
  - Sources: [Perplexity, Introducing Deep Research](https://perplexity.ai/hub/blog/introducing-perplexity-deep-research); [TechCrunch 2025-02-15](https://techcrunch.com/2025/02/15/perplexity-launches-its-own-freemium-deep-research-product/); [Perplexity, Deep research in Computer](https://hub-prod.perplexity.ai/hub/blog/deep-research-now-in-computer)

### Inferences
- Google's pattern of a long context plus RAG over what was already gathered amounts to treating collected material as a retrievable store, not as raw history. Its shared-state task manager matches the persistent-state and resume pattern Anthropic describes.
- OpenAI and Kimi (Q5) suggest that RL-trained models learn to manage long trajectories internally. Little of that transfers to a model-agnostic harness.

### Gaps
- None of the three publishes how it compacts context, stores evidence, deduplicates queries, or verifies citations after compression. Anything more specific is speculation.

---

## Q3. LangChain open_deep_research (supervisor and researcher, compressing findings)

### Takeaway
SHIPPED open source; the repository has been archived and read-only since 2026-08-21. It runs in three phases: scope (a research brief), research (a supervisor plus isolated sub-agents), and write (a single report call). Context survives because each sub-agent compresses its own findings in a final LLM call that drops raw pages and failed tool calls. A separate summarisation model condenses search results before the researcher sees them. Measured costs are large: 58M to 207M tokens per 100-task benchmark run.

### Cited Findings
- **Phases** (BLOG, **2025-07-16**):
  - Scope: clarifying questions, then the chat is condensed into a **research brief** that acts as the success criteria.
  - Research: a **supervisor** splits the brief into independent sub-topics and delegates each to a sub-agent with its **own context window**, and can spawn more sub-agents to fill gaps.
  - Write: the report is produced in **one** LLM call from the brief and all findings.
  - [LangChain blog, Open Deep Research](https://www.langchain.com/blog/open-deep-research)
- **Compression:** when a sub-agent finishes, one final LLM call writes a detailed answer to its sub-question with the useful sources cited. This strips raw scraped pages and failed tool calls. The stated motivation is that raw tool output bloats tokens and risks context, cost and TPM limits. — [LangChain blog](https://www.langchain.com/blog/open-deep-research)
- **Separate model roles** in the shipped config:
  - Summarisation of search results (default gpt-4.1-mini)
  - Research
  - Compression of research findings
  - Final report
  - [GitHub, langchain-ai/open_deep_research](https://github.com/langchain-ai/open_deep_research)
- **Lessons:**
  - Use multi-agent only for parallelisable research, never for writing; parallel section writers produced disjointed reports.
  - The supervisor scales depth to the request.
  - [LangChain blog](https://www.langchain.com/blog/open-deep-research)
- **Measurements** on Deep Research Bench (RACE, 100 tasks):
  - gpt-4.1 defaults: 0.4309, 58.0M tokens, $45.98
  - Claude Sonnet 4: 0.4401, 138.9M tokens, $187.09
  - GPT-5: 0.4943, 204.6M tokens
  - Submission with gpt-4.1-nano summarisation: 0.4344, 207.0M tokens, $87.83
  - [GitHub README](https://github.com/langchain-ai/open_deep_research)
- An earlier multi-agent supervisor-researcher version (kept in `src/legacy/`) was "faster but less performant". — [GitHub](https://github.com/langchain-ai/open_deep_research)

### Inferences
- Citations survive because the compressed finding itself carries the source references, so they are part of the compressed text. The blog does not say how they are checked against the original pages later.

### Gaps
- The README and blog do not describe what happens on token-limit errors (for example truncate-and-retry) or the default iteration and concurrency limits. Those live in `configuration.py` and the code, which I did not inspect.

---

## Q4. GPT-Researcher and Stanford STORM / Co-STORM (outline-driven, per-source stores)

### Takeaway
Both are shipped open source, and both avoid context exhaustion by never putting everything in one context. GPT-Researcher summarises and source-tracks each resource separately, then filters passages by relevance. STORM collects a reference set during simulated conversations. It writes each section separately, retrieving only the references relevant to that section, and its citations point into the reference set.

### Cited Findings
- **GPT-Researcher** (SHIPPED):
  - A planner generates research questions, and execution agents crawl for each one.
  - "Each resource is summarized and source-tracked", then the summaries are filtered and aggregated. Reports draw on 20+ sources and can exceed 2,000 words.
  - Passage filtering defaults to an LLM relevance scorer (Jev), falling back to BM25. Embeddings are optional; the README reports 73% versus 46% relevant passages kept.
  - Deep research mode is a recursive tree with configurable breadth and depth that runs branches concurrently: about $1.30 and 7–12 minutes per run. Standard reports cost about $0.08 and take about 1 minute.
  - [GitHub, assafelovic/gpt-researcher](https://github.com/assafelovic/gpt-researcher)
- **STORM** (SHIPPED as `knowledge-storm`, NAACL 2024; PAPER):
  - Every search result that passes a reliability filter during the simulated writer-expert conversations is added to a reference set ℛ.
  - The outline is drafted, then revised using the conversations.
  - The article is written **one section at a time because the full reference set does not fit in context**. For each section, references are retrieved from ℛ by Sentence-BERT similarity to the section and subsection headings, and the section is written with citations to the retrieved documents. Sections are then concatenated and deduplicated.
  - Measurements:
    - About 100 unique references per topic, versus 54 without perspective-guided questions and 40 without multi-turn conversations.
    - Citation recall 84.83% and precision 85.18%, judged by Mistral-7B.
    - Failure modes: improper inferential linking, inaccurate paraphrasing, citing irrelevant sources.
  - [STORM paper, arXiv 2402.14207](https://arxiv.org/html/2402.14207); [GitHub, stanford-oval/storm](https://github.com/stanford-oval/storm)
- **Co-STORM** (EMNLP 2024, released 2024/09) keeps a dynamic **mind map** that organises collected information into a hierarchical concept structure, which reduces mental load in long discussions. A moderator raises questions "based on information retrieved but not yet used". The knowledge base is reorganised before the report is written. — [GitHub, stanford-oval/storm](https://github.com/stanford-oval/storm)

### Inferences
- STORM is the clearest example of an **evidence store plus structure, not history** design. Evidence is a keyed set, the outline is the plan, and each generation step retrieves only what it needs. Co-STORM's prompt about information "retrieved but not yet used" is a coverage signal that steers what to look for next.

### Gaps
- The README does not cover the internal information-table and URL-to-snippet structures, and I did not inspect the code.

---

## Q5. Tongyi DeepResearch: ReSum and IterResearch / WebResearcher (workspace reconstruction)

### Takeaway
These are PAPERs from Alibaba Tongyi, with code and models in `Alibaba-NLP/DeepResearch`. They give the strongest measured evidence that **replacing history with a compact, agent-maintained state** beats a growing ReAct context.
- **ReSum:** when the context nears its limit, a summariser condenses the history into "Essential Information" and the agent restarts from the question plus the summary. This adds about +4.5 points training-free and +8.2 more with RL.
- **IterResearch / WebResearcher:** every round, the workspace is rebuilt from the question, an evolving report and only the latest action and result. This holds context roughly constant, reaches thousands of interactions, and adds +10–19 points over ReAct, even as a prompting strategy for o3 and DeepSeek-V3.1.

### Cited Findings
- **ReSum** (PAPER, arXiv 2509.13313, v1 **2025-09-16**, v3 2026-03-26):
  - Mechanism:
    - Training-free and plug-in. A rule-based trigger fires when history approaches the context limit; the agent does not choose when.
    - The summariser keeps only information that is "explicitly stated and certain" and directly useful, under an "Essential Information" heading.
    - The authors **deliberately do not** ask for a list of gaps or a plan, saying it distracts the agent and causes repeated self-verification loops. Summarisers sometimes add them anyway.
    - History is reset to the question plus the summary.
    - [ReSum HTML](https://arxiv.org/html/2509.13313v3)
  - ReSumTool-30B: Qwen3-30B-A3B fine-tuned on more than 9k conversation-summary pairs, with GPT-OSS-120B as teacher. — [ReSum](https://arxiv.org/html/2509.13313v3)
  - **Measurements** (Pass@1):
    - WebSailor-30B, BrowseComp: ReAct 12.8 → ReSum 16.0 → ReSum-GRPO 18.3.
    - WebSailor-3B, GAIA: 25.6 → 35.3.
    - WebSailor-3B, BrowseComp-zh: 8.2 → 13.7 → 20.5 with GRPO.
    - Even at 128K context (Tongyi-DR), BrowseComp ReAct 42.2 → ReSum 44.5.
    - Settings: 32K context, 60-tool-call budget.
    - [ReSum](https://arxiv.org/html/2509.13313v3)
  - **Summariser ablation** (WebSailor-3B, GAIA): GPT-OSS-120B 40.5, DeepSeek-R1 39.2, ReSumTool-30B 35.3, Qwen3-235B 32.4, Qwen3-30B base 27.5. Summary quality matters a lot; small agents gain most from a strong summariser. — [ReSum](https://arxiv.org/html/2509.13313v3)
  - **Limitations:**
    - The trigger is rule-based, not agent-driven.
    - Long-range dependencies may be lost.
    - Uncertain but potentially useful details are dropped by design.
    - RL training takes 33–69% longer per step.
    - The prompt does not explicitly require keeping URLs or citations; the authors only credit GPT-OSS-120B with good source attribution.
    - [ReSum](https://arxiv.org/html/2509.13313v3)
- **WebResearcher** (PAPER, arXiv 2509.13309, 2025-09-16) and **IterResearch** (PAPER, arXiv 2511.07327, 2025-11-10; ICLR 2026):
  - Each round's workspace is: question + evolving report (memory) + most recent action and tool response. That is O(1) in the number of rounds.
  - Each round outputs **Think** (discarded), **Report** (updated synthesis, which "actively integrates" new findings rather than appending them) and **Action** (a tool call or the answer).
  - Sources: [WebResearcher](https://arxiv.org/html/2509.13309v2); [IterResearch](https://arxiv.org/html/2511.07327v2)
  - **Ablation with the same data** (HLE / BC-en / BC-zh):
    - Mono-context agent: 18.7 / 25.4 / 34.6
    - Mono + iterative training data: 25.4 / 30.1 / 40.4
    - Iterative paradigm: 28.8 / 37.3 / 45.2
    - The six-benchmark average is 36.5 for mono versus 49.1 for iterative, even though the mono baseline had a 64K context against 40K.
    - [IterResearch](https://arxiv.org/html/2511.07327v2); [WebResearcher](https://arxiv.org/html/2509.13309v2)
  - **Interaction scaling:** BrowseComp accuracy rises with the turn budget up to 2048 turns. The paper is internally inconsistent: Section 4.4 says 5.5% → 50.1%, the abstract says 3.5% → 42.5%. Average turns were about 4.7 on HLE and 61.4 on BrowseComp, sometimes more than 200. — [IterResearch](https://arxiv.org/html/2511.07327v2); [WebResearcher](https://arxiv.org/html/2509.13309v2)
  - **As a prompting strategy with no training:** BrowseComp improves over ReAct by +12.7 pp for o3 and +19.2 pp for DeepSeek-V3.1. — [IterResearch](https://arxiv.org/html/2511.07327v2)
  - Research-Synthesis: n parallel IterResearch agents and a synthesis agent. On HLE, gains are largest from n=1 to 8. — [WebResearcher](https://arxiv.org/html/2509.13309v2)
  - **Limitations:** information lost from the report is not measured, report-size boundedness is assumed, and the extrapolation claim rests on one benchmark. — [IterResearch](https://arxiv.org/html/2511.07327v2)

### Inferences
- Both methods assume a capable writer, either the agent or the summariser, keeps the right facts. The ReSum ablation shows small models summarise badly; for local models an external or stronger summariser, or a structured schema, matters.
- Neither design guarantees provenance. Unless the report or summary is told to keep source IDs, citations can be lost at the reset.

### Gaps
- No measured tokens per step, no measurement of citation retention through summaries, and no data on repeated queries after a reset.

---

## Q6. Kimi-Researcher, MiroThinker and other 2025–2026 open agents

### Takeaway
Kimi-Researcher (shipped product, described in a blog) uses a learned context-management mechanism that discards unneeded documents. It extends rollouts from fewer than 10 iterations to more than 50, and the model trained with it ran 30% more iterations and scored higher. MiroThinker (paper with open weights) uses simple **recency masking**: it keeps all thoughts and actions but only the last K=5 tool results, and an LLM condenses scraped pages. That supports up to 600 tool calls in 256K context, though the authors report redundant tool calls.

### Cited Findings
- **Kimi-Researcher** (BLOG and product, **2025-06-20**):
  - A naive agent "can easily exceed the limitation within 10 iterations".
  - The context-management mechanism keeps important information and discards unneeded documents, extending a rollout past 50 iterations.
  - An ablation found that the model trained **with** context management used **30% more iterations** and reached higher performance.
  - Per task: about 23 reasoning steps, more than 200 URLs explored, up to 70+ queries.
  - HLE 26.9% Pass@1 (from 8.6% before RL); xbench-DeepSearch 69%.
  - The format reward penalises exceeding the context and iteration limits.
  - [Moonshot, Kimi-Researcher](https://moonshotai.github.io/Kimi-Researcher/)
- **MiroThinker v1.0** (PAPER, arXiv 2511.11793, **2025-11-14**, v3 2026-04-21):
  - Context handling:
    - Recency-based retention keeps the **last K=5 tool responses**. Older observations are masked, but "the complete sequence of thoughts and actions" stays.
    - Long tool outputs are cut and tagged "[Result truncated]".
    - Scraped pages are condensed to task-relevant text by Qwen3-14B.
  - The authors claim no performance loss but give no formal ablation.
  - Budgets: 600 turns, 256K context.
  - 72B results: GAIA 81.9, HLE 37.7, BrowseComp 47.1, BC-zh 55.6.
  - Stated limitations: RL makes the model call tools more often, with some calls redundant, and produce overlong, repetitive reasoning.
  - [MiroThinker HTML](https://arxiv.org/html/2511.11793v3); [arXiv abs](https://arxiv.org/abs/2511.11793)

### Inferences
- MiroThinker is the open design closest to YADA's stub compaction. Keeping the full action trace, including the queries issued, while masking old observations means the model can still see which searches it already ran. That is a cheap guard against repeated searches which YADA loses when it drops early steps entirely.
- Kimi's 30% figure is about RL-trained use of context management, so it is not direct evidence for a prompt-only harness.

### Gaps
- Kimi does not publish the mechanism itself (learned or rule-based, what is kept).
- I found no paper that directly measures **query deduplication** or a search log as an intervention.

---

## Q7. Cross-cutting patterns and measured effects

### Takeaway
Six patterns recur across these systems:
1. Isolate subtasks in sub-agents or sub-contexts that return condensed results.
2. Carry structured state (plan, brief, evolving report) instead of raw history.
3. Mask or compact old observations but keep the action trace.
4. Keep evidence in an external keyed store that later steps retrieve from.
5. Resolve citations in a dedicated pass, or keep source IDs inside the compressed text.
6. Checkpoint and resume.

The best controlled evidence is IterResearch (+12.6 pp average over mono-context with the same data, and +12.7 to +19.2 pp as prompting for o3 and DeepSeek-V3.1) and ReSum (+4.5 pp training-free). Anthropic's data shows the multi-agent gains largely buy more tokens.

### Cited Findings
- **Structured state instead of history:**
  - The Anthropic plan in Memory — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
  - The LangChain research brief — [LangChain](https://www.langchain.com/blog/open-deep-research)
  - The IterResearch evolving report — [IterResearch](https://arxiv.org/html/2511.07327v2)
  - The ReSum "Essential Information" summary — [ReSum](https://arxiv.org/html/2509.13313v3)
- **Sub-agent isolation with condensed returns:**
  - [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
  - [LangChain](https://www.langchain.com/blog/open-deep-research)
  - GPT-Researcher's per-resource summaries — [GPT-Researcher](https://github.com/assafelovic/gpt-researcher)
- **Observation masking that keeps actions:** MiroThinker K=5 — [MiroThinker](https://arxiv.org/html/2511.11793v3)
- **Keyed evidence store with per-step retrieval:**
  - STORM reference set ℛ with per-section retrieval — [STORM](https://arxiv.org/html/2402.14207)
  - Gemini 1M context plus RAG — [Gemini](https://gemini.google/overview/deep-research/)
- **Citations after compression:**
  - Anthropic's CitationAgent re-locates sources after the fact — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
  - LangChain carries cited sources inside the compressed finding — [LangChain](https://www.langchain.com/blog/open-deep-research)
  - STORM cites indices into a persistent reference set — [STORM](https://arxiv.org/html/2402.14207)
- **Coverage signals and avoiding repeats:**
  - Anthropic relies on explicit task boundaries — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
  - Co-STORM tracks "retrieved but not yet used" information — [STORM repo](https://github.com/stanford-oval/storm)
  - ReSum found that adding gaps and plans to summaries caused repeated self-verification — [ReSum](https://arxiv.org/html/2509.13313v3)
- **Accuracy versus tokens:**
  - Tokens explain 80% of BrowseComp variance; multi-agent uses about 15x chat tokens — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
  - open_deep_research uses 58M–207M tokens per 100 tasks for RACE 0.43–0.49 — [GitHub](https://github.com/langchain-ai/open_deep_research)
  - IterResearch accuracy keeps rising with the turn budget while context stays bounded — [IterResearch](https://arxiv.org/html/2511.07327v2)
- **Checkpoint and resume:**
  - Anthropic resumes from the point of failure — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
  - Gemini recovers without restarting the whole task — [Gemini](https://gemini.google/overview/deep-research/)

### Inferences
- The more a system relies on the model to curate its own memory (IterResearch reports, ReSum summaries), the more it depends on model quality or training. The ReSum summariser ablation shows a spread of 27.5 to 40.5. Harness-enforced structure (STORM's reference set, MiroThinker's action trace, Anthropic's plan file) is more robust for weak models.

### Gaps
- I found no published ablation of evidence ledgers or search logs against the repeated-query rate.
- I found no measurement of citation faithfulness before and after compaction in any long-horizon agent.

---

## Q8. Which patterns apply to YADA's architecture, and why

### Takeaway
YADA already has the event-log substrate (a full log, rebuilt context, R# re-reading) that these systems approximate. What it lacks is a **harness-maintained, always-shown digest of progress** that survives when steps are dropped. The changes most likely to fix the "small models repeat searches after early steps leave context" problem do not depend on the model choosing to take notes.

### Cited Findings
- Small models write poor summaries; ReSum's 3B agent gains most from a strong external summariser — [ReSum](https://arxiv.org/html/2509.13313v3). The open models that worked (IterResearch, Kimi) were RL-trained to maintain their own state — [IterResearch](https://arxiv.org/html/2511.07327v2), [Kimi](https://moonshotai.github.io/Kimi-Researcher/).

### Inferences (applicability notes; my recommendations, not sourced facts)
1. **Never drop the action trace, only observations (MiroThinker).** Instead of dropping the earliest steps entirely, keep a compact, harness-generated **search log** that is always shown. It would list every query and tool call issued, with its R# key and hit count or top S# keys. This is deterministic and model-agnostic, and it addresses repeated searches directly. The harness could also flag or short-circuit exact or near-duplicate queries by pointing to the existing R#.
2. **A harness-built evidence ledger instead of an optional notebook (STORM reference set, Anthropic Memory).** Models rarely use the notebook, so the harness itself should record every S# passage that was shown, with a one-line gist and the R# it came from, and render a bounded ledger each call. Citations stay checkable because the ledger holds only keys that were actually shown, which fits YADA's "must have been shown" rule. A citation-check pass in the style of Anthropic's CitationAgent can then confirm claims against the ledger.
3. **An IterResearch-style rebuilt workspace as the fallback when context is tight.** Instead of pausing with `context_limit`, rebuild the context from the question, the plan or open questions, the evidence ledger and search log, and the latest result. IterResearch shows this beats a growing context even for un-trained o3 and DeepSeek (+12.7 to +19.2 pp). Its evolving report is model-written, so for local models the harness should build most of the state, with only an optional model-written "findings so far" field.
4. **Optional summarisation with a stronger model (ReSum), mode-dependent.** In Standard and Pro modes, a hosted model could produce a ReSum-style "Essential Information" digest at the compaction trigger. It should be instructed to keep S# keys. Follow ReSum's warning: do not force gap or next-step lists, which caused self-verification loops. Coverage state already covers that role.
5. **Sub-agent isolation is lower priority** for one-agent, fixed-corpus investigation. Anthropic notes the 15x token cost and the poor fit for tightly coupled tasks. A lightweight version, running one sub-question in a fresh context and returning a condensed, S#-cited answer into the ledger, fits naturally in the event log if needed later.
6. **Checkpoint and resume** already matches the industry practice of resumable pauses (Anthropic, Gemini). Persisting the digest (plan, ledger, search log) as events makes resumes cheap.

### Gaps
- None of these sources measured these patterns with small local models on a closed document collection. Gains will need checking on YADA's own benchmark (baseline 0.18).
