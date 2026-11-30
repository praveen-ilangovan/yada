# Hybrid evaluation 2, revised: citations re-extracted after AL-21 (2026-11-29)

**Not in the public repository:** `answers/`, the answers with their cited passages, which reproduce the benchmark
documents' text (`EXCLUDED.md` in the benchmark folder). The models' answers are in `results/<run>/<Q>/answer.md`.

The package of `../hybrid/`, rebuilt with the corrected citation extraction (AL-21, 55e9522), and the agent judge's
sheet with grounding reassessed for the 17 answers the defect affected. `../hybrid/` (its answers, sheet and analysis),
the results and the session logs are unchanged; no investigation was rerun.

## How it was made

1. **Revalidation** (`../revalidated/<run>/<Q>.json`, `eval/revalidate_citations.py`): each final answer, exactly as
   recorded, re-extracted and validated against its session's stored log (the data directory
   `~/.local/share/yada-benchmark-eval-20261129`, read only; its database checksum unchanged), as the harness now does.
   Each file keeps the recorded fields (`recorded`) beside the revised ones. 17 answers change; the other 53 are
   identical. Every key the 17 ranges cover was shown in its session: all 17 are `valid` (Qwen3.6's C8 was
   `unverifiable`).
2. **Package**: `build_evaluation_package.py --seed 20261129 --revalidated ../revalidated` (same runs and seed, so the
   same items and key as `../hybrid/`). Only the 17 answer files differ from `../hybrid/`, plus U2-07 (below); the
   rubric and questions are identical.
3. **Grounding reassessed** for the 17, by three fresh agent judges (blind, as in `../hybrid/`; sections 1 to 3 of the
   rubric, the questions and the revised answers only; grounding alone): N1-01, 02, 03, 06; R4-04, 05, 07, U4-02, 07,
   C8-04; W3-02, 03, H3-01, 07, X2-06, X3-02, 05. Their sheets: `assessments/regrounding/judge-{A,B,C}.csv`.
4. **Revised sheet** `assessments/agent-judge.csv`: `../hybrid/assessments/agent-judge.csv` with the 17 grounding
   scores and grounding deductions replaced (other dimensions, core marks and gates unchanged; the judges' notes
   appended). `validate_assessment.py`: valid, no warnings. `analysis.json`: `analyse_hybrid_evaluation.py`.

## Grounding, original → reassessed

| Item | Configuration | Grounding | Item | Configuration | Grounding |
|---|---|---|---|---|---|
| C8-04 | Qwen3.6 | 0 → 3 | R4-07 | Qwen3.6 | 3 → 3 |
| H3-01 | Qwen3.6 | 2 → 2 | U4-02 | Qwen3.8 | 3 → 4 |
| H3-07 | GPT-5.6 Luna | 3 → 4 | U4-07 | Qwen3.6 | 3 → 3 |
| N1-01 | Qwen3.6 | 2 → 2 | W3-02 | Qwen3.8 | 2 → 3 |
| N1-02 | Sol | 2 → 4 | W3-03 | Qwen3.6 | 2 → 3 |
| N1-03 | Qwen3.8 | 2 → 2 | X2-06 | Qwen3.8 | 3 → 3 |
| N1-06 | Astra | 2 → 4 | X3-02 | GPT-6 Luna | 2 → 4 |
| R4-04 | Sol | 2 → 4 | X3-05 | GPT-5.6 Luna | 3 → 4 |
| R4-05 | GPT-6 Luna | 3 → 4 | | | |

11 rise, 6 unchanged, none falls.

## Quality, original → revised

| Configuration | Original | Revised | Original without AL-21 grounding (sensitivity) | Questions that changed |
|---|---|---|---|---|
| GPT-6.2 Astra | 0.988 | **1.000** | 1.000 | N1 0.88 → 1.00 |
| GPT-6.2 Sol | 0.963 | **0.988** | 0.988 | R4 0.88 → 1.00; N1 0.88 → 1.00 |
| GPT-5.6 Luna | 0.959 | **0.971** | 0.971 | X3 0.94 → 1.00; H3 0.94 → 1.00 |
| GPT-6 Luna | 0.922 | **0.941** | 0.940 | R4 0.94 → 1.00; X3 0.84 → 0.96 |
| Qwen3.8 | 0.891 | **0.904** | 0.917 | W3 0.80 → 0.86; U4 0.86 → 0.92 |
| Gemma 4 | 0.855 | **0.855** | 0.855 | none (no answer affected) |
| Qwen3.6 | 0.704 | **0.729** | 0.742 | W3 0.71 → 0.78; C8 0.75 → 0.94 |

Mean grounding: Qwen3.6 1.7 → 2.1, Qwen3.8 3.0 → 3.2, Astra 3.8 → 4.0, Sol 3.6 → 4.0, GPT-5.6 Luna 3.7 → 3.9, GPT-6
Luna 3.4 → 3.7, Gemma 4 3.5. The ranking is unchanged. The revised means are within 0.013 of the sensitivity
analysis, which dropped the affected grounding scores instead of reassessing them.

## Faulty passages

- **U2-07's S29** (Sol): a table-of-contents block (`contents`), which belongs to no search unit, so the builder,
  which rebuilds block text from units, had none for it ("could not be resolved"). The block exists and was shown to
  the model (`read_document`). The builder now falls back to the text the session's tools showed under its key, marked
  as such; S29 now reads the contents of On Liberty. Not regrounded: U2-07's grounding was 4 and its claim is also
  cited to S33.
- **X3-04's S34** (Qwen3.6): not a package fault. The block (page 34 of Loper Bright) is the heading "Opinion of the
  Court" and nothing else; the model cited the heading block. The package shows it as it is.

## Remaining issues

- One agent judge per item for the reassessment, of the same model family as Mike and the original judges, and not
  the original judge: a reassessed score mixes the change of evidence with a change of judge. No control items were
  rescored to measure that.
- Judgment calls that decide scores (`assessments/regrounding/`, notes): N1-01 and N1-03 have quotations reworded from
  their passages, deducted as inaccurate (a stricter reading, invented, would cap both at 1); W3-03 places an uncited
  moment in the wrong scene, left to correctness (the stricter reading would cap grounding at 1); C8-04's single range
  on its heading was read as weakly attached (3, not 2).
- Some cited passages are fragments ("better!", "MAY", "[RFC2324]") or cut mid-sentence; ranges can cover unrelated
  passages (R4-07's S27-S43 includes Kant passages), which the judges assessed claim by claim.
- Mike's and Donna's sheets are blank.
