# Evaluation of 2026-11-29: execution report

Execution (times, tokens, costs, curation, failures), answer quality under the hybrid rubric, and a comparison with
run-005 and run-006. Plan: `PLAN.md`.

**The revised assessment (`hybrid-revised/`) is the v0.1 investigation quality baseline.** The original assessment
(`hybrid/`) is kept as scored.

## Run

- Harness: commit `458e054` (local and frontier); smoke tests at `d57c13c`.
- Queue: 2026-11-29 14:46:46Z to 17:35:01Z (2 h 48 min), unattended; local, then frontier.
- Results: `results/eval-20261129-<profile>/` (per question: `answer.md`, `session.json`, `process.json`,
  `ollama_parser_failures.json`; per run: `run.json`; the session logs are kept locally, not distributed:
  `../../EXCLUDED.md`). Logs: `~/.local/share/yada-benchmark-eval-20261129/logs/`.
- Token figures: `eval/benchmark_metrics.py --prices results/run-006-prices.json`.

## Outcome

70 of 70 investigations answered; none stopped by the spending limit, none unrecoverable.

| Configuration | Wall time | Answered | Validation | Resumes | Model calls | Tool calls |
|---|---|---|---|---|---|---|
| Qwen3.6 35B-A3B | 17.6 min | 10 | 8 valid, 2 unverifiable | 9 | 124 | 126 |
| Gemma 4 31B | 44.9 min | 10 | 10 valid | 3 | 61 | 54 |
| Qwen3.8 27B | 89.5 min | 10 | 10 valid | 2 | 46 | 87 |
| GPT-6.2 Astra (high) | 4.6 min | 10 | 10 valid | 0 | 38 | 69 |
| GPT-6.2 Sol (high) | 3.7 min | 10 | 10 valid | 0 | 42 | 98 |
| GPT-5.6 Luna (high) | 5.1 min | 10 | 10 valid | 0 | 47 | 93 |
| GPT-6 Luna (none) | 2.9 min | 10 | 10 valid | 2 | 59 | 56 |

Local total 2 h 32 min (plan: 3–5 h); frontier total 16.3 min (plan: 1–2 h).

Qwen3.6's two unverifiable answers: C8 cites a range, `[S3-S5]`, which the extractor does not read as keys; U2 cites
the document key `(D3)`, not an `S#` key. Both carry the warning "the answer cites no FEU or block keys (S#)".

## Time per question (seconds)

| | W3 | R4 | M4 | X3 | U4 | N1 | H3 | X2 | C8 | U2 |
|---|---|---|---|---|---|---|---|---|---|---|
| Qwen3.6 | 117 | 95 | 110 | 253 | 80 | 187 | 104 | 54 | 22 | 29 |
| Gemma 4 | 273 | 437 | 289 | 271 | 152 | 469 | 275 | 303 | 74 | 142 |
| Qwen3.8 | 914 | 688 | 1461 | 617 | 158 | 542 | 342 | 339 | 44 | 260 |
| Astra | 40 | 30 | 20 | 31 | 16 | 56 | 18 | 30 | 10 | 14 |
| Sol | 29 | 24 | 18 | 30 | 13 | 45 | 15 | 19 | 7 | 18 |
| GPT-5.6 Luna | 29 | 35 | 37 | 38 | 15 | 55 | 29 | 30 | 10 | 23 |
| GPT-6 Luna | 18 | 19 | 12 | 34 | 9 | 24 | 8 | 15 | 6 | 24 |

Qwen3.8 M4 includes a first process of 901 s that ended at Ollama's 600-second timeout (see Failures).

## Tokens

| Configuration | Input | of which cached | Output | Reasoning | Largest prompt |
|---|---|---|---|---|---|
| Qwen3.6 | 2,116,478 | 1,839,915 | 45,099 | – | 48,015 |
| Gemma 4 | 605,215 | 481,048 | 22,054 | – | 20,938 |
| Qwen3.8 | 678,146 | 511,606 | 40,603 | – | 36,681 |
| Astra | 512,590 | 179,690 | 6,365 | 282 | 50,687 |
| Sol | 616,757 | 200,226 | 7,941 | 849 | 48,158 |
| GPT-5.6 Luna | 793,024 | 225,896 | 22,237 | 11,314 | 64,075 |
| GPT-6 Luna | 889,787 | 287,504 | 5,342 | – | 43,443 |

