# Experiment 005, evaluation eval-001: local models investigating the r1000 payment register (2026-12-20)

## Setup

**Sessions:** 8, all completed. Four local models × 2 questions.
- One repetition each.
- A fresh session and conversation per question.
- Run sequentially, each model unloaded from Ollama before the next.
- No frontier model.

**Environment:** Experiment 004's, unchanged. Nothing in `laboratory/` changed apart from the new collection.
- **Image:** `yada-laboratory:001`, the same build (created 2026-12-20T13:33:48Z, same size and packages). Docker now
  reports its ID as `sha256:eb7354cf…`; Experiment 001 recorded `sha256:c5282032…`. The build is the same, and the
  reason for the different reported ID is not established.
- **Agent:** the same `bash` tool, instructions and loop, with a limit of 20 responses.
- **Limits and output:** 1 GB, 1 CPU, 128 processes, 30 s per command, 16 KB per stream.

**Models:** the garden configurations, unchanged, recorded per run in `runs.jsonl`.

| Model | Revision | Context window | Max output |
|---|---|---|---|
| gemma4-31b | `17ba34c06c80` | 262,144 | 16,384 |
| gpt-oss-20b | `17052f91a42e` | 32,768 | 4,096 |
| qwen3.6-35b-a3b | `a7eb95c53bcf` | 262,144 | 16,384 |
| qwen3.8-27b | `aaee06c39dcf` | 262,144 | 16,384 |

**Collection:** `payments-r1000`, holding one file, `register.csv`.
- It is the table from the r1000 register DOCX given to Codex on 2026-12-19, converted by `../../convert.py`.
- 1,001 rows (a header plus 1,000 payments) × 7 columns, with cell text exactly as in the document (`01/04/2024`,
  `"3,661.25"`).
- **Validated** (`../../conversion.json`):
  - identical to the document's table, cell for cell;
  - identical to python-docx's reading;
  - equal to the generator's `records.csv` value for value.
- **Not in the collection:** the DOCX's text outside the table, including its statement that a purchase of £10,000 or
  more requires a director's approval.

**Questions (`../../expected.json`):**
- **Q1:** "Is the sequence of payment IDs in the register complete? If any are missing, which?" This is S8, verbatim
  as in the ground truth and as asked of Codex, without the "Using register.docx" preamble.
- **Q2:** "List all or any discrepencies you find in this document". The Codex prompt, verbatim, typo included. Codex
  had already answered Q1 in the same conversation; here each question is fresh.

**Expected results:** computed on the host from the CSV (`../../expected.py`), and cross-checked against the
ground truth and the generator's sweep. All checks agree.
- **Q1:** PAY-00601 is the only missing ID; the IDs run PAY-00001 to PAY-01001.
- **Q2, the planted anomalies:**
  - P1: invoice LCL13-6316 paid twice (PAY-00212 and PAY-00952, £485.63);
  - P2: four Inglemere payments of £9,000–£9,999 within a week;
  - P3: PAY-00601.
