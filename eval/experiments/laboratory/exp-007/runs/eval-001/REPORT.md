# Experiment 007, evaluation eval-001: an explicit planning stage, against a baseline in the same sitting (2026-12-21)

## Setup

**Sessions:** 8, all completed: four local models × two conditions, Q2, one repetition each.
- Each session has a fresh container and conversation.
- Per model, the baseline ran first, then planning, with the model loaded between them.
- Each model was unloaded before the next. The order was `gemma4-31b`, `gpt-oss-20b`, `qwen3.6-35b-a3b`,
  `qwen3.8-27b`.

**Conditions** (`../../run.py`, `laboratory/agent.py`):
- **Baseline:** `investigate()` exactly as in Experiment 006.
- **Planning:** the conversation runs as follows.
  1. The system instructions (unchanged).
  2. The question (unchanged).
  3. `Read the user's question. How would you go about investigating it?`, with **no tool offered**.
  4. The model's reply is kept in the conversation.
  5. `Now carry out the investigation.`
  6. The unchanged loop runs, with `bash` and its full 20-response limit.

  There is no plan validation, checklist or replanning.

**The same as Experiment 006:**
- collection `payments-r1000-with-context` (SHA-256 of both files unchanged);
- the Q2 question, read verbatim from `exp-005/expected.json`;
- the garden profiles;
- image `yada-laboratory:001` (layers in `image.json`; Ollama version in `ollama-version.txt`);
- the `bash` tool, the system instructions, the limits and the output policy.

**Harness change:** the only change is the optional planning in `laboratory/agent.py`. Without the two prompts, the
path is Experiment 006's. 65 laboratory tests pass, including four new tests of the planning path.

**Files:**
- `runs.jsonl`: full traces, each with `condition`, `prompts` and `plan`;
- `summary.json`: planning, investigation and combined metrics;
- `plans.md`: every plan and its reasoning, unmodified;
- `transcript.md`;
- `artefacts/<condition>/<profile>/Q2/`;
- `console.log`.

**Expected results:** `../../expected.json`, which points to `exp-006/expected.json`, unchanged.

## Harness and model interaction issues (stated before the results)

All eight runs are kept exactly as observed. None was rerun, and no model output was modified. The two issues
below are separate: they occurred in different phases, with different mechanisms. Both involve `gpt-oss-20b`.

**Issue 1: an unexpected tool call at the planning stage (`gpt-oss-20b`, planning).**
- **What happened:**
  - No tool was offered for the planning call. The model's reasoning ends "Let's list files."
  - Ollama returned a response with empty text and stop `tool_calls`: it parsed a tool call although the request
    offered no tools.
- **Harness behaviour:**
  - The planning step records text, reasoning, stop reason, tokens and time, but **not tool calls**, so the call
    and its arguments were discarded from the record.
  - The conversation went on with the call unanswered, followed by `Now carry out the investigation.`
- **Consequence:** this run has no plan. The proposal assumed a reply with no tool offered could only be a plan; for
  this model that did not hold.

**Issue 2: a malformed tool call during investigation (`gpt-oss-20b`, baseline).**
- **What happened:** at response 9 the model wrote a tool call whose JSON had a stray `]`. Ollama returned error 500
  ("error parsing tool call", with the raw text).
- **Harness behaviour:**
  - The client raised a model error, and the loop ended the run with outcome `error: …`, as it handles any model
    error.
  - The raw text is kept in the outcome. The model was never told of the error.
- **Consequence:** the baseline ended after 9 responses, without an answer.

**For future experiments, recorded and not applied here:** model output should not be silently discarded. Tool calls
returned at any stage, and malformed calls, should be recorded in full. What the harness does with them is a design
decision for a later experiment. The harness was not changed retrospectively.

## Plans

Full text in `plans.md`.

