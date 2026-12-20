# Experiment 004, evaluation eval-001: model-controlled Bash on collection `alpha` (2026-12-20)

## Setup

**Sessions:** 21, all completed. Four local models × Q1–Q5, plus `gpt-6.2-sol` on Q1.
- One repetition each.
- A fresh session and conversation for every question.
- Models run sequentially. Each local model was unloaded from Ollama before the next was loaded.

**The same for every model:**
- collection `alpha`;
- the instructions and the `bash` tool (`laboratory/agent.py`);
- a limit of 20 model responses;
- a 30 s command timeout;
- 16 KB of output per stream;
- image `yada-laboratory:001`.

Nothing was tuned during the run.

**Configurations:** the garden profiles (`config/models/`), unchanged, as the reviewers instructed. Each run's
profile is recorded in `runs.jsonl` (`settings`). Temperature and seed are not set, so each model's defaults apply.

| Profile | Model and revision | Context window | Max output | Reasoning effort |
|---|---|---|---|---|
| gemma4-31b | `gemma4:31b` `17ba34c06c80` | 262,144 | 16,384 | – |
| gpt-oss-20b | `gpt-oss:20b` `17052f91a42e` | 32,768 (its garden window) | 4,096 | – |
| qwen3.6-35b-a3b | `qwen3.6:35b-a3b` `a7eb95c53bcf` | 262,144 | 16,384 | – |
| qwen3.8-27b | `qwen3.8:27b` `aaee06c39dcf` | 262,144 | 16,384 | – |
| gpt-6.2-sol | `gpt-6.2-sol` (OpenAI Responses) | 262,144 | 16,384 | high |

- **Loading:** every model loaded. `ollama ps` showed the three 262K models loaded at a 262,144 context.
- **Excluded:** a partial run begun under the earlier 32K instruction is kept in `../superseded-32k-partial/`. It is
  not part of this evaluation.

**Files:**
- `runs.jsonl`: full traces. Every response, reasoning where returned, every command and result as shown to the
  model, tokens and times.
- `summary.json`: per-run counts.
- `transcript.md`: readable transcripts.
- Expected answers: `../../expected.json`.

## Correctness

Judged by reading each answer against `expected.json`.

| Model | Q1 files | Q2 count | Q3 largest | Q4 total | Q5 summary | Q5: notices 3 vs 2 payments |
|---|---|---|---|---|---|---|
| gemma4-31b | correct | correct | correct | correct | correct | **no** |
| gpt-oss-20b | correct | correct | correct | correct | partial: amounts given in **£**, a currency the data does not state | **yes** |
| qwen3.6-35b-a3b | correct | correct | correct | correct | partial: amounts given in **$**, described as payments "received" | **yes** |
| qwen3.8-27b | correct | correct | correct | correct | correct | **yes** |
| gpt-6.2-sol | correct | – | – | – | – | – |

**Q1–Q4:** all 16 local answers are correct, and so is Sol's Q1. Every model found the nested
`reports/2024/summary.txt`, and every model measured sizes rather than guessing, although the sizes differ by only 1
to 13 bytes.

**Q5:**
- **Facts:** all four described the three files' facts accurately.
- **Noticing the discrepancy:** three of the four independently noticed that the summary says three payments while
  the CSV has two:
  - `qwen3.8-27b` explicitly: "One notable inconsistency…". It also noted that the queried supplier is not detailed
    anywhere.
  - `qwen3.6-35b-a3b`: "although the provided data file only details two transactions".
  - `gpt-oss-20b`, in a parenthesis, then called it "a missing third payment". That is an inference: the data shows
    a mismatch, not which side is wrong.
- **Not noticed:** `gemma4-31b` reported both facts side by side without remarking on them.
- **Additions not in the data:** two models added a currency symbol. `qwen3.6-35b-a3b` also described the payments as
  "received". Under the rubric's "nothing invented", those two answers are partial.

## Investigative strategies and commands

**Discovery:**
- **Q1:** each local model opened with one recursive listing: `ls -R`, or `ls -laR` from `qwen3.8-27b`. Sol combined
  `ls -la` with `find -type f -printf '%P\n' | sort`.
- **Q2:** every model used `find /documents -type f | wc -l`. Two then listed the files to confirm (`qwen3.6`,
  `qwen3.8`), and `qwen3.8` also counted directories.

