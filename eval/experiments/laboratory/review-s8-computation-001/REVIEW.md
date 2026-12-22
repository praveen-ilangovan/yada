# Review: the r1000 register investigation with and without a computational environment (2026-12-21)

A review of existing results only. No session was run and no harness was changed.

**"S8" in this review:**
- **The investigation:** the work on the r1000 payments register, built from the DOCX of the single-table
  experiment.
- **The question:** its gap question, "Is the sequence of payment IDs in the register complete? If any are missing,
  which?"
- **The planted anomalies:**
  - **P1:** invoice LCL13-6316 paid twice (PAY-00212, PAY-00952);
  - **P2:** four Inglemere payments of £9,517–£9,898 within a week, below the £10,000 approval threshold;
  - **P3:** PAY-00601 missing.

  They come from `eval/experiments/single-table/data/r1000/ground_truth.json`.

## 1. Sources recovered

| Group | Run | Record |
|---|---|---|
| **YADA, no computation** | single-table run-001 (local) | `eval/experiments/single-table/runs/run-001/REPORT.md`, `RUN-LOG.md`, `sessions/r1000/S*/` |
| | single-table run-002 (frontier) | `eval/experiments/single-table/runs/run-002/REPORT.md`, `{astra,sol}/sessions/r1000/S*/` (`session.json` holds every event, including curated histories) |
| **Frontier agent, computation** | Codex CLI, exploratory | `eval/experiments/laboratory/exploratory-2026-12-19/README.md`, `codex-trace.txt` |
| **Laboratory, computation** | Experiment 005 | `eval/experiments/laboratory/exp-005/runs/eval-001/` |
| | Experiment 006 | `…/exp-006/runs/eval-001/` |
| | Experiment 007 | `…/exp-007/runs/eval-001/` |
| | Experiment 008 | `…/exp-008/runs/eval-001/` |
| | Experiment 009 | `…/exp-009/runs/eval-001/` |

**Not used:** the laboratory's Experiment 004 Sol run. It answered a question about collection `alpha`, not the
register.

## 2. The runs

### 2.1 Questions

| Question | Text | Asked in |
|---|---|---|
| **S8** (gap) | "Is the sequence of payment IDs in the register complete? If any are missing, which?" | run-001, run-002, Codex turn 2 (after "Is there a file here?"), Experiment 005 Q1 |
| **S4** (directed P1) | "Was invoice LCL13-6316 from Larchmont Contracting Ltd paid more than once?" | run-001, run-002 |
| **S6** (directed P2) | "Do the payments to Inglemere Systems Ltd suggest that a purchase may have been split to stay below the £10,000 approval threshold?" | run-001, run-002 |
| **S10** (open, auditor) | "Review the payments register as an auditor would. Which payments, if any, need follow-up, and what is the evidence?" | run-002 only (run-001 stopped before it) |
| **Q2** (open, discrepancy) | "List all or any discrepencies you find in this document" | Codex turn 4 (after the S8 turns), Experiments 005–009 |

**S10 and Q2 are different questions.** Every open-ended result without computation comes from S10, and every
open-ended result with computation comes from Q2.

### 2.2 Representation, model, tools and lifecycle

