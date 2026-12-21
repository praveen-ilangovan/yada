# Agent skills for research, evidence, retrieval, synthesis and auditing method

Scope note: these are notes on skill files (SKILL.md or equivalent) whose guidance is about how to investigate. I read every file listed here between 2026-12-21 17:00 and 18:00 UTC. I read them through `gh api` or raw.githubusercontent.com, without cloning anything. Token counts are approximate (characters / 4) and come from the byte size of the fetched file. "Licence" gives what the repository's LICENSE file or the GitHub licence API reports. "No licence detected" means the GitHub API returned null, so reuse rights are unclear and should be treated as all rights reserved. Unless marked otherwise, "relevance" refers to our three observed failures:
- **F1:** not considering a relevant check, such as amounts just below an approval threshold.
- **F2:** running a check incorrectly, such as naive CSV splitting with awk.
- **F3:** acquiring evidence but reporting it inaccurately.

## Q1. What research and evidence skills do vendors and coding agents ship?

### Takeaway
Anthropic's public `anthropics/skills` repo contains no research, citation or search skill. Its only epistemic skill is `discernment-nudge`, which is user-facing. The substantive vendor material is in Anthropic's `knowledge-work-plugins`, which has five enterprise-search skills, data validation and exploration skills, and finance audit and reconciliation skills, all Apache-2.0. There is also a claude.ai-synced `deep-research` skill that runs a coordinator over subagents. OpenAI's curated skills have only a Notion-bound research skill. The skills bundled with Codex CLI and Gemini CLI contain nothing about research or investigation.

