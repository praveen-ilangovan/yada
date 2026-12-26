# Introducing investigative knowledge: observations, options and recommendations (for discussion)

*2026-12-23. A discussion paper for the reviewers, before any skill is proposed or implemented. It draws on:*
- *Experiments 004–014 (`EXPERIMENTS.md` and each experiment's report);*
- *the familiarisation analysis and the S8 review;*
- *the agent-skills survey (`docs/research/agent-skills/REPORT.md`, read with its README's qualifications);*
- *the DeepRead and RLM findings and evaluation design (`docs/research/agent-skills/deepread-rlm/`).*

*Nothing here is implemented, and no evaluation is proposed for running.*

**How claims are marked:**
- **Observed:** taken from traces and reports.
- **Interpretation:** an explanation of observations, which could be wrong.
- **Recommendation:** for discussion, not decided.

## 1. Where we stand

**Observed:**
- **The environment works.** With image 002 and a factual environment description, local models reach every document
  format directly through established libraries (Experiment 012).
- **qwen3.8-27b can investigate a 2,043-page document with nothing but `bash`,** given enough responses
  (Experiment 014). At 100 responses it answered W3 twice, acquiring 13–14 of 14 evidence passages, with grounded
  answers (0.79 and 0.85, one judge).
- **It is inefficient:** 35–46 responses, 38–66 minutes, and 1–2M input tokens.
- **Context was never the limit.** Peak occupancy was 33%, and nothing was truncated.

**What remains is method:** how the investigator spends its responses. That is the question investigative knowledge
would address.

## 2. What the laboratory's traces show about investigative strategy

### 2.1 Strategies associated with success

| Strategy | Where observed |
|---|---|
| **Extract once into the workspace, then navigate by address.** Full text to a file, then `grep -n` and `sed -n` by line range. | qwen3.8-27b in Exp 013 (the most evidence acquired) and every Exp 014 session. It is RLM's "offload the input" in its depth-0 form. |
| **Navigate by the document's own structure** once phrase searches fail. Map the book and chapter headings to line numbers, then read ranges. | Exp 014 C (responses 16–18) and D. D said at response 35: "let me stop relying on memory and just read", and found the final illness soon after. |
| **Compute rather than read** for structured data: Python over the CSV, counted in code. | Exp 005–009: S8 correct by computation for 3 of 4 models. |
| **Use the established library when it is there and described.** | Exp 012: every session, at once. |
| **Re-extract compactly after a cut output.** | Exp 011: every cut was followed by a compact re-read. |
| **A fresh enumeration of checks after orientation,** which sometimes includes a hypothesis about circumvention (the near-threshold split, P2). | Familiarisation analysis: every success considered splits at a post-orientation enumeration. It is not reliable: 2 of 3 in C and D, and 0 of 3 in A and B. |
| **Conclude when every part of the question has evidence.** | Exp 014 C and D: each answered a few responses after acquiring the last stage, not prompted by the budget. |

### 2.2 Patterns associated with failure or waste

| Pattern | Where observed | Failure type |
|---|---|---|
| **Searching for remembered wording** that this edition does not contain, and persisting: "Sofia, where are you?", "the dark kingdom", "I have repented", a "Borodino sky". | Exp 013 A; Exp 014 B, C and D (10–30 responses each) | locating |
| **Assuming the vocabulary:** "Andrei", where this translation uses "Andrew". | Exp 013 gemma4-31b (found at response 7) | locating |
| **Assuming locations from memory:** the oak in Book One. | Exp 013 qwen3.6-35b-a3b, never recovered | locating |
| **Re-deriving the text in every command:** re-opening and scanning the whole PDF each time. | Exp 013 gemma4-31b | efficiency |
| **Wholesale reading or paging into context,** against the output bound. | Exp 005 gpt-oss-20b (context exhausted); Exp 010 | access |
| **A naive CSV split** (`awk -F,`), silently wrong; uniqueness taken for continuity. | Exp 005, 006 and 008 (several models) | executing a check (F2) |
| **Testing a rule's own condition, never how it could be circumvented.** | Exp 006: all four models | not considering a check (F1) |
| **Overclaiming:** intent asserted ("deliberately"), "violation", wrong ranges, miscounts; scenes misplaced; quotations spliced. | Exp 006, 008, 009, 014 | reporting (F3) |
| **Not concluding** with the findings in hand, on open-ended questions. | Exp 005 and 006 gemma4-31b; run-002 S10 (Astra, Sol) | concluding |
| **Not following stage instructions:** investigating during familiarisation; ignoring the budget countdown. | Exp 008, 009 (3 of 6); Exp 014 probe | instruction uptake |

### 2.3 Interpretation

- **The failures fall into a few transferable kinds:**
  - **orienting:** vocabulary, structure, size;
  - **locating:** search strategy and noticing that a search is failing;
  - **computing correctly;**
  - **considering alternatives;**
  - **reporting with evidence;**
  - **deciding when the evidence is sufficient.**

  None is specific to War and Peace or to payments. The same model shows the same habit, misremembered wording, in
  every W3 session.
- **The model's priors are both an asset and a liability.** Remembered structure gets it to the right region fast,
  and remembered wording keeps it searching for text that is not there. A method that treats memory as a hypothesis
  to check against the document, not as a search key, addresses that without naming any book.
- **Concluding is question-dependent:**
  - **W3 names its four parts,** which gave the model a natural checklist, and it concluded when the list was
    complete.
  - **Open-ended questions** (r1000 Q2, S10) have no such list, and that is where investigations ran out without
    answering.
- **Instruction uptake is a real variable.**
  - qwen3.8-27b read the system instructions, but ignored a tool-role status message.
  - Half of the familiarisation stages were not followed.

  Any skill must be checked for whether it is read and followed, not just whether it is present.

## 3. What the external material offers

**From the survey and the DeepRead and RLM findings, condensed:**
- **RLM (code-only half):**
  - keep the corpus out of the context;
  - probe the format first;
  - count and aggregate in code;
  - check coverage.

  It already matches the laboratory's most successful behaviour. The sub-call half needs programmatic model
  invocation, which is excluded. The paper's own ablation suggests offloading carries much of the gain on
  retrieval-like tasks.
- **DeepRead (a discipline, with no evaluation):**
  - a reading question;
  - survey before close reading;
  - an evidence ledger (claim, evidence, location, caveat);
  - four provenance labels;
  - "state the gap and stop claims that depend on it".

  These address reporting and sufficiency. Its "progress todo list" maps naturally onto a notes file in
  `/workspace`.
- **arXiv DeepRead (unrelated work, the only measured evidence on locate-then-read):** structure-aware retrieval
  plus section reading. Its *tools* would be a confound here, but its *habit* (use the document's headings to
  locate, then read whole sections) is exactly what succeeded in Exp 014.
- **Method skills (survey sets 1–3):**
  - verification: calculate two ways, trace records;
  - parsing contracts: the `csv` module, uniqueness against continuity;
  - hypothesis generation: competing hypotheses, a pre-mortem, data and process explanations;
  - reporting: locators, verbatim figures, "not found" against "contradicted".
- **Search strategy:** query variants and broadening in a set order. Nothing published covers navigation *within*
  a long document, or recognising a failing search. That gap matches our most costly observed pattern.
- **The Agent Skills specification:**
  - a catalogue of about 100 tokens per skill;
  - a body under 5,000 tokens;
  - references one level deep;
  - activation by the model reading `SKILL.md` with its own file tool.

  It fits the laboratory with no new tool.

**Interpretation:** the published material supplies most of the content, scattered and written for frontier models
with richer tools. None is written for a 27B model with one `bash` tool, and none has evidence at that scale. The
survey's conclusion still holds: borrow method, not machinery.

## 4. Architectural options

### 4.1 One general skill or several

| Option | For | Against |
|---|---|---|
| **One general skill** (about 3–5k tokens): orient, locate, read, compute, consider alternatives, record evidence, conclude | Simple to deliver and evaluate; one activation decision | Long for a 27B model to hold; parts that do not apply to a task (CSV rules on a novel) are noise; contributions cannot be separated; it drifts towards a workflow |
| **Several independent skills,** each a competence | Each small; loaded only when relevant; each can be ablated | The model must choose correctly among them, which is an extra failure point at this scale; overlap and inconsistency between them |
| **Layered: a short core skill, with focused companion skills or references** loaded on demand | The core carries the transferable principles every task needs; companions carry domain method (structured data, long documents, hypothesis generation, evidence reporting); progressive disclosure keeps each read short; the core can name when each companion applies | Still needs the model to load a companion at the right time; two levels to evaluate |

**Recommendation:** the layered option. Keep the core small, about 1.5–2.5k tokens, written as principles and
checks rather than steps. It would cover:
- **orient before searching:** the document's own vocabulary, structure and size;
- **use the workspace as memory:** extract once, keep notes and an evidence ledger there;
- **treat remembered wording and locations as hypotheses,** and switch from phrase search to structural navigation
  when searches fail;
- **tie every claim to a located passage or computation,** with provenance labels;
- **a sufficiency check against the question's parts** before concluding;
- **state what was not found or not read.**

**Companions, each under about 2k tokens:**
1. **Long-document navigation:** locate-then-read, heading maps, query variants, failed-search escalation.
2. **Structured-data verification:** parsing contracts, count in code, two ways, coverage, uniqueness against
   continuity.
3. **Alternative hypotheses:** competing explanations, including circumvention and data or process artefacts, with
   discriminating tests.
4. **Evidence reporting:** ledger, locators, verbatim quotation, qualification, "absent" against "not found".

**Why not a workflow:**
- The traces show that useful order varies with the task: compute first for a register, orient by structure for a
  novel.
- Stepwise prescriptions have already shown weak uptake (familiarisation).
- Principles plus checks leave the investigator to choose its strategy, which is the competence we want to transfer.

### 4.2 Exposure, discovery and loading

| Option | Description | Assessment |
|---|---|---|
| **Inline** | The full skill text in the system instructions | **Proven channel:** the system text was read (Exp 014 probe). It removes "did it load the skill?" as a variable. Every response carries the tokens (cheap with prefix caching, but occupancy grows). It does not scale to a collection. |
| **Catalogue + read-only mount** (Agent Skills specification) | `/skills/<name>/SKILL.md` mounted read-only; a short catalogue in the system instructions; the model reads a skill with `bash` | Spec-conformant; no new tool; the trace shows every activation and which references were read; scales to a collection. Activation is a model decision that may not happen. |
| **Harness-triggered** | The harness inserts a skill at a stage (for example after orientation) | It decides for the investigator. It drifts towards workflow, and the channel matters: a tool-role insertion was ignored in Exp 014. |
| **Skill tool** | A dedicated `load_skill` tool | Adds a tool, which confounds evaluation; unnecessary when `bash` can read files. |

**Recommendation:**
- **The target is the catalogue and read-only mount.** It honours the read-only principle and needs no new tool,
  with the catalogue in the system instructions, the channel the model is shown to read.
- **Inline is a diagnostic arm,** to separate "the content helps" from "the model loaded it".
- **Not harness triggering or a skill tool.**
- **Skills live in the repository,** versioned, written by us, with attribution where method is adapted from MIT
  or Apache sources.
- **Text only at first:** no scripts. Scripts would be capabilities, and would confound the evaluation.

## 5. Evaluating a skill's contribution independently

**Hold fixed** (the current baseline):
- image 002 and its environment description;
- `bash` only;
- the model profiles;
- 100 responses;
- context observability;
- the original documents, with no pre-extraction or index.

The skill text is the only change.

**Arms:**

| Arm | Delivery | Separates |
|---|---|---|
| A, baseline | none | – |
| P, placebo | a neutral skill of similar length, delivered the same way | the effect of having a skill and the extra tokens |
| S, skill | the skill | the skill's content: S − P |
| S-inline (diagnostic) | the skill text in the system instructions | content against loading: S-inline − S |

**Later, for a collection:** leave-one-out ablations of each companion.

**Transfer, not W3:**
- **Develop on one set of tasks and evaluate on another, held out.** The benchmark has ground truth for ten
  questions (`eval/corpus/benchmark/ground_truth/`: C8, H3, M4, N1, R4, U2, U4, W3, X2, X3) across different
  documents, plus the r1000 register's expected results.
- **A development set** (for example W3, r1000 Q2 and A1) would inform the writing.
- **A held-out set** of other documents and question types would measure transfer.
- **A leak check:** the skill text names no document, character, figure or question, and is reviewed by someone
  other than its author.

**Repetitions and models:**
- **At least 3 sessions per arm,** interleaved in one sitting; variation has been large in every experiment.
- **qwen3.8-27b as the primary model,** and at least one other (gemma4-31b) to check the skill is not tuned to one
  model.

**Measures:**
- **Outcome:** answered or not; answer quality on the rubric, judged blind where possible.
- **Evidence acquired through the trace:** the passages actually shown to the model.
- **Process measures tied to the skill's claims:**
  - responses to first contact with each required passage;
  - the longest run of failed searches before a change of strategy;
  - an early vocabulary or structure probe;
  - whether an evidence ledger was kept;
  - unsupported claims and quotation accuracy;
  - whether a sufficiency check came before concluding.
- **Uptake:** whether and when the skill was read, which parts, and whether its principles appear in the actions.
  Without uptake, a null result says nothing about the content.
- **Cost:** responses, tokens and time.

## 6. Risks and open questions

- **Prescription creep.** A skill written to fix W3's observed failures could become a W3 walkthrough. The held-out
  set and the leak check are the guards.
- **Uptake at 27B.** Long or many skills may be skimmed or ignored, as the countdown and familiarisation
  instructions were. That favours short texts, and measuring uptake.
- **Skill reading costs responses.** With a 100-response limit, the cost is small, but it is not zero.
- **Interaction with priors.** Telling a model to distrust its memory may also slow the fast, correct orientation
  that memory gives. Measure time to first contact, not only outcome.
- **One judge.** The answer-quality judgements so far are mine and unblinded. A skill evaluation should use the
  benchmark's blinded procedure.
- **Open:** whether the core alone carries most of the benefit; whether companions are chosen correctly at this
  scale; whether a skill shortens investigations or only improves their reports.

## 7. Recommendations, for discussion

1. **Architecture:** a layered collection, with a small core of transferable principles and checks, and a few focused
   companions. It should be text only, principles rather than procedure, and written by us from the surveyed method
   sources.
2. **Delivery:** the Agent Skills catalogue with a read-only `/skills` mount, read through `bash`. Inline delivery is
   a diagnostic arm only. No new tool, and no harness-triggered insertion.
3. **First step after this discussion:** draft the core only, and review it for leaks and prescription before any
   run. Companions follow only if the core's contribution and uptake are measurable.
4. **Evaluation:**
   - placebo-controlled;
   - interleaved, with n ≥ 3;
   - two models;
   - a held-out task set;
   - uptake measured;
   - nothing changed but the skill text.
5. **Decisions needed from the reviewers:**
   - (a) one skill or a layered collection;
   - (b) catalogue, inline or both arms;
   - (c) the development and held-out task sets;
   - (d) the models;
   - (e) the judging procedure;
   - (f) whether any published skill should also be tested verbatim as a reference arm, as the earlier DeepRead
     design proposed.
