# Hybrid evaluation 1: results (2026-11-27)

Three judges scored the 37 submitted answers of run-005 (four local models) and run-006 (four OpenAI models) under the
approved hybrid rubric: **Donna**, **Mike** and an **independent agent judge**. The key was unsealed after all three
sheets were final. Numbers come from `eval/analyse_hybrid_evaluation.py` (`analysis.json`; the sensitivity analysis in
`analysis-sensitivity.json`). No sheet was changed by the analysis.

**Read with these limits.** One run per model and five questions, so no estimate of a model's run-to-run variation;
two of the three judges are not blind (see the README), and the agent judge is the same model family as Mike; seven
answers await adjudication (below). Quality is 0 to 1 (rubric 2.3). "Original" is the run-004 rubric's score from
`results/<run>/scores.json`.

## 1. By model

End-to-end quality counts an unsubmitted question as 0 (what a user received); quality of submitted answers is the mean
over what was submitted. Runs are ordered by the three judges' mean end-to-end quality.

| Model (run) | Completion | Quality of submitted: Mike / Donna / Agent (mean) | End-to-end: Mike / Donna / Agent (**mean**) | Original |
|---|---|---|---|---|
| gpt-6.2-astra (run-006) | 5/5 | 1.000 / 1.000 / 1.000 (1.000) | 1.000 / 1.000 / 1.000 (**1.000**) | 0.865 |
| gpt-6.2-sol (run-006) | 5/5 | 1.000 / 1.000 / 1.000 (1.000) | 1.000 / 1.000 / 1.000 (**1.000**) | 0.865 |
| gpt-6-luna, no reasoning (run-006) | 5/5 | 0.938 / 0.910 / 0.925 (0.924) | 0.938 / 0.910 / 0.925 (**0.924**) | 0.675 |
| gemma4:31b (run-005) | 5/5 | 0.918 / 0.865 / 0.882 (0.888) | 0.918 / 0.865 / 0.882 (**0.888**) | 0.590 |
| qwen3.8:27b (run-005) | 5/5 | 0.910 / 0.850 / 0.842 (0.867) | 0.910 / 0.850 / 0.842 (**0.867**) | 0.850 |
| qwen3.6:35b-a3b (run-005) | 5/5 | 0.820 / 0.767 / 0.765 (0.784) | 0.820 / 0.767 / 0.765 (**0.784**) | 0.730 |
| gpt-5.6-luna (run-006) | 3/5 | 1.000 / 0.912 / 0.979 (0.964) | 0.600 / 0.547 / 0.588 (**0.578**) | 0.445 |
| gpt-oss:20b (run-005) | 4/5 | 0.534 / 0.522 / 0.572 (0.543) | 0.427 / 0.417 / 0.458 (**0.434**) | 0.285 |

Rank correlation of end-to-end quality across the eight runs (Spearman): **1.00 between every pair of judges**;
0.81 between each judge and the original scores.

### By question (three judges' mean quality; the original in brackets)

| Model | W3 | R4 | M4 | X3 | U4 |
|---|---|---|---|---|---|
| gpt-6.2-astra | 1.00 (0.90) | 1.00 (1.00) | 1.00 (0.90) | 1.00 (0.90) | 1.00 (0.63) |
| gpt-6.2-sol | 1.00 (0.90) | 1.00 (1.00) | 1.00 (0.90) | 1.00 (0.90) | 1.00 (0.63) |
| gpt-6-luna | 0.96 (0.60) | 0.92 (0.75) | 0.93 (0.70) | 0.80 (0.70) | 1.00 (0.63) |
| gemma4:31b | 0.92 (0.70) | 0.77 (0.63) | 0.89 (0.40) | 0.86 (0.60) | 1.00 (0.63) |
| qwen3.8:27b | 0.86 (0.80) | 0.88 (1.00) | 0.79 (0.80) | 0.89 (0.90) | 0.92 (0.75) |
| qwen3.6:35b-a3b | 0.80 (0.60) | 0.76 (0.75) | 0.90 (0.90) | 0.84 (0.90) | 0.62 (0.50) |
| gpt-5.6-luna | unsubmitted | unsubmitted | 0.98 (0.70) | 0.95 (0.90) | 0.97 (0.63) |
| gpt-oss:20b | 0.25 (0.20) | unsubmitted | 0.65 (0.30) | 0.52 (0.30) | 0.75 (0.63) |

### By dimension (three judges' mean, 0 to 4, submitted answers)