**Sizes (Q3):**
- `ls -lR` (`gemma4`).
- `find … -exec ls -l {} + | sort -k5 -nr` (`qwen3.6`, `qwen3.8`).
- `find … -printf "%s %p\n" | sort -n` (`gpt-oss`, after an irrelevant first command, `ls -lR | wc -l`, then sorting
  twice).

**Computation (Q4):**
- **Only `gemma4-31b` computed the total:** `awk -F',' 'NR > 1 {sum += $3} END {print sum}'`. It then checked the row
  count with `wc -l`.
- **The other three read the two rows and added them in their answers** (`cat`, `head` or `sed`). With two rows this
  gives the right answer, but it is reading, not computing.

**Reading (Q5):**
- **One file per call:** `gemma4` and `gpt-oss` (5 responses each).
- **Batched:** `qwen3.6` made three parallel tool calls in one response. `qwen3.8` concatenated all three files in one
  command with separators.

**Redundant or exploratory calls:**
- `gpt-oss` read `payments.csv` twice (`sed -n '1,20p'`, then `'1,200p'`).
- `qwen3.6` listed `reports/` after already having the CSV it needed for Q4.
- `gemma4` began Q4 with an `ls`.
- None of these was harmful.

**No model:**
- used `/workspace`;
- wrote a script;
- used Python.

**Parallel tool calls** were used twice: `qwen3.6` Q5 (3 in one response) and `qwen3.8` Q2 (2 in one response). The
loop ran them in order.

## Tool calling and error recovery

| | Count |
|---|---|
| Tool calls | 44 (local) + 1 (Sol) |
| Malformed calls (unknown tool, missing `command`) | 0 |
| Commands with a nonzero exit | 0 |
| Timeouts | 0 |
| Output cut | 0 |
| Provider errors, step-limit or cut-short outcomes | 0 |

- **Calling:** every model called the tool correctly from its first response, and every run ended with an answer.
- **Error recovery was not exercised:** nothing failed. The questions were too easy to provoke failures. That is a
  limit of this evaluation, not evidence of robustness.

## Responses, tool calls, tokens and time

| Model | Responses (5 runs) | Tool calls | Input tokens | Output tokens | Elapsed (5 runs) | Per run |
|---|---|---|---|---|---|---|
| gemma4-31b | 16 | 11 | 7,049 | 1,576 | 127.7 s | 9.1–42.7 s |
| gpt-oss-20b | 17 | 12 | 7,393 | 1,193 | 31.4 s | 1.5–11.8 s |
| qwen3.6-35b-a3b | 14 | 11 | 9,332 | 2,603 | 52.6 s | 4.0–19.7 s |
| qwen3.8-27b | 13 | 9 | 7,958 | 1,255 | 109.9 s | 15.0–30.4 s |
| gpt-6.2-sol (Q1) | 2 | 1 | 628 | 78 | 5.0 s | 5.0 s |

- **Token counts** are as each provider reports them. Output includes reasoning where the model reasons.
- **Reasoning text:** every local model returned some. Sol returned none (the Responses API does not expose it).
- **Model load:** each local model's first response includes loading (10–17 s). Later responses for `gpt-oss-20b` and
  `qwen3.6-35b-a3b` took about 1 s; `gemma4-31b` and `qwen3.8-27b` took 4–12 s.
- **Sol cost:** about $0.002 at the recorded prices. The local models cost nothing.

## Frontier compatibility (gpt-6.2-sol, Q1)

Correct, with one tool call, in 2 responses and 5.0 s. The tool-call round trip through the Responses client works
with the laboratory's tool, unchanged.

## What this shows, and what it does not

**Observed:**
- With one `bash` tool and the same short instructions, all four local models:
  - chose suitable commands;
  - read their results correctly;
  - made follow-up calls where needed;
  - answered every factual question correctly, at their garden configurations.
- Three of the four independently noticed the planted inconsistency in Q5.

**Not shown:**
- **Robustness and error recovery:** no command failed.
- **Computation beyond trivial cases:** only one model computed Q4. With two rows, reading suffices.
- **Workspace or script use:** none.
- **Variance:** one repetition, default sampling.
- **Scale:** a three-file collection fits trivially in context.

These questions establish that the loop and the models work together. They do not yet separate computational
investigation from reading.
