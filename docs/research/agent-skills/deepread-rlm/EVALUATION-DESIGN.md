# Evaluating DeepRead and RLM in the investigator laboratory: a proposed design (2026-12-22)

**Status:** proposal for review. Nothing here is implemented, adapted or run.

**Sources:**
- Findings: `FINDINGS.md`, with the notes in `notes/` and the preserved files in `sources/`.
- The laboratory as it stands: `laboratory/agent.py` and `laboratory/session.py`, and
  `docs/research/investigator-laboratory/EXPERIMENTS.md` (Experiments 004–009).

## 1. Aim and principle

**Aim:** to measure the contribution of each skill by itself.
- **The two skills are evaluated separately:** DeepRead in one experiment, RLM in another, never combined.
- **Everything else stays fixed wherever possible:** the models, tools, datasets and harness.

**What "the skill" means here:** the skill's text, given to the model as guidance, and nothing else.
- Where a skill also needs a capability the laboratory lacks, such as RLM's sub-model calls, that capability is a
  separate experimental factor, evaluated in its own stage.
- That way, the skill's text and the added capability are never confounded.

## 2. What must change in the laboratory, at minimum

The harness has no way to give a model a skill today.

**Recommended:** the Agent Skills specification's own mechanism.
- The skill folder is mounted read-only (for example at `/skills/<name>/`).
- One catalogue entry is added to the system instructions: the skill's `name` and `description`, and its path. This
  is the specification's "catalogue" stage, about 100 tokens.
- The model activates the skill by reading `SKILL.md` with its existing `bash` tool, as the specification allows.
  No new tool is needed.

**The alternative:** put the full skill text in the system instructions, so the model is always exposed to it.
- That removes "did the model choose to read it?" as a variable.
- But it departs from how skills are meant to be used, and it costs every response the full text.

**Decision 1:** catalogue or inline, or both, as separate arms.

**Recording:**
- The existing trace already records every command, so the harness would show whether and when the model read the
  skill, and which reference files it opened.
- No other change to the loop, the budget, the completion rule or the output policy is needed.

## 3. Controls

For each skill, every model and question gets three arms, interleaved in one sitting:

| Arm | What the model receives | Separates |
|---|---|---|
| **A**, baseline | the current system instructions, unchanged | – |
| **P**, placebo skill | the same delivery as S, with a neutral skill of similar length and structure, unrelated to investigation (for example, house style for writing commit messages) | the effect of *having* a skill, and the extra tokens, from the effect of the skill's *content* |
| **S**, skill | the skill, delivered as in §2 | the skill's content |

**Contrasts:**
- **S − P:** the skill's content.
- **P − A:** the effect of the delivery mechanism and the extra length.

## 4. DeepRead

### 4.1 Which text

**Three variants exist, all MIT** (`sources/deepread/`):
- the original in Chinese (xiehuan123);
- the author's English text submitted to alirezarezvani, with later citations added by that maintainer;
- the author's different English text submitted to sickn33.

**Proposed:** test one variant verbatim. That evaluates the published skill, not our edit of it.
- **Candidates:**
  - the sickn33 text: the author's own English, unchanged since merging;
  - or the alirezarezvani text, which has the maintainer's additions.
- **What verbatim keeps:**
  - parts that cannot apply, such as URL fetching, exports, and the Feynman and book modes;
  - the "~9,000 words" split threshold, a mistranslation of 9,000 Chinese characters.
- **Both are recorded as known properties of the skill, not corrected.**

**Decision 2:** which variant. And whether a second, adapted variant is wanted later, as a separate experiment
(adapted DeepRead against verbatim DeepRead).

### 4.2 Datasets and questions

**DeepRead's intended use** is reading prose material: papers, reports and books. Its claimed value is traceable
claims, meaning the evidence ledger, the four source labels and the gap-and-stop rule. It does not claim better
discovery.

**Staged:**
- **Stage 1, existing data:** `payments-r1000-with-context` with Q2, unchanged.
  - This keeps the dataset fixed and links the results to Experiments 006–009.
  - But it tests DeepRead outside its intended use: a table plus one paragraph.
- **Stage 2, a prose collection** in DeepRead's intended domain, with ground truth set before the runs, so the skill
  is judged where it claims to help.
  - The only prose ground truth the project already holds is in PDFs. The container cannot extract PDF text today.
  - So stage 2 needs either a prose collection supplied as text, or an extended environment.

**Decision 3:** whether stage 2 is wanted, and with which collection.

### 4.3 Measures

**The existing measures:**
- P1, P2 and P3 with evidence;
- final-answer accuracy;
- unsupported claims;
- completion;
- responses, tokens and time.

**Measures specific to DeepRead's claims** (judged by reading, against fixed rules):
- **Locators:** the share of factual claims that carry one (file and row, line or section).
- **Labels:** the share that carry one of the four source labels, and whether the label is right. For example, a
  computed total labelled as source fact counts as wrong.
- **Ledger:** whether one is present, and its completeness for the claims in the answer.
- **Gaps:** gaps stated, and claims that should have been stopped by the gap rule but were made anyway.
- **Number context:** whether numbers keep their unit, period and population.
- **Uptake:** whether the skill was read (catalogue arm), and how much of it, in characters and files.

### 4.4 Expectations, stated in advance (not results)

- If DeepRead works as it claims, S should reduce unsupported and mislabelled claims, against P.
- It need not change P1–P3 discovery.
- It may cost responses and tokens.

## 5. RLM

