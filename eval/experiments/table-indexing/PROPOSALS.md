# Proposals (A awaiting approval, not run; B run 2026-12-16)

## A. Table investigation baseline (step 5)

**Purpose.** How the existing investigator discovers, reads and reasons over the production table FEUs, with no
table-specific change to prompts, tools, model defaults or retrieval.

**Infrastructure reused.** `table-raw-baseline/expansion/analyser_expansion.py` (the runner: one `yada ask` process
per question, the resume rule, the index-hash stop rule) and `analyse_sessions.py` (mechanical session facts, blind
judging packets, joining verdicts). Both read the expansion study's libraries; for this run they would read
`table-indexing/runs/run-001/libraries/baseline/` instead, with table membership taken from spans
(`retrieval_baseline.ProductionLibrary`). That is the only adaptation: eval scripts, no production change.

**Questions and sessions.** The 183 research questions, every one in the library of its format: Corpus A 131 in
`A`; Corpus B 52 in each of `B-md`, `B-docx`, `B-pdf`. **287 sessions**, one condition (production), one sample each.
(Of these, 259 have a gold table; the rest are no-table and unanswerable controls, kept as in the research.) A pilot of
20 sessions first (stratified across formats and shapes) is recommended, to confirm timing and the facts extraction.

**Model configuration.** The research's frozen profile, `eval/profiles/qwen3.6-35b-a3b-32k.toml` (32,768-token
window, 4,096 output), YADA's default agent settings, up to 2 resumes (`run.RESUMES`), as in BERT run-001 and the
expansion pilot, so those runs compare directly. (Alternative: the main evaluation's Gemma 4 at 256K, slower, with no
table-research history.)

**Estimated time.** The expansion pilot's sessions took a median 27–40 s, but up to 1,076 s (step-limit loops). At
45–90 s on average, 287 sessions take **about 4–7 hours** unattended on this machine; the 20-session pilot about 20–30
minutes.

**Cost.** No API cost (local models). Judging uses fresh Claude agents (below): about 15 judge agents for 287 answers
(about 20 answers each), within the usual session usage.

**Judging methodology.**
1. *Mechanical facts* (`analyse_sessions.py facts`): per session, for every frozen evidence item, whether it occurred
   in any tool result the model received, at which call, and by which path: `table unit` (a search returned a table
   FEU holding it), `table block` (a read showed the canonical table), `text unit` or `text read` (prose); whether the
   gold table surfaced at all; citations and whether any cited source is the gold table; mechanical support of the
   answer's values by cited text.
2. *Blind verdicts*: answers in shuffled packets with the library and run hidden (`packets`), each judged correct,
   partial or wrong against the question's ground truth by an independent agent, as in BERT run-001; joined back
   (`join`).
3. *Outcome classes*, derived from 1 and 2, as requested:
   - **not discovered**: the gold table never surfaced (no table FEU of it returned, no read of its block);
   - **discovered, not read**: the gold table surfaced, but the required evidence values were never shown;
   - **read, wrong**: the evidence was shown, and the verdict is partial or wrong;
   - **correct through prose**: correct, with the evidence shown only by text paths, never the table;
   - **correct, citations insufficient**: correct, but no cited source is the gold table, or the cited text does not
     support the answer's values.

**Historical comparisons.** BERT run-001 (30 PDF questions, Base and Raw, judged: Base 29 correct, Raw 24 correct and
6 partial): directly comparable on its questions (same profile and judging). The expansion pilot (15 unjudged Corpus A
sessions, stopped 2026-12-14): process measures only. Retrieval baselines: `FINDINGS.md` (production) and
expansion-001 (Base, Raw), joined per question.

## B. Paid regression run (step 3): run 2026-12-16

**Outcome.** Approved and run 2026-12-16 (`regression-2026-12-16/run-frontier.sh`): 40 of 40 answered, no failures;
ledger $4.05, billed $4.92 (OpenAI bills uncached input as cache writes at 1.25×, which the price file omits); no
regression attributable to table indexing (`regression-2026-12-16/REPORT.md`). The proposal as written follows.

**Configuration.** The established frontier set of the 2026-11-29 evaluation (`evaluations/eval-2026-11-29/run.sh
frontier`): GPT-6.2 Astra (high), GPT-6.2 Sol (high), GPT-5.6 Luna (high), GPT-6 Luna (none); the same 10 questions;
curator Gemma 4 at 262,144; 8 steps, up to 3 resumes; on the re-ingested benchmark copy
(`~/.local/share/yada-benchmark-tables-20261215`). Unchanged apart from the data directory and run IDs.

**Estimated cost.** The 2026-11-29 run cost **$4.13** for these four configurations (Astra $2.99, Sol $0.93, GPT-5.6
Luna $0.14, GPT-6 Luna $0.07; ledger $4.74 with an aborted start), at `run-006-prices.json`. The index changes only for
questions on documents with tables (25 table FEUs, mostly RFC 9110: H3, and C8), so a comparable run should cost about
**$4–6**; prices should be re-read before running. Proposed spend limit: **$15** (`--spend-limit`, as `run.sh` uses
$50). Time: about 17 minutes.

**Judging.** As for the local regression: blind hybrid-rubric agent judges with each question's old and new answers
mixed.
