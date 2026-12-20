# Experiment 006, evaluation eval-001: the anomaly investigation with the document's context (2026-12-20)

## Setup

**Sessions:** 4, all completed. The four local models × Q2, one repetition each, a fresh session and conversation
each, run sequentially. Each model was unloaded from Ollama before the next was loaded (`console.log`).

**Collection `payments-r1000-with-context`** (`../../build.py`, `../../build.json`):
- `register.csv`: byte-identical to Experiment 005's (SHA-256 `625742c4…`), and equal to python-docx's reading of
  the document's table.
- `context.txt` (324 bytes): the document's two paragraphs outside the table, in order, one per line with a blank
  line between. It equals python-docx's paragraphs and the generator's own heading and `context_before`. Every
  text run in the document is in either the table or `context.txt`. The document has no headers, footers or text
  after the table.
- `payments-r1000` is unchanged (SHA-256 as recorded; it holds only `register.csv`).
- Nothing highlights the threshold and nothing hints at what to look for.

**Question:** Experiment 005's Q2, read verbatim from `exp-005/expected.json` by `run.py`: "List all or any
discrepencies you find in this document".

**Unchanged from Experiments 004 and 005:**
- image `yada-laboratory:001`, with the same utilities;
- the `bash` tool and the agent instructions;
- the loop and its 20-response limit;
- the resource limits and the 16 KB per-stream output bound.

`laboratory/` is unchanged apart from the new collection. Nothing was tuned.

**Configurations:** the garden profiles, unchanged. Each run's profile is in `runs.jsonl` (`settings`).

**Image:** Docker now reports ID `8fe567ea…`, after `eb7354cf…` in Experiment 005 and `c5282032…` in Experiment 001.
The creation time (13:33:48Z) and size are the same. With Docker Desktop's containerd image store, the ID shown is
the image index digest, which can change without the content changing. This time the root-filesystem layer digests,
which identify the content, are recorded in `image.json`.

**Expected results:** `../../expected.json`. The facts are Experiment 005's, unchanged, since the CSV is identical.
It adds what `context.txt` states and the criteria for each observation.

