# AL-01 evaluation at 256K with curation enabled (2026-11-28)

Runs: `al01-256k-curation-{qwen38,qwen36,gemma4}`. Questions: W3, R4, M4, X3 and U4.

**Settings**
- Window: 262,144 tokens. Per-call budget: 257,024 prompt tokens and 4,096 output tokens.
- `YADA_AGENT_CONTEXT=curation`, with gemma4:31b as the curator at a 262,144 window.
- `--resumes 3`.

Log: `experiments/context_windows/eval-256k.log`.

## Completion

All 15 questions finished and were answered. Every process exited with code 0. Ollama returned no errors between 00:22 and 02:11.

| Model | Q | Processes | Seconds | Model calls | Peak prompt tokens | Pauses / notes |
|---|---|---|---|---|---|---|
| qwen3.8 | W3 | 1 | 428 | 5 | 16,557 | |
| qwen3.8 | R4 | 2 | 934 | 10 | 26,351 | step_limit; two submit corrections |
| qwen3.8 | M4 | 1 | 787 | 7 | 15,678 | |
| qwen3.8 | X3 | 1 | 522 | 5 | 15,355 | |
| qwen3.8 | U4 | 1 | 97 | 2 | 9,898 | |
| qwen3.6 | W3 | 1 | 158 | 8 | 20,584 | |
| qwen3.6 | R4 | 3 | 227 | 20 | 30,407 | step_limit ×2 |
| qwen3.6 | M4 | 2 | 346 | 8 | 26,261 | truncated (hit the 4,096 output limit once) |
| qwen3.6 | X3 | 3 | 217 | 19 | 23,242 | step_limit, unsubmitted |
| qwen3.6 | U4 | 1 | 78 | 4 | 14,425 | |
| gemma4 | W3 | 1 | 813 | 8 | 17,689 | |
| gemma4 | R4 | 1 | 780 | 7 | 14,658 | |
| gemma4 | M4 | 1 | 434 | 4 | 13,065 | |
| gemma4 | X3 | 1 | 496 | 8 | 12,341 | |
| gemma4 | U4 | 1 | 191 | 4 | 8,624 | |

## Context usage and curation

- The highest prompt in any call was 30,407 tokens, 11.8% of the 257,024-token budget.
- Curation never triggered: none of the 15 sessions recorded a `curated` or `curation_failed` event. The curator model was therefore never loaded alongside an investigator.

## Answer quality (hybrid rubric, blind agent judge)

- **Method.** The package was built with `eval/build_evaluation_package.py`, from a scratch copy that tolerates a missing `scores.json`. A fresh agent with no context scored it blind. The sheet passes `eval/validate_assessment.py`; one missing deduction was added at the validator's request.
- **Scoring.** Quality per answer uses the weights in `analyse_hybrid_evaluation.py`.
- **Not comparable with earlier runs.** The single judge is a different agent instance from hybrid-1, and run-005 used the pre-AL-02/AL-03 harness.

| Model | W3 | R4 | M4 | X3 | U4 | Mean |
|---|---|---|---|---|---|---|
| qwen3.8 | 0.69 | 0.72 | 0.89 | 1.00 | 0.88 | 0.83 |
| qwen3.6 | 0.69 | 0.54 | 0.89 | 0.82 | 0.92 | 0.77 |
| gemma4 | 0.96 | 0.90 | 0.90 | 0.72 | 0.90 | 0.88 |
| *run-005 agent judge, for reference* | | | | | | q3.8 0.84 · q3.6 0.77 · g4 0.88 |

Main deductions:
- **qwen3.6 R4 (correctness 0).** Two major errors: it claims Russell himself identifies the tension, and it misstates his point on induction. Several citations do not support their claims.
- **qwen3.8 R4.** One major error: it treats induction as distinguished by being elicited by experience.
- **W3, both Qwens.** Minor dating and sequencing errors, plus claims grounded on the wrong scene.
- **gemma4 X3.** Core 4 missing (No. 78's silence on agency deference) and an unweighed "yes".

Item-to-model key: `sealed/key.json`. Sheet: `assessments/agent-judge.csv`.

## Package issue

Six cited keys are not among their sessions' resolved citations, so the package could not show their passages:
- qwen3.8 W3: S25, S34
- qwen3.6 W3: S117, S121
- qwen3.6 R4: S29, S31, from the range "S29–S31"

The judge deducted grounding where a claim depended on them. The cause has not been investigated.
