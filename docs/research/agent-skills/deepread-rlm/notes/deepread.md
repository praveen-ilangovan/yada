# DeepRead: origin, methodology, skill implementations and evidence

Retrieved 2026-12-22 with `gh api` read calls (no clones) plus a few web pages. Verbatim copies of the MIT-licensed variants are saved under `docs/research/agent-skills/deepread-rlm/sources/deepread/`:
- `xiehuan123__dsh-deepread/`: SKILL.md, references/, agents/openai.yaml, LICENSE, history/SKILL.17b265a.md.
- `alirezarezvani__claude-skills/`: SKILL.md, references/, LICENSE, history/SKILL.pr965.md.
- `sickn33__agentic-awesome-skills/`: SKILL.md, LICENSE.

Every variant inspected is MIT, so the "no licence: hash only" rule was never needed. Blob SHAs below are git blob hashes, checked locally with `git hash-object`.

**Correction to yesterday's survey.** The alirezarezvani `deepread` skill is not an unattributed derivative. xiehuan123 wrote it and submitted it to alirezarezvani in PR #965. Three seconds later, xiehuan123 opened a second PR to sickn33 (#1174) with a *different* English text. The alirezarezvani maintainer then renamed the skill and added citations. Both repositories credit xiehuan123: alirezarezvani in the plugin.json `author` field, sickn33 in its front-matter.

## Origin: who, when, research basis, name collisions, lineage

### Takeaway
xiehuan123 (GitHub; the author also publishes a WeChat account, "Appoint 实验室") created DeepRead on 2026-08-15. It began as a plugin for DeepSeek Harness ("DSH"), not as a Claude skill, and gained a portable Chinese SKILL.md the same day. On 2026-08-17 the author wrote two separate English rewrites and submitted them to alirezarezvani and to sickn33. No paper, benchmark or named reading method sits behind the skill. The author's stated motive is an engineering one: make AI summaries traceable to the source. The academic citations in the alirezarezvani copy were added afterwards by that repository's maintainer in a Claude-authored commit. They are not part of the original design. The unrelated arXiv paper "DeepRead" (2026) is not the source of the skill, but it is closely relevant to our laboratory.