The largest prompt of any call was 64,075 tokens (GPT-5.6 Luna, N1), 26% of the 244,736-token budget.

## API costs

Priced from each session's recorded usage at `run-006-prices.json` (short-context tier); equal to the ledger
(`logs/frontier-spending.json`).

| Configuration | Cost | Plan estimate | Most expensive question |
|---|---|---|---|
| GPT-6.2 Astra | $2.99 | $7–16 | N1 $1.24 |
| GPT-6.2 Sol | $0.93 | $10–30 | N1 $0.30 |
| GPT-5.6 Luna | $0.14 | $0.20–0.60 | N1 $0.04 |
| GPT-6 Luna | $0.07 | $0.03–0.08 | X3 $0.03 |
| **Evaluation** | **$4.13** | about $25 | |
| Aborted Astra start (W3, R4) | $0.60 | | |
| **Ledger total** | **$4.74 of $50** | | |

The smoke tests (about $0.08) ran before the ledger existed and are not in it.

## Curation events

None. No investigation reached its budget: no curation, no `CurationFailed`, no compaction, no `context_limit`
pause. The context workflow ran its first branch (complete history, sent unchanged) on every call.

## Failures

- **Unrecoverable:** none.
- **Recovered, Ollama timeout:** Qwen3.8 M4, first process exit 1 after Ollama did not answer within 600 seconds;
  resumed (14 tool results kept), answered.
- **Recovered, step limit:** 15 pauses at 8 steps, all resumed and answered: Qwen3.6 9 (N1 and X3 twice; W3, R4, M4,
  H3, U4 once), Gemma 4 3 (R4, N1, H3), Qwen3.8 1 (N1), GPT-6 Luna 2 (X3, U2).
- **Ollama parser failures:** 0 in all 30 local investigations (the log was read; every file is an empty list).
- **Empty replies, `model_failed`:** none.
- **Failed tool calls** (the model's arguments, reported to it): Qwen3.6 4 (X3 `read_document` 3, H3
  `list_sections` 1), Qwen3.8 2 (M4 `search_collection`, invalid `method`), Astra 1 (U4 `search_collection`), GPT-6
  Luna 1 (X3 `read_section`).
- **Spending limit:** not reached; no question stopped or skipped.

## Incident before the run

The first launch (14:45:04Z, `f2a3e64`) failed in local mode (bash 3.2 rejected an empty array under `set -u`) and
started the frontier run first. It was stopped after Astra answered W3 and began R4; those results are kept in
`results/eval-20261129-gpt-6.2-astra-aborted/` (`STOPPED.md`; removed from the tree on 2026-11-30 (v0.1.0 release cleanup); in Git history at `389a2a7`) and their $0.60 in the ledger. Fixed in `458e054`;
the queue was relaunched at 14:46:46Z.

## Recorded, not interpreted

Ground-truth evidence the investigator was shown (any tool) / read (reading tools), of 114 components:

| | Qwen3.6 | Gemma 4 | Qwen3.8 | Astra | Sol | GPT-5.6 Luna | GPT-6 Luna |
|---|---|---|---|---|---|---|---|
| Shown | 81 | 56 | 71 | 98 | 101 | 91 | 77 |
| Read | 56 | 18 | 34 | 18 | 56 | 39 | 15 |

Neither is a quality measure (PLAN.md, known limitations).

## Answer quality: the v0.1 baseline

Quality 0–1 (hybrid rubric 2.3), the mean over the 10 questions; every answer was submitted, so end-to-end equals
submitted. Two assessments, both kept:

- **Original** (`hybrid/`): five agent judges, one per question pair, on the citations recorded at run time.
- **Revised, the baseline** (`hybrid-revised/`): the answers' citations re-extracted from their session logs with the
  AL-21 fix (`revalidated/`, `eval/revalidate_citations.py`), the package rebuilt (same seed and items), and grounding
  reassessed by three fresh blind agent judges for the 17 answers the defect affected; every other score is the
  original's. Method and per-item changes in `hybrid-revised/README.md`.

| Configuration | Revised (baseline) | Original | Change | Original without AL-21 grounding |
|---|---|---|---|---|
| GPT-6.2 Astra | **1.000** | 0.988 | +0.012 | 1.000 |
| GPT-6.2 Sol | **0.988** | 0.963 | +0.025 | 0.988 |
| GPT-5.6 Luna | **0.971** | 0.959 | +0.012 | 0.971 |
| GPT-6 Luna | **0.941** | 0.922 | +0.019 | 0.940 |
| Qwen3.8 | **0.904** | 0.891 | +0.013 | 0.917 |
| Gemma 4 | **0.855** | 0.855 | 0 | 0.855 |
| Qwen3.6 | **0.729** | 0.704 | +0.025 | 0.742 |

Revised per question:

| Configuration | W3 | R4 | M4 | X3 | U4 | N1 | H3 | X2 | C8 | U2 |
|---|---|---|---|---|---|---|---|---|---|---|
| GPT-6.2 Astra | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| GPT-6.2 Sol | 1.00 | 1.00 | 0.94 | 0.94 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| GPT-5.6 Luna | 0.92 | 1.00 | 1.00 | 1.00 | 0.91 | 0.94 | 1.00 | 1.00 | 0.94 | 1.00 |
| GPT-6 Luna | 0.94 | 1.00 | 0.90 | 0.96 | 0.96 | 0.78 | 0.94 | 1.00 | 1.00 | 0.94 |
| Qwen3.8 | 0.86 | 0.94 | 0.94 | 0.91 | 0.92 | 0.69 | 0.99 | 0.93 | 0.94 | 0.93 |
| Gemma 4 | 0.90 | 0.76 | 0.84 | 0.84 | 0.81 | 0.59 | 1.00 | 0.94 | 1.00 | 0.88 |
| Qwen3.6 | 0.78 | 0.60 | 0.62 | 0.88 | 0.69 | 0.69 | 0.72 | 0.81 | 0.94 | 0.56 |

Of the 17 reassessed grounding scores, 11 rose and 6 were unchanged; none fell. Mean grounding, original → revised:
Qwen3.6 1.7 → 2.1, Qwen3.8 3.0 → 3.2, Astra 3.8 → 4.0, Sol 3.6 → 4.0, GPT-5.6 Luna 3.7 → 3.9, GPT-6 Luna 3.4 → 3.7,
Gemma 4 3.5 (no answer affected). The ranking is the same in both. All U4 and U2 answers pass their gates; no critical
errors; 3 major, all Qwen3.6 (R4, U4, H3).

## Comparison with run-005 and run-006

The five questions both evaluations have (W3, R4, M4, X3, U4). Before: run-005 (local) and run-006 (OpenAI), scored in
hybrid evaluation 1 (`../hybrid-2026-11-26/`): its agent judge, and in brackets the three judges' mean (end-to-end, an
unsubmitted answer counting 0). Now: the revised assessment, and in brackets the original.

| Configuration | Completion before → now | Before: agent (3 judges) | Now: revised (original) |
|---|---|---|---|
| GPT-6.2 Astra | 5/5 → 5/5 | 1.000 (1.000) | 1.000 (1.000) |
| GPT-6.2 Sol | 5/5 → 5/5 | 1.000 (1.000) | 0.975 (0.950) |
| GPT-5.6 Luna | 3/5 → 5/5 | 0.588 (0.578) | 0.968 (0.955) |
| GPT-6 Luna | 5/5 → 5/5 | 0.925 (0.924) | 0.953 (0.915) |
| Qwen3.8 | 5/5 → 5/5 | 0.842 (0.867) | 0.915 (0.890) |
| Gemma 4 | 5/5 → 5/5 | 0.882 (0.888) | 0.830 (0.830) |
| Qwen3.6 | 5/5 → 5/5 | 0.765 (0.784) | 0.713 (0.700) |

