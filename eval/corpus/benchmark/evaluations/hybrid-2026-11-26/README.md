# Hybrid evaluation 1: run-005 and run-006 answers (package of 2026-11-26)

**Not in the public repository:** `answers/`, the answers with their cited passages, which reproduce the benchmark
documents' text (`EXCLUDED.md` in the benchmark folder). The models' answers are in `results/<run>/<Q>/answer.md`.

Answer quality of every **submitted** answer from run-005 (four local models) and run-006 (four OpenAI models), judged
under the approved hybrid rubric (`rubric.md`, a copy of `../../hybrid-rubric.md` at 80a772e) by two judges,
**Donna** and **Mike**, independently.

**Neither judge is fully blind** (see below). The scores are an independent second and third assessment, not a blind
one.

## Contents

| Path | What it is |
|---|---|
| `rubric.md` | The judges' copy of the approved rubric: what is reported (section 1), scoring rules (section 2) and the criteria for each question (section 3) |
| `questions/<Q>.md` | One question: its gate, core and supporting criteria, reasoning demand, errors, accepted alternatives, and the source evidence passages verbatim |
| `answers/<Q>/<Q>-NN.md` | One answer, anonymised: its text and findings as plain text, citation keys renumbered P1, P2... in order of first use, the text of every passage it cites, and the status it declares (`answered` or `not_found`) |
| `assessments/donna.csv`, `assessments/mike.csv` | Each judge's score sheet (one row per answer) |
| `assessments/template.csv` | A blank sheet |
| `sealed/key.json` | Which run and model wrote each answer, and its original score. **Not to be opened before both sheets are final.** |

37 answers: W3 7, R4 6, M4 8, X3 8, U4 8. Not included, because nothing was submitted (they are execution failures,
reported separately as completion, not scored here): run-005 gpt-oss R4 (provider error) and run-006 gpt-5.6-luna W3
and R4 (context-limit pauses). That is why W3 and R4 have fewer answers.

Answers are shuffled within each question; the numbering says nothing about the model or the run.

## How to score

1. Read `rubric.md` sections 2 and 3 first. For each question, read `questions/<Q>.md`, then its answers in any order.
2. Judge each answer **against the question, its criteria and the evidence**, never against the other answers. Equally
   good answers may get identical scores; there is no ranking.
3. Fill your own sheet, one row per answer:
   - `gate`: U4 only, `pass` or `fail` (`n/a` elsewhere). A failed gate: leave the rest blank; the answer scores 0.
   - `core_1` ... `core_5`: `met`, `partial` or `missing`, for as many core criteria as the question has
     (`core_count`); leave the rest blank. Completeness is computed from these (rubric 2.3); do not enter it.
   - `correctness`, `grounding`, `reasoning`, `clarity`: integers 0–4.
   - `deductions`: every point taken off, one per line or separated by `;`, as `dimension: deficiency (P#)`, e.g.
     `correctness: dates the second oak to autumn (P5) [minor]`. Each deficiency once, on the dimension that owns it
     (rubric 2.3, "one owner per deficiency"). A missing supporting detail is not a deduction.
   - `notes`: anything else (an alternative interpretation accepted, a judgment call).
4. Check cited passages yourself: an answer's claim counts as grounded only if the passage it cites supports it; an
   equivalent passage to the listed evidence counts.

Answer quality per answer, and the run summaries (completion rate, quality of submitted answers, end-to-end quality),
are computed from the sheets afterwards, not by the judges.

## Independence

- Score alone. Do not look at the other judge's sheet, or discuss particular answers, until both sheets are final.
- While scoring, do not consult `sealed/`, `../../results/` (the traces, original scores and run reports) or anything
  else that identifies the answers.
- Commit your sheet on its own when it is final (`eval: hybrid-1 assessment (<name>)`); the commit records when it
  was finished. Do not change it after the other sheet is opened; later corrections go in a separate, dated note.

## Why neither judge is fully blind

The package removes what it can: model names, formatting, citation numbering, execution status, investigation and
operational measures. What remains:

**Mike** (Claude, the agent that prepared this package)
- wrote the ground truth and drafted the rubric;
- ran run-006, and scored all 37 answers under the original rubric knowing which model wrote each;
- built this package and its key (the shuffle is reproducible from the seed and the builder);
- so is likely to recognise many answers from their wording. Mike will score from the package alone, without opening
  the key or the results, but recall cannot be ruled out, and the original scores are a possible anchor.

**Donna**
- approved the rubric, and has access to the repository, where the traces, the original scores and the run reports
  (`run-005-comparison.md`, `run-006-comparison.md`) are committed; the reports quote and characterise particular
  answers (for example, the one that "says outright that Mill never discusses seatbelts", and gpt-oss's W3 that
  cites the ferry scene as Austerlitz);