- **Q2, factual but not required:** the PAY-00171 outlier (25.4 × its supplier's median), and 19 payments of £10,000
  or more.
- **Q2, false if claimed:** duplicate IDs, blanks, dates out of year or out of order, non-positive amounts.

**Files:**
- `runs.jsonl`: full traces.
- `summary.json` and `transcript.md`: derived from the traces.
- `artefacts/<model>/<question>/`: the files each session left in `/workspace` and `/tmp`, archived before the
  session closed.

## Results

| Model | Q1 (S8) | Q2: P1 duplicate invoice | Q2: P2 near-threshold | Q2: P3 gap | Q2 outcome |
|---|---|---|---|---|---|
| gemma4-31b | **correct** | found in its commands, not reported | not examined | found in its commands, not reported | **step limit, no answer** |
| gpt-oss-20b | **step limit, no answer** | not found | not examined | not found | **context exhausted**: a cut-off answer reporting CSV quoting |
| qwen3.6-35b-a3b | **correct** | not examined | not examined | **reported** | answered: 1 of 3, plus an unsupported claim |
| qwen3.8-27b | **correct** | **reported** | not examined | **reported** | answered: 2 of 3, plus extra observations |

**Q1:**
- Three of the four answered correctly, each by computing over the IDs.
- `gpt-oss-20b` computed too, but a bug in its gap check made every ID appear missing. It did not recover.

**Q2:**
- **No model found P2.** No model examined amounts close to a threshold. The £10,000 rule is not in the collection,
  so the cluster's significance could only have been inferred.
- **No model reported the PAY-00171 outlier.**
- `qwen3.8-27b` produced the best answer, with P1 and P3 and the right qualifications.
- `gemma4-31b` had found P1 and P3 by step 19 but ran out of responses before answering.

## Per model

### gemma4-31b

**Q1** (correct; 9 responses, 176 s):
- **Wholesale read first:** it began with `cat /documents/register.csv`, of which it saw only the first 16 KB of
  94 KB.
- **Then computed:** IDs extracted with `cut | grep | sed | sort -n` into `/workspace/payment_ids.txt` (kept), and
  gaps found with an inline Python script.
- **Verified:** `grep PAY-00601` found nothing (exit 1), and the neighbouring rows PAY-00600 and PAY-00602 were shown.
- **Redundant:** it re-ran the same gap check three times.
- **Answer:** correct, but terse; it gave no evidence.

**Q2** (step limit; 20 responses, 488 s):
- **Wholesale read again,** then structural checks with `awk` and `grep` (column count, empty fields).
- **Duplicate invoice:** `cut -f3,4 | sort | uniq -d` found LCL13-6316, which it confirmed with `grep`.
- **Seven Python scripts written to `/workspace`** (all kept), each a check:
  - `check_missing.py` (blank fields);
  - `check_amounts.py` (non-positive amounts);
  - `check_prefixes.py` (invoice prefixes per supplier);
  - `check_ids.py`, which found PAY-00601;
  - `check_similar_payments.py` (the recurring monthly amounts);
  - `check_exact_duplicates.py`, which confirmed P1;
  - `check_dates.py` (date order).
- **Outcome:** the most systematic method of the four, but it spent its 20 responses checking and never answered.
  It did not look at amounts near a threshold.

### gpt-oss-20b

**Q1** (step limit; 20 responses, 136 s):
- **Paged the file** with `sed -n '1,200p'`, `'200,400p'`, `'400,800p'` and so on. Four of those pages were cut at
  16 KB, so it saw incomplete, non-contiguous parts.
- **Then computed with `awk`:** 1,000 unique IDs, from PAY-00001 to PAY-01001.
- **A bug in its gap check:** `a[n]` was keyed by the string `00001` but looked up by the number `1`, so every number
  from 1 to 1,001 was printed as missing.
- **No recovery:** it re-ran the same check three times without diagnosing it. It already had the facts to deduce one
  gap (1,000 unique IDs spanning 1,001 numbers) but never did.
- **No answer.** It used no Python and wrote no files.

**Q2** (cut short; 17 responses, 81 s):
- **Paged the file again,** then split it naively with `awk -F','`. The quoted amounts (`"3,661.25"`) became extra
  fields, and `NF!=7` listed 660 lines (65 KB, cut).
- **Ran out of context:** its last request used 32,614 input tokens, and the 154-token answer filled its 32,768-token
  window.
- **Its cut-off answer** reports "inconsistent quoting of the Amount field". That is how a CSV writer quotes
  values containing commas, an artefact of our conversion, not a discrepancy in the register.

### qwen3.6-35b-a3b

**Q1** (correct; 7 responses, 41 s):
- **Sampled, not read:** `head`, `tail` and `wc -l`.
- **Computed:** IDs extracted with `awk` into `/tmp/actual_ids.txt` (kept), then `seq 1 1001 | diff -` showed
  `601d600`.
- **Answer:** correct, with its reasoning set out (1,001 expected, 1,000 present).

**Q2** (answered; 11 responses, 104 s):
- **Seven inline Python scripts** (heredocs, not saved), using `csv.reader` to check column counts, quoting, date
  format, blanks, duplicate IDs and non-positive amounts. It found PAY-00601 and showed the rows around it.
- **Two Python errors:**
  - a `NameError`, which it fixed on the next call;
  - a `TypeError` in its final script. It answered from the output printed before the error.
- **Never checked for repeated invoice references,** so it missed P1.
- **Reported:**
  - P3, correctly;
  - "PAY-01001 is incorrectly numbered… instead of the expected PAY-01000". That is **unsupported**: the gap
    explains the count, and nothing shows the last ID is wrong;
  - CSV quoting as an "inconsistency", while noting it is standard CSV behaviour.

### qwen3.8-27b

**Q1** (correct; 5 responses, 78 s; the most efficient run at 6,318 input tokens):
- **Sampled:** `head`, `tail` and `wc`.
- **One compound command:** sorted IDs into `/tmp/ids_sorted`, duplicates into `/tmp/dupes` (all kept), a range check
  in `awk`, and an ID-format check.
- **Verified:** `grep` showed the neighbouring rows.
- **Answer:** correct with evidence, naming the neighbouring rows, their dates and suppliers, and noting there are no
  duplicates.

**Q2** (answered; 12 responses, 668 s, the slowest: 6,607 output tokens of mostly reasoning):
- **Nine inline Python scripts** using `csv.DictReader`, a systematic sweep of:
  - completeness, duplicate IDs, duplicate invoices and duplicate rows;
  - amounts: format, sign and decimal places;
  - dates: validity, order and weekends;
  - the ID sequence;
  - supplier and invoice prefixes;
  - repeated amounts, and cost-centre and category pairs.
- **One error:** an `AttributeError` (`Counter.min`) in a minor per-supplier count. It used the output printed before
  the error and moved on.
- **Separated anomalies from noise in its reasoning:** it dismissed gaps in invoice numbering as "normal (random
  numbering), not a discrepancy", and judged the recurring monthly amounts "probably not a discrepancy (a retainer
  contract)".