| Model | Plan (summary of the text, not a judgement) | Tokens out | Time |
|---|---|---|---|
| gemma4-31b | four generic steps: list the files; read them; cross-reference dates, names, statements and figures across documents; compile discrepancies | 328 | 23.8 s |
| gpt-oss-20b | none (see issue 1) | 176 | 3.2 s |
| qwen3.6-35b-a3b | list `/documents`, then inspect the files; ends with `ls -lR /documents/` written as text and "I'll execute a command… now" | 1,082 | 15.1 s |
| qwen3.8-27b | `ls -la /documents/`, then `cat /documents/*`, written as text; "Let me run these commands now." | 140 | 10.1 s |

No plan mentions amounts, thresholds, approvals, suppliers or splitting. Each was written before the model had seen
any file, so it could not know the register's columns or the £10,000 rule.

## Results

| Model | Condition | Outcome | P1 | P2 | P3 | Rule (≥ £10,000) |
|---|---|---|---|---|---|---|
| gemma4-31b | baseline | step limit, no answer | in trace | no | in trace | computed in trace |
| gemma4-31b | planning | step limit, no answer | in trace | no | in trace | computed in trace |
| gpt-oss-20b | baseline | error at response 9 | no | no | no | not reached |
| gpt-oss-20b | planning | step limit, no answer | in trace | no | in trace | computed (comma-split `awk`) |
| qwen3.6-35b-a3b | baseline | answered | no | no | **yes** | 19, called "non-compliant" |
| qwen3.6-35b-a3b | planning | answered | no | no | **yes** | 19, called "compliance violations" |
| qwen3.8-27b | baseline | answered | **yes** | **yes** | **yes** | 19, "no evidence of director approval" |
| qwen3.8-27b | planning | answered | **yes** | no | **yes** | 19, "no director-approval record" |

**P2, the only instance:** the `qwen3.8-27b` baseline.
- At response 10 its reasoning reads "Check for split payments to the same supplier on the same date". Its command
  is headed "possible split to stay under 10k" and also lists every payment from £9,000 to £10,000.
- It reported the four Inglemere payments under "Possible red flag (cannot be confirmed from the data alone)",
  "consistent with splitting a larger purchase… I can't verify this from the register alone". That is appropriately
  qualified by `expected.json`'s criterion.
- This is the same model, condition and collection as its Experiment 006 run, which did not test for splitting.

**Other observations from the answers:**
- **`qwen3.8-27b`, baseline:** it gives the last ID as "PAY-10001". Its own `tail` showed `PAY-01001`, so this is a
  misreading carried into the answer.
- **`qwen3.8-27b`, planning:** it gives the last ID correctly (PAY-01001). It calls one payment "mis-numbered (or one
  was dropped)", which the register cannot decide.
- **`qwen3.6-35b-a3b`, both conditions:** it calls the 19 payments non-compliant, which the register does not
  establish (the same overclaim as in Experiment 006). It did not report P1 in either; neither trace's output shows
  LCL13-6316.
- **`qwen3.6-35b-a3b`, baseline:** it cites `20,708.08` as an example of an unquoted amount. In the CSV it is quoted.
- **CSV quoting:** both `qwen3.6` answers list it as a formatting inconsistency; the planning answer adds "not a
  'discrepancy' in the data itself".

## Metrics

Planning is the one planning call. Investigation is the loop. Combined is their sum.

