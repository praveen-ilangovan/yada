# How YADA's text investigations have been evaluated, and what carries over to tables (2026-12-18)

Read-only review for the reviewers, before Workstream B's objectives are approved. Nothing was run or changed. Each
statement is **[measured]** (from a file named) or **[interpretation]**.

**Sources:**
- the main benchmark: `eval/corpus/benchmark/` (`questions.json`, `ground_truth/`, `hybrid-rubric.md`,
  `EVALUATION-PHASE-2026-11.md`);
- the evaluations: `evaluations/eval-2026-11-29/` (the v0.1 baseline), `hybrid-2026-11-26/`,
  `context-workflow-2026-11-29.md`, `regression-2026-12-16/`, `workstream-a-2026-12-16/`;
- the scripts: `eval/benchmark_metrics.py`, `eval/build_evaluation_package.py`, `eval/analyse_hybrid_evaluation.py`,
  `eval/revalidate_citations.py`;
- the limitations and contracts: `docs/agent-limitations.md`, `docs/tool-review/12-read-coverage.md`, ADR 0001.

## Summary

- **We already have a researcher's evaluation for text, and it is stronger than the table work.**
  - Ground truth separates verbatim evidence from interpretation.
  - Each answer component lists the required claims and the evidence passages each claim rests on.
  - A validated multi-judge rubric scores correctness apart from grounding.
  - Every trace records which evidence passages reached the investigator, and how.
- **Two things were never done:**
  - Joining what was acquired to what was required, claim by claim.
  - Reading correctness against acquisition.
- **Coverage figures exist but are deliberately "not a quality measure".** Effort is measured in detail but never
  related to what a question needs.
- **Depth is entirely the model's choice** (AL-09, open). Unsupported answers built from the model's own knowledge go
  undetected (AL-16, open). The investigator's own coverage tools go unused (AL-10, open).
- **Tables fit this framework without a separate methodology [interpretation].** A table cell, row or total is an
  evidence item like a passage. Distributed table evidence is the same problem as distant-connection or
  multi-evidence text questions.
- **What is genuinely missing is common to text and tables:**
  - a claim-level sufficiency measure;
  - evidence-distribution labels on retrieval units;
  - calibration of effort to need;
  - repeat runs;
  - ground truth for most questions.

## 1. Questions with evidence across FEUs, sections and documents

**The question set [measured]** (`questions.json`, 50 questions, written independently of YADA):
- 34 analytical, 4 cross-document, 8 factual controls, 4 unanswerable or false-premise.
- Each is tagged with capabilities from a fixed vocabulary:
  - `distant-connection` (19 questions);
  - `multi-evidence`, `synthesis`, `comparison`, `contradiction`, `evolution`;
  - `cross-document`, `factual-lookup`, `abstention`, `false-premise`.

**Ground truth exists for 10 questions** (W3, R4, M4, X3, U4, N1, H3, X2, C8, U2). Their evidence spread, from the
files:

| Q | Evidence passages | Documents | PDF pages spanned | Chapters or sections (approx.) | Required claims | Claims needing more than one passage |
|---|---|---|---|---|---|---|
| W3 | 14 | 1 | 466–1641 | 4 | 11 | 4 |
| N1 | 16 | 1 | 276–373 | 6 | 12 | 4 |
| H3 | 19 | 1 | 126–137 | 7 | 10 | 8 |
| R4 | 12 | 1 | 32–57 | 5 | 8 | 6 |
| M4 | 11 | 1 | 13–88 | 5 | 8 | 5 |
| X2 | 15 | **2** | 8–175 | 5 | 7 | 7 |
| X3 | 13 | **2** | 2–262 | 5 | 7 | 6 |
| C8 | 6 | 1 | 141–171 | 3 | 5 | 2 |
| U4 | 6 | 1 | 4–20 | 3 | 5 | 1 |
| U2 | 2 | 1 | 6–13 | 1 | 2 | 1 |

**Assessment:**
- The text benchmark already tests evidence distributed across sections (all 8 analytical questions with ground
  truth) and across documents (X2, X3).
- Distribution is described by capability tags and page locations. It is **not labelled on retrieval units**: no
  count of FEUs, sections or blocks a sufficient answer needs.