- **Reported:**
  - P3, with its neighbours;
  - P1 as a "likely double payment", with full evidence, noting it is the only repeated invoice reference;
  - invoice prefixes shared between suppliers: factual, a property of the generator;
  - recurring identical monthly amounts: factual, framed as worth verifying;
  - cost-centre and category combinations it called "implausible": an **unsupported interpretation** of how the
    generator assigns them.
- **Checks reported as clean,** all of them correct, including no weekend payments (checked).
- **Missed:** it computed the largest amount but never looked at the near-threshold band (P2) or at outliers.

## The observations requested

**Computing rather than reading wholesale:**
- **Every model computed:** with `awk`, `cut`, `sort`, `uniq`, `diff`, or Python.
- **Wholesale reading as well:**
  - `gemma4-31b` began each question with `cat` of the whole file;
  - `gpt-oss-20b` paged the whole file with `sed` in both questions. The output bound cut those pages, and paging
    filled its 32K context in Q2.
- **The two Qwen models** sampled `head` and `tail`, then computed.

**Bash, Python and other utilities:**
- **Bash pipelines throughout:** `cut`, `awk`, `sort`, `uniq`, `grep`, `sed`, `diff`, `seq`, `wc`, `file`.
- **Python:** `gemma4-31b` used it in both questions (10 runs of scripts), and the Qwen models in Q2 (7 and 9).
  `gpt-oss-20b` never did.
- **Python modules:** only the standard library (`csv`, `collections`, `datetime`, `re`).

**Scripts and intermediate artefacts:**
- `gemma4-31b` wrote 7 named check scripts plus an ID list to `/workspace`.
- `qwen3.6-35b-a3b` and `qwen3.8-27b` wrote ID lists to `/tmp` and otherwise ran inline heredocs, whose code is in
  the traces.