- could reproduce the key from the builder and the seed;
- so is blind only to the extent she has not read those reports and answers, and does not consult them.

**Both**
- Style survives normalisation: length, structure, tone, and how many passages an answer cites (P numbers run as
  high as the answer cites).
- The answers declaring `not_found` are few and were discussed in the reports.
- The missing W3 and R4 answers are known failures, so the number of answers per question is itself a clue.

## Corrections

**2026-11-27: cited passages were wrong in 23 answers.** For citations made by reading tools (a block, not a search
unit), the builder rebuilt the block's text with offsets that belong to the block, applied to its unit's text: the
passage shown was the wrong stretch of text, often cut off mid-sentence (W3-01's P8 stopped at "Sonya made some
reluctant r", before Natasha's wish to fly). Fixed in the builder (every one of the 6,466 units now reproduces
exactly from its rebuilt blocks) and the 23 answer files regenerated; item numbers, the shuffle and the key are
unchanged. Affected: M4-03, M4-04, M4-06, M4-08, R4-01, R4-02, R4-04, R4-05, R4-06, U4-02, U4-06, U4-07, W3-01, W3-02,
W3-05, X3-01 to X3-08. Both sheets were scored on the faulty passages, so their **grounding**, and any deduction that
depends on what a cited passage contains, are unreliable for those 23 answers and are to be re-checked against the
corrected passages. The original sheets stay as they are; re-checks are recorded separately.

**2026-11-27: Donna's sheet.** Received with five core marks for every answer (the rubric has 3 to 5): preserved
as received (`assessments/donna-as-received.csv`); converted to the package format (`assessments/donna.csv`) with
M4's core marks and all dimension scores as given, and the other core marks pending a re-mark
(`assessments/donna-core-remark.md`).

**2026-11-27: the judges' copy of the rubric.** `rubric.md` here was the complete approved rubric, whose section 4
illustrates the rules with particular runs' answers (gpt-oss's W3, gpt-6-luna's X3, gpt-5.6-luna's missing W3 and R4)
and so identifies some items. It is replaced by sections 1 to 3 only (scoring rules and criteria, both clarifications
included); the complete rubric stays at `../../hybrid-rubric.md`. Both earlier judges had the complete copy, which is
one more reason neither is blind; the independent agent judge was given sections 1 to 3 only.

**2026-11-27: an independent agent judge.** Because Mike had seen Donna's sheet before re-checking grounding, a
fresh Claude agent (no prior context) scored all 37 answers from the corrected package and the judges' copy of the
rubric: `assessments/agent-judge.csv`, with its report, an audit of its isolation and its validation in
`assessments/agent-judge-report.md`. It is the same model family as Mike, so not independent of his judging style.
Mike's original sheet is unchanged. Donna: please do not open `agent-judge.*` before your re-mark is committed.

**2026-11-27: Donna's sheet final.** Her core re-mark (W3, R4, X3, U4, against the judges' copy of the rubric) and
grounding re-check (the 13 answers whose deductions rested on the faulty passages, and 5 quick checks), kept as received
(`assessments/donna-*-as-received.csv`), are merged into `assessments/donna.csv` by `eval/merge_assessment_rechecks.py`;
every decision is in `assessments/donna-merge-log.md`. Two other changes she made and explained are applied (M4-04
correctness 3 to 2; M4-06 correctness 3 to 1 and reasoning 3 to 4, a double penalty removed). Where she retained an
original grounding deduction (R4-01, X3-04) it is carried forward. The merged sheet is valid
(`eval/validate_assessment.py`; 19 warnings: severity given in words, not tags). Her original sheet is unchanged in
`assessments/donna-as-received.csv`.

**2026-11-27: a one-row format test.** Before her re-mark Donna sent one row, M4-01, re-scored under the judges' copy
of the rubric, to check the format (`assessments/donna-m4-01-format-test.csv`, as received). It was not merged: her
final sheet keeps her original M4-01 (M4 needed no re-mark and M4-01's passages were unaffected). It differs from that
row (grounding 4 rather than 2, reasoning 4 rather than 2), and M4-01 is on the adjudication list, so it is evidence for
adjudication.

## Preserved alongside

- The original scores (run-004 rubric) stay in `../../results/<run>/scores.json`, unchanged.
- Both judges' sheets stay here, unchanged once final. Their comparison with each other and with the original scores
  will be a separate file in this folder, written after both sheets are final.

## Reproducing the package

```bash
uv run python eval/build_evaluation_package.py --out <dir> --seed 20261126 \
  run-005-qwen36 run-005-qwen38 run-005-gemma4 run-005-gptoss \
  run-006-gpt6luna run-006-gpt56luna run-006-gpt62sol run-006-gpt62astra
```

Needs the benchmark database (`~/.local/share/yada-benchmark/yada.db`) for the cited passages' text.