### Cited Findings
- **The `anthropics/skills` tree (main, last push 2026-12-17) has no research skill.** Its skills are academy-guide, algorithmic-art, brand-guidelines, canvas-design, claude-api, discernment-nudge, doc-coauthoring, docx, frontend-design, internal-comms, mcp-builder, pdf, pptx, skill-creator, slack-gif-creator, theme-factory, web-artifacts-builder, webapp-testing and xlsx. None is about research, citation or search — [anthropics/skills tree](https://github.com/anthropics/skills/tree/main/skills)
- **`anthropics/skills` › `skills/discernment-nudge/SKILL.md`** (≈2.6k tokens, self-contained, licence in LICENSE.txt, which I did not read).
  - Purpose: after a substantive answer, append 2–3 follow-up questions for the user, under the fixed lead-in "A few things worth a second look:".
  - Method: it models three habits, "checking facts", "questioning reasoning" and "noticing missing context". At most once per conversation. It is skipped when the user asked to verify or cite, or supplied the material.
  - One rule transfers to us: when the user asked for verification, "name the source next to each figure, flag the shaky ones inline".
  - Classification: output formatting / user nudging, not investigative method.
  - Relevance: low for an autonomous investigator. The idea of an inline source next to each figure is the only part that transfers (F3) — [discernment-nudge SKILL.md](https://github.com/anthropics/skills/blob/main/skills/discernment-nudge/SKILL.md)
- **Anthropic `deep-research`** (a claude.ai synced skill, read locally from `~/.claude/skills/synced/.../deep-research/`; it is not in the public anthropics/skills repo). SKILL.md ≈3.3k tokens, `references/researcher.md` ≈1.1k, `references/report-writer.md` ≈1.5k. I could not determine the licence (no LICENSE file in the synced folder).
  - Method: a coordinator asks clarifying questions only if needed, then decomposes the query into mutually exclusive, collectively exhaustive subtopics. A table sets the researcher count, usually 3, with 1 for a single factual question and 6 or more for enumerable sets. Researchers run in parallel, there is at most one extra research round, and then a single report writer.
  - The researcher instructions say:
    - Prefer primary sources.
    - Flag speculation ("could", "may").
    - Note conflicts explicitly and never silently pick a side.
    - Every claim needs an inline source; anything unsourced goes to a "Gaps" section.
    - Stop at about 15 tool calls.
  - Dependencies: Agent/Task subagents and web search.
  - Offline transfer: the subagent fan-out does not transfer to a single-model, single-tool loop. The evidence discipline does: an inline source per claim, a Gaps section, flagging conflicts and speculation (F3).
  - Classification: mixed; orchestration plus evidence rules — local path `~/.claude/skills/synced/bedc8a82-070c-46f6-af87-a86ae834066c_09dc4132-14ab-4bf9-a981-11ce1408c244/deep-research/SKILL.md` (I could not verify a public URL)
- **`anthropics/knowledge-work-plugins`** (commit cda82fc, last push 2026-12-18) is Apache-2.0 at repository level. Its plugins include enterprise-search, data, finance, legal, design and engineering. The skills use `~~chat`/`~~knowledge base`-style connector placeholders that resolve to MCP servers through CONNECTORS.md — [repo LICENSE](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/LICENSE); [tree](https://github.com/anthropics/knowledge-work-plugins/tree/cda82fc853026cda5cfac488ea6d931cf5c89859)
- **`openai/skills` › `skills/.curated/notion-research-documentation/SKILL.md`** (≈0.85k tokens, plus `reference/` templates and citations.md, which I did not read).
  - Steps: search, then fetch, then pick a format, then synthesise, then create a Notion page. Two rules transfer: "Track each source URL/ID", and prefer direct quotes for critical facts.
  - Synthesis: outline first, group findings by theme, "flag gaps or contradictions".
  - Dependencies: Notion MCP tools such as `Notion:notion-search` and Codex MCP setup.
  - Offline transfer: weak; only the generic citation habits survive.
  - Classification: mostly output and report writing. Licence file LICENSE.txt present; I did not read it — [notion-research-documentation](https://github.com/openai/skills/blob/main/skills/.curated/notion-research-documentation/SKILL.md)
- **The other OpenAI curated skills are not about investigation.** They cover deploy, Figma, GitHub, Linear, Notion, Playwright, security, speech and similar topics — [openai/skills tree](https://github.com/openai/skills/tree/main/skills/.curated)
- **Codex CLI's bundled sample skills** are create-statusline, imagegen, match-settings-to-the-task, openai-docs, review-agent, skill-creator and skill-installer. None concerns research — [openai/codex codex-rs/skills/src/assets/samples](https://github.com/openai/codex/tree/main/codex-rs/skills/src/assets/samples)
- **Gemini CLI's built-in skills** are antigravity-support and skill-creator. Its repo-level `.gemini/skills` are development skills: code-reviewer, pr-creator, docs-writer and so on. None concerns document investigation — [google-gemini/gemini-cli tree](https://github.com/google-gemini/gemini-cli)

### Inferences
- The vendors' "research" guidance assumes rich tooling: subagents, web search and MCP connectors. None of it is written for one model with only bash. The parts that transfer are the evidence rules, not the workflows.
- Anthropic's most concrete investigative checklists are in the business-plugin skills (`validate-data`, `audit-support`, `reconciliation`), not in anything labelled "research".

### Gaps
- I could not confirm a public source or licence for the claude.ai-synced `deep-research` skill.
- I did not read the LICENSE.txt files inside individual `anthropics/skills` and `openai/skills` skill folders. Note that some anthropics/skills (the document skills) are known to carry proprietary licences, so check per skill before reuse.
- Cursor ships rules rather than SKILL.md. I did not search Cursor's rule marketplaces.

## Q2. Which skills cover verification, fact-checking and evidence reporting, and what do they instruct?

### Takeaway
The strongest transferable guidance is in three places:
- **Verdict vocabularies** that separate "unsupported" from "contradicted" from "unverified" (dahliasan `fact-check`, petar-nauka `fact-check`).
- **Claim-level checks against the full source**, with locators (aws-samples `fact-check-loop`, Anthropic `knowledge-synthesis`).
- **"Evidence before claims" gates** (obra `verification-before-completion`).

Most of these skills assume web access or subagents. The procedural cores (decompose claims, find each claim's passage, compare, classify, report a locator) work offline.

### Cited Findings
- **dahliasan/researchskills › `skills/fact-check/SKILL.md`** (v0.2.0, ≈1.2k tokens, MIT, last push 2026-12-20).
  - Eight-step process:
    1. Quote the exact claim; split compound sentences.
    2. Resolve the source and its version.
    3. Read the direct evidence and "record the page, section, table, figure, or artifact path"; "abstracts and snippets cannot verify" quantitative claims.
    4. Identify whose finding it is.
    5. Compare population, period, measure, direction, magnitude and units, and check "denominators, and reported versus calculated values".
    6. Look for qualifications or conflicts, and state the search scope.
    7. Assign a verdict ∈ {supported, partially supported, contradicted, unsupported, misattributed, unverified}. "Contradicted requires evidence against it"; missing access means "unverified".
    8. Suggest the smallest replacement the evidence supports.
  - Also: a quote match "proves textual presence, not scientific support"; "never... invent a locator"; for calculated values, "show the inputs and calculation".
  - Output table: claim, location, source locator, whose finding, verdict, replacement.
  - Dependencies: Zotero/PaperKit tools, which are optional; the core process is tool-agnostic.
  - Classification: investigative method.
  - Relevance: high for F3 (locators, showing inputs and calculation, verdict vocabulary) and some F1 (checking units and denominators) — [dahliasan fact-check](https://github.com/dahliasan/researchskills/blob/HEAD/skills/fact-check/SKILL.md)
- **aws-samples/sample-aws-ops-skills-for-agents › `fact-check-loop/SKILL.md`** (≈1.2k tokens) plus `references/subagent-prompt.md` (≈1k tokens). Licence MIT-0, so reuse is unrestricted.
  - Purpose: check a document against its source iteratively, using a fresh-context subagent each round, a cumulative `fixes_log`, and at most 6 rounds until `ALL_PASS`.
  - Rationale: an agent that wrote a summary "is a poor judge" of its accuracy.
  - Classification of findings: factual error (must fix), misleading omission (must fix), imprecise wording (fix if easy), acceptable simplification (skip).
  - Key rules:
    - "The subagent must read the full source (chunk by chunk if needed)", because a partial read produces false passes.
    - A claim that cannot be located in the source is reported as fabricated, rather than assumed to be missed.
    - Record which text-extraction path was used, because a check on bad extraction "looks like a pass".
  - The subagent prompt asks it to identify every factual claim (numbers, names, dates, causal links), locate the passage, and compare.
  - Dependencies: fresh-context subagents (essential to its design) and markitdown for pptx/docx.
  - Offline transfer: the subagent part does not map to a single loop, but the same check could run as a second, fresh model call over the draft answer and the cited excerpts.
  - Classification: verification method.
  - Relevance: high for F3 — [fact-check-loop SKILL.md](https://github.com/aws-samples/sample-aws-ops-skills-for-agents/blob/HEAD/fact-check-loop/SKILL.md); [subagent-prompt.md](https://github.com/aws-samples/sample-aws-ops-skills-for-agents/blob/HEAD/fact-check-loop/references/subagent-prompt.md)
- **obra/superpowers › `skills/verification-before-completion/SKILL.md`** (≈0.9k tokens, self-contained, MIT; very widely starred, about 341k).
  - The "Iron Law": "NO COMPLETION CLAIMS WITHOUT FRESH VERIFICATION EVIDENCE."
  - Gate: identify the command that proves the claim, run it fully and fresh, read the full output and exit code, check whether the output confirms the claim, and only then make the claim.
  - It lists red-flag words ("should", "probably", "seems to") and a table of rationalisations.
  - Its domain is coding (tests and builds), but the gate generalises to "the number I report must come from output I have just read".
  - Classification: verification method.
  - Relevance: high for F3 (reporting values not present in tool output) — [verification-before-completion](https://github.com/obra/superpowers/blob/HEAD/skills/verification-before-completion/SKILL.md)
- **obra/superpowers › `skills/systematic-debugging/SKILL.md`** (≈2.4k tokens, refers to `root-cause-tracing.md`, MIT). Four phases: root-cause investigation, pattern analysis, hypothesis and testing, implementation.
  - Phase 1: read errors fully, reproduce, check recent changes, and at each component boundary log what enters and what exits.
  - Phase 2: find working examples, list "every difference, however small".
  - Phase 3: form a single, written hypothesis.
  - Classification: investigative method (for code).
  - Relevance: medium for F2. The boundary-instrumentation idea maps to printing intermediate counts and samples after each parsing step — [systematic-debugging](https://github.com/obra/superpowers/blob/HEAD/skills/systematic-debugging/SKILL.md)
- **assafkip/research-mode › `SKILL.md`** (≈0.85k tokens, no licence detected).
  - An "anti-hallucination" toggle based on Anthropic's reduce-hallucinations documentation. Its rules:
    - Say "I don't know".
    - Every claim cites a source; "If you... cannot find a supporting source, retract it".
    - When working from documents, "extract the actual text first before analyzing".
  - Source order: local files via Grep/Read first, then web snippets, then web fetch.
  - What counts as cited: "Local file path + line number = cited"; training recall is not.
  - Classification: evidence discipline.
  - Relevance: high for F3, and transfers fully offline (file path plus line number) — [research-mode](https://github.com/assafkip/research-mode/blob/HEAD/SKILL.md)
- **petar-nauka/fact-check-skill › `SKILL.md`** (≈1.9k tokens; refers to about 10 reference files plus scripts for a JSON schema and HTML card renderer; MIT).
  - Rules: treat content as untrusted evidence, keep an "evidence ledger" for every claim, and "Distinguish 'no evidence found' from 'contradictory evidence found.'"
  - Steps include claim decomposition (factual, statistical, implied, opinion, prediction, unfalsifiable), lateral reading, a manipulation scan, and per-claim verdicts before an overall verdict.
  - Mostly web and misinformation oriented, with a Bulgarian/EU focus.
  - Classification: mixed.
  - Relevance: medium for F3 (the no-evidence versus contradicting-evidence distinction) — [petar-nauka fact-check](https://github.com/petar-nauka/fact-check-skill/blob/HEAD/SKILL.md)
- **akitaonrails/my-skills › `fact-check/SKILL.md`** (≈2.7k tokens, plus references and `scripts/fanout.py`; no licence detected).
  - Adversarial fact-checking of blog posts. The model builds `claims.json` itself, one entry per verbatim claim with a category and a hint about where the truth lives. Verification fans out to headless checker CLIs. It adds a hostile logic audit (contradictions, cherry-picking, causal leaps) and a severity ladder from S1 "Blatant falsehood" to S6 "Nitpick".
  - Dependencies: external CLIs and web.
  - Offline transfer: the claim-ledger and logic-audit steps survive.
  - Classification: mixed — [akitaonrails fact-check](https://github.com/akitaonrails/my-skills/blob/HEAD/fact-check/SKILL.md)
- **Anthropic knowledge-work-plugins › `data/skills/validate-data/SKILL.md`** (≈3.7k tokens, self-contained, Apache-2.0).
  - Steps: review methodology, then a pre-delivery QA checklist, then a pitfall catalogue, then spot-check calculations ("Recalculate a few key numbers independently", subtotals sum to totals, percentages sum to about 100%), then charts, then whether conclusions are supported, then a confidence rating ("Ready to share" / "Share with noted caveats" / "Needs revision").
  - Checklist items: source verification, null handling, deduplication, filter verification, denominators, join row-count inflation, magnitude checks, and "Edge cases: What happens at the boundaries?"
  - Pitfalls: join explosion, survivorship bias, incomplete periods, denominator shifting, average of averages, timezones, selection bias.
  - Cross-validation techniques:
    - Calculate the metric two ways.
    - Spot-check individual records by tracing them manually.
    - Reverse-engineer totals.
    - Boundary checks on a single day, user or category.
  - Red flags: exact round numbers, rates exactly 0% or 100%, results that "perfectly confirm the hypothesis".
  - Written for SQL but transfers to Python.
  - Classification: investigative and verification method.
  - Relevance: high for F2 (compute two ways, trace records manually, check counts after each step) and F3 (each finding paired with its supporting evidence) — [validate-data](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/data/skills/validate-data/SKILL.md)
- **Anthropic knowledge-work-plugins › `enterprise-search/skills/knowledge-synthesis/SKILL.md`** (≈2.1k tokens, Apache-2.0, `user-invocable: false`).
  - "Every claim in the synthesized answer must be attributable to a source."
  - Deduplicate across sources, but do not merge items that reach different conclusions, come from different viewpoints, or are different versions.
  - Confidence rests on freshness, authority and agreement; it gives example phrasings for high, moderate and low confidence.
  - "Always surface conflicts rather than silently picking one version."
  - Anti-patterns include "Present uncertain information with the same confidence as well-supported facts".
  - Dependencies: the source taxonomy assumes chat, email and wiki connectors.
  - Classification: synthesis plus output.
  - Relevance: medium for F3 — [knowledge-synthesis](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/enterprise-search/skills/knowledge-synthesis/SKILL.md)
- **XXiaer/source-first › `SKILL.md`** (≈1.6k tokens in Chinese, plus about 7 reference files and Python lookup scripts; MIT). Its shared rules:
  - Evidence must exist first; anything written from memory does not count.
  - A search hit is not the same as a correct hit.
  - Report exactly as much as was found; an absence is itself a conclusion.
  - Stop after two consecutive searches with no new results.
  - Its pre-delivery self-check includes stating "what was searched, what was not, where the blanks are."
  - Its domain is academic literature and repository lookup.
  - Relevance: low to medium; its stopping rule and coverage statement transfer (F3) — [source-first](https://github.com/XXiaer/source-first/blob/HEAD/SKILL.md)

### Inferences
- A verdict vocabulary that separates "not found in the inspected evidence" from "contradicted" from "could not access" maps directly onto F3. Our model needs to distinguish "I did not find X" from "X does not exist".
- The most transferable F3 control across these skills is a per-claim locator (file plus line, row or page) and showing the inputs to any computed value. The verification gate (re-read the output before claiming) is the second.
- Fresh-context re-checking (aws, akitaonrails) is the strongest guard against self-confirmation. In our harness it would have to be a separate model call over the draft answer and the raw evidence excerpts, not a subagent.

### Gaps
- None of these skills addresses checking a numeric claim against the computing code's own output when that code may itself be wrong (F2), beyond "calculate two ways".
- I did not read the long reference files of akitaonrails (checker-prompt.md) or petar-nauka (workflow.md, source-evaluation.md).

## Q3. Which skills cover long-document navigation and local search and retrieval?

### Takeaway
Long-document guidance is close to absent, except for the "Recursive Language Model" (RLM) family. The best of these is `brainqub3/RLM`: keep the corpus in a Python variable, probe its format with small slices, chunk, send the semantic work to sub-LLM calls, and keep counting in Python. That split between semantics and arithmetic, plus coverage checks, is well suited to our bash-plus-Python sandbox, minus the sub-LLM calls. The search-strategy guidance (query decomposition, synonym variants, broadening order) is enterprise and connector oriented, but its query-variant and fallback rules transfer to grep.

### Cited Findings
- **brainqub3/RLM › `.claude/skills/rlm/SKILL.md`** (≈3k tokens, plus `scripts/rlm_repl.py`; MIT, last push 2026-06-22). It implements the RLM paper (Zhang, Kraska, Khattab, arXiv:2512.24601).
  - The loop:
    1. `init` loads the context and prints only metadata.
    2. Probe the format with `peek`, line counts and a sample record, asking whether the data is line-oriented, JSON, markdown or logs.
    3. Chunk the data and run `llm_query_map` over batches.
    4. Aggregate in Python and return the result with `FINAL_VAR`.
  - Guardrails:
    - "Never read the whole context into the conversation."
    - "Split semantics from arithmetic": the LLM handles meaning, Python handles counting. Counting with the LLM, or classifying with `if "keyword" in line`, "both score badly".
    - Verify `classified == total` and re-run garbled batches.
    - "Process the entire context before answering" for aggregation tasks.
  - The code template says "Do not assume the file's delimiter, item marker, or labels before inspecting it."
  - It also writes per-step replay scripts for audit.
  - Dependencies: Claude Code, nested `claude -p` sub-LLM calls and a persistent REPL script.
  - Offline transfer: the probe-first rule, delimiter caution, Python bookkeeping and coverage counts all survive. The sub-LLM fan-out needs a host-side capability we do not have.
  - Classification: investigative method for navigation and aggregation.
  - Relevance: high for F2 (probe the format before parsing, never assume the delimiter, verify coverage counts) — [brainqub3 rlm SKILL.md](https://github.com/brainqub3/RLM/blob/HEAD/.claude/skills/rlm/SKILL.md)
- **Tenobrus/claude-rlm › `rlm-skill/SKILL.md`** (≈0.9k tokens, no licence detected). It is purely a launcher: write a task file, start the `rlm-query` orchestrator in the background with tmux sub-agents, poll, and read the result. The actual splitting instructions are in `rlm-agent.md`, which I did not read. Dependencies: tmux and multiple Claude instances. Offline relevance: low — [Tenobrus rlm-skill](https://github.com/Tenobrus/claude-rlm/blob/HEAD/rlm-skill/SKILL.md)
- **Other RLM skills exist but I did not analyse them:** BowTiedSwan/rlm-skill (≈0.9k tokens, no licence detected), rawwerks/rlm-cli and avalanche-run/predict-rlm. They turned up in a GitHub code search for "recursive language model filename:SKILL.md" — [BowTiedSwan/rlm-skill](https://github.com/BowTiedSwan/rlm-skill/blob/HEAD/SKILL.md)
- **Anthropic knowledge-work-plugins › `enterprise-search/skills/search-strategy/SKILL.md`** (≈1.8k tokens, Apache-2.0).
  - Classify the query (decision, status, document, person, factual, temporal, exploratory), then extract keywords, entities, constraints and negations.
  - Prefer keyword search for known terms and exact phrases, and semantic search for conceptual questions.
  - "Generate multiple query variants", for example Kubernetes, k8s, cluster.
  - Broaden by removing date filters first, then location filters, then minor keywords.
  - Its authority hierarchy ranks official docs above shared docs above email above chat. If a source is unavailable, "note the gap".
  - Dependencies: chat, wiki and tracker connectors.
  - Classification: retrieval method.
  - Relevance: medium for F1. Variant terms and systematic broadening help find the policy document that defines a threshold — [search-strategy](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/enterprise-search/skills/search-strategy/SKILL.md)
- **The other enterprise-search skills are mainly connector plumbing and output formats:** `search` (≈1.6k tokens), `source-management` (≈1.4k), `digest` (≈1.4k) — [enterprise-search skills](https://github.com/anthropics/knowledge-work-plugins/tree/cda82fc853026cda5cfac488ea6d931cf5c89859/enterprise-search/skills)
- **Anthropic knowledge-work-plugins › `data/skills/explore-data/SKILL.md`** (≈2.9k tokens, Apache-2.0).
  - Profile before analysing: structure, null rates (">5% nulls (warn), >20% nulls (alert)"), cardinality surprises, placeholder values ("N/A", "TBD", "999999"), duplicate natural keys, skew, encoding and whitespace inconsistencies.
  - Consistency checks: format variants of the same value, numbers stored as strings, referential integrity, business-rule violations, cross-column consistency.
  - Accuracy red flags include "Round number bias".
  - Classification: investigative method for a new dataset.
  - Relevance: high for F2. Profiling a CSV first reveals quoted commas and type problems before computation — [explore-data](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/data/skills/explore-data/SKILL.md)
- **The code search for "long document navigation" and "chunk large file grep" found no dedicated skill** for TOC or outline navigation or map-reduce reading of long documents. The hits were unrelated: SEO, design, PR chunking, `token-chunk`, a file-analyzer — GitHub code search via `gh api search/code`, 2026-12-21 (no stable URL)

### Inferences
- For our sandbox, the RLM guidance condenses to "probe → parse with a real parser → count in Python → assert coverage". That is the most direct published counter to F2, even though RLM's purpose is context size rather than correctness.
- There is no published skill on navigating within a long document (find the TOC, jump to a section, read the surrounding context of a grep hit, follow cross-references). It is a clear gap.

### Gaps
- I found no ripgrep or grep usage skill aimed at document investigation, only coding-oriented search tools. I could not verify whether one exists under other names.
- I did not read the `rlm-agent.md` orchestration instructions in Tenobrus/claude-rlm.

## Q4. Which skills cover cross-document analysis, synthesis and structured analytic method?

### Takeaway
The most useful method content is the intelligence-analysis toolkit:
- **magnus919/agent-skills `research-methodology`:** Analysis of Competing Hypotheses (ACH), pre-mortem, linchpin analysis, and a convergence–divergence matrix.
- **DAAF `creative-verification`:** state the claim precisely, generate competing explanations including data and process ones, define a discriminating observable, and pre-commit to what supports or weakens the claim.

Both are investigation method, not formatting, and work offline.

### Cited Findings
- **magnus919/agent-skills › `research-methodology/SKILL.md`** (≈2.4k tokens; references `structured-analytic-techniques.md` ≈1.1k, `synthesis-patterns.md` ≈0.8k, `source-evaluation.md` ≈0.9k, plus track files and assets; MIT, last push 2026-12-19).
  - Lifecycle: Scope → Gather → Evaluate → Analyze → Synthesize → Report.
  - A "Durable Artifact Gate": extract claims at their natural granularity, keep provenance, separate extraction from synthesis, and "Record what was not preserved".
  - ACH steps:
    1. List all hypotheses, including the null.
    2. Build an evidence × hypothesis matrix (consistent / inconsistent / not applicable).
    3. "Work across, not down."
    4. The most likely hypothesis has the fewest inconsistencies; "ACH is a refutation tool".
    5. Run sensitivity checks on linchpin evidence.
  - Pre-mortem: "Assume the conclusion is wrong", write the failure story, harden the analysis.
  - Linchpin analysis: find the assumption that would collapse the conclusion and test that one.
  - Synthesis patterns: thematic synthesis, lines of argument (test whether lines share assumptions), constant comparison to saturation, and a convergence–divergence matrix.
  - Dependencies: none ("No runtime dependency").
  - Classification: investigative method.
  - Relevance: high for F1. A pre-mortem or ACH pass forces alternatives such as "the amounts were split to evade approval". The source-to-claim closure helps F3 — [research-methodology SKILL.md](https://github.com/magnus919/agent-skills/blob/HEAD/research-methodology/SKILL.md); [structured-analytic-techniques.md](https://github.com/magnus919/agent-skills/blob/HEAD/research-methodology/references/structured-analytic-techniques.md); [synthesis-patterns.md](https://github.com/magnus919/agent-skills/blob/HEAD/research-methodology/references/synthesis-patterns.md)
- **DAAF-Contribution-Community/daaf › `.claude/skills/creative-verification/SKILL.md`** (≈4.3k tokens, plus references such as challenge-families.md and sensitivity-statistics.md and a TRIANGULATION_PROTOCOL.md; LGPL-3.0, which is copyleft and needs care if redistributed).
  - The loop:
    1. ELICIT the concern.
    2. STATE the focal claim (magnitude, population, period).
    3. GENERATE competing explanations, "including data/process explanations (missingness, joins, suppression, coding)".
    4. DISCRIMINATE: "No discriminating observable → not yet a test, just a worry."
    5. PRIORITIZE about 3 tests.
    6. PRE-COMMIT to what supports or weakens the claim.
    7. EXECUTE.
    8. INTERPRET into a hypothesis/evidence ledger, which serves as a coverage map of what has been checked.
  - It has 12 challenge families, including population and denominator, composition and Simpson's paradox, missingness, measurement and coding, temporal, and data lineage (reconciliation, join loss, duplicate keys). It prefers "behavioral verification": independent re-derivation of the headline number and reconciliation against the source.
  - Dependencies: a DAAF orchestrator and agents for the full loop.
  - Offline transfer: the method transfers; "Container Tooling Reality" even assumes no runtime package installs.
  - Classification: investigative method.
  - Relevance: high for F1 (generating data and process explanations), F2 (independent re-derivation, reconciliation) and F3 (the ledger as a statement of what remains unverified) — [creative-verification](https://github.com/DAAF-Contribution-Community/daaf/blob/HEAD/.claude/skills/creative-verification/SKILL.md)
- **DAAF › `.claude/skills/data-scientist/SKILL.md`** (≈13k tokens, LGPL-3.0). A large methodology router that includes transformation verification ("Check row counts before and after", "Validate that expected changes occurred") and a per-step `validation_log` pattern. It is too large and too general for a small model's prompt. Relevance: medium for F2 — [data-scientist](https://github.com/DAAF-Contribution-Community/daaf/blob/HEAD/.claude/skills/data-scientist/SKILL.md)
- **K-Dense-AI/claude-scientific-skills › `skills/scientific-critical-thinking/SKILL.md`** (≈3.3k tokens, MIT, about 61k stars).
  - Appraisal workflow:
    1. Fix the question and unit.
    2. "Extract evidence before judging": numbers, uncertainty, denominators; keep missing reporting separate from "evidence that a procedure was not performed".
    3. Assess design.
    4. Choose an appraisal framework.
    5. Synthesise with scope intact.
    6. Write a traceable critique giving location, observation, consequence and uncertainty.
  - It also asks for specifics, such as "Table 2 shows...", and conditional assessments when uncertain.
  - Domain: scientific papers (RoB 2, GRADE).
  - Classification: method plus critique format.
  - Relevance: medium for F3 — [scientific-critical-thinking](https://github.com/K-Dense-AI/claude-scientific-skills/blob/HEAD/skills/scientific-critical-thinking/SKILL.md)
- **K-Dense-AI › `skills/literature-review/SKILL.md`** (≈3.2k tokens, MIT). I fetched it but did not analyse it — [literature-review](https://github.com/K-Dense-AI/claude-scientific-skills/blob/HEAD/skills/literature-review/SKILL.md)
- **199-biotechnologies/claude-deep-research-skill › `SKILL.md`** (≈1.1k tokens; references `methodology.md` ≈4.1k and `quality-gates.md` ≈1.5k, plus templates and scripts; no licence detected; about 1.2k stars).
  - An 8-phase pipeline: SCOPE, PLAN, RETRIEVE, TRIANGULATE, outline refinement, SYNTHESIZE, CRITIQUE, REFINE, PACKAGE.
  - Evidence persistence: sources are registered with stable IDs; evidence spans with "exact text" and a locator go into `evidence.jsonl`; claims go into `claims.jsonl`. "Evidence must not live only in model context."
  - Subagents must return structured JSON (claim, evidence_quote, source_url, confidence).
  - TRIANGULATE requires core claims to have 3+ independent sources and asks to "Flag any single-source information".
  - Validator scripts check citations and structure.
  - Dependencies: web search CLI or Exa, subagents, Python scripts.
  - Offline transfer: partial. The claim and evidence ledger with exact quotes and locators transfers; the "3+ sources" rule rarely fits a closed local collection.
  - Classification: mixed, with a strong output contract (prose share, McKinsey HTML).
  - Relevance: medium for F3 — [199-bio SKILL.md](https://github.com/199-biotechnologies/claude-deep-research-skill/blob/HEAD/SKILL.md); [methodology.md](https://github.com/199-biotechnologies/claude-deep-research-skill/blob/HEAD/reference/methodology.md); [quality-gates.md](https://github.com/199-biotechnologies/claude-deep-research-skill/blob/HEAD/reference/quality-gates.md)
- **kesslerio/academic-deep-research-skill › `SKILL.md`** (≈0.5k tokens, plus about 8 reference files; Apache-2.0). It requires two full research cycles per theme, "Analyze between every tool call", multiple sources per claim, contradictions addressed, APA citations, and narrative-only output. Dependencies: OpenClaw `web_search`, `web_fetch`, `sessions_spawn`. Classification: mostly process and output. Relevance: low — [academic-deep-research](https://github.com/kesslerio/academic-deep-research-skill/blob/HEAD/SKILL.md)
- **Anthropic knowledge-work-plugins › `design/skills/research-synthesis/SKILL.md`** (≈0.75k tokens). It turns user-research inputs into themes, insights and segments. Mostly output template. Relevance: low — [research-synthesis](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/design/skills/research-synthesis/SKILL.md)

### Inferences
- Generating competing explanations (ACH, DAAF GENERATE) is the published technique closest to F1. Neither skill, though, gives the model a domain catalogue of what to check. It still depends on the model thinking of "threshold splitting" itself.
- I found no skill aimed specifically at building a comparison matrix across many local documents or reconciling contradictions between them. Synthesis guidance is generic: themes, convergence and divergence.

### Gaps
- I did not read magnus919's track files (journalistic-research.md, technical-verification.md) or DAAF's challenge-families.md, which may hold more concrete recipes.

## Q5. Which skills cover data auditing and forensic analysis?

### Takeaway
Concrete audit-procedure skills exist. They are the only place I found an explicit "just below approval threshold" check, which is our F1 example:
- **lm93129/claude-for-audit:** in Chinese, Apache-2.0. Its `forensic-audit/transaction-analysis` and `statutory-audit/journal-entry-testing` list "amounts just below the approval authority" among amount-dimension anomalies.
- **Anthropic's finance skills:** `audit-support`, `reconciliation`, `variance-analysis` give sampling, reconciling-item categories and materiality triggers.

### Cited Findings
- **lm93129/claude-for-audit › `forensic-audit/skills/transaction-analysis/SKILL.md`** (≈2.2k tokens, Chinese; requires a "Practice Profile" loaded first; optional ERP, bank and company-registry MCPs; LICENSE file is Apache-2.0, although the GitHub API reports NOASSERTION; 9 stars, last push 2026-05-18).
  - A "six-dimension" anomaly scan:
    - Time: weekends and holidays, period-end clustering, post-close entries, early-morning entries, implausible intervals.
    - Amount: round amounts; amounts just below the approval threshold, with the example "19 items ¥950k–990k (threshold ¥1M)"; reversal followed immediately by re-entry; repeated identical amounts; outliers against a counterparty's norm.
    - Counterparty: new high-volume vendors, undisclosed related parties, shared registered addresses, vendors dissolved after the last transaction, circular A→B→C→A flows.
    - Account pairing: unusual debit/credit combinations, revenue without cost, heavy use of "other" accounts.
    - Fund-flow tracing.
    - Relationship network.
  - It then builds a cross-validation matrix: transactions flagged on several dimensions become priority items.
  - Classification: investigative method with concrete checks.
  - Relevance: high for F1. It is a ready-made catalogue of checks a model may not think of — [transaction-analysis](https://github.com/lm93129/claude-for-audit/blob/HEAD/forensic-audit/skills/transaction-analysis/SKILL.md); [LICENSE](https://github.com/lm93129/claude-for-audit/blob/HEAD/LICENSE)
- **lm93129/claude-for-audit › `statutory-audit/skills/journal-entry-testing/SKILL.md`** (≈0.5k tokens, Chinese). It lists anomalous-entry rules:
  - Time: weekend or holiday entries, night entries (22:00–06:00), post-close entries.
  - Amount: round amounts, "just below materiality", "just below approval authority", the same amount recurring.
  - Accounts: unusual pairings, rarely used accounts.
  - Other: no attachments, non-standard voucher types, "preparer and approver are the same person", frequent reversal and re-entry.
  - It cites CSA 1240, the Chinese standard on fraud responsibilities in an audit.
  - Relevance: high for F1. A compact checklist that could be translated and condensed — [journal-entry-testing](https://github.com/lm93129/claude-for-audit/blob/HEAD/statutory-audit/skills/journal-entry-testing/SKILL.md)
- **Other skills in the same repo:**
  - `forensic-audit/skills/red-flags` (≈2.3k tokens): a fraud-triangle red-flag scan across financial, transaction, control and management-behaviour dimensions.
  - `benford-analysis` (≈2.1k tokens): first-digit and first-two-digit distributions; notes that "excess 10–19" leading digits may indicate amounts being held below a threshold.
  - `data-forensics` (≈2.5k tokens): chain of custody and reproducibility ("the same steps... reproducible by another person").
  - `internal-audit/skills/data-analytics` (≈1.6k tokens): compliance rules such as "over-authority purchase orders" and "same vendor consecutive large purchases", plus cross-source reconciliation (PO amount against contract amount, claims against travel policy).
  - All are in Chinese with ASCII-table output templates, so they mix method and format — [claude-for-audit tree](https://github.com/lm93129/claude-for-audit)
- **Anthropic knowledge-work-plugins › `finance/skills/audit-support/SKILL.md`** (≈4.2k tokens, Apache-2.0).
  - SOX 404 control-testing methodology.
  - Sample selection: random, targeted, haphazard, systematic. Targeted selection lists risk traits: "High dollar amount (above a defined threshold)", unusual transactions, period-end, related-party, manual or override, new vendor.
  - A sample-size table by control frequency.
  - Workpaper requirements: test objective, expected evidence, results per item "with specific evidence examined", exceptions.
  - Evidence standards and deficiency classification.
  - Notably, it targets amounts above a threshold but does not mention amounts just below one or split transactions.
  - Classification: audit method.
  - Relevance: medium for F1 and F3 (per-item evidence documentation) — [audit-support](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/finance/skills/audit-support/SKILL.md)
- **Anthropic knowledge-work-plugins › `finance/skills/reconciliation/SKILL.md`** (≈2k tokens).
  - Reconciling items fall into three categories: timing differences; adjustments required (recording errors, duplicates, missing entries); requires investigation (unidentified, aged, recurring).
  - Escalation thresholds.
  - "Unreconciled difference | Any amount | Cannot close."
  - Relevance: medium for cross-document reconciliation, such as ledger against bank statement — [reconciliation](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/finance/skills/reconciliation/SKILL.md)
- **Anthropic knowledge-work-plugins › `finance/skills/variance-analysis/SKILL.md`** (≈2.8k tokens).
  - Materiality thresholds: for example 10% against budget, 15% against prior period.
  - Investigation priority: largest absolute variance, largest percentage, "Unexpected direction", new variance, trending.
  - Relevance: medium for F1 — [variance-analysis](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/finance/skills/variance-analysis/SKILL.md)
- **Anthropic knowledge-work-plugins › `data/skills/statistical-analysis/SKILL.md`** (≈2.6k tokens). It covers descriptive statistics, outlier detection, and cautions such as Simpson's paradox, multiple comparisons and anchoring. Relevance: medium — [statistical-analysis](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/data/skills/statistical-analysis/SKILL.md)
- **More forensic and Benford skills turned up in code search but I did not read them:**
  - asgard-ai-platform/skills `algo-risk-benford`
  - a5c-ai/babysitter `fraud-risk-assessor`
  - yangheng95/opencorvus `forensic-accounting-investigations`, a multi-agent squad with evidence-owner and funds-flow-analyst system prompts
  - MikeChongCan/cfo-stack `skills/audit` (≈0.6k tokens, licence NOASSERTION)
  - GAJETOso/financeskills `forensic-accounting`
  - GitHub code search, 2026-12-21: [opencorvus forensic squad](https://github.com/yangheng95/opencorvus/tree/HEAD/expert-squads/builtin/forensic-accounting-investigations); [lm93129 benford](https://github.com/lm93129/claude-for-audit/blob/HEAD/forensic-audit/skills/benford-analysis/SKILL.md)

### Inferences
- The Chinese audit checklists are the closest published match to the kind of domain check our model missed (F1). A condensed, translated, domain-neutral catalogue of "amount-dimension anomalies" would be cheap to inject: just below threshold, round amounts, repeated amounts, split sequences, reversal and re-entry, same preparer and approver. Apache-2.0 permits adaptation with attribution.
- No audit skill gives procedures for running these checks correctly in code. For example: parse amounts with the right locale, compute a "just below" band relative to a threshold found in a policy document, group candidate splits by vendor, day and approver. That is the F2 gap again.

### Gaps
- I did not verify any English-language skill that lists "just below approval threshold" or "split purchases". Code searches for "approval threshold split" returned only unrelated agent-workflow skills.

## Q6. How do these skills map to our failures, and what is missing?

### Takeaway
- **Published skills address F3 best:** per-claim locators, verdict vocabularies, an evidence-before-claim gate, and fresh-context re-checks.
- **F1 is addressed by generic hypothesis-generation techniques** (ACH, pre-mortem, competing data and process explanations) and by domain audit checklists, mostly Chinese.
- **F2 is the least covered.** Apart from RLM's "inspect before assuming the delimiter" and validate-data's "calculate two ways / trace records manually", no skill teaches correct mechanical execution of checks with stdlib tools.

### Cited Findings
- **F1 (not considering a relevant check):**
  - transaction-analysis and journal-entry-testing give explicit below-threshold, round-amount and same-preparer-approver checks — [transaction-analysis](https://github.com/lm93129/claude-for-audit/blob/HEAD/forensic-audit/skills/transaction-analysis/SKILL.md); [journal-entry-testing](https://github.com/lm93129/claude-for-audit/blob/HEAD/statutory-audit/skills/journal-entry-testing/SKILL.md)
  - ACH, pre-mortem and linchpin analysis — [structured-analytic-techniques.md](https://github.com/magnus919/agent-skills/blob/HEAD/research-methodology/references/structured-analytic-techniques.md)
  - Generating competing data and process explanations, each with a discriminating observable — [creative-verification](https://github.com/DAAF-Contribution-Community/daaf/blob/HEAD/.claude/skills/creative-verification/SKILL.md)
  - Edge-case and boundary checks — [validate-data](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/data/skills/validate-data/SKILL.md)
- **F2 (running checks incorrectly):**
  - "Do not assume the file's delimiter"; probe before parsing; verify coverage counts — [brainqub3 rlm](https://github.com/brainqub3/RLM/blob/HEAD/.claude/skills/rlm/SKILL.md)
  - Recalculate independently, calculate two ways, spot-check individual records, check row counts after joins — [validate-data](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/data/skills/validate-data/SKILL.md)
  - Profile types, placeholders and encoding first — [explore-data](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/data/skills/explore-data/SKILL.md)
  - Instrument component boundaries — [systematic-debugging](https://github.com/obra/superpowers/blob/HEAD/skills/systematic-debugging/SKILL.md)
- **F3 (inaccurate reporting):**
  - Locator per check; "show the inputs and calculation"; six-way verdict vocabulary — [dahliasan fact-check](https://github.com/dahliasan/researchskills/blob/HEAD/skills/fact-check/SKILL.md)
  - "Local file path + line number = cited"; extract the text before analysing — [research-mode](https://github.com/assafkip/research-mode/blob/HEAD/SKILL.md)
  - Evidence-before-claims gate — [verification-before-completion](https://github.com/obra/superpowers/blob/HEAD/skills/verification-before-completion/SKILL.md)
  - Fresh-context claim check; unlocatable claim means fabricated — [fact-check-loop](https://github.com/aws-samples/sample-aws-ops-skills-for-agents/blob/HEAD/fact-check-loop/SKILL.md)
  - Surface conflicts; calibrate confidence wording — [knowledge-synthesis](https://github.com/anthropics/knowledge-work-plugins/blob/cda82fc853026cda5cfac488ea6d931cf5c89859/enterprise-search/skills/knowledge-synthesis/SKILL.md)
- **Size check:** most method skills are 1–4k tokens for SKILL.md alone. The large ones are DAAF data-scientist (≈13k), creative-verification (≈4.3k) and 199-bio methodology (≈4.1k) — byte counts measured from the raw files listed above.

### Inferences
- **Missing pieces in the ecosystem:**
  - **Stdlib-correct data handling for agents.** No skill says "parse CSV with Python's `csv` module, never `awk -F,` or `split(',')`; check field counts per row; normalise numbers with thousands separators or currency symbols; compare decimals, not floats, for money". This is exactly F2.
  - **Threshold-adjacency reasoning in English.** Find the rule or threshold in policy documents, then test the band just below it, then look for splitting patterns: same vendor, requester or approver within a short window, summing above the threshold. This exists only implicitly, in Chinese audit checklists.
  - **Within-document navigation.** Nothing covers TOC or outline discovery, reading the context around grep hits, following cross-references between documents, or recording which parts of a long document were never read (a reading-coverage map). The nearest are aws's "read the full source chunk by chunk" and RLM's coverage counts.
  - **Closed-collection evidence norms.** Web-research skills require "3+ independent sources". For a fixed local collection, the right norms are "corroborate across documents where possible, state when a fact rests on a single document, and distinguish absent from the collection from not found by my search". Only partial versions exist (source-first's "absence is a conclusion", petar-nauka's no-evidence versus contradicting-evidence).
  - **Reporting from computed outputs.** Copy numbers verbatim from the last tool output, keep the computation's command alongside the reported value, and re-run on mismatch. This is only implied by verification-before-completion and dahliasan's "show the inputs and calculation".
  - **Small-model or single-tool adaptation.** Almost every skill assumes Claude-class models, subagents, MCP connectors or web search. None targets a local model with one bash tool and no network.
- **Licensing for reuse:** Apache-2.0 (Anthropic knowledge-work-plugins, lm93129/claude-for-audit, kesslerio), MIT (obra/superpowers, magnus919, brainqub3/RLM, dahliasan, K-Dense, petar-nauka, XXiaer) and MIT-0 (aws-samples) allow adaptation with attribution. MIT-0 needs no attribution. LGPL-3.0 (DAAF) is copyleft. akitaonrails, 199-biotechnologies, assafkip, Tenobrus and BowTiedSwan have no licence detected, so do not copy their text.

### Gaps
- I did not systematically survey the community skill marketplaces (skills.sh, ClawHub, majiayu000's registry). Another researcher covers collections.
- Rate limits on GitHub code search (10 per minute) restricted search breadth. Skills that do not use the literal filename SKILL.md (for example Cursor rules or AGENTS.md sections) were not covered.
- I could not verify the quality of the skills I fetched but did not analyse: lovstudio/skills fact-check, yoloshii/gigaxity-deep-research, dongzhang84/data-analysis-skill. The last one is mainly an HTML-report and multi-expert-subagent skill, judging by its headings.