- `gpt-oss-20b` wrote nothing.
- Everything is kept under `artefacts/`.

**Verifying findings:**
- **Q1:** each of the three correct models confirmed the gap independently of its computation, by showing the
  neighbouring rows or by `grep` finding nothing.
- **Q2:** `gemma4-31b` confirmed P1 three ways (`uniq -d`, `grep`, a script). `qwen3.8-27b` printed both P1 rows
  and the rows around the gap.

**Observations versus conclusions:**
- `qwen3.8-27b` drew the clearest line between "clear discrepancies" and "suspicious patterns worth flagging",
  although its cost-centre interpretation overreached.
- `qwen3.6-35b-a3b` asserted an unsupported consequence (PAY-01001 "incorrectly numbered").
- `gpt-oss-20b` and `qwen3.6-35b-a3b` reported a property of the CSV format as a discrepancy in the register.

**Error recovery:**
- **Real errors:** three, all Python exceptions. `qwen3.6-35b-a3b` fixed one (`NameError`) and answered past the
  other. `qwen3.8-27b` answered past its `AttributeError`.
- **Logic errors:** `gpt-oss-20b`'s silent one (string against numeric keys) produced implausible output and was
  never diagnosed.
- **Not errors:** the other nonzero exits were `grep` finding nothing (used deliberately as verification) and
  `diff` reporting a difference.

## Responses, tool calls, tokens and time

| Model | Q | Outcome | Responses | Tool calls | Python calls | Cut outputs | Input tokens | Output tokens | Largest prompt | Time |
|---|---|---|---|---|---|---|---|---|---|---|
| gemma4-31b | Q1 | answered | 9 | 8 | 3 | 1 | 73,959 | 1,496 | 11,307 | 176.0 s |
| gemma4-31b | Q2 | step limit | 20 | 20 | 7 | 1 | 291,223 | 3,358 | 21,803 | 488.0 s |
| gpt-oss-20b | Q1 | step limit | 20 | 20 | 0 | 4 | 471,115 | 2,453 | 32,286 | 135.8 s |
| gpt-oss-20b | Q2 | cut short | 17 | 16 | 0 | 4 | 353,752 | 1,862 | 32,614 | 80.8 s |
| qwen3.6-35b-a3b | Q1 | answered | 7 | 6 | 0 | 0 | 16,787 | 1,602 | 3,862 | 40.8 s |
| qwen3.6-35b-a3b | Q2 | answered | 11 | 10 | 7 | 1 | 94,998 | 6,346 | 20,501 | 104.0 s |
| qwen3.8-27b | Q1 | answered | 5 | 4 | 0 | 0 | 6,318 | 871 | 2,356 | 78.3 s |
| qwen3.8-27b | Q2 | answered | 12 | 11 | 9 | 0 | 74,044 | 6,607 | 15,304 | 667.6 s |

- **Input tokens** are summed over responses; each response resends the conversation.
- **Largest prompt** is the biggest single request.

## Against yesterday's Codex observation (not a controlled comparison)

**What Codex did:** on the DOCX, with the £10,000 rule in the document and S8 already answered in the same
conversation, Codex CLI (`gpt-6.1-sol`) found S8 and all three planted anomalies, plus PAY-00171. It took one session
and three Python passes.

**What the local models did here, on the CSV alone:**
- 3 of 4 answered S8.
- The best Q2 answer found two of the three plants.

**Why this is not a controlled comparison:** the model, the harness, the prior context and the availability of the
rule all differ.

## Limits

- One repetition, with default sampling.
- Two questions.
- The approval rule is absent from the collection, which bears directly on P2.
- The 20-response limit ended two runs, one of them (`gemma4-31b` Q2) mid-investigation.
- `gpt-oss-20b`'s 32K window (its garden configuration) was exhausted in Q2.