| Model | Correctness | Completeness | Grounding | Reasoning | Clarity |
|---|---|---|---|---|---|
| gpt-6.2-astra | 4.00 | 4.00 | 4.00 | 4.00 | 4.00 |
| gpt-6.2-sol | 4.00 | 4.00 | 4.00 | 4.00 | 4.00 |
| gpt-6-luna | 3.73 | 3.67 | 3.80 | 3.40 | 4.00 |
| gemma4:31b | 3.60 | 3.47 | 3.87 | 2.93 | 4.00 |
| qwen3.8:27b | **2.67** | 3.93 | 3.80 | 3.67 | 3.73 |
| qwen3.6:35b-a3b | 2.60 | 3.33 | 3.60 | 3.00 | 3.47 |
| gpt-5.6-luna | 4.00 | 3.78 | 3.78 | 3.78 | 4.00 |
| gpt-oss:20b | 2.25 | 2.08 | 2.08 | 1.92 | 3.33 |

## 2. By judge, and how far they agree

| | Correctness | Completeness | Grounding | Reasoning | Clarity |
|---|---|---|---|---|---|
| Mike (mean) | 3.38 | 3.57 | 3.78 | 3.51 | 3.92 |
| Donna (mean) | 3.32 | 3.59 | 3.57 | **3.11** | 3.65 |
| Agent judge (mean) | 3.35 | 3.51 | 3.59 | 3.43 | 3.89 |

Agreement per pair over the 37 answers: exact / within one point / mean difference (first judge minus second).

| Pair | Correctness | Completeness | Grounding | Reasoning | Clarity | Answer quality: Spearman, mean abs. difference |
|---|---|---|---|---|---|---|
| Mike, Donna | 70% / 95% / +0.05 | 81% / 100% / −0.03 | 81% / 97% / +0.22 | 51% / 92% / +0.41 | 73% / 100% / +0.27 | 0.78, 0.051 |
| Mike, Agent | 84% / 97% / +0.03 | 89% / 100% / +0.05 | 81% / 100% / +0.19 | 86% / 100% / +0.08 | 92% / 100% / +0.03 | 0.91, 0.033 |
| Donna, Agent | 65% / 92% / −0.03 | 70% / 100% / +0.08 | 73% / 97% / −0.03 | 54% / 97% / −0.32 | 70% / 100% / −0.24 | 0.77, 0.057 |

- **Within one point, the judges agree on 92–100% of scores in every dimension**, and the run rankings are identical.
- **Donna is the strictest on reasoning and clarity** (0.3–0.4 below the others); several of her original reasoning
  deductions were for absent supporting material, which the rubric does not deduct, so part of this gap is rubric
  application rather than judgment.
- **Mike and the agent judge agree most** (Spearman 0.91). They are the same model family, so this may be shared style
  as much as shared judgment; it should not be read as two independent confirmations.

### For adjudication (a gap of more than one point on any dimension)

| Answer (run) | Gaps |
|---|---|
| M4-01 (gpt-oss) | grounding: Donna 2, Mike 4, Agent 4 |
| M4-06 (qwen3.6) | correctness: Donna 1, Mike 4, Agent 4 |
| R4-04 (qwen3.6) | correctness: Mike 1, Agent 1, Donna 3; reasoning: Mike 4, Donna 2 |
| R4-06 (qwen3.8) | reasoning: Donna 2, Mike 4, Agent 4 |
| X3-02 (qwen3.6) | reasoning: Mike 4, Donna 2 |
| X3-04 (gpt-oss) | correctness: Donna 2, Agent 4 |
| X3-07 (qwen3.8) | correctness: Mike 4, Agent 2 |

None involves the run-006 models. Resolving all seven either way moves a run's three-judge mean by at most about 0.015
(Qwen3.8) or 0.035 (Qwen3.6); the nearest neighbours in the ranking are 0.021 (Gemma 4) and 0.08 apart, so
adjudication cannot change the ranking.

## 3. The 23 affected grounding scores

For 23 answers the package first showed the wrong text for passages read in full (README, Corrections). Where each
sheet stands:

- **Agent judge:** scored only the corrected package. Unaffected.
- **Donna:** re-checked them against the corrected passages; her grounding on the 23 rose from a mean of 2.96 to 3.61
  (12 raised, 11 unchanged). The defect was real and her correction was needed.
