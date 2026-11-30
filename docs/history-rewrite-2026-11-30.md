# History rewrite of 2026-11-30

Before the v0.1.0 release, the benchmark material that reproduces the benchmark documents' text was removed from
every commit (`eval/corpus/benchmark/EXCLUDED.md`). Nothing else changed: the other files, authors, dates and
messages are the same, except that commit hashes within messages were rewritten to the new ones.

Commits before the benchmark was added keep their hashes; the 93 after it have new ones. Hashes cited in
documents and records written before 2026-11-30 (ADRs, limitation entries, reports, `run.json`) are the original
ones: look them up here.

| Original | Now | Date and subject |
|---|---|---|
| `c748540` | `f34987e` | 2026-11-26 feat(eval): add the investigation benchmark: corpus manifest, verified ground truth and runs |
| `174ac77` | `9c39e81` | 2026-11-26 feat: persist FEUs at ingest and add FTS5 lexical search with `yada find` |
| `e28c72f` | `59c3ffc` | 2026-11-26 feat(agent): investigation notebook, reading coverage, submit_answer, budgets and search_text |
| `550a9a6` | `63a9fdc` | 2026-11-26 feat(agent): report per-turn retrieval coverage once, at the end of the model's context |
| `af29052` | `019ab68` | 2026-11-26 feat(agent): expose page lookup, FEU listing, block traversal, source reads, metadata and history |
| `806261d` | `f73f08f` | 2026-11-26 feat(agent): layered prompt, investigation instructions, finalisation and a separate investigation state |
| `2716cc0` | `e0459d1` | 2026-11-26 eval: run-005, the five-question benchmark on four local models |
| `761b342` | `6a50698` | 2026-11-26 feat(llm): an OpenAI-compatible provider (OpenAI, OpenRouter, vLLM, ...) |
| `c1f9205` | `2a643e6` | 2026-11-26 test(llm): the investigation state over the OpenAI-compatible provider; full model revisions in benchmark records |
| `e6b3c98` | `177a180` | 2026-11-26 feat(llm): reasoning effort for the OpenAI-compatible provider; LLM settings recorded with benchmark runs |
| `12cf204` | `24bd0ab` | 2026-11-26 feat(llm): an OpenAI Responses API provider, for reasoning models that call tools |
| `ed2f749` | `8f20a89` | 2026-11-26 eval: run.json records the investigation budget and tool limits a run used |
| `583fa16` | `3fcee19` | 2026-11-26 eval: the benchmark runner asks for an explicit choice of questions |
| `a780a50` | `d205aa7` | 2026-11-26 eval: run-006, the five-question benchmark on four OpenAI models |
| `80a772e` | `8eb60c7` | 2026-11-26 eval: the hybrid rubric (approved) and an anonymised evaluation-package builder |
| `2eee027` | `3953c7e` | 2026-11-26 eval: hybrid evaluation 1, an anonymised package of run-005 and run-006 answers |
| `44ec17c` | `bc937cc` | 2026-11-26 eval: hybrid-1 assessment (Mike) |
| `8aa4a23` | `3a47a46` | 2026-11-27 eval: hybrid-1 assessment (Donna), as received |
| `ee34d2b` | `14218f2` | 2026-11-27 eval: hybrid-1 corrections: cited passages rebuilt correctly; Donna's sheet converted |
| `4a8ec5d` | `0795672` | 2026-11-27 eval: hybrid-1 judges' copy of the rubric (sections 1-3) |
| `40ea797` | `a35c108` | 2026-11-27 eval: hybrid-1 assessment (independent agent judge) |
| `36cbb4d` | `b453fcf` | 2026-11-27 eval: hybrid-1 Donna's core re-mark and grounding re-check, as received |
| `090da9b` | `81b1834` | 2026-11-27 eval: hybrid-1 Donna's final sheet (core re-mark and grounding re-check merged) |
| `feb4d07` | `50b17d9` | 2026-11-27 eval: hybrid-1 results, the key unsealed |
| `93f4127` | `60cca18` | 2026-11-27 eval: close out the evaluation phase; lock the investigation-mode product decisions |
| `427891a` | `cc4f169` | 2026-11-27 docs: known agent and harness limitations; a session is bound to one collection |
| `87fc716` | `0f68dec` | 2026-11-27 docs: the agreed order for addressing the agent limitations |
| `44c8c5c` | `30d4f5f` | 2026-11-27 agent: model profiles and per-call budgets from the model's bounds (AL-03) |
| `efda696` | `8929177` | 2026-11-27 agent: tool results kept whole, shared out within each call's budget, and read on (AL-02) |
| `a73dda1` | `cf414f0` | 2026-11-28 agent: a context curator over the session's original event log (AL-01) |
| `f4b7bfe` | `f2e76a1` | 2026-11-28 agent: one identity per entity, and findings as the answer's only citations (ADR 0001) |
| `6b89dac` | `507dae9` | 2026-11-28 eval: an original score only for runs scored by the run-004 rubric |
| `5777ab3` | `2a02a19` | 2026-11-28 agent: every model message keeps its reasoning throughout the investigation |
| `008de26` | `cecb300` | 2026-11-28 agent: a response cut off at the output limit is retried once, then pauses (AL-06) |
| `8321352` | `c80829c` | 2026-11-28 agent: a model response that cannot be used is retried once, then pauses (AL-07) |
| `751df6a` | `b0123c3` | 2026-11-28 agent: token usage of the investigator and the curator, per turn and session |
| `399f9e4` | `cb0d8fa` | 2026-11-28 eval: W3 at 32K and 256K on the three local models, curation enabled |
| `24ac56c` | `f7194f6` | 2026-11-28 docs: Ollama's log, why it grew to 68 GB and how it was emptied |
| `619493c` | `ff78ed8` | 2026-11-28 eval: why W3 quality differs across run-005, the overnight and today's evaluations |
| `6ebf0b5` | `ad5f8cf` | 2026-11-28 docs: limitations AL-15 to AL-20 from the W3 trace analysis |
| `46d1110` | `65e592b` | 2026-11-28 docs: AL-04 deferred: token tracking is sufficient for v1 |
| `69e5576` | `2c16f1c` | 2026-11-28 agent: steps used and remaining in the investigation state; new passages counted in each search |
| `89b191c` | `78f2c94` | 2026-11-28 docs: ADR 0003, the tool definition contract, common vocabulary and naming |
| `8f24716` | `7c5d394` | 2026-11-28 agent: search_collection, semantic and lexical search in one tool (ADR 0003, tool review 1) |
| `43ca1e7` | `a359638` | 2026-11-28 agent: list_documents, and the collection by name and size in the system prompt (tool review 2) |
| `e29cd35` | `0c82e44` | 2026-11-28 settings: list_documents' page size and maximum configurable, as a convention for every tool (ADR 0003) |
| `b346fd3` | `51ebb32` | 2026-11-28 settings: no hardcoded ceiling on configurable tool limits; only 1 <= default <= maximum (ADR 0003) |
| `a0e86ca` | `39ff0e6` | 2026-11-28 agent: Settings the only source of tool limits; a limit above the maximum clamped; paging at any offset |
| `830cade` | `3eafef4` | 2026-11-28 agent: read_document_info, one required document, FEUs and search availability as facts (tool review 3) |
| `f75b02a` | `49fd171` | 2026-11-28 agent: read_document_info's semantic availability under the current embedding settings |
| `b3afec6` | `3dbb0c2` | 2026-11-28 agent: read_document, reading on from a document, page, section or FEU (tool review 4) |
| `35ebf83` | `35783fc` | 2026-11-28 agent: chars alike in read_document, read_section and read_page (ADR 0003) |
| `16c6ea5` | `88479be` | 2026-11-28 agent: list_sections, a document's or section's sections in parts, headings whole (tool review 5) |
| `fb4ee99` | `1d319e4` | 2026-11-28 agent: search_sections, headings searched in the collection, a document or a section (tool review 6) |
| `9d520f5` | `cce4360` | 2026-11-28 agent: read_section, read_document's conventions for one section (tool review 7) |
| `4900aa7` | `e108de2` | 2026-11-28 agent: navigate_document, explicit directions, children in parts, previews in Settings (tool review 8) |
| `6bb9a94` | `149d7d8` | 2026-11-28 agent: read_page reads a page in cursor-based parts, as the other reads (tool review 9) |
| `85b48d9` | `287374e` | 2026-11-28 tests: a PDF with extractable text, read by read_page and read_document in text and source modes |
| `636ba87` | `952f851` | 2026-11-28 agent: list_passages becomes list_feus (tool review 10) |
| `bda9d94` | `29ba326` | 2026-11-28 agent: retrieval coverage speaks of FEUs, not passages |
| `14d1853` | `eba7eee` | 2026-11-28 agent: list_blocks takes a scope, its own limits and shows filtered blocks' paths (tool review 11) |
| `f8b7696` | `99bb6e9` | 2026-11-28 agent: content coverage replaces reading and retrieval coverage; reading_coverage becomes read_coverage (tool review 12) |
| `5b508ca` | `7b0427f` | 2026-11-28 agent: content coverage as a conservative per-block extent, measured from block records only |
| `9e076cf` | `1b72e14` | 2026-11-28 agent: the note tools under ADR 0003, with list_notes (tool review 13) |
| `c2a7b73` | `7988023` | 2026-11-28 agent: list_events, read_event and search_events, shared by the investigator and the curator (tool review 14) |
| `dcfb0f4` | `864b9a8` | 2026-11-28 agent: the submission tools under ADR 0003; the curator speaks of events (tool review 15) |
| `935e10e` | `53d1750` | 2026-11-28 agent: fix the tool-refactor audit's findings |
| `f6cdc5a` | `40c6a78` | 2026-11-28 agent: a result shown in part counts its blocks only as far as they were shown |
| `a9a759c` | `012ae84` | 2026-11-28 docs, eval: the limitations record reflects the tool refactor; notes are not document evidence |
| `66828a1` | `16f009f` | 2026-11-28 agent: irrelevant optional parameters are ignored, not refused (ADR 0003) |
| `3aa3a93` | `e0853ef` | 2026-11-29 agent: the final answer is a reply without tool calls, its citations validated deterministically (ADR 0001) |
| `6f8fdef` | `b256065` | 2026-11-29 agent: one context management workflow; the harness decides when, the reducers how (ADR 0004) |
| `19c79db` | `ce592c7` | 2026-11-29 eval: the context workflow measured with Qwen3.6 at 32K: W3 and a three-turn session |
| `07fdf51` | `69790e2` | 2026-11-29 Merge harness-dev: deterministic final answers, the context management workflow and its evaluations |
| `8307c2c` | `69eb423` | 2026-11-29 eval: the benchmark runner resumes investigations an error interrupted, as it does paused ones |
| `f92c622` | `13bad6f` | 2026-11-29 eval: prepare the next evaluation: citations in parentheses, the package on the current contract, parser failures |
| `3133a70` | `4907de7` | 2026-11-29 eval: the plan and launch script for the evaluation of 2026-11-29 (10 questions, 7 configurations) |
| `d57c13c` | `53e7831` | 2026-11-29 eval: one set of bounds for all seven investigators, and equal ground-truth weights |
| `fb09da7` | `21d6ab9` | 2026-11-29 eval: the frontier smoke tests of 2026-11-29: C8 on GPT-6.2 Astra and Sol, GPT-5.6 Luna and GPT-6 Luna |
| `f2a3e64` | `b03efad` | 2026-11-29 eval: a cumulative API spending limit in the benchmark runner ($50 for the frontier runs) |
| `458e054` | `ca7c41e` | 2026-11-29 eval: run.sh passes no spending options when there are none (bash 3.2 refuses an empty array under set -u) |
| `c9f95f6` | `83bd676` | 2026-11-29 eval: the evaluation of 2026-11-29, its results, scoring and report |
| `55e9522` | `87d3acf` | 2026-11-29 agent: citation ranges, members read one by one, malformed S# citations reported (AL-21) |
| `a4d35cd` | `1b21eb6` | 2026-11-29 eval: the assessment validator takes each question's gate from the package's rubric |
| `c41a110` | `5d83b44` | 2026-11-29 eval: the revised assessment of 2026-11-29, the v0.1 investigation quality baseline |
| `5109867` | `c654a63` | 2026-11-29 docs: AL-19 diagnosed as a deferred text normalisation improvement; AL-20 deferred |
| `abcc754` | `f35e0ab` | 2026-11-29 docs: limitations review: AL-01, AL-02 and AL-11 resolved; AL-22 to AL-24 recorded |
| `702198f` | `7a3c6b1` | 2026-11-30 eval: preserve harness-dev's uncommitted results (overnight and smoke runs) before its worktree is removed |
| `768dc6d` | `389a2a7` | 2026-11-30 settings: no default model profile; asking requires YADA_LLM_PROFILE |
| `2fe3c0f` | `7b1386f` | 2026-11-30 release: remove obsolete experiments, early, aborted and smoke runs, and the withdrawn product plans |
| `1e8b5c5` | `a215e7c` | 2026-11-30 release: AGPL-3.0 licence, the README, and corrected profile and corpus docs |
| `a5ffe64` | `a9aa318` | 2026-11-30 release: make install includes the layout extra; README sets .env lines instead of appending them |
| `0d87a13` | `e356de5` | 2026-11-30 release: changelog for v0.1.0 (experimental) |
