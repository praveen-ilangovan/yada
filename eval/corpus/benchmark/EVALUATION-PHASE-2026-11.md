# Evaluation phase close-out (2026-11-25 to 2026-11-27)

This phase asked whether stronger hosted models improve YADA's answers over local ones, with the agent held fixed, and
built a fairer way of judging the answers. It is closed: the results below are final as recorded, the assessment
sheets are frozen, and the product decisions it informed are in `docs/product-decisions.md`.

## What was done

1. **Hosted models through the same agent.** Two LLM providers, with no change to the agent or harness: an
   OpenAI-compatible Chat Completions provider (761b342; reasoning effort, e6b3c98) and an OpenAI Responses API
   provider (12cf204), needed because Chat Completions refuses function tools with reasoning on current OpenAI models.
2. **run-005** (four local models) and **run-006** (four OpenAI models) on the same five questions (W3, R4, M4, X3, U4),
   corpus, tools, step budget (30, 3 resumes) and prompt budget (27,648 tokens), scored under the run-004 rubric
   (`results/run-005-comparison.md`, `results/run-006-comparison.md`).
3. **A hybrid rubric** (`hybrid-rubric.md`, approved 2026-11-26): answers judged against the question and its evidence
   (gate, core and supporting criteria; correctness, completeness, grounding, reasoning and clarity, weighted
   30/25/25/15/5), reported apart from investigation behaviour and operational performance.
4. **Hybrid evaluation 1** (`evaluations/hybrid-2026-11-26/`): the 37 submitted answers of both runs, anonymised and
   shuffled, scored independently by three judges (Donna, Mike and a fresh agent judge), then unsealed and compared.

## Findings

1. **The judges agree on the ranking.** All three order the eight runs identically (rank correlation 1.00 between every
   pair); they differ in level, not order. Within one point they agree on 92–100% of scores in every dimension.
2. **gpt-6.2-astra and gpt-6.2-sol are at the ceiling** (every judge, every answer, every dimension at full marks; end-
   to-end 1.000). These five questions no longer separate them or measure their margin.
3. **Below them**: gpt-6-luna without reasoning 0.924, Gemma 4 0.888, Qwen3.8 0.867, Qwen3.6 0.784 (three-judge
   end-to-end means). The middle three are within 0.06, inside what a second run could change.
4. **The hybrid rubric reorders the middle against the original** (rank correlation 0.81): short, correct answers (Gemma
   4, gpt-6-luna) rise; fuller answers with more errors (Qwen3.8, correctness 2.67/4) fall. It rewards being right over
   being comprehensive, as designed.
5. **Completion, not quality, separates the bottom.** gpt-5.6-luna's submitted answers average 0.964, but the harness
   paused two of its five questions at the context limit (end-to-end 0.578). gpt-oss:20b is weak on both (4/5
   submitted after a provider failure; 0.543 submitted, 0.434 end-to-end).
6. **Cost and time** (run-006): the whole five-question benchmark cost $1.42 on gpt-6.2-astra, $4.19 on gpt-6.2-sol
   (its R4 alone $3.10 over 70 model calls), $0.05 on gpt-5.6-luna and $0.01 on gpt-6-luna. Input re-sent each call is
   97–99% of tokens; caching covered 15–42% of it.
7. **"High" reasoning effort produced little reasoning** on the 6.2 models: astra reasoned in 6 of its 17 responses and
   sol in 19 of 103 (240 and 893 reasoning tokens over the whole benchmark), and each returned summary text only once.
   gpt-5.6-luna reasoned in every response and returned summaries for 11 of 19. So the traces record little of the
   6.2 models' reasoning.
8. **Reasoning is the weakest dimension** for every model below the 6.2 pair; grounding, once judged on the correct
   passages, is strong almost everywhere.

## Limitations

- **Small and single-shot**: five questions, one run per model. No estimate of run-to-run variation; differences of a
  few hundredths are not reliable.
- **Saturated at the top**: the benchmark cannot rank the strongest models against each other.
- **Judges not fully blind**: Mike (the agent that prepared everything) wrote the ground truth, ran run-006, scored the
  answers non-blind under the original rubric and built the package; Donna had access to the reports; both had a rubric
  copy whose section 4 identified some answers. The agent judge was isolated, but is the same model family as Mike, and
  agrees with him most (Spearman 0.91 against 0.77–0.78 for pairs with Donna).
- **A package defect**: 23 answers were first shown with the wrong passage text. Fixed; Donna and the agent judge scored
  grounding on the corrected passages, Mike did not (he had seen Donna's sheet). Excluding his 23 scores changes no
  ranking (run means move by at most 0.043; three-judge means by at most 0.014).
- **Not adjudicated**: seven answers differ by more than a point between judges (all run-005); adjudication cannot change
  the ranking (at most about 0.015 to 0.035 on a run, against gaps of 0.021 and more).
- **Two harness gaps** shape the results: an oversized latest round of tool results can never fit the context
  (gpt-5.6-luna lost two answers), and `search_text` results are uncapped. Not fixed: the agent and harness were held
  fixed for the evaluation.
- **Local and hosted conditions differ**: local models ran on one machine through Ollama; hosted models through OpenAI.
  Time and cost are not comparable across them, only quality.
- **Prices** are OpenAI's list prices read on 2026-11-26 (`results/run-006-prices.json`), including a promotional
  price; gpt-6.2 prices assume the short-context tier.

## Audit trail

| What | Where |
|---|---|
| Runs, traces and original scores | `results/run-005-*`, `results/run-006-*` (`session.json`, kept locally and not distributed (`EXCLUDED.md`); `process.json`, `run.json`, `scores.json`), `results/run-00{5,6}-comparison.md`, `results/run-00{5,6}-metrics.json`, `results/run-006-prices.json` |
| Incidents kept as evidence | `results/aborted-run-006-gpt6luna-all-questions/` (the run started without `--questions`), `results/probe-gpt41-w3/` (the first live provider check); both removed from the tree on 2026-11-30 (v0.1.0 release cleanup); in Git history at `389a2a7` |
| The rubric | `hybrid-rubric.md` (complete, approved); the judges' copy in the package |
| The evaluation package | `evaluations/hybrid-2026-11-26/`: README (procedure, blindness, every correction dated), `questions/`, `answers/` (corrected), `sealed/key.json` |
| Assessment sheets (frozen) | `assessments/mike.csv`, `assessments/donna.csv` (merged final; `donna-as-received.csv`, `donna-core-remark-as-received.csv`, `donna-grounding-recheck-as-received.csv`, `donna-merge-log.md`, `donna-m4-01-format-test.csv`), `assessments/agent-judge.csv` with `agent-judge-report.md` (its report, isolation audit and validation) |
| Results | `evaluations/hybrid-2026-11-26/comparison.md`, `analysis.json`, `analysis-sensitivity.json` |
| Tools (reproducible) | `eval/run_benchmark.py`, `eval/benchmark_metrics.py`, `eval/build_evaluation_package.py`, `eval/validate_assessment.py`, `eval/merge_assessment_rechecks.py`, `eval/compare_assessments.py`, `eval/analyse_hybrid_evaluation.py` |
| Commits | 761b342 to feb4d07, and the close-out commit |

## Carried forward

1. Adjudicate the seven answers (mainly how Reasoning treats absent supporting material).
2. Repeat runs, three per model, before reading the middle cluster's order.
3. Harder questions, so the strongest models do not saturate the benchmark.
4. Fix the two harness gaps, as a separate change, re-run, and compare.
5. Keep evaluating every existing benchmark model under the same conditions as new candidates are added.
