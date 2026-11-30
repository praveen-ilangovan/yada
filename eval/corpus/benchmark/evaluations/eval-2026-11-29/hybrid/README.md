# Hybrid evaluation 2: the evaluation of 2026-11-29 (package of 2026-11-29)

**Not in the public repository:** `answers/`, the answers with their cited passages, which reproduce the benchmark
documents' text (`EXCLUDED.md` in the benchmark folder). The models' answers are in `results/<run>/<Q>/answer.md`.

Answer quality of all 70 answers (10 questions × 7 configurations; execution in `../REPORT.md`), judged under the
hybrid rubric by an agent judge.

## Contents

| Path | What it is |
|---|---|
| `rubric.md` | The complete rubric as the builder copies it; the judges were given sections 1 to 3 only |
| `questions/<Q>.md`, `answers/<Q>/<Q>-NN.md` | As in hybrid evaluation 1 (`../../hybrid-2026-11-26/README.md`) |
| `assessments/agent-judge.csv` | The agent judge's sheet |
| `assessments/mike.csv`, `assessments/donna.csv`, `assessments/template.csv` | Blank sheets |
| `sealed/key.json` | Which configuration wrote each answer |
| `analysis.json` | `analyse_hybrid_evaluation.py . agent-judge` |
| `analysis-sensitivity.json` | The same, without grounding for the 17 answers whose citations YADA did not extract (below) |

Built with:

```bash
YADA_BENCHMARK_DB=~/.local/share/yada-benchmark-eval-20261129/yada.db uv run python eval/build_evaluation_package.py \
  --out <dir> --seed 20261129 eval-20261129-qwen3.6-35b-a3b eval-20261129-gemma4-31b eval-20261129-qwen3.8-27b \
  eval-20261129-gpt-6.2-astra eval-20261129-gpt-6.2-sol eval-20261129-gpt-5.6-luna eval-20261129-gpt-6-luna
```

## The judge

Five fresh general-purpose Claude agents (the same model family as Mike), each given two questions with all seven of
their answers, so each question was judged by one agent: W3 and C8; R4 and U2; M4 and H3; X3 and X2; U4 and N1. Each
had a folder outside the repository holding sections 1 to 3 of the rubric, its questions, its answers and its rows of
the template, with the scoring instructions of hybrid evaluation 1. No agent saw the key, the results or another
agent's sheet. All five report reading and writing nothing outside their folders. Two read back a harness file holding
their own command output (text from their folder). The five sheets were merged unchanged.

`validate_assessment.py`: valid, no warnings. (It first reported U2's 7 gates as errors, expecting a gate on U4 only;
since 2026-11-29 it takes each question's gate from the package's `rubric.md`.)

Mike and Donna have not scored.

## Results

Answer quality (0–1) per question, its mean over the 10 questions, and the mean without grounding for the 17 answers
(sensitivity):

| Configuration | W3 | R4 | M4 | X3 | U4 | N1 | H3 | X2 | C8 | U2 | Mean | Sensitivity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Qwen3.6 35B-A3B | 0.71 | 0.60 | 0.62 | 0.88 | 0.69 | 0.69 | 0.72 | 0.81 | 0.75 | 0.56 | 0.704 | 0.742 |
| Gemma 4 31B | 0.90 | 0.76 | 0.84 | 0.84 | 0.81 | 0.59 | 1.00 | 0.94 | 1.00 | 0.88 | 0.855 | 0.855 |
| Qwen3.8 27B | 0.80 | 0.94 | 0.94 | 0.91 | 0.86 | 0.69 | 0.99 | 0.93 | 0.94 | 0.93 | 0.891 | 0.917 |
| GPT-6.2 Astra (high) | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.88 | 1.00 | 1.00 | 1.00 | 1.00 | 0.988 | 1.000 |
| GPT-6.2 Sol (high) | 1.00 | 0.88 | 0.94 | 0.94 | 1.00 | 0.88 | 1.00 | 1.00 | 1.00 | 1.00 | 0.963 | 0.988 |
| GPT-5.6 Luna (high) | 0.92 | 1.00 | 1.00 | 0.94 | 0.91 | 0.94 | 0.94 | 1.00 | 0.94 | 1.00 | 0.959 | 0.971 |
| GPT-6 Luna (none) | 0.94 | 0.94 | 0.90 | 0.84 | 0.96 | 0.78 | 0.94 | 1.00 | 1.00 | 0.94 | 0.922 | 0.940 |

Every answer was submitted, so end-to-end quality equals submitted quality.

Mean dimension scores (0–4):

| Configuration | Correctness | Completeness | Grounding | Reasoning | Clarity |
|---|---|---|---|---|---|
| Qwen3.6 | 2.8 | 3.4 | 1.7 | 3.5 | 3.5 |
| Gemma 4 | 3.8 | 2.8 | 3.5 | 3.4 | 3.9 |
| Qwen3.8 | 3.6 | 3.9 | 3.0 | 3.9 | 3.5 |
| Astra | 4.0 | 4.0 | 3.8 | 4.0 | 4.0 |
| Sol | 4.0 | 3.8 | 3.6 | 4.0 | 4.0 |
| GPT-5.6 Luna | 3.8 | 3.9 | 3.7 | 4.0 | 3.9 |
| GPT-6 Luna | 4.0 | 3.6 | 3.4 | 3.6 | 4.0 |

Gates: all 14 U4 and U2 answers pass. Errors: no critical; 3 major, all Qwen3.6 (R4, U4, H3).

## Citations YADA did not extract (AL-21)

A bracket group containing a range (`[S77, S79, S67–S68]`, `[S3-S5]`) is not a citation to YADA's extractor
(ADR 0001), so the whole group, its single keys included, is left out of the answer's citations, without a warning.
The package shows only extracted citations, and the judges were told to treat claims citing keys not listed as uncited.
17 answers are affected (keys cited but not extracted, ranges expanded): N1-02 (95), N1-01 (50), N1-06 (44), N1-03
(39), R4-04 (29), W3-03 (29), R4-07 (16), H3-07 (14), X3-02 (11), X3-05 (10), U4-02 (6), W3-02 (4), C8-04 (3), H3-01 (3),
R4-05 (2), U4-07 (2), X2-06 (1). By configuration: Qwen3.6 6, Qwen3.8 4, Sol 2, GPT-5.6 Luna 2, GPT-6 Luna 2, Astra 1.
Their grounding therefore measures YADA's extraction as well as the answer; `analysis-sensitivity.json` leaves it out.

8 answers also cite document, search-hit or event keys (`D3`, `H80`, `E9`), which are not passages; judges treated
these as uncited or ignored them (`notes`).

## Other observations from the judges

- U2-07 cites S29, whose text the builder could not resolve; the claim is also cited to S33 (no deduction).
- X3-04's S34 is a heading only; some passages are cut mid-sentence or carry line-break hyphens.
- Judgment calls each judge made are in the sheet's `notes`. Recurring ones: inaccurate quotations whose words occur
  in the source were deducted −1, not treated as invented (cap 1); X2-07 was capped at 1 for a quotation in no
  cited passage.