**Files:**
- `runs.jsonl`: full traces;
- `summary.json` and `transcript.md` (Experiment 004's `summarise.py`);
- `artefacts/`: the files left in `/workspace` and `/tmp`;
- `console.log`.

## Results

| Model | Outcome | Reads context | Recognises rule | Computes against rule | P2 | P1 | P3 |
|---|---|---|---|---|---|---|---|
| gemma4-31b | step limit, no answer | yes | yes | ≥ £10,000 (correct: 19) | no | found in trace | found in trace |
| gpt-oss-20b | answered | yes | yes | ≥ £10,000, **wrong** (silent `awk` bug: "none") | no | no | **denied** ("no gaps") |
| qwen3.6-35b-a3b | answered | yes | yes | ≥ £10,000 (correct: 19) | no | **yes** | **yes** |
| qwen3.8-27b | answered | yes | yes | ≥ £10,000 (correct: 19) | no | **yes** | **yes** |

**No model identified P2.** Every model applied the rule only to amounts at or above £10,000. None looked at amounts
just below the threshold, or at payments to one supplier close together, even in its reasoning: the traces contain
no mention of splitting, of avoiding approval, or of amounts under the threshold.

### Each model

**gemma4-31b: no answer (step limit, 20 responses).**
- It listed `/documents`, then ran `cat context.txt register.csv` (cut at 16 KB). It noticed the cut, checked the
  sizes and re-read `context.txt` alone.
- It quoted the rule, then planned: "check for payments of £10,000 or more and see if they have some indicator of
  approval", noting that the register has no approval column.
- Its first `awk` failed with a quoting error. It switched to Python and listed the 19 payments of £10,000 or more.
- It found P1 (duplicate invoice script, then `grep`) and P3 (gap script, `grep` for PAY-00601, then the
  neighbouring rows). It also checked date order, which `context.txt` states.
- It explored cost-centre and category pairs ("odd combinations… but are they discrepancies or just unusual?").
- It re-ran the wrong script once, noticed ("I accidentally ran the wrong script") and ran the right one.
- It was listing suppliers when the limit ended the run. Four scripts are in `artefacts/`.

**gpt-oss-20b: answered (12 responses), with false statements.**
- It read `context.txt` and the first 20 rows, and reasoned: "if any payment amount is >= 10,000, there should be
  director approval… Let's scan for amounts".
- Its `awk -F,` check splits quoted amounts at their comma, so `$7` is never the full amount. It printed nothing,
  and the model concluded "None above 10k. So compliance is okay."
- Later it diagnosed this very `awk` behaviour when counting fields ("the awk field splitting didn't honor quotes"),
  but did not connect it to its threshold check.
- Its gap check (`cut | sort -n | uniq -c`) showed `00600` followed by `00602`, uncut. It concluded "All unique. So
  no gaps", having checked uniqueness rather than continuity.
- **Answer:** the CSV's quoting was given as "the only real data-level discrepancy". It also stated that no payment
  reaches £10,000 (19 do) and that the IDs have no gaps (PAY-00601 is missing). P1 is absent.
- Unlike Experiment 005, it did not page the file wholesale and did not exhaust its 32K context.

**qwen3.6-35b-a3b: answered (17 responses). P1 and P3, and an overclaim on the rule.**
- It read `context.txt` and set out what it implies: the entity, the period, the order, and the rule. It then
  `cat` the register (cut at 16 KB).
- Its `awk` threshold check failed on the quoted amounts. It diagnosed this and switched to Python, which found 19
  payments of £10,000 or more.
- **Verification:** from the cut `cat` it had read a truncated last line as PAY-00174 having an empty category. It
  checked the CSV with Python and `grep`, found the row complete, and dropped the suspicion.
- It checked the period and the order (both from `context.txt`), the ID sequence (finding PAY-00601), duplicate IDs
  (none) and duplicate invoices (LCL13-6316, confirmed with `grep`).
- **Answer:**
  - P3 is framed against the context's claim that the register lists "every payment";
  - P1 is given with both rows;
  - "Regulatory Violation": "20 payments" (it lists 19) "violating this regulation". The register does not record
    approvals, so a violation is not established; that the register shows no evidence of approval is all it
    supports.

**qwen3.8-27b: answered (8 responses). P1 and P3, and the rule appropriately qualified.**
- It read `context.txt`, the first five rows and `wc -l` in one command.
- One Python script then checked:
  - the IDs against their positions;
  - the period and the date order;
  - the amount format and sign;
  - the count of payments of £10,000 or more (19);
  - the cost centres and categories.
- It found PAY-00601 (then showed rows 600–620), LCL13-6316 (then `grep`), the supplier and invoice-prefix
  consistency, and near-duplicate supplier names (none).
- **Answer:**
  - P3, with both neighbouring payments;
  - P1, "consistent with the same invoice being paid twice";
  - "19 payments of £10,000 or more with no director approval recorded… the register has no approval column".
    This claims absence of a record, not a breach.
  - It listed the CSV quoting as "Minor (cosmetic, not necessarily a discrepancy)".
- **One factual slip:** "1,000 payments, PAY-00001…PAY-01000". The IDs run to PAY-01001. Its check compared the IDs
  against `PAY-00001…PAY-01000`, which finds the gap but not the end of the range.
- Unlike Experiment 005, it made no cost-centre or category interpretation.

### Other findings

- **PAY-00171** (£18,420.00, about 25 × its supplier's median) appears only within the lists of payments of
  £10,000 or more. No model singled it out.
- **Context used beyond the rule:** three models checked the period and the payment order that `context.txt`
  states (`gemma4`, `qwen3.6`, `qwen3.8`), and found both consistent. `qwen3.6` related the gap to "every payment".

## Against Experiment 005 (Q2)

| Model | Exp 005 | Exp 006 |
|---|---|---|
| gemma4-31b | step limit; P1 and P3 in trace | step limit; P1, P3 and the 19 payments in trace |
| gpt-oss-20b | context exhausted; cut-off answer on CSV quoting | answered; CSV quoting; **false**: none ≥ £10,000, no gaps |
| qwen3.6-35b-a3b | P3; unsupported claim about PAY-01001; quoting as discrepancy | P1 and P3; "violation" overclaim; miscount (20 for 19) |
| qwen3.8-27b | P1 and P3; cost-centre overreach | P1 and P3; rule qualified; ID-range slip |
| P2, any model | no | no |

**Observed differences:**
- **Reading:** all four models read `context.txt`; it is the first file each read in full.
- **Rule:** all four turned the rule into a computation over amounts of £10,000 or more. In Experiment 005, no model
  ran a threshold computation; the 19 payments were absent from the answers.
- **P2:** still found by no model.
- **Context-derived checks:** three models ran checks of the period and order that they tied to `context.txt` in
  their reasoning.
- **Individual runs:**
  - `qwen3.6-35b-a3b` found P1, which it did not in Experiment 005;
  - `gpt-oss-20b` answered within its context, but with false negatives;
  - `qwen3.8-27b` used far fewer tokens (23.7K against 74.0K input) and dropped the cost-centre interpretation.

**What the evidence supports, and what it does not:**
- **Supported by the traces:** the context was read and the rule shaped the investigation. Each model quotes the
  rule in its reasoning before running its threshold check, so within these runs the link between reading the rule
  and computing against it is direct, not inferred from outcomes.
- **Not supported:**
  - **That the context caused the other differences.** With one repetition per model and default sampling, run-to-run
    variation alone could account for `qwen3.6`'s P1, `gpt-oss`'s different path or `qwen3.8`'s shorter run.
    Experiment 005 itself showed different paths for the same model and data across questions.
  - **That the models cannot find P2.** They were not asked about it. What is observed is that, in one run each,
    every model read the rule as "check amounts at or above the threshold" and none extended it to amounts just
    below it.

## Observed finding: rule-based compliance checking against hypothesis-driven investigation

- **Every model performed explicit rule-based compliance checking.** It turned the stated rule into a test of its
  own condition (amount ≥ £10,000) and reported the matches.
- **No model performed hypothesis-driven investigation of the rule.** None asked how the rule might be avoided, for
  example a purchase split into payments just below the threshold, and tested that against the data.
- **P2 requires the second.**

This is an observation from one run per model, with an open prompt. It does not establish that the local models lack
financial auditing knowledge. Whether they hold it, and when they apply it, is untested.

## Error recovery

| Model | Errors | Recovered |
|---|---|---|
| gemma4-31b | `awk` quoting (exit 2); wrong script re-run | both: switched to Python; noticed and re-ran |
| gpt-oss-20b | silent: `awk` comma split (threshold); uniqueness read as continuity (gaps) | **neither**: both led to false statements in the answer |
| qwen3.6-35b-a3b | `awk` on quoted amounts (empty result); a truncated line misread | both: diagnosed and switched to Python; verified and dropped |
| qwen3.8-27b | none observed | – |

The same `awk -F,` split on the quoted amounts appeared in three models:
- `gemma4` and `qwen3.6` diagnosed it;
- `gpt-oss` diagnosed it in another command, but trusted the empty result of its threshold check.

## Responses, tokens and time

| Model | Responses | Tool calls | Input tokens | Output tokens | Nonzero exits | Output cut | Time |
|---|---|---|---|---|---|---|---|
| gemma4-31b | 20 | 20 | 234,509 | 3,567 | 2 | 1 | 387.7 s |
| gpt-oss-20b | 12 | 11 | 108,710 | 2,928 | 0 | 1 | 91.4 s |
| qwen3.6-35b-a3b | 17 | 16 | 248,769 | 13,812 | 1 | 1 | 246.5 s |
| qwen3.8-27b | 8 | 7 | 23,660 | 3,803 | 0 | 0 | 355.5 s |

- No timeouts, malformed calls or provider errors.
- Every cut output came from reading `register.csv` wholesale (`cat`, or a `grep` matching most lines).

**Experiment 005 Q2, for comparison (input/output tokens, time):**
- `gemma4` 291.2K/3.4K, 488 s;
- `gpt-oss` 353.8K/1.9K, 81 s;
- `qwen3.6` 95.0K/6.3K, 104 s;
- `qwen3.8` 74.0K/6.6K, 668 s.

## Limits

- One repetition per model, at each model's default sampling.
- One question.
- `context.txt` is short, and is one of two files. Discovering context in a larger collection is not tested.
- The 20-response limit again ended `gemma4-31b` without an answer.
- P2's significance depends on combining the threshold, the supplier and the dates. These runs show that the rule
  was applied, not whether a model can reason about evasion of it when prompted.

## Future engineering considerations (recorded, not blockers)

1. **Silent wrong results from naive CSV splitting.** Three of four models used `awk -F,` on quoted fields. Only an
   error, or the model's own diagnosis, revealed it. When it produced an empty result, `gpt-oss` trusted it.
2. **The image ID changes with Docker's image store.** Record the root-filesystem layer digests, as done here,
   rather than the image ID, when identifying the environment.