- Some questions without ground truth ask for **complete coverage**: A3 (every virtue Book I credits to someone),
  F2 (the Papers' whole case), N3 (every missed opportunity against the recommendations). The text counterpart of
  table aggregation exists, but is unannotated.

## 2. How sufficient evidence was defined and annotated

**The ground truth schema [measured]** (`ground_truth/<Q>.json`; `make benchmark-verify` checks every quote against
its page):
- **`evidence`:** verbatim quotes, each with document, PDF page, structural location and a neutral statement of what
  it says. Evidence is kept apart from interpretation.
- **`components`:** the parts of a correct answer. Each holds **required claims**, and each claim names the evidence
  passages that support it.
- **`acceptable_interpretations`** and **`incorrect_conclusions`**.
- **`scoring.evidence_matching`:** "a cited passage counts if it is one of the evidence passages or another passage
  stating the same thing in the same chapter". Alternative evidence is therefore admitted.

**The hybrid rubric (§3)** turns these into tagged criteria, set before any answer is seen:
- gate, core and supporting criteria, each with its evidence IDs;
- the reasoning demand;
- errors classed minor, major or critical;
- accepted alternatives.

**Assessment:**
- This is a **claim-level definition of sufficiency**: the evidence a core claim needs, with equivalents allowed. It
  is what the table annotations lack, since they name only the answer cell (REVIEW §2).
- It was written for judges, not for a trace measure. The "same thing in the same chapter" rule needs a judge to
  apply, so the claim–evidence links have never been used mechanically.

## 3. How acquisition and coverage were measured

**Per passage, from traces [measured]** (`benchmark_metrics.py`): each ground-truth passage is classed by a
normalised prefix match.
- **Read:** its quote appears in a reading tool's result.
- **Glimpsed:** it appears only in a search or listing.
- **Not shown.**

Notes, coverage, metadata and event replays are excluded as "not evidence".

**Reported:**
- **run-006:** evidence read in full or seen, of 56 passages. gpt-6-luna read 3 of 56; gpt-6.2-sol read 36.
- **eval-2026-11-29**, of 114 passages, "recorded, not interpreted":

  | | Shown | Read |
  |---|---|---|
  | Qwen3.6 | 81 | 56 |
  | Gemma 4 | 56 | 18 |
  | Sol | 101 | 56 |
  | GPT-6 Luna | 77 | 15 |

- **The plan's stated limitation:** content coverage is recorded at tool time; neither it nor citation validity is
  a quality measure.

**The investigator's own coverage** (tool review 12, since 2026-11-28):
- Every content block, tables included, is covered, partially covered, uncovered or unavailable, as tools present it.
- The investigation state shows per-document coverage after each call, and `read_coverage` reports it by section.

**Assessment:**
- **Acquisition is measured at passage level only.** It is never rolled up to "were the passages for core claim k
  shown?". Coverage is a count over all passages, so a high count can still miss a core claim's only passage.
- **Read vs glimpsed is a path, not sufficiency.** run-006 shows Astra reaching the same scores from search
  excerpts (23 read) as Sol from full reads (36).
- **The prefix match has not been checked** against manual inspection.
- **Content coverage records what was presented to the model.** No evaluation has used it as a measure, and models
  have not used it (§5).

## 4. Correctness against evidential support

**Distinguished, by the rubric [measured]:**
- Correctness (30%) owns false statements. Evidence grounding (25%) owns uncited, unsupported, mis-located or invented
  citations.
- "One owner per deficiency": a true claim with no supporting citation loses grounding, not correctness.
- Judges receive the text of each cited passage, and check support against it.

**Separately, operationally (ADR 0001):** citation validity (valid, partially valid, unverifiable) checks only that
cited keys were shown in the session.

**Validated [measured]:**
- Hybrid evaluation 1: three judges ranked eight runs identically (rank correlation 1.00), and agreed within one point
  on 92–100% of scores per dimension.
- Limitations recorded:
  - judges not fully blind;
  - the agent judge is the same family as Mike;
  - seven disagreements never adjudicated;
  - ceiling at the top.
- eval-2026-11-29 used five, then three, fresh blind agent judges. The AL-21 citation fix was reassessed blind.

**Not distinguished:**
- **The judge never sees the trace**, by design (rubric §2.4.5). So grounding is support *by what was cited*, not
  support *by what was acquired*.
- **AL-16 (open):** when an investigation misses evidence, the answer fills the gap from the model's knowledge.
  Evidence: W3, Gemma 4 and Qwen3.6 never reached Austerlitz or the final illness, and made major errors.
  - Grounding catches it only when the citation is visibly wrong.
  - A correct claim from prior knowledge, cited to a loosely related passage the model did see, can pass.
- **The table track's simpler verdicts** (correct, partial, wrong, with `evidence_ok`) are coarser than the rubric.
  `evidence_ok` comes closest to grounding.

## 5. How effort was evaluated

**Measured per question [measured]:**
- completion path and status (submitted, unsubmitted, failed);
- processes and resumes, model and tool calls by tool, failed calls;
- input, cached, output and reasoning tokens, and the largest context;
- wall time and API cost.

These are reported as "investigation behaviour" and "operational performance", apart from answer quality, never
mixed into it.

**What effort has shown:**
- The same questions get 14 to 145 tool calls (AL-09).
- Step-limit pauses: 15 in eval-2026-11-29, all resumed.
- Unproductive searches are repeated (AL-17).
- Notes, coverage and history tools go almost unused: one `create_note` in run-005, none in run-006, no
  `read_coverage` (AL-10).

**Assessment:**
- Effort is well instrumented but **never related to need.** No analysis asks whether effort rose with the evidence
  a question requires, or whether stopping preceded the evidence.
- The harness requires no coverage before an answer (AL-09). Completion criteria are prompt text only.

## 6. What can be reused for Workstream B

| Asset | Status | Reuse for tables |
|---|---|---|
| Ground truth schema: evidence apart from interpretation; components → required claims → evidence; alternatives, errors | Used on 10 questions; quotes verified | **Directly.** A table evidence item is a cell, row, total or caption, with its location. An aggregation's component lists every row it needs; "a stated total *or* the rows" is an alternative |
| Hybrid rubric (gate, core, supporting; five weighted dimensions; one owner per deficiency) | Approved; three-judge agreement validated | **Directly**, for investigative table questions. The correct/partial/wrong verdict can stay for factual controls |
| Blind package and judging (`build_evaluation_package.py`, shuffled, sealed key, cited passages attached) | Used in four evaluations | **Directly**. repeat-001 used the same pattern |
| `analyse_hybrid_evaluation.py` (quality, agreement, Spearman) | Used | Directly |
| Passage acquisition from traces (`benchmark_metrics.py`: read, glimpsed, not shown) | In every report; unvalidated | **With extension:** match table evidence items (values with their row and column identifiers) on the representation the tools return. `expansion/analyse_sessions.py facts` already does this, by path |
| Effort and operational measures (`benchmark_metrics.py`, `run.json`) | Mature | Directly |
| Content coverage (investigation state, `read_coverage`) | Implemented, tables included; unused by models, never evaluated | **As a measure:** whether a whole table, or its units, was presented |
| Execution-status reporting (completion, submitted quality, end-to-end) | Approved | Directly |
| Capability vocabulary (`distant-connection`, `multi-evidence`, `cross-document`…) | In use | **Extend**, rather than a table taxonomy: complete coverage, aggregation, anomaly or inconsistency, whole-artefact understanding apply to text and tables alike |
| Pre-registered criteria, run log, discrepancy record (repeat-001) | Used once | Directly |

## 7. What is validated, and what is missing

**Validated:**
- the ground truth quotes (`benchmark-verify`);
- the hybrid rubric's inter-judge agreement and ranking stability (five questions, eight runs);
- judge stability on simple verdicts (repeat-001: 46 of 48 against run-001);
- the trace instrumentation's arithmetic (tokens and costs equal the ledger).

**Measured but never validated or interpreted:**
- passage acquisition (prefix match), recorded "not a quality measure";
- content coverage.

**Genuinely missing, for text and tables alike:**

| | Missing | Why it matters |
|---|---|---|
| M1 | **Claim-level acquisition:** for each core claim, whether a sufficient set of evidence was shown | The only measure of "acquired sufficient evidence"; the links exist in the ground truth but have never been joined to traces |
| M2 | **Correctness × acquisition reading** (well-founded, unfounded, comprehension failure, acquisition failure) | Separates luck and prior knowledge from investigation (AL-16) |
| M3 | **Support by acquired evidence**, not only by cited evidence | Judges never see the trace |
| M4 | **Distribution labels on retrieval units** (FEUs, sections, blocks, documents a sufficient answer spans) | Needed to ask "irrespective of distribution" for text as well as tables |
| M5 | **Calibration:** effort against need, and whether stopping preceded sufficiency | AL-09 is open and unmeasured |
| M6 | **Ground truth for most questions:** 40 of 50 have none, including the complete-coverage ones (A3, F2, N3) and 7 of 8 factual controls | Limits the question classes that can be scored |
| M7 | **Repeat runs** (carried forward 2026-11-27, not done for text; repeat-001 shows about ±0.1 swings) | Small differences are unreadable |
| M8 | **Validation of the acquisition matcher** against manual reading | M1 rests on it |

## 8. Implications for the Workstream B review (for discussion)

- **Frame B as an extension of the investigator evaluation, not a table benchmark [interpretation].**
  - Adopt the text ground-truth schema and the hybrid rubric for table questions.
  - Extend the capability vocabulary with complete coverage, aggregation, anomaly or inconsistency, and whole-artefact
    understanding.
  - Label distribution on retrieval units for text and tables alike.
- **The REVIEW's proposed measures map onto existing assets:**
  - A, correctness: the rubric's correctness and completeness.
  - B, acquisition: M1, built on `benchmark_metrics.py` and `analyse_sessions.py facts`.
  - C, support: grounding plus M3.
  - D, effort: existing.
  - New work is M1–M5, not a new framework.
- **A mixed question set becomes possible:**
  - the 10 text questions with ground truth, unchanged;
  - text complete-coverage questions given ground truth (A3, F2, N3);
  - table questions in the REVIEW's classes;
  - all judged and measured the same way. Whether YADA handles distributed evidence differently in tables and in
    text would then be measured, not assumed.
- **Revisions to REVIEW.md this suggests** (once you have reviewed this):
  - B-O1 to B-O4 restated for evidence of any kind, with tables as the case under study;
  - the measures tied to the rubric and to M1–M5;
  - text questions included as controls and comparators.