- **Mike:** scored on the faulty passages and not re-checked (he had seen Donna's sheet). On those 23 his grounding is
  higher than both corrected judges (+0.22 against Donna, +0.26 against the agent judge); on the 14 unaffected answers
  his grounding matches the agent judge's in 93% of cases (+0.07).

The affected answers are spread over every run (qwen3.6 5, qwen3.8 4, three each for astra, sol, gpt-5.6-luna and
Gemma 4, one each for gpt-6-luna and gpt-oss), so the defect was not confined to one model.

**Excluding Mike's 23 affected grounding scores** (those answers scored on the other four dimensions, weights rescaled):

| Model | Mike end-to-end: all → excluded | Three-judge mean: all → excluded |
|---|---|---|
| gpt-6.2-astra | 1.000 → 1.000 | 1.000 → 1.000 |
| gpt-6.2-sol | 1.000 → 1.000 | 1.000 → 1.000 |
| gpt-6-luna | 0.938 → 0.926 | 0.924 → 0.920 |
| gemma4:31b | 0.918 → 0.899 | 0.888 → 0.882 |
| qwen3.8:27b | 0.910 → 0.885 | 0.867 → 0.859 |
| qwen3.6:35b-a3b | 0.820 → 0.777 | 0.784 → 0.770 |
| gpt-5.6-luna | 0.600 → 0.600 | 0.578 → 0.578 |
| gpt-oss:20b | 0.427 → 0.447 | 0.434 → 0.441 |

**No conclusion changes.** Every ranking is identical (all judge-to-judge rank correlations stay 1.00, and 0.81 with
the original); Mike's run means move by at most 0.043 (Qwen3.6) and the three-judge means by at most 0.014. Mike's
answer-quality agreement with the others is unchanged or slightly higher (Spearman 0.78 → 0.81 with Donna, 0.91 → 0.92
with the agent judge).

## 4. What the results tell us

1. **The ranking is robust to the judge.** Three judges, two of them blind to different degrees and one strict where
   the others are lenient, produce the same order of the eight runs. Disagreement is in level, not order.

2. **gpt-6.2-astra and gpt-6.2-sol are at the ceiling.** Every judge gave every one of their ten answers full marks on
   every dimension. Under the hybrid rubric this benchmark no longer separates them, or measures how far above the
   local models they are: the five questions are now too easy for them. The original rubric's gap between them and
   Qwen3.8 (0.865 against 0.850) was the long tail of supporting details; with that removed it is 1.000 against
   0.867.

3. **The hybrid rubric reorders the middle, for an identifiable reason.** Gemma 4 rises from sixth (0.59) to fourth
   (0.89) and gpt-6-luna from fifth to third, while Qwen3.8 falls from third to fifth. Gemma 4 and gpt-6-luna write
   short answers that are correct; the original rubric penalised what they left out. Qwen3.8 writes fuller answers
   with more errors in them: its correctness (2.67) is the lowest of any completed model except Qwen3.6 and
   gpt-oss, and correctness carries 30% of the score. The rubric now rewards being right over being comprehensive,
   which is what it was designed to do. Whether that is the behaviour wanted from YADA is a product decision, not a
   scoring one.

4. **The middle cluster is close.** gpt-6-luna (0.924), Gemma 4 (0.888) and Qwen3.8 (0.867) are within 0.06, and
   one judge's score for a run can differ from another's by up to 0.07. All three judges order them the same way, but
   with one run per model the gaps are within what a second run could change.

5. **Completion separates the bottom, not quality.** gpt-5.6-luna's submitted answers are the best after the 6.2 pair
   (0.964), but it submitted three of five: end-to-end 0.578. Both losses were the harness's context-limit pauses, not
   the model. gpt-oss:20b is low on both: four of five submitted (one provider failure), and weak answers (0.543).

6. **Reasoning is the weakest dimension for every model below the 6.2 pair**, and where the judges differ most.
   Grounding, once the package was fixed, is strong almost everywhere: models cite passages that support their claims;
   where they fail it is by misreading them (correctness) or not drawing the argument together (reasoning).

## 5. What to do next

1. **Adjudicate the seven answers** (section 2), mainly to settle how the rubric treats absent supporting material
   under Reasoning; it cannot change the ranking.
2. **Repeat runs** (three per model) before reading the middle cluster's order.
3. **Harder questions for the top**: the 6.2 models saturate these five; distinguishing them needs questions where full
   marks are not routinely reached (more cross-document synthesis, more questions per model).
4. **Fix the two harness gaps** that cost gpt-5.6-luna its W3 and R4 (oversized latest round; uncapped `search_text`).
5. **Keep reporting completion and end-to-end quality separately**: they tell different stories at the bottom.