### 5.1 Two things to separate

1. **The RLM procedure without sub-calls.** This is the paper's "no sub-calls" ablation. The model keeps the
   document outside its context and works on it with code: probing the format, searching, chunking, counting in
   Python, and checking coverage.
   - The laboratory's `bash` and Python already provide this capability.
   - So this stage can test the procedure's text with no new capability.
2. **Full RLM with sub-model calls,** where code calls a model on pieces of the document. This adds a capability the
   laboratory does not have:
   - a sub-call facility reachable from the container, such as vladcioaba's standard-library helper pointed at an
     OpenAI-compatible endpoint like the local Ollama;
   - a network route or proxy;
   - an enforced call cap. The published runs made hundreds to thousands of sub-calls.

### 5.2 Which text

**No published RLM skill fits the laboratory verbatim.**
- brainqub3's needs `claude -p` and a writable state directory.
- vladcioaba's needs an endpoint.
- The paper's prompts assume a `context` variable and `llm_query`.

**Stage 1 (procedure only):** the options are:
- (a) the paper's no-sub-calls prompt from rlm-minimal (MIT), restated for files instead of a `context` variable;
- (b) the method sections of brainqub3's `SKILL.md` (MIT), with the sub-call steps removed.

Both are adaptations, so the adapted text would be preserved beside the original, with every change listed.

**Stage 2 (full):** vladcioaba's skill (MIT) is the closest to verbatim. It needs only an endpoint and a writable
state location.

**Decision 4:** stage 1's text, (a) or (b). And whether to do stage 2 at all, which requires extending the
environment.

### 5.3 Datasets, models and questions

**RLM's claimed value** is in tasks whose context exceeds what the model can hold, or degrades in, such as dense
aggregation over long inputs.

- **The existing collection is about 94 KB.** That fits within the 262K-token windows of `qwen3.8-27b`,
  `gemma4-31b` and `qwen3.6-35b-a3b`. It exceeded `gpt-oss-20b`'s 32,768-token window in Experiment 005, where that
  model paged the file and ran out of context.
- **Proposed models:**
  - `qwen3.8-27b`: comparable with Experiments 006–009;
  - `gpt-oss-20b`: the case where the document does not fit, so RLM's premise applies.
  - Both at their unchanged profiles.
- **Questions:**
  - S8 (Q1: a whole-table enumeration, close to RLM's aggregation tasks);
  - Q2 (open discrepancies);
  - both on `payments-r1000-with-context`, unchanged.
- **Optional, later:** a larger collection beyond every model's window, to test RLM where it claims most.

**Decision 5:** the models, and whether a larger collection is wanted.

### 5.4 Measures

**The existing measures**, as for DeepRead.

**Measures specific to RLM's claims:**
- **Context:** the largest prompt in tokens per run, and whether the context limit was reached ("cut short").
- **Reading:** wholesale reading (`cat` or paging the whole file) against probing and slicing.
- **Computation:** whether counts and aggregates were computed in Python, or asserted by the model.
- **Coverage:** whether coverage was checked before answering (for example, rows processed against rows present).
- **Stage 2 only:** the number of sub-calls, their tokens and time, the call-cap hits, and the cost of the sub-calls
  against the root model.

### 5.5 Expectations, stated in advance (not results)

- **For `gpt-oss-20b`:** S should reduce context exhaustion and wholesale paging, against P.
- **For `qwen3.8-27b`, whose window holds the file:** little effect on discovery is expected. The paper and the
  independent replication both report RLM hurting models that already handle the context well.

## 6. Runs and analysis

**Runs:**
- At least 5 per arm, model and question. Three per condition proved too few to separate effects in Experiments
  008–009.
- Arms interleaved and their order randomised within one sitting.
- Fresh sessions; the model loaded throughout.

**Rough cost, `qwen3.8-27b` at about 10 minutes a run:**
- 3 arms × 5 runs × 1 question ≈ 2.5 hours per skill and model.
- `gpt-oss-20b` runs take about 1–2 minutes.

**Judging:**
- Answers judged against `expected.json` and the skill-specific rules in §§4.3 and 5.4, written before the runs.
- Ideally blind to the arm, with answers shuffled and anonymised, as run-002's judge was.
- Uptake and procedure measures come from the traces, by script where possible.

**Analysis:**
- S − P and P − A per measure, with run-level values reported, not only means.
- With 5 runs per arm, differences are exploratory. The report would say so.

**Protocol:** written and committed before any evaluated run, as in Experiments 008–009.

## 7. Laboratory changes required, by stage

| Stage | Change | Scope |
|---|---|---|
| DeepRead stage 1; RLM stage 1 | a read-only skills mount and an optional catalogue entry in the system instructions; recording which skill files were read | the laboratory harness only; inactive in the baseline |
| DeepRead stage 2 | a prose collection as text (or PDF extraction in the image) | dataset, or environment |
| RLM stage 2 | a sub-call facility reachable from the container, an endpoint route, a call cap, and a writable state location | environment and harness; a new capability |

Production YADA is unaffected in every stage.

## 8. Decisions needed

1. The delivery: a catalogue entry, the full text inline, or both as arms.
2. The DeepRead variant, and whether an adapted version is wanted later.
3. DeepRead stage 2: a prose collection, and which.
4. RLM stage 1's text, and whether stage 2 (sub-calls) goes ahead.
5. The RLM models, and whether a larger collection is wanted.
6. The placebo skill's content.
7. Runs per arm: 5 proposed.