Per question, agent judges, before → now (revised):

| Configuration | W3 | R4 | M4 | X3 | U4 |
|---|---|---|---|---|---|
| GPT-6.2 Astra | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| GPT-6.2 Sol | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 0.94 | 1.00 → 0.94 | 1.00 → 1.00 |
| GPT-5.6 Luna | unsubmitted → 0.92 | unsubmitted → 1.00 | 0.94 → 1.00 | 1.00 → 1.00 | 1.00 → 0.91 |
| GPT-6 Luna | 1.00 → 0.94 | 0.90 → 1.00 | 0.90 → 0.90 | 0.82 → 0.96 | 1.00 → 0.96 |
| Qwen3.8 | 0.79 → 0.86 | 0.86 → 0.94 | 0.85 → 0.94 | 0.79 → 0.91 | 0.92 → 0.92 |
| Gemma 4 | 0.96 → 0.90 | 0.69 → 0.76 | 0.86 → 0.84 | 0.90 → 0.84 | 1.00 → 0.81 |
| Qwen3.6 | 0.79 → 0.78 | 0.68 → 0.60 | 1.00 → 0.62 | 0.76 → 0.88 | 0.60 → 0.69 |

API cost on the five questions, before → now: Astra $1.42 → $1.33; Sol $4.19 → $0.52; GPT-5.6 Luna $0.05 → $0.07;
GPT-6 Luna $0.01 → $0.04. Before, each call was capped at 27,648 tokens of prompt; now at 244,736.

What differs between the two, so no change can be attributed to one cause: the harness (the final answer is the reply,
not `submit_answer`, ADR 0001 amendment; one context workflow, ADR 0004; results shown whole; ranges read, AL-21), the
bounds (262,144-token window and 16,384 output for all; before, 45,056 for the OpenAI profiles and 4,096 output for the
local ones), the judges (agents, against three judges), and the sample (one run per question each time).

## Defects found, and what became of them

- **Citation extraction (AL-21, `docs/agent-limitations.md`).** A citation group containing a range was dropped whole,
  without a warning: 17 of 70 answers. Fixed (55e9522); the revised assessment re-extracts the recorded answers and
  reassesses their grounding. The results and session logs keep the citations recorded at run time.
- **Validator.** `eval/validate_assessment.py` expected a gate on U4 only, so U2's 7 `pass` gates were reported as
  errors (the analysis was unaffected). Fixed (a4d35cd): gates come from the package's rubric. Both sheets are valid.
- **Package.** U2-07's S29, a table-of-contents block in no search unit, had no text in the package. Fixed in the
  builder: such a block is shown as the session's tools showed it, marked (revised package only). X3-04's S34 is not a
  fault: the block is the heading "Opinion of the Court" alone, and the model cited it.

## Assessment limitations

- **Judges.** Agent judges only, of the same model family as Mike, which prepared both packages and knows the runs. One
  judge per item; no second judge, so no agreement measure. Mike's and Donna's sheets are blank.
- **The reassessment** of the 17 used different judges from the original scores, so each change mixes the new evidence
  with the change of judge; no unaffected answers were rescored as a control. Only grounding was reassessed; the other
  dimensions were scored on the original package, where those answers' range citations were missing.
- **Judgment calls that decide scores** (in the sheets' notes): reworded quotations scored as inaccurate, not invented
  (N1-01, N1-03; the stricter reading caps grounding at 1); an uncited scene misplacement left to correctness (W3-03;
  likewise); a single range on a heading read as weakly attached (C8-04: 3, not 2).
- **Passages.** Some cited passages are fragments ("better!", "MAY", "[RFC2324]") or cut mid-sentence; a range can cover
  unrelated passages (R4-07's S27-S43), assessed claim by claim.
- **Sample.** One run per question and configuration; temperature and seed not set; ten questions.