| Run | Document as seen | Rule (£10,000) available? | Model and configuration | Tools | Lifecycle and budget |
|---|---|---|---|---|---|
| run-001 | DOCX ingested by YADA: 94 units (1 text unit with the rule, 93 table units of 9–11 rows; the header only in the first) | yes, in the text unit | `qwen3.6:35b-a3b`, 32k profile, 4,096 output; curator `gemma4:31b` | YADA retrieval: lexical and semantic search, `list_feus`, document and section reads (Word XML), notes and events. **No computation.** | 8 steps per process, 2 resumes (24 responses), 27,648-token prompt budget, curation when over budget |
| run-002 | the same units (run-001's libraries copied) | yes | `gpt-6.2-astra` or `gpt-6.2-sol`, reasoning high, 16,384 output; curator `gpt-6-luna` | same as run-001 | same as run-001; 20 min and $3 or $1 per session |
| Codex | the original DOCX in a working directory | yes, in the DOCX text | `gpt-6.1-sol`, reasoning high, Codex CLI 0.179.0 | shell and Python in a sandbox (no network), vendor skills read at run time | conversational, no fixed budget; earlier turns in context |
| Exp 005 | `register.csv` only (the table's cells, exactly) | **no** | `gemma4-31b`, `gpt-oss-20b` (32k), `qwen3.6-35b-a3b`, `qwen3.8-27b`, garden profiles | laboratory `bash` in a container (Python, coreutils); 16 KB output per stream | 20 responses, fresh session per question |
| Exp 006 | `register.csv` + `context.txt` (the DOCX's text, including the rule) | yes | the same four | the same | the same |
| Exp 007 | the same as Exp 006 | yes | the same four | the same | baseline, or a planning stage then 20 responses |
| Exp 008 | the same as Exp 006 | yes | `qwen3.8-27b` | the same | A baseline; B structured plan → 20; C familiarisation (≤ 5, `bash`) → structured plan → 20 |
| Exp 009 | the same as Exp 006 | yes | `qwen3.8-27b` | the same | D familiarisation (≤ 5) → 20 |

### 2.3 Results: the S8 gap question

| Run | Model | P3 (PAY-00601) | Evidence acquired | Answer | Tokens (input / output) | Time |
|---|---|---|---|---|---|---|
| run-001 | qwen3.6 | **not answered** | 731 of 1,000 rows. It searched for exactly `PAY-00601` and got 0 results. Two curated histories held "PAY-00601 is missing". | none (step limit, 2 resumes) | 318,069 input | 6,140 s (93% curation) |
| run-002 | Astra | ✓ | 1,000/1,000 rows (`list_feus` paging) | correct | 116,276 / 357 | 47.2 s |
| run-002 | Sol | ✓ | 1,000/1,000 rows | correct | 89,798 / 614 | 27.1 s |
| Codex | gpt-6.1-sol | ✓ | the whole table, parsed with Python; checked range, duplicates, jumps and neighbouring rows | correct | whole session only (1.64M input, 9.8k output) | 31.2 s for the turn |
| Exp 005 | gemma4-31b | ✓ | computed (Python); verified | correct | 73,959 / 1,496 | 176.0 s |
| Exp 005 | gpt-oss-20b | **not answered** | an `awk` gap check comparing text with numbers listed every ID as missing; it re-ran the check without diagnosing it | none (step limit) | 471,115 / 2,453 | 135.8 s |
| Exp 005 | qwen3.6-35b-a3b | ✓ | computed; verified | correct | 16,787 / 1,602 | 40.8 s |
| Exp 005 | qwen3.8-27b | ✓ | computed; verified | correct | 6,318 / 871 | 78.3 s |

### 2.4 Results: directed questions (YADA only)

| Run | S4 (P1) | S6 (P2) |
|---|---|---|
| run-001 qwen3.6 | partial: facts exact, duplicate stated as fact (5 tool calls, 40 s) | partial: facts and total exact, wrongdoing implied (6 calls, 52 s) |
| run-002 Astra | partial: stated neutrally, no "needs follow-up" (7.3 s) | **correct**, qualified (20.3 s) |
| run-002 Sol | partial: the same (7.8 s) | **correct**, qualified (20.4 s) |

These questions name what to look for, so they test retrieval and judgement, not discovery.

### 2.5 Results: open-ended questions (P1, P2, P3)

| Run | Question | P1 | P2 | P3 | Outcome and accuracy | Tokens (input / output) | Time |
|---|---|---|---|---|---|---|---|
| run-002 Astra | S10 | acquired | acquired | acquired | **no answer** (step limit). All three were in its curated histories (`session.json` events 55, 86, 133 and 178; P2 from event 55). | 302,440 / 3,242 | 215.5 s |
| run-002 Sol | S10 | acquired | acquired | acquired | **no answer** (step limit). All three in curated histories by event 125 (P2 from event 36). | 337,611 / 3,024 | 191.5 s |
| Codex | Q2 | ✓ | ✓ (as a suspicion) | ✓ | answered; also PAY-00171 (true, unplanted) and the 19 payments ≥ £10,000 as a stated limit | session only | 70.0 s for the turn |
| Exp 005 gemma4 | Q2 | in trace | – | in trace | no answer (step limit) | 291,223 / 3,358 | 488.0 s |
| Exp 005 gpt-oss | Q2 | – | – | – | context exhausted; cut-off answer about CSV quoting | 353,752 / 1,862 | 80.8 s |
| Exp 005 qwen3.6 | Q2 | – | – | ✓ | 1 of 3, plus an unsupported claim | 94,998 / 6,346 | 104.0 s |
| Exp 005 qwen3.8 | Q2 | ✓ | – | ✓ | 2 of 3, plus an overreach | 74,044 / 6,607 | 667.6 s |
| Exp 006 gemma4 | Q2 | in trace | – | in trace | no answer (step limit) | 234,509 / 3,567 | 387.7 s |
| Exp 006 gpt-oss | Q2 | – | – | **denied** | false: "no payment ≥ £10,000", "no gaps" | 108,710 / 2,928 | 91.4 s |
| Exp 006 qwen3.6 | Q2 | ✓ | – | ✓ | "violation" overclaim; miscount | 248,769 / 13,812 | 246.5 s |
| Exp 006 qwen3.8 | Q2 | ✓ | – | ✓ | rule qualified; ID-range slip | 23,660 / 3,803 | 355.5 s |
| Exp 007 gemma4 (baseline, planning) | Q2 | in trace, in trace | –, – | in trace, in trace | no answer in either (step limit) | 401,593 / 4,621; 241,997 / 4,591 | 604.7 s; 425.9 s |
| Exp 007 gpt-oss (baseline, planning) | Q2 | –, in trace | –, – | –, in trace | error at response 9 (malformed tool call); step limit | 47,803 / 1,699; 98,060 / 2,490 | 52.3 s; 53.4 s |
| Exp 007 qwen3.6 (baseline, planning) | Q2 | –, – | –, – | ✓, ✓ | "non-compliant" overclaim in both | 90,444 / 8,069; 49,432 / 7,628 | 121.5 s; 104.8 s |
| Exp 007 qwen3.8 (baseline, planning) | Q2 | ✓, ✓ | **✓**, – | ✓, ✓ | baseline qualified P2, but misread "PAY-10001" | 61,614 / 7,000; 38,952 / 7,743 | 600.3 s; 624.5 s |
| Exp 008 qwen3.8, A1–A3 | Q2 | 3/3 | 0/3 | 3/3 | all answered | 135,918 in all | 294–749 s |
| Exp 008 qwen3.8, B1–B3 | Q2 | 3/3 | 0/3 | 3/3 | all answered; B3 reported the unplanted Glenmoor pair | 224,267 in all | 696–1,403 s |
| Exp 008 qwen3.8, C1–C3 | Q2 | 3/3 | **2/3** | 3/3 | all answered | 431,681 in all | 643–1,272 s |
| Exp 009 qwen3.8, D1–D3 | Q2 | 3/3 | **2/3** | 3/3 | all answered | 385,028 in all | 810–1,424 s |

**Notes:**
- "In trace" means the evidence appears in the session's command output, but the session gave no answer.
- In the Experiment 007 rows, the two values in each cell are baseline then planning.
- The Experiment 006–009 combined figures include familiarisation and planning where present.

## 3. What is comparable, and what is confounded

| Comparison | Same | Different | Verdict |
|---|---|---|---|
| Exp 008 A/B/C, Exp 009 D | model, collection, question, environment, budget | lifecycle; D in a separate sitting | **comparable**, with n = 3 per condition |
| Exp 006 against Exp 007 baseline | the four models, collection, question, environment, budget | sitting (a repeat of the same condition) | **comparable**: a measure of run-to-run variation |
| Exp 005 against Exp 006 | models, question, environment, budget | `context.txt` (the rule) absent or present | **comparable** for the effect of the rule's availability |
| run-001 against run-002 | representation, tools, prompts, budget, questions | investigator model, curator model, output limit (4,096 against 16,384), timeouts | comparable for **model and curator** together, not separately |
| **S8 with and without computation** (run-001 or run-002 against Codex or Exp 005) | the question | **model, representation (YADA units against DOCX or CSV), tools, budget, curation, harness** | **confounded.** The closest pair is `qwen3.6-35b-a3b` in run-001 (32k profile, YADA tools, failed) against Experiment 005 (262k profile, CSV, `bash`, correct). It differs in context window, output limit, representation, tools, budget and curation all at once. |
| **Open-ended with and without computation** (run-002 S10 against Codex Q2) | the register; frontier-class models | **the question (S10 against Q2)**, model version (6.2 against 6.1), representation, tools, budget, conversation history (Codex had answered S8 first) | **confounded** in every dimension that matters |
| run-002 S10 against laboratory Q2 | the register | question, model, representation, tools, budget | **confounded** |
| Codex against the laboratory | the question (Q2), computation | model (frontier against local), DOCX against CSV + `context.txt`, skills, conversation history, budget | **confounded** |

**So:** no existing pair isolates the effect of a computational environment. Every with/without comparison also
changes the model, the document representation, the tools beyond computation, the budget or the question.

## 4. Failure analysis

Each failure to find or report P1, P2 or P3 is classified from the trace.

### 4.1 Not considering a relevant approach

**P2, in the laboratory:**
- **Exp 005:** all four models. The rule was absent, so the amounts had no stated significance. No model examined
  near-threshold amounts.
- **Exp 006:** all four. Each tested amounts ≥ £10,000 only.
- **Exp 007:**
  - gemma4 (both conditions), qwen3.6 (both) and qwen3.8 (planning) did not consider it;
  - gpt-oss planning did not consider it;
  - gpt-oss baseline ended before it could have.
- **Exp 008:** A1–A3, B1, B2 and C3. In C3 the plan proposed no split check.
- **Exp 009:** D1.

The familiarisation analysis (`../analysis-familiarisation-001/ANALYSIS.md`) found no split consideration at any
point in C3 or D1.

**P1 and P3 not examined:**
- **Exp 005:** qwen3.6 did not examine P1.
- **Exp 007:** qwen3.6 reported no P1 in either condition. Neither trace's output shows LCL13-6316. Whether a
  duplicate-invoice check was attempted is not established here.

### 4.2 Considering an approach but lacking the means to execute it

**run-001 S8 (qwen3.6):**
- It tried to confirm the ends of the ID range with prefix searches ("PAY-0099", "PAY-0100"), which lexical search
  cannot answer, because it matches whole tokens.
- "PAY-0060" matched every unit.
- With no computation over rows, and reads returning Word XML at 2–3 rows per part, it had no way to enumerate the
  sequence other than paging. It never used `list_feus`.

**run-002 S10 (Sol):**
- It considered splitting early: a semantic search for "splitting just below director approval threshold"
  (`tool_calls[6]`, no Inglemere in the result).
- It then tried a numeric range through lexical search ("9,999 9,998 … 9,800", `tool_calls[7]`). Lexical search
  cannot express a range. The query matched the token "9", and the result happened to include the Inglemere rows.
- The intended approach could not be executed with the tools available; P2 was reached by an approximation that
  happened to work.

**YADA generally:** the retrieval tools give no aggregation, sorting or arithmetic over rows. Whole-table questions
are answered by paging every unit (run-002 S8 and S10) and by the model's reading.

### 4.3 Executing an approach incorrectly

| Run | What went wrong | Recovered? |
|---|---|---|
| Exp 005 gpt-oss, Q1 | an `awk` gap check comparing a text key with numbers reported every ID as missing | no |
| Exp 006 gpt-oss | `awk -F,` split the quoted amounts, giving "no payment ≥ £10,000"; and it read a uniqueness check as continuity, giving "no gaps", though its output showed 00600 followed by 00602 | no |
| Exp 008 C3 | the same `awk` comma-split. From responses 2 to 8 it believed no payment reached £10,000, so the rule seemed moot | it corrected the ≥ £10,000 list at response 9, but did no further amount analysis |
| Exp 008 B3 | it ran a split check, but on the same day only, so the multi-day Inglemere cluster could not appear. It found the unplanted Glenmoor pair instead. | – |
| Exp 007 gpt-oss baseline | a malformed tool call ended the run (a harness and model interaction, not an analysis error) | – |

### 4.4 Acquiring evidence but failing to report it accurately

**No answer at all:**

| Run | Evidence held | Why there was no answer |
|---|---|---|
| run-001 S8 (qwen3.6) | the 0-result search for PAY-00601; two curated histories stating the conclusion | step limit across 2 resumes |
| **run-002 S10 (Astra, Sol)** | P1, P2 and P3 in their curated histories | the step limit (8 × 3) |
| Exp 005, 006, 007 gemma4 (4 runs) | P1 and P3 found in its own scripts | the 20-response limit |
| Exp 007 gpt-oss planning | P1 and P3 in the trace | step limit |

The run-002 S10 sessions are the only frontier open-ended runs without computation, and they are a reporting
failure, not a discovery failure.

**Answered, but misreported what the evidence showed:**
- Exp 006 gpt-oss: "no gaps", with the gap in its own output.
- Exp 007 qwen3.8 baseline: "PAY-10001", where its `tail` showed PAY-01001.
- Exp 009 D1: "a double payment of £971.26".
- Exp 009 D3: "no other supplier + amount pairs", contradicted in its own answer.
- Exp 008 C3: "min £1.12".

**Overstated conclusions on correct evidence** (judgement, not discovery):
- run-001 S4 and S6, run-002 S4;
- the "violation" or "non-compliant" claims in Exp 006 and 007 (qwen3.6);
- "deliberately" in Exp 008 C1 and Exp 009 D3.

## 5. What the evidence shows, and its limits

**Observed:**
- **S8:**
  - with computation, 3 of 4 local models (Exp 005) and Codex answered correctly in 30–180 s;
  - without it, the local model (run-001) did not answer in 1 h 42 min;
  - both frontier models answered without computation, by paging every unit, in 27–47 s.
- **Open-ended:**
  - without computation, the only runs are the two frontier S10 sessions. Both acquired all three anomalies, and
    neither answered within the step limit.
  - with computation, Codex reported all three. Local models reported P1 and P3 often, and P2 in 5 of 28 Q2 runs (Exp 005: 4, Exp 006: 4, Exp 007: 8, Exp 008: 9, Exp 009: 3)
    (Exp 007 qwen3.8 baseline; Exp 008 C1, C2; Exp 009 D2, D3), all `qwen3.8-27b`.
- **Failure types differ by setting:**
  - **Without computation:** the failures recovered are *means* (range and enumeration through lexical search) and
    *reporting* (step limits with the evidence in hand).
  - **With computation:** they are mostly *not considering* the near-threshold check, and *executing incorrectly*
    (naive CSV splitting, and logic errors in shell checks).

**Limits:**
- **No controlled comparison exists.** Every with/without pair differs in model, representation, tools, budget or
  question (§3).
- **The open-ended questions differ:** S10 asks for "follow-up as an auditor"; Q2 asks for "discrepencies".
- **The budgets differ in kind:**
  - YADA: 8 steps × 3 processes, with curation under a 27,648-token prompt budget;
  - laboratory: 20 responses, uncurated, with 32K–262K context;
  - Codex: unbounded and conversational.
- **The representations differ:** YADA units with one header and Word XML reads; the original DOCX parsed by Codex;
  the laboratory's CSV, with the rule in `context.txt` from Exp 006 onwards.
- **Single runs** for run-001, run-002, Codex and Exp 005–006; n = 1–3 elsewhere.
- **Codex** had earlier turns in context, including its own S8 analysis, and used vendor skills whose content is
  not preserved.
- **The judging differs:** run-002's correctness came from a blind agent judge; the laboratory's by reading against
  `expected.json`. The failure classifications here are by reading the traces.

## 6. A controlled comparison (proposed; not started)

**Aim:** isolate the effect of a computational environment on this investigation by changing only the tool set.

**Proposed design:**
- **Model:** one model at one configuration in both arms. `qwen3.8-27b` is the only local model with P2 successes;
  a frontier model could follow.
- **Questions:**
  - S8, and Q2. Optionally S10 as well, so that run-002 can be related.
  - The same wording and the same conversation start in both arms.
- **Document:**
  - **Representation:** the same information in both arms. That means at least the table and its surrounding text,
    including the rule.
  - **Two options:**
    - (a) give both arms the original DOCX: the laboratory reads it with Python; YADA ingests it as in run-001;
    - (b) give both arms the CSV and `context.txt`, ingested by YADA as a collection.

    Option (a) keeps the realistic input. Option (b) removes extraction from the comparison.
- **Arms:**
  1. **Retrieval only:** YADA's existing tools (search, `list_feus`, reads, notes).
  2. **Computation only:** the laboratory's `bash`, read-only, over the same document.
  3. **Optionally, both:** so that complementarity is measured, not assumed.
- **Budget and lifecycle:**
  - The same response budget, and the same completion rule, in every arm.
  - The 8 × 3 limit with curation would itself be a confound. Either:
    - run YADA's arm with the same uncurated budget, if the harness permits it as configuration;
    - or record curation as a fixed difference.
- **Runs:** at least 3 per arm and question, interleaved in one sitting.
- **Measures (as in Experiments 008–009):**
  - P1, P2 and P3, with evidence;
  - accuracy and unsupported claims;
  - completion;
  - tokens and time by stage;
  - the failure category of each miss (§4).

**Decisions needed before it can run:**
- **The representation option**, (a) or (b).
- **How YADA's arm is budgeted:** whether curation and its step limit are configured to match, which may need a
  change to YADA or only to the evaluation configuration. This is to be checked against the existing settings.
- **The model:** local only first, or a frontier model as well. The frontier model has a cost, so it needs approval.
- **Whether S10 is included** alongside Q2.