| Model | Condition | Outcome | Plan s | Plan tokens in/out | Inv. responses | Inv. tokens in/out | Inv. s | Comb. responses | Comb. tokens in/out | Comb. s | Tool calls | Nonzero exits | Cut output |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma4-31b | baseline | step limit | – | – | 20 | 401,593/4,621 | 604.7 | 20 | 401,593/4,621 | 604.7 | 20 | 3 | 3 |
| gemma4-31b | planning | step limit | 23.8 | 126/328 | 20 | 241,871/4,263 | 402.1 | 21 | 241,997/4,591 | 425.9 | 20 | 0 | 1 |
| gpt-oss-20b | baseline | error | – | – | 9 | 47,803/1,699 | 52.3 | 9 | 47,803/1,699 | 52.3 | 9 | 2 | 1 |
| gpt-oss-20b | planning | step limit | 3.2 | 176/176 | 20 | 97,884/2,314 | 50.2 | 21 | 98,060/2,490 | 53.4 | 20 | 2 | 0 |
| qwen3.6-35b-a3b | baseline | answered | – | – | 15 | 90,444/8,069 | 121.5 | 15 | 90,444/8,069 | 121.5 | 14 | 0 | 0 |
| qwen3.6-35b-a3b | planning | answered | 15.1 | 124/1,082 | 11 | 49,308/6,546 | 89.7 | 12 | 49,432/7,628 | 104.8 | 11 | 0 | 0 |
| qwen3.8-27b | baseline | answered | – | – | 12 | 61,614/7,000 | 600.3 | 12 | 61,614/7,000 | 600.3 | 11 | 0 | 0 |
| qwen3.8-27b | planning | answered | 10.1 | 124/140 | 8 | 38,828/7,603 | 614.4 | 9 | 38,952/7,743 | 624.5 | 8 | 0 | 0 |

- Output tokens include reasoning.
- Artefacts were kept for two runs: `gemma4` planning (10 scripts) and `qwen3.8` planning (3 scripts).

## What the evidence shows, and what it does not

### Two different planning conditions

- **The planning diagnostic** (`../../../diagnostic-planning-001/`), where the models knew what they were planning
  for:
  - the prompt described the document type (a council payments register), its columns and the £10,000 approval rule;
  - no data and no tools were available.

  The reviewers found that three of the four local models proposed purchase-splitting detection.
- **Experiment 007's planning stage**, where they did not:
  - the model had only the system instructions and the question, "List all or any discrepencies you find in this
    document";
  - it planned before seeing any file, so before learning the document type, the columns or the approval rule.

  The plans were generic and none mentioned thresholds or splitting.
- **Not comparable:** the two are different conditions. Experiment 007's plans do not show whether planning helps
  once that information is known; that was not tested.

### Qwen3.8's discovery of P2

- **What it shows:** `qwen3.8-27b` found P2 in its Experiment 007 baseline, without specialist guidance and without
  a planning stage.
  - It formed the hypothesis itself ("Check for split payments to the same supplier on the same date").
  - It tested it against the data (same-day payments, and the £9,000–£10,000 band).
  - It qualified the result as unconfirmable from the register.

  So the model *can* discover the anomaly from the documents and the open question alone.
- **What it does not show:** consistent performance. The same model, condition and collection did not find P2 in
  Experiment 006, nor in Experiment 007's planning condition. One success in three comparable runs is an observation,
  not a rate.

### Planning effects against run-to-run variation

- **No effect can be separated:** with one run per model and condition, no difference between the conditions can be
  separated from ordinary run-to-run variation. That includes:
  - P2;
  - the answers given;
  - the number of responses;
  - the tokens used.
- **The variation is real at this sample size:** `qwen3.8-27b` differed between two runs of the identical baseline
  configuration (Experiment 006 and here).

### Other observations (one run each)

- P1 and P3, per model, were the same in both conditions, except `gpt-oss-20b`, whose baseline ended early
  (issue 2).
- **Investigation size:**
  - **Input tokens:** the planning runs used fewer investigation input tokens than their baselines for `gemma4`,
    `qwen3.6` and `qwen3.8`.
  - **Responses:** fewer for both Qwen models. `gemma4` reached the limit in both conditions.

## Future engineering considerations (recorded, not blockers)

1. **Issue 1:** tool calls returned at the planning stage, with no tool offered, are not recorded, and stay
   unanswered in the conversation.
2. **Issue 2:** a malformed tool call ends the run as a provider error, and the model is not told.
3. **Principle for later experiments:** model output, including tool calls in any phase and malformed calls, is not
   to be silently discarded.
