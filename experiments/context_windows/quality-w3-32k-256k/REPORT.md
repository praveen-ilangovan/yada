# W3 at 32K and 256K, with curation enabled (2026-11-28)

**Runs:** `w3-32k-{qwen38,qwen36,gemma4}` and `w3-256k-{qwen38,qwen36,gemma4}`, question W3 only. The harness was
`main` at `6b89dac`: before reasoning retention, AL-06 and AL-07.

**Settings**
- `YADA_AGENT_CONTEXT=curation`, with gemma4:31b as the curator at a 262,144-token window.
- `--resumes 3`.
- Output limit 4,096 tokens.
- **32K:** profiles copied with `context_window = 32_768`, giving a 27,648-token prompt budget. They were kept
  outside the repository.
- **256K:** the shipped profiles, with a 257,024-token prompt budget.

Log: `experiments/context_windows/w3-32k-256k.log` (local only: `*.log` is git-ignored).

## Results

| Model | Window | Result | Quality | Processes | Time | Model calls | Peak prompt (share of budget) | Cached input |
|---|---|---|---|---|---|---|---|---|
| Qwen3.8 | 32K | answered | 0.85 | 1 | 524 s | 5 | 17,500 (63%) | 32% |
| Qwen3.8 | 256K | answered | 0.84 | 1 | 946 s | 8 | 27,031 (11%) | 45% |
| Qwen3.6 | 32K | answered | 0.72 | 1 | 235 s | 9 | 22,271 (81%) | 25% |
| Qwen3.6 | 256K | answered | 0.40 | 4 (3 step-limit pauses) | 754 s | 31 | 68,844 (27%) | 76% |
| Gemma 4 | 32K | not submitted | — | 4 (each paused `unsubmitted`) | 774 s | 10 | 10,736 (39%) | 71% |
| Gemma 4 | 256K | answered | 0.62 | 3 (2 step-limit pauses) | 1,267 s | 19 | 20,634 (8%) | 54% |

**Quality**
- Scored under the hybrid rubric by one blind agent judge, using `assessments/agent-judge.csv`.
- The sheet is valid, with two warnings: correctness deductions without a severity tag.
- Item-to-run key: `sealed/key.json`.

**Completion and citations**
- Every process exited with code 0, and no response was cut off at the output limit.
- Every passage the five answers' findings cite resolved to its source text.
- The package is the first built under ADR 0001: original `S#` keys, the prose unchanged.

**Curation**
- No `Curated` or `CurationFailed` event was recorded in any run.
- No call's complete input exceeded its budget. The highest was 81% of 27,648 tokens.
- W3 does not put the curator under pressure at these window sizes.

## Observations

- **Gemma 4 at 32K never answered, and context was not the cause.**
  - It wrote a prose answer without calling `submit_answer`, so finalisation began.
  - Offered only `submit_answer`, it then replied eight times with reasoning and no text or tool call, across
    four processes.
- **Main deductions**
  - Qwen3.6 at 256K:
    - a major chronology error: the first oak placed before Austerlitz, and the second oak "returning from
      Austerlitz";
    - a quotation the judge could not find in the passage it cites.
  - Gemma 4 at 256K:
    - a major error: the principle of eternal love placed after the Austerlitz wound, not Borodino;
    - its Austerlitz stage cited to the ferry passage.
  - Qwen3.8 (both windows) and Qwen3.6 at 32K: minor dating and sequencing errors.
- **Variation between runs is large.** Against the overnight W3 at 256K (`quality-256k`), Qwen3.8 went from 0.69 to
  0.84, Qwen3.6 from 0.69 to 0.40, and Gemma 4 from 0.96 to 0.62. There is one answer per run and the judges were
  different agent instances, so these differences are not effects of the window.
- **Cache use** is the baseline for AL-05, before reasoning retention: 25–76% of input tokens cached.