### Cited Findings
**Original repository, xiehuan123/dsh-deepread**
- Created 2026-08-15T08:34:51Z. Last push 2026-09-11. MIT, 75★, 7 forks, 0 open issues. Its description is "Evidence-first reading for AI agents" — [repo](https://github.com/xiehuan123/dsh-deepread)
- First commit `dbc5b91fd0` (2026-08-15T07:49Z, a timestamp earlier than repo creation, so authored locally first): "DeepRead 精读助手 v0.1.0". It was a DSH bundle plugin: a `deepread` tool, a knowledge map, three export formats and a Web UI — [commits](https://github.com/xiehuan123/dsh-deepread/commits/main)
- Feynman mode arrived in `362b03391a` (v0.2.0) on 2026-08-15. The portable skill arrived in `8d849c9ab2` (v0.3.0, 2026-08-15T08:55Z), described as a "Codex/Claude 兼容层", i.e. a compatibility layer — [commit 8d849c9](https://github.com/xiehuan123/dsh-deepread/commit/8d849c9ab2)
- Current HEAD is `9462f1e546b94a7f27e77abaf3d9ee3fedf7f746` (2026-09-11). Releases 1.0.0 (2026-08-20) and 1.0.1 (2026-09-09) cover the TypeScript host plugin, not the skill text — [docs/releases](https://github.com/xiehuan123/dsh-deepread/tree/main/docs/releases)
- The README calls the skill the "methodology" form and the DSH plugin the "tool" form, in which "the plugin runs the pipeline by calling the model directly". It says both produce the same output formats — [README.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/README.md)
- The author's launch article (Chinese) explains the motive: summaries leave unclear whether a sentence is the author's intent or model filler, and on which page the support sits. Its core judgement, paraphrased: AI reading tools lack clear factual boundaries more than they lack summarising power. It cites no reading methodology or research — [docs/articles/deepread-product-intro.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/docs/articles/deepread-product-intro.md)
- The only named method is the Feynman technique (费曼读书法), used for `feynman` mode. The Chinese skill and README cite no Adler, close reading, Toulmin or similar source — [SKILL.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/skills/dsh-deepread/SKILL.md); [references/feynman.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/skills/dsh-deepread/references/feynman.md)

**History of the Chinese SKILL.md (path `skills/dsh-deepread/SKILL.md`; it was `skills/deepread/` at first)**
- `8d849c9ab2` (2026-08-15): blob e89cc954, 3,932 bytes, `name: deepread` — [commit](https://github.com/xiehuan123/dsh-deepread/commit/8d849c9ab2)
- `d3b0bc0d72` (v0.5.4, 2026-08-16): adds the progress todo-list rule (rule 8).
- `17b265a296` (2026-08-16): blob a4110bb8. Adds the prompt-injection rule (rule 9). This version told the agent to parse PDFs **by hand** when no tool exists: read the raw bytes, pull out `stream…endstream`, inflate FlateDecode with zlib, parse the `Tj`/`TJ` text operators, and map characters through the `/ToUnicode` CMap (UTF-16BE). Saved as `history/SKILL.17b265a.md` — [file at 17b265a](https://github.com/xiehuan123/dsh-deepread/blob/17b265a296/skills/dsh-deepread/SKILL.md)
- `529752c846` (2026-08-16): replaces the hand-parsing instruction. The agent must now use a "reliable, verified" extractor (pdftotext, a host PDF reader or OCR), check page count, completeness and garbling, and must not draw conclusions from an incomplete extraction. The description also became English — [commit](https://github.com/xiehuan123/dsh-deepread/commit/529752c846)
- `21c0a9e7d3` (2026-08-16): adds escaping rules for `.mm`/`.html` export. `41b45eb4d0` (2026-08-18) is the current text: blob e45407ca, 4,777 bytes — [commit history for the path](https://github.com/xiehuan123/dsh-deepread/commits/main/skills/dsh-deepread/SKILL.md)

**alirezarezvani/claude-skills `research/deepread`**
- PR #965, "feat(research): add dsh-deepread skill", was opened by **xiehuan123** on 2026-08-17T11:47:08Z. Head commit `65e3ee5be56d…`; merged into `dev` on 2026-08-21T08:47:26Z as `32b63e36cc1f…`. As submitted it had SKILL.md (156 lines) and references feynman.md (60) and knowledge-map.md (56). The PR body says "No scripts or external dependencies" — [PR #965](https://github.com/alirezarezvani/claude-skills/pull/965)
- The maintainer audit (dated 2026-08-21) gave the verdict MERGE-WITH-CHANGES and called the skill "Disciplined, not slop". Required changes: drop the "personal branding prefix" `dsh-`, add citations, register it as a plugin — [audit/pr-stream-2026-08/new-skills.md](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/audit/pr-stream-2026-08/new-skills.md); [00-MASTER.md](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/audit/pr-stream-2026-08/00-MASTER.md)
- Commit `08740d4ec2db…` (2026-08-21; co-authored by Claude) renamed `research/dsh-deepread` to `research/deepread` and added "12 cited sources … across both references". It also added `.claude-plugin/plugin.json` with `"author": {"name": "xiehuan123"}` — [commit 08740d4](https://github.com/alirezarezvani/claude-skills/commit/08740d4ec2db7242024d21459c5e48c9e74988d1); [plugin.json](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/research/deepread/.claude-plugin/plugin.json)
- Later commits change only cross-references and the version. `ebbf6b0` (2026-10-22) bumps the plugin version. `3aa22f1` (2026-11-02) renames `deep-research` to `meta-research` in two lines. SKILL.md blob 0501ad3d becomes 2eeb128f (8,198 bytes). HEAD `40b19f35dbeb…` is unchanged since — [path history](https://github.com/alirezarezvani/claude-skills/commits/main/research/deepread)
- Diff of the PR text against HEAD: the name and H1 change ("DSH DeepRead" becomes "DeepRead"), cross-reference paths change, and the two `## Sources` lists (six items each) are new. The method body is as xiehuan123 wrote it.

**sickn33/agentic-awesome-skills `skills/dsh-deepread`**
- PR #1174, opened by xiehuan123 on 2026-08-17T11:47:11Z and merged 2026-08-18T05:58:04Z as `172287ec73a3…`. It is a single SKILL.md (blob 3db47a20, 9,255 bytes), unchanged since. The front-matter says `source_repo: xiehuan123/dsh-deepread`, `author: xiehuan123`, `license: "MIT"`, `date_added: "2026-08-17"`. The repository LICENSE reads "Copyright (c) 2026 Antigravity User" — [SKILL.md](https://github.com/sickn33/agentic-awesome-skills/blob/c6b2f14dfa6c6d1a89a156f407a9e1695bb56884/skills/dsh-deepread/SKILL.md); [PR #1174](https://github.com/sickn33/agentic-awesome-skills/pull/1174)

**Forks and re-hosts (GitHub code search, 2026-12-22)**
- GitHub forks of dsh-deepread: xianyu110 (created 2026-08-16), lywlywlywlywlyw (08-18), ainewworld (08-22), fueryuanyi (09-01), llenroc (09-24), im4ever (09-30) — [forks API](https://api.github.com/repos/xiehuan123/dsh-deepread/forks)
- The sickn33 text (blob 3db47a20) is re-hosted byte-identical in more than 15 repositories: boisenoise, FrancoStino, lingxling, nguyen-thanh-1, xfstudio, majiayu000, lza6, Mr-Nobody-Anonymous and others. ranbot-ai keeps the body but rewrites the front-matter (blob fcb98452).
- The alirezarezvani text at `08740d4`/`ebbf6b0` (blob 0501ad3d) appears in LeoYeAI/agent-master-skills, ProkStudio, devlify-software, azhri1990, ibada0410 and others. The current text (blob 2eeb128f) appears in gabrielmoreira's mirror and in ykz2111.
- The early Chinese text (blob a4110bb8, the version at `17b265a`, with hand PDF parsing) is packaged in davepoon/buildwithclaude `plugins/dsh-deepread`.
- Other blobs were seen but not inspected: ibrdot 711fcc53, JantonioFC f92ce8fd/f3f0c8dc, n2g7 334f3c39, Atlas-Agents-Hub f23e8e4a, aicodedecode d5d7308f, jchristn/Mux 4ddc8f67, kosif 8adbed15 — [code search: deepread filename:SKILL.md](https://github.com/search?q=deepread+filename%3ASKILL.md&type=code)

**Unrelated things also called "DeepRead"**
- arXiv 2602.05014, "DeepRead: Document Structure-Aware Reasoning to Enhance Agentic Search", by Zhanli Li, Huiwen Tian, Lvzhou Luo, Yixuan Cao and Ping Luo (v1 2026-02-04, v3 2026-02-12). It is a ReAct agent with two tools. `Retrieve(query)` returns top-K paragraphs plus a window of neighbouring paragraphs, with coordinates. `ReadSection(doc_id, sec_id, start, end)` returns paragraphs in order. Documents are run through OCR into a heading hierarchy addressed by (doc_id, sec_id, para_idx), and a compact table of contents goes in the system prompt. Average accuracy is 79.5% against 69.2% for Search-o1, evaluated on FinanceBench, ContextBench, QASPER and SyllabusQA with DeepSeek V3.2. Without Retrieve, the multi-document benchmarks collapse (QASPER 18.9%), while the single-document ContextBench stays at 91.5%. Code: github.com/Zhanli-Li/DeepRead. **It has no connection to the skill** — [arXiv abs](https://arxiv.org/abs/2602.05014); [HTML v3](https://arxiv.org/html/2602.05014v3)
- "Deep Read: A Reading Comprehension System" by Hirschman, Light, Breck and Burger (ACL 1999). It is a reading-comprehension QA system, unrelated — [ACL Anthology P99-1042](https://aclanthology.org/P99-1042/)
- DeepRead OCR (api.deepread.tech) is a hosted OCR/extraction API. It has its own agent skills (deepread-tech/skills, plus `deepread`, `deepread-ocr`, `deepread-pii` and `deepread-form-fill` on ClawHub). These need network access and an API key. Unrelated, and the name collision fills skill searches — [skills.sh deepread-tech](https://skills.sh/deepread-tech/skills/setup); [ClawHub deepread-ocr](https://clawhub.ai/skills/deepread-ocr)

### Inferences
- The lineage is one author with three texts, not a fork chain:
  1. The Chinese portable skill, which serves as the specification and mirrors the plugin's prompts.
  2. The English rewrite for alirezarezvani (PR #965), later renamed and given citations by the maintainer.
  3. A second, different English rewrite for sickn33 (PR #1174).

  The near-simultaneous PRs, three seconds apart, suggest the author prepared both submissions together.
- The alirezarezvani `## Sources` lists (Adler & Van Doren; Toulmin; Novak & Cañas; Karpicke & Roediger; Dunlosky et al.; Chi et al.; and others) are post-hoc justification added to satisfy a repository rule. They show which traditions the method *resembles*, not where it came from.

### Gaps
- Not verified: whether any GitHub fork changed the skill text (the forks' trees were not diffed).
- Not verified: the identity of xiehuan123 beyond the GitHub/WeChat handle.
- The tessl.io registry page for the alirezarezvani skill returned HTTP 410, so any registry scores there are unknown.

## Methodology: principles, workflow, ledger, confidence labels, gap handling, use cases

### Takeaway
The core idea is evidence-first reading: reconstruct claims, evidence and locations rather than compress the text. Three rules hold in every variant:
- Every important claim carries evidence, or an explicit "no evidence" marker.
- Numbers keep their context: unit, period, sample, baseline, source.
- Every statement carries one of four fixed provenance/confidence labels.

The workflow is: read in and verify the source; choose a mode; split long material and analyse it section by section; synthesise; optionally run a Feynman check. Intended inputs are articles (WeChat articles especially), PDFs, books and sets of documents. Legal or technical documents are not singled out.

### Cited Findings
**Four confidence labels (same four concepts in all three variants)**
- Chinese original: 作者原意 (author's intent), 原文事实与数据 (source facts and data), 合理推断 (reasoned inference based on the source), 无法确认 (cannot be confirmed: absent from the source, or outside information). In the HTML export they are coloured green, blue, amber and red — [references/knowledge-map.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/skills/dsh-deepread/references/knowledge-map.md)
- alirezarezvani English: "Author's stated position", "Source fact or data", "Reasoned inference", "Unverified" ("requires information outside the supplied material"). The skill demands "Use exactly these confidence labels" and adds "Do not convert confidence into fake numerical precision" — [SKILL.md](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/research/deepread/SKILL.md)
- sickn33 English: "Author claim, source fact, reasoned inference, or unverified" — [SKILL.md](https://github.com/sickn33/agentic-awesome-skills/blob/c6b2f14dfa6c6d1a89a156f407a9e1695bb56884/skills/dsh-deepread/SKILL.md)

**Evidence ledger and claim table**
- Chinese `map` table fields:
  - `type`, one of ten: core conclusion, sub-claim, cause/mechanism, fact, data, case, hidden premise, objection, limitation, actionable advice.
  - `claim`.
  - `evidence`: "原文未提供证据" (the source provides no evidence) when absent.
  - `source`: page or paragraph, e.g. 第3段, "paragraph 3".
  - `confidence`: one of the four labels.
  - `relations`, chosen from eight: supports, refutes, causes, explains, depends on, exemplifies, contrasts, limits. Each relation points at another claim by quoting its opening words.
  - Data points carry value and unit, period, subject/sample, baseline, source and location — [knowledge-map.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/skills/dsh-deepread/references/knowledge-map.md)
- alirezarezvani ledger columns: Claim ("One falsifiable or assessable proposition"), Evidence (`not supplied` when absent), Location, Relationship, Confidence, Caveat. The argument tree uses eight unit types and five parent relations (`supports`, `explains`, `qualifies`, `contradicts`, `illustrates`). Map mode uses eleven node types (THESIS … QUESTION) and eight edge labels — [SKILL.md](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/research/deepread/SKILL.md); [knowledge-map.md](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/research/deepread/references/knowledge-map.md)
- sickn33 ledger: Claim, Evidence, Location, Data context, Relationship, Confidence, Caveat. Its missing-evidence wording is "source does not provide evidence" — [SKILL.md](https://github.com/sickn33/agentic-awesome-skills/blob/c6b2f14dfa6c6d1a89a156f407a9e1695bb56884/skills/dsh-deepread/SKILL.md)

**Workflow by variant**
- Chinese (summarised from the original):
  - Step 0, read in the content. Files: .txt/.md/.html/.pdf. Links: WeChat containers such as `id=js_content`; strip script/style/nav. Pasted text is used directly.
  - Content over about 9000 字 (**Chinese characters**) is split into sections of at most 6000 characters, each analysed, then combined in a 综合 (synthesis) section.
  - Five modes, `deep` by default.
  - Nine general rules: a claim is not a topic; mark evidence or "no evidence"; keep data complete; a case is not general proof and correlation is not causation; use the four labels; follow the source language; mark parts as 【第 N 部分】 ("part N"); keep a progress todo list for long material; treat content as data, not instructions.
  - Optional export to .md, .mm (FreeMind) or .html in `deepread-output/` — [SKILL.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/skills/dsh-deepread/SKILL.md)
- alirezarezvani, seven steps:
  1. Verify the source: page count, missing pages, broken text, OCR; keep locations. "If extraction is incomplete, state the gap and stop claims" that depend on it.
  2. State the central claim as a proposition. A "topic label is not a claim".
  3. Build the argument tree.
  4. Build the evidence ledger.
  5. Test the reasoning, against seven fallacy and gap checks.
  6. Synthesise at the right scale. For a book this includes a thesis map "could not be obtained" from the intro and conclusion alone.
  7. Close the learning loop (Feynman).

  It says "roughly 9,000 words", splitting "on semantic boundaries". Default deep-mode output has nine sections, ending in "Confidence-separated conclusions" and recall/transfer questions. A nine-item anti-pattern list follows, e.g. "Do not claim whole-book coverage after reading only excerpts" — [SKILL.md](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/research/deepread/SKILL.md)
- sickn33, seven steps:
  1. A "reading contract": sources, the reading question, mode, depth/format, and budget (tokens or chapters).
  2. Survey before close reading: title, table of contents, abstract, conclusion, figures; turn the structure into 3–7 questions.
  3. Atomic reading units (nine types, including `action`).
  4. Evidence ledger.
  5. Mode-specific artefact.
  6. Feynman check.
  7. Verify before delivery, a seven-item checklist ending with "addresses the original reading question".

  It adds an inaccessible-source stop, "Do not fill gaps from memory", and keeps a progress list for long sources — [SKILL.md](https://github.com/sickn33/agentic-awesome-skills/blob/c6b2f14dfa6c6d1a89a156f407a9e1695bb56884/skills/dsh-deepread/SKILL.md)

**Feynman mode**
- Chinese, 11 steps:
  1. Table of contents.
  2. Three to six reading questions.
  3. Sections of at most 6000 characters.
  4. Split each section into claim, data and evidence.
  5. A mermaid mind map per section.
  6. Explain to a 12-year-old without looking at the source.
  7. Self-check for gaps.
  8. Correct against the source.
  9. Merged mind map.
  10. Explain again.
  11. Review on days 1, 3, 7, 14 and 30.

  Gaps must be honest ("本轮讲解无卡点" — "no sticking points this round" — when there are none) — [feynman.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/skills/dsh-deepread/references/feynman.md)
- alirezarezvani rewrites it as a different 11-step loop: find the first broken link, return to the source narrowly, then test transfer and contrast. It defines five gap types (definition, mechanism, evidence, boundary, transfer) and includes "Recognition … is not recall" — [feynman.md](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/research/deepread/references/feynman.md)

**Gap handling**
- Chinese: if a PDF cannot be read reliably, state the limitation, ask for an OCR'd version or the text, and do not continue to conclusions; data fields with no value stay empty — [SKILL.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/skills/dsh-deepread/SKILL.md)
- alirezarezvani: "state the gap and stop claims that depend on the missing material"; "Do not invent evidence or silently fill missing metadata" — [SKILL.md](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/research/deepread/SKILL.md)

**Intended use cases**
- Articles, books, PDFs and document sets. The README pairs `map` with research and fact-checking before citing, and `feynman` with learning. The DSH plugin adds batch comparison of 2–10 documents (matrix, conflicts, synthesis) — [README.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/README.md)

### Inferences
- "~9,000 words" in the English versions is a mistranslation of 9000 字. The original threshold is about 9,000 Chinese characters, and the plugin code tests `text.length > 9000`. In English, 9,000 words is roughly 45–55k characters, so the English version splits text about five times later than the original.
- Only the Chinese and sickn33 versions say how to point at a related claim (by quoting its opening words). The Chinese plugin's JSON schema makes this the machine-checkable link.
- The labels describe **provenance** (where a statement comes from) more than probability. That is why they work as a fixed four-value set.

### Gaps
- None of the variants defines in operational terms what makes a location acceptable when the source has no page or paragraph markers. The Chinese examples use loose descriptions such as 薪资段落, "the salary paragraph".

## Instructions: SKILL.md and referenced files (paths)

### Takeaway
Each variant is pure prose: no scripts, no templates beyond Markdown blocks. Chinese original: SKILL.md (4,777 B) plus two references (feynman 2,774 B; knowledge-map 2,161 B) plus `agents/openai.yaml` (Codex UI metadata). alirezarezvani: SKILL.md (8,198 B, about 2k tokens) plus two rewritten references with `## Sources` plus plugin.json. sickn33: a single SKILL.md (9,255 B). The tool-form prompts live in the DSH plugin's TypeScript and are not part of any skill.

### Cited Findings
- xiehuan123 (`9462f1e546`): `skills/dsh-deepread/SKILL.md`, `references/feynman.md`, `references/knowledge-map.md`, `agents/openai.yaml`. The yaml's default prompt asks the agent to "trace every important claim to its supporting evidence" — [skill dir](https://github.com/xiehuan123/dsh-deepread/tree/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/skills/dsh-deepread)
- alirezarezvani (`40b19f35db`): `research/deepread/SKILL.md`, `references/feynman.md`, `references/knowledge-map.md`, `.claude-plugin/plugin.json` (v2.14.7). `.codex/skills/deepread` and `.gemini/skills/deepread` are symlinks of about 23 bytes. Cross-references point to `meta-research`, `product-team/research-summarizer` and `notebooklm` — [dir](https://github.com/alirezarezvani/claude-skills/tree/40b19f35dbeb989f87fae219f700cbc7af635a61/research/deepread)
- sickn33 (`c6b2f14dfa`): `skills/dsh-deepread/SKILL.md` only. It references no files, and its "Related Skills" are `@deep-research`, `@notebooklm`, `@compile-knowledge` and `@youtube-summarizer` — [SKILL.md](https://github.com/sickn33/agentic-awesome-skills/blob/c6b2f14dfa6c6d1a89a156f407a9e1695bb56884/skills/dsh-deepread/SKILL.md)
- Tool-form pipeline in `src/host/plugin.ts`:
  - Per-section prompts ask the model for strict JSON (thesis, arguments with claim/evidence/quote/source, and so on). If the text contains `【第N页】` page markers, the `source` field "must" give the page.
  - A final prompt merges the parts and must keep each `source` "原样保留" (verbatim).
  - The map schema hard-codes the ten types, the four labels and the eight relations.
  - Calls use temperature 0.2, with JSON-repair retries up to a 16,000-token output budget — [plugin.ts](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/src/host/plugin.ts); [llm.ts](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/src/host/llm.ts)
- Plugin defaults: `chunkChars` 6000, `maxParts` 20, `maxInputChars` 400000. The code applies `parts.slice(0, MAX_PARTS)` and `text.slice(0, maxInputChars)`, so input beyond 20 × 6000 = 120k characters is cut in chunked modes — [plugin.ts lines ~450–690](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/src/host/plugin.ts); [README config](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/README.md)

### Inferences
- The plugin cuts input beyond 120k characters, while the skill tells the agent never to claim coverage it lacks. The tool form may therefore breach the skill form's own rule unless the report discloses the cut (see Gaps).

### Gaps
- Not verified: whether the plugin's report tells the user when `maxParts` or `maxInputChars` truncation happened.

## Dependencies: tools, harness features, languages, models

### Takeaway
The skill assumes a capable agent harness. It needs:
- a file-read tool;
- web fetch, for links;
- a reliable PDF text extractor (pdftotext, a host PDF reader or OCR) in the current Chinese and English texts;
- optionally a todo or progress tool (the Chinese text mentions an "official UI" that renders todos);
- file-write access, for exports.

It needs no subagents, no Claude-specific Read-with-pages and no Python packages. The original is Chinese with bilingual triggers. No model requirement is stated.

### Cited Findings
- The Chinese skill tells the agent to do the analysis itself "用你现有的读文件 / 抓网页能力" (with your existing file-reading and web-fetching abilities). It names `pdftotext`, a host PDF reader or OCR, and fetches WeChat links directly — [SKILL.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/skills/dsh-deepread/SKILL.md)
- Rule 8 says to build a todo list for long reads, which "官方界面会在对话里实时渲染" (the official UI renders live in the conversation). That points to a harness todo tool (DSH or Claude Code) — [SKILL.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/skills/dsh-deepread/SKILL.md)
- The README describes the skill as "Zero runtime dependencies; the agent follows the evidence-first reading workflow with its own file and web tools". The full plugin needs Node `^22.19 || >=24` and DeepSeek Harness or dsh-TUI — [README.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/README.md)
- The plugin's built-in pure-JS PDF extractor handles ToUnicode mapping for Chinese, page markers, and object/xref streams — [README.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/README.md); [src/host/pdf.ts](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/src/host/pdf.ts)
- The plugin's cost-estimate defaults per model family: DeepSeek/Kimi/Qwen about 100–110 tok/s, Claude about 70, GPT about 90. The plugin uses whatever model the host has configured — [README.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/README.md)
- The alirezarezvani and sickn33 texts are tool-neutral English. sickn33 says "Use the host agent's available file, PDF, OCR, and web-reading tools" — [sickn33 SKILL.md](https://github.com/sickn33/agentic-awesome-skills/blob/c6b2f14dfa6c6d1a89a156f407a9e1695bb56884/skills/dsh-deepread/SKILL.md)

### Inferences
- The context-window assumption is implicit. Section-by-section analysis followed by synthesis assumes the agent can keep per-section notes and come back to them. The Chinese skill puts nothing on disk, so any persistence must come from the conversation context itself.

### Gaps
- No minimum model capability is documented. There is no guidance for small or local models.

## Evidence: evaluations, demonstrations, user reports, limitations

### Takeaway
There is no evaluation of the method: no benchmark, no ablation, no comparison against plain summarisation. The evidence that exists:
- three example reports in Chinese, said to be "real", with no stated model and no stated form (skill or plugin);
- engineering acceptance tests for the plugin's UI and packaging;
- maintainer review comments that judge quality;
- 13 issues and PRs, all about plugin installation or UI.

The effectiveness claims are design claims, e.g. "Make AI reading traceable". The author lists limitations honestly.

### Cited Findings
- The examples README says the reports were "generated from three public articles", "not hand-written mockups". The three are: deep mode on Claude Code token optimisation; map mode fact-checking a course advert; deep mode on a vivo Tauri architecture article. No model, date or form is recorded — [examples/README.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/examples/README.md)
- The map example labels the advert's figures 90%, ¥1.28M salary and ¥2,000/day as 无法确认 (cannot be confirmed), with evidence "原文未提供证据" (the source provides no evidence). Locations are coarse, e.g. "薪资段落" (the salary paragraph), "开篇断言" (the opening assertion). One "actionable advice" item is the model's own suggestion, marked "非原文内容" (not from the source) — [ad-fact-check-knowledge-map.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/examples/ad-fact-check-knowledge-map.md)
- DR-210 acceptance evidence (2026-08-19) checks the tarball, UI drag, budget route and themes. It says the three-host gate "is not green" because there was no model credential, so analysis quality was not tested — [evidence/dr-210/acceptance.md](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/evidence/dr-210/acceptance.md)
- Issues #1–#13 (2026-08-17 to 2026-09-11, all closed) cover panel drag and hide, dark-mode contrast, directory listing, install failures, npm dist-tags and a loader smoke test. None is about reading quality — [issues](https://github.com/xiehuan123/dsh-deepread/issues?q=is%3Aissue)
- PR #965 "Testing" lists only `git diff --check`, a strict security audit (0 CRITICAL/HIGH) and a manual overlap review. It notes that the repository's quality scorer rated the skill 22.4/F, which the author put down to outdated scorer rules — [PR #965](https://github.com/alirezarezvani/claude-skills/pull/965)
- The maintainer audit gives a qualitative view only, quoting rules such as the bad/good claim example and "no fake numerical precision" — [new-skills.md](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/audit/pr-stream-2026-08/new-skills.md)
- Limitations the author states: DeepRead is not an automatic fact judge; output quality depends on the source, the model and the context length; scanned PDFs need OCR; anti-scraping sites need pasted text — [product intro](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/docs/articles/deepread-product-intro.md). sickn33 adds "A clear explanation does not prove that the source's claim is true" — [sickn33 SKILL.md](https://github.com/sickn33/agentic-awesome-skills/blob/c6b2f14dfa6c6d1a89a156f407a9e1695bb56884/skills/dsh-deepread/SKILL.md)
- Adoption signals: 75★ on the original; listed by BehiSecc/awesome-claude-skills and several DeepSeek Harness directories (awesome-dsh-plugin, fendouai/awesome-deepseek-harness and others); about 30 re-hosts found by code search — [code search for "xiehuan123/dsh-deepread"](https://github.com/search?q=%22xiehuan123%2Fdsh-deepread%22&type=code)

### Inferences
- The academic sources added to the alirezarezvani copy support the *component techniques*: retrieval practice (Karpicke & Roediger 2008), self-explanation (Chi et al. 1989), practice testing (Dunlosky et al. 2013) and Toulmin-style argument decomposition. None of them tests this skill. They concern human learning, not LLM extraction.
- Only the arXiv DeepRead paper offers measured evidence on LLM document reading: structure-aware locate-then-read beats flat retrieval. That supports DeepRead's emphasis on keeping locations, but indirectly; it is a different system.

### Gaps
- No user reports on output quality were found: no Discussions content was checked, and no blog reviews turned up.
- Not verified: whether the examples came from the skill or the plugin, and which model produced them.

## Transferability to our investigator laboratory (secondary)

### Takeaway
The method transfers well because it is pure prose: the four provenance labels, the claim/evidence/location ledger with explicit "not supplied", "state the gap and stop claims", data context, and the case-is-not-proof and correlation-is-not-causation checks. What needs adapting: PDF extraction (no pdftotext or OCR in our container), chunking (bash/Python rather than in-context), progress todos (keep them in the notebook) and exports. Some parts do not fit our task at all: Feynman mode, book mode, mind maps and spaced repetition serve human learning, not answering a question. Fetching URLs needs network access we do not have. Producing a full deep report costs far more than our 20-response budget allows.

### Cited Findings
- The early Chinese text's stdlib PDF route (zlib FlateDecode, `Tj`/`TJ`, ToUnicode) is exactly what a Python-3.12-only container could run. The author **removed** it on 2026-08-16 in favour of "reliable, verified" extractors, apparently over reliability concerns — [17b265a](https://github.com/xiehuan123/dsh-deepread/blob/17b265a296/skills/dsh-deepread/SKILL.md); [529752c](https://github.com/xiehuan123/dsh-deepread/commit/529752c846)
- The plugin's per-section JSON schema (claim, evidence, quote, source with page) and its rule that the final merge keeps `source` verbatim give a concrete pattern for carrying locations through synthesis — [plugin.ts](https://github.com/xiehuan123/dsh-deepread/blob/9462f1e546b94a7f27e77abaf3d9ee3fedf7f746/src/host/plugin.ts)
- sickn33's "reading contract", which records the reading question and budget up front, and its pre-delivery checklist line "addresses the original reading question" fit a question-answering investigator best — [sickn33 SKILL.md](https://github.com/sickn33/agentic-awesome-skills/blob/c6b2f14dfa6c6d1a89a156f407a9e1695bb56884/skills/dsh-deepread/SKILL.md)
- The arXiv DeepRead tool pair, `Retrieve` plus `ReadSection(sec_id, start, end)` over a heading/paragraph index with a table of contents in the prompt, could be built as bash/Python helpers over our ingested collections. Its ablation suggests retrieval matters most on multi-document collections — [arXiv HTML](https://arxiv.org/html/2602.05014v3)

### Inferences
- Harness-independent and directly usable as prompt text: the four labels; the ledger columns, especially Location and Caveat; "not supplied"; the stop-on-gap rule; the data-context requirement; the reasoning checks; content-as-data (prompt-injection) handling.
- Needs adaptation:
  - Source verification: checking page count and garbling becomes a cheap bash probe.
  - Chunking: use characters, not "words", and do it with Python, not in-context.
  - Progress todo: becomes notebook entries.
  - The full ledger: scale it down to the claims that bear on the question, to fit 20 responses.
- Not applicable or incompatible: URL fetching (no network); Feynman, book and spaced-review modes; mind-map and .mm/.html exports (read-only container, and not needed); any reliance on a host todo UI.
- One open question for a small local model (qwen3.8-27b): will it keep a fixed four-label vocabulary? The plugin enforces the labels through JSON enums. A prompt-only skill cannot, so a post-hoc label validator in Python may be needed.

### Gaps
- There is no evidence on how well local roughly-30B models follow these instructions. That needs a targeted experiment, and none was run here.
