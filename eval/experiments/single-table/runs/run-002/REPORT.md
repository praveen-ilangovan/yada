# Single-table investigation, run-002: frontier baseline

**Question:** what can the existing YADA architecture do on run-001's single-table experiment with frontier models?
Approved by the reviewers on 2026-12-18.

## Setup

**Unchanged from run-001:**
- the 12 questions, both registers and the ground truth;
- the indexed representations: run-001's libraries copied, with units checked identical to run-001's distribution;
- tools and prompts, investigator and curator alike;
- the 27,648-token prompt budget, 8 steps and 2 resumes.

**Changed:**

| | run-001 | run-002 |
|---|---|---|
| Investigator | qwen3.6:35b-a3b (local) | `gpt-6.2-astra` or `gpt-6.2-sol`, reasoning high (`eval/profiles/gpt-6.2-*-27k.toml`) |
| **Output limit** | **4,096** | **16,384** (reviewers' decision; prompt budget unchanged) |
| Curator | gemma4:31b on Ollama | `gpt-6-luna` over the Responses API, reasoning low (new adapter, below) |
| Per-call timeout | 600 s investigator, 3,600 s curator | 180 s |
| Limits enforced | none | 20 min and $3 (Astra) or $1 (Sol) per session; $40 overall |

**Code change:** a Responses API curator (`ResponsesCurator`, `src/yada/agent/curation.py`).
- **Unchanged:** the same prompts, tools and selection/condensation rules as `OllamaCurator`, which itself is
  unchanged.
- **New configuration:** `CuratorProfile.provider` and `reasoning_effort`, and `YADA_CURATOR_PROVIDER`,
  `YADA_CURATOR_REASONING_EFFORT` and `YADA_CURATOR_CALL_LOG`. An Ollama curator's recorded configuration is
  unchanged.
- **Tests:** 1,322 pass (6 new); ruff and mypy are clean.
- **Version:** run from an uncommitted tree; the source diff's hash is in `astra/run.json` and `sol/run.json`.

**Smoke test** (`curator-smoke*/`): S5's real run-001 log, replayed through the Luna curator.
- **Selection:** 2 calls, 5.9 s.
- **Condensation**, with the budget forced down to 6,000: 1 call, 2.2 s.
- **Cost:** about $0.003. Gemma took 1,191 s on the same input.

## Results

**Correctness:** one blind agent judge, run-001's instructions, all 24 answers shuffled together. Verdicts are in
`judging/verdicts.json`; the key is in `judging/key.json`.

**Results by scenario:**

| Scenario | run-001 Qwen3.6 | Astra | Sol |
|---|---|---|---|
| S1 factual control | correct | correct | correct |
| S2 within one FEU | correct | correct | correct |
| S3 total across the year | correct | correct | correct |
| S4 duplicate invoice | partial (overstated) | partial (stated neutrally; no "needs follow-up") | partial (same) |
| S5 invoice paid once | correct | correct | correct |
| S6 split purchase | partial (overstated) | **correct** (appropriately qualified) | **correct** (appropriately qualified) |
| S7 no split purchase | correct | correct | correct (correctness 3: "warrant a check") |
| S8 ID gap, 1,000 rows | **not_found** (1 h 42 min, step limit) | **correct**, 47 s | **correct**, 27 s |
| S9 dates outside the year, 1,000 rows | stopped (1 h 35 min) | correct, 20 s | correct, 71 s |
| S10 open review | not run | **not_found** (step limit) | **not_found** (step limit) |
| r200 S8 | not run | correct | correct |
| r200 S9 | not run | correct | **not_found** (step limit) |
| **Totals** | 5 correct, 2 partial, 1 not_found of 8 | **10 correct**, 1 partial, 1 not_found | **9 correct**, 1 partial, 2 not_found |

**No answer was wrong.** All three `not_found` answers are empty: the session reached the step limit on its last
resume without answering.

## Evidence acquisition

Deterministic, as in run-001 (`astra/facts.json`, `sol/facts.json`).

**Directed questions (S1–S7):** every required row acquired by both models, mostly through lexical search.

**Whole-table questions:**
- **S8 (both registers):** both models acquired every row, 1,000/1,000 and 200/200. They paged the table with
  `list_feus`, which Qwen never used. The missing ID shows as "not acquired" only because it does not exist.
- **S9 on 1,000 rows:** both answered "none outside the year" correctly, but saw only part of the table. Astra saw
  40 rows (4%); Sol saw 266 (27%).
  - **What the answers rest on:** the register's stated period and its payment order. That is an inference from
    order, which holds here by construction but was not verified row by row.
  - **Under the support rule recorded before run-001:** absence claimed with coverage below 100%, so both are
    **unsupported absence claims**, though correct.
- **S10:** both models saw all 1,000 rows and ran out of steps before writing an answer.

## Evidential support

**IDs:** no answer stated an ID that it had not been shown, or that does not exist.

**Amounts not shown in any tool result:** all derived correctly from acquired rows:
- £26,814.63 (S3 total);
- £971.26 (S4, two × £485.63);
- £38,919.21 (S6 total);
- £10,994.23 (S7, PAY-00513 + PAY-00568);
- £75,575.66 (S7, the 14-payment total).

**Absence claims:**
- S5 and S7: domain coverage 100%, so supported.
- r1000 S9: unsupported by coverage, as above.
- S8 and r200 S9: complete coverage.

**Suspicion against proof:**
- **S6:** both models qualified it ("red flag … not proven"). Qwen called it "structuring … smurfing".
- **S4:** both stated the duplicate as fact, without saying it needs follow-up. That makes them partial, as Qwen was.

## Effort, latency and cost

**By model:**

| | Astra | Sol | run-001 Qwen3.6 (8 sessions) |
|---|---|---|---|
| Wall clock, all sessions | **447 s** (7.4 min) | **563 s** (9.4 min) | 8,482 s (2 h 21 min); S9 another 1 h 35 min |
| Investigator calls / time | 75 / 216 s, 2.9 s mean | 102 / 268 s, 2.6 s mean | – |
| Slowest investigator call | 15 s | 15 s | – |
| Curations | 9 (2 failed) / 207 s | 17 (4 failed) / 264 s | 12 / 13,294 s |
| Investigator tokens (input / cached / output / reasoning) | 784k / 386k / 6.3k / 1.7k | 1,266k / 528k / 9.6k / 3.1k | – |
| Cost, investigator + curator | $3.59 + $0.11 = **$3.70** | $1.62 + $0.12 = **$1.75** | local |

**Totals:** $5.45 of the $40 cap. The most expensive session was Astra S10 at $1.67, within its $3 cap.

**Limits:** no limit was reached. There were no timeouts, no kills and no output-length stops.

**Prices:** as recorded for run-006 (2026-11-26, `prices.json`); not re-verified today.

**Curation** (`*/curator-calls.jsonl`, every call with its timing, tokens and output):
- **Volume:** 26 curations in 160 curator calls (141 selection, 19 condensation), 454 s in all.
- **Latency per curation:** median 17.5 s, maximum 66 s. Run-001: 676–2,794 s.
- **Per call:** selection median 1.3 s (max 7.6); condensation median 9.0 s (max 43).
- **Cost:** $0.24 for all curation.
- **Six selections failed** with "no selection submitted within 8 steps". The harness compacted instead, as
  designed.

## Behaviours and failures

1. **The open review (S10) does not finish within 8 steps × 3 processes for either model.**
   - **Astra:** 73 tool calls. **Sol:** 47 tool calls, including `read_event` and `list_events` over its own
     history.
   - Both saw every row; neither wrote an answer.
   - This is the step limit, not time or cost: each session took 3–4 minutes.
2. **Condensing to the conclusion persists with Luna.** As with Gemma in run-001, the condenser often reduces the
   history to the conclusion alone ("No. PAY-00601 is missing…").
   - **Where it helped:** in S8 both models then answered.
   - **Where it didn't:** in Sol r200 S9, three successive curated histories said "No. All listed payment dates
     fall within …". Sol still went on reading (37 calls) and paused at the step limit without answering, as Qwen
     did in run-001 S8.
3. **Whole-table questions are answered by paging, not searching.** `list_feus` gives every row of the table,
   about 11 rows per FEU. Both models used it; the local model did not.
4. **Reasoning is light.** Reasoning tokens were 0 on most directed questions at effort high, and 1.7k (Astra) and
   3.1k (Sol) across all 12 sessions. The 16,384 output limit was never approached; the largest output was well
   under 2k.
5. **Missing column headers did not matter here either**, although only the first FEU carries them.

## Deviations and notes

- **Runner check:** Sol S1 ran first, alone, to check the runner end to end. It counts as that session's single
  run; it was not rerun.
- **Run records:** the first `run.json` for Sol recorded the parent process's curator settings (Gemma). The session
  itself used Luna, as its `session_runs` snapshot shows. The recorder was fixed and Sol's `run.json` rewritten
  when the full run started.
- **Provider retries:** the provider's existing retries of a failed call (up to 2) were left as they are. No session
  was retried.
- **Judging** was done by a Claude subagent, not on OpenAI credits, so it cost nothing against the $40 cap.
- **Ground truth, noted by the judge:**
  - **S7:** the range "£2,000 to £8,400" is the generator's bound, not the actual range (£3,299.67–£7,965.05).
    Answers were not penalised.
  - **The 200-row register:** its last date is 25/03/2025. The ground truth says so; run-001's run log misstated it.
- **Run-001** is untouched apart from the correction in its run log.

## What this shows

**Shown, for this register:**
- With frontier investigators and a fast curator, the existing architecture answers 9–10 of the 12 questions
  correctly within minutes, for a few dollars.
- That includes the whole-table gap question that the local configuration never finished.

**What still fails:**
- The open review (S10) at 8 steps.
- One 200-row date check (Sol).
- Neutral framing of the duplicate (S4).
- Absence claims from partial coverage (r1000 S9).

**The remaining limits are architectural, not model speed:**
- the step limit;
- curated histories that hold a conclusion without its evidence;
- the investigator not acting on them;
- selection that does not submit.

**Not shown:**
- repeatability (single sessions);
- whether more steps would let S10 finish;
- other models or registers.
