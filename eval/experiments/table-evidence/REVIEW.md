# Workstream B re-examined: can YADA acquire sufficient table evidence? (2026-12-17)

> **Status (2026-12-18):** Decision 1, the objectives, is approved with refinements (§1.1, J-055). Decision 2, the
> corpus, is approved in direction (§4.4, J-056). The methodology
> extends the text-investigation framework (`TEXT-METHODOLOGY.md`), with text as a comparator. §4 is the proposal
> before that decision; it is to be revised once decisions 2–5 are taken. Nothing has been run.

Review for discussion (J-053). Read-only: no session run, no code, prompt, tool or representation changed. Each statement
is **[measured]** (from a file or result named) or **[interpretation]**.

**Research question (reviewers):** *Can YADA recognise and acquire sufficient table evidence to answer a question,
irrespective of how that evidence is distributed across retrieval units?*

## Summary

1. **The objectives no longer match the question.** Workstream B as agreed (`docs/investigator-interface-plan.md` §0)
   asks how best to read *one discovered table*. Its candidates are all representations or specialist models. Its
   comprehension motive leaned on run-001's Raw degradation, which did not reproduce (J-052). It defines no notion of
   evidence sufficiency, of effort matched to the question, or of evidence spread over several tables or documents.
2. **The corpus is rich enough; the questions are not.**
   - **Tables:** the evaluation documents already hold tables that production splits into 10–23 retrieval units, and
     related table families.
   - **Questions:** almost every table question is answered by one cell or one row in one unit. Even "highest" and
     "total" questions are answered from a stated total or one cell.
3. **Nothing measures sufficiency yet.**
   - Judged answers exist for one PDF and 24 questions (run-001, repeat-001).
   - The evidence annotations name the answer cell, not the set of evidence needed to justify the answer.
   - No run has measured whether an investigator saw enough.
4. **Proposed:** a baseline on the current implementation over questions graded by how their evidence is distributed.
   - Four separate measures: answer correctness, evidence acquisition, support for the answer's claims, and effort.
   - Factual controls show whether Raw's efficiency is kept.
   - No new tools, representations or prompts.

## 1. Workstream B's objectives against the research direction

What B says now (plan §0, `TABLE-DISCOVERABILITY.md` §1.8): *"Having discovered a relevant table, what is the most
effective way for an investigator to retrieve, understand and use its contents as evidence?"*

| Element of B | Fit with the research question | Assessment |
|---|---|---|
| Unit of study: "a relevant table", once discovered | The question is about evidence wherever it lies: rows far apart, several tables, several documents | **Too narrow.** Assumes one table, and assumes discovery is done |
| Candidates: indexed or structured representations, whole tables or portions, visual content, specialist models | The reviewers rule out new representations, tools and prompts before a baseline | **Premature.** Every candidate is a means. None is a measurement of the current capability |
| Motive: comprehension of flattened table text | run-001's Raw-vs-Base gap did not reproduce. Gemma 4 answered 23 of 24 correctly from search hits alone (J-052) | **Weakened.** Comprehension errors exist (Qwen3.6, in both conditions), but no longer justify B on their own |
| Known limitation: headerless continuation fragments | Directly about evidence split across units | **Kept.** A concrete instance of the question |
| Known limitation: DOCX reads return Word XML | Matters when an investigator reads a large DOCX table | **Kept as a possible cause.** Not an objective until a baseline shows it matters |
| Sufficiency, completeness, effort matched to the question | Central to the question | **Missing** |

Related plans:
- **Track B draft** (`TRACK-B-tabular-access.md`, 2026-12-11): extraction fidelity, grid recovery, canonical
  representation, selective access, scale. These are possible *means* for later. B1 (the fidelity audit) is done.
  B-Q7 and B-Q8 (selective access, scale) are the parts nearest the new question, but they are infrastructure.
- **Table investigation baseline** (`table-indexing/PROPOSALS.md` A, not run):
  - Closest to what is needed. Its outcome classes already separate acquisition from correctness:
    - not discovered;
    - discovered but not read;
    - read but wrong;
    - correct through prose;
    - citations insufficient.
  - But its 183 questions are single-fact discovery questions, so it would measure lookup, not sufficiency.

### 1.1 Revised objectives: approved 2026-12-18 (Decision 1, J-055)

The restatement first proposed here (B-O1 to B-O4, 2026-12-17) was revised after the review of the text-investigation
methodology (`TEXT-METHODOLOGY.md`, J-054). It was then approved with the reviewers' refinements. This section
supersedes it.

**Framing:**
- YADA is fundamentally a researcher and investigator, and tables are one form of evidence within that capability.
- Workstream B keeps tabular evidence as its immediate subject.
- Its evaluation methodology must apply to evidence of any kind. It reuses and extends the existing
  text-investigation framework (ground-truth schema, hybrid rubric, blind judging, trace measures); it does not build
  a separate one for tables.
- Textual evidence is included as a comparator, to establish whether differences in investigative performance are
  specific to tables or more fundamental.

**Research question:** *Can YADA recognise and acquire sufficient evidence to answer a question, irrespective of how
that evidence is distributed across retrieval units?* Tables are the case under study, and text is the comparator.

**Objectives:**
- **B-O1 · Investigative capability (baseline):** on the current implementation, establish whether YADA conducts a
  sound investigation. For each question, measure separately:
  - whether it acquires sufficient evidence;
  - whether it uses that evidence correctly;
  - whether its answer is correct;
  - whether its claims are supported.
  Report all of these by how the evidence is distributed, and by evidence kind (table, text, mixed).
- **B-O2 · Diagnosis:** where an investigation falls short, locate the failure:
  - the need was not recognised;
  - the evidence could not be reached;
  - it could not be held (step or context budget);
  - it was acquired but misinterpreted or misused.
  Establish whether the failures are specific to tables or shared with text.
- **B-O3 · Investigative efficiency:** only once capability is established, assess whether effort is proportionate to
  what the question requires. Simple questions should stay as cheap as Raw showed (J-052); questions needing
  distributed or exhaustive evidence should receive enough investigation.
- **B-O4 · Research directions:** only after B-O2's diagnosis, and aimed at the failures found. Candidates are open,
  and none is predetermined:
  - delegation;
  - deterministic computation;
  - specialist agents;
  - alternative representations, and the representations and tools in today's candidate list.

**Distinctions to preserve:**

| | Distinction | Consequence for measurement |
|---|---|---|
| 1 | **Acquisition vs utilisation:** acquiring sufficient evidence does not mean interpreting or using it correctly | Acquisition is measured from traces. Utilisation is judged against acquired evidence. Neither is inferred from the other |
| 2 | **Sufficiency vs exhaustive coverage:** the evidence required depends on the question; exhaustive reading is necessary for some investigations and unnecessary for others | Each question's ground truth states its sufficient evidence set(s), and whether sufficiency requires exhaustive coverage. Coverage is never scored as a good in itself |
| 3 | **Capability vs efficiency:** soundness first, proportionality second | Efficiency is assessed only on questions where capability is established, and against what each question needs |
| 4 | **Four measures stay separate:** answer correctness, evidence acquisition, evidential support, investigative effort | Reported side by side, never combined into one score |

**Not decided by this approval:** the corpus, the question count, models, sampling, production limits, and whether
this baseline replaces `table-indexing/PROPOSALS.md` A (§4.4, decisions 2–5).

## 2. The evaluation corpus and questions: what exists

| Set | Questions | Tables | Judged answers | Evidence annotation |
|---|---|---|---|---|
| Main benchmark (`eval/corpus/benchmark/questions.json`) | 50, prose only | none used | many runs | none for tables. Its capability taxonomy (distant connection, multi-evidence, contradiction, cross-document) is a model to reuse |
| BERT (`table-raw-baseline/questions.json`) | 30 (24 with a gold table) | 8 small PDF tables, **each one unit** | run-001 and repeat-001: Qwen3.6 ×2, Gemma 4 ×1, Base and Raw | gold table; expected answer; evidence text |
| Expansion, Corpus A (`expansion/questions/corpusA.json`) | 131 | 70 table blocks in 7 real documents (PDF, DOCX, Markdown) | **none** (analyser stopped at 15 of 574 sessions, unjudged) | evidence items (value + identifiers) and labels: extraction, co-location, spread |
| Expansion, Corpus B (`corpusB.json`) | 52 × 3 formats | 12 synthetic tables (Experiment 01), constructed ground truth | none | as Corpus A |
| discovery-001 (`table-ter/discovery-001/questions.json`) | 16 | 3 tables | analyser found all (discovery only) | table and region |
| Experiment 01 (`table-semantics/dataset/`) | 181 description facts | the 12 synthetic tables | description scoring, not answers | every cell, header path, note, by construction |

### Capability coverage **[measured from the question files]**

Production unit counts are from `table-indexing/runs/run-001/acceptance.json`. Of 114 table blocks, 32 span more
than one unit and 5 span 10 or more.

| Capability | Existing questions | Judged | Assessment |
|---|---|---|---|
| **Factual lookup in one unit** | BERT lookups (8) and most of Corpus A/B (lookup 54, distinguish 27, paraphrase 41, explicit 16) | BERT only | **Covered**; the efficiency control |
| **Reasoning across rows and columns of a small table** | BERT comparison and derived (10: R05, R06, N05, N08…); Corpus A/B comparison (25: S-02, S-10, D2-T04.3, I21…) | BERT only | **Partly covered**, only within one unit |
| **Comparing rows far apart** (hundreds of rows) | **None.** The large tables carry only lookups: t08 (260 rows, 17 production units) S-04 to S-06; t09 (147 rows, 10 units) S-07, S-08; privacy T10 (859 rows, 23 units) P-02, I12 | – | **Gap**; the material exists |
| **Aggregation needing complete coverage** | **None genuine.** S-06 "total parts cost" reads the table's Total row; I23 "dirtiest on average" reads a Mean column; S-02 "highest in December" needs one column of one unit | – | **Gap** |
| **Anomalies, inconsistencies, patterns** | Explaining a *flagged* anomaly: N06 (80.5 vs 82.1), S-03 and D2-T02.4 (why a value is missing). No question asks the investigator to *find* one | BERT N06 | **Gap** for detection; a few explanation questions |
| **A table as a whole** | Discovery-level "which table shows X" (S-11, S-12, discovery-001); BERT conceptual on small tables (R08, R09) | BERT only | **Gap** for large tables |
| **Relationships across tables** (one document) | 15 questions with gold in 2–3 tables (some any-of): concrete family (X-C2, X-C3, C-02, I14), wellbeing (W-02, X-D4, I05), privacy (D2-XR.2, P-02, I12), B-R12 | BERT R12 and R13 only (any-of gold) | **Thin**, unjudged |
| **Relationships across documents** | **None.** Corpus A's documents are unrelated; Corpus B's are unrelated by design | – | **Gap** |
| **Effort matched to the question** | Never measured. Observed only: Raw sessions 2.7–3.7 tool calls; the C-01 pilot used all 24 steps without answering | – | **Gap** |

### How evidence is annotated today **[measured]**

- **Spread** (`expansion/labels.json`, units holding a question's evidence items): Corpus A 95 questions at 1 unit,
  15 at 2, 3 at 3. Corpus B: 1 unit everywhere except 5 DOCX questions at 2.
- **Spread was computed on the research's Raw units**, before Milestone 1. Example: privacy T10 had 443 Word-XML units
  there; production has 23 Docling-HTML units. It must be recomputed on production FEUs.
- **Evidence items name the answer cell, not the evidence that justifies it.**
  - S-02's items are the winning site's December value. Proving it is the highest needs every site's December value.
  - S-06's item is the Total row.
  - The annotation cannot say whether an investigator saw *enough*.
- **Sufficiency measured so far:**
  - run-001's judge rated whether the gold table's text *could* answer (21 of 24 yes): input sufficiency, not
    acquisition.
  - repeat-001's "gold shown" rule works at table level, not item level.
  - `expansion/analyse_sessions.py facts` records, per evidence item, whether and by which path it reached the model.
    It is tested on the pilot only.

## 3. Gaps

| | Gap | Consequence |
|---|---|---|
| G1 | No questions whose evidence spans many units of one table (distant rows) | The core of the question is untested |
| G2 | No aggregation or anomaly-detection questions with verifiable ground truth | Cannot test complete coverage, or over-confident completeness |
| G3 | No whole-table questions on large tables | Cannot test "understanding a table as a whole" beyond one unit |
| G4 | No cross-document table questions; cross-table questions few and unjudged | Relationships untested |
| G5 | Evidence annotated as answer cells, not sufficient sets; no judged run measures acquisition | Correctness and sufficiency are conflated: a correct answer may rest on luck, prose or a stated total |
| G6 | No effort or calibration measure by question type | Cannot show that simple questions stay cheap while complex ones go deeper |
| G7 | Spread labels predate production FEUs | Existing distribution labels are wrong for production |
| G8 | Scale and domain: the largest real table has 859 rows; no multi-year, multi-document records of one schema | The "accountant over years of records" case has no analogue in the corpus |
| G9 | One sample per cell; judged table history for two local models only | Run-to-run variation of about ±0.1 (J-052) hides small effects |

## 4. Proposed baseline on the current implementation (for discussion; nothing run)

> **Pending revision after Decision 1:**
> - the classes apply to text and mixed evidence as well as tables;
> - ground truth follows the text schema (components, required claims, evidence; whether exhaustive coverage is
>   required);
> - A is scored with the hybrid rubric for investigative questions;
> - acquisition is measured per required claim (`TEXT-METHODOLOGY.md` M1);
> - efficiency (calibration) is read only where capability is established.

**Principle:** measure the system as it is. The code is today's production code at `HEAD`, unchanged: tools, prompts,
representations, retrieval and agent defaults. Where a production limit (steps, prompt budget, 32k window) ends a
session, record it as a finding; do not raise it.

### 4.1 Questions graded by how their evidence is distributed

Each question gets three things:
- the answer;
- its **sufficient evidence set(s)**: the minimum evidence that justifies the answer, with alternatives where they
  exist (a stated total, or the rows that sum to it);
- distribution labels computed on **production FEUs**: units, tables and documents spanned, and the row distance
  between items.

| Class | What it needs | Source |
|---|---|---|
| D0 · Single-unit fact | One cell or row (efficiency control) | Reuse BERT and a stratified subset of Corpus A/B |
| D1 · Multi-row, one unit | Comparison or derivation inside one unit | Reuse (BERT, S-02, S-10, I21…), with sufficient sets added (e.g. every December value for S-02) |
| D2 · Distant rows, one table | Items in different units of one large table | New, on t08, t09, privacy T10 (and T8/T9) |
| D3 · Complete-coverage aggregation | Count, sum, extremes or filters over a multi-unit table, **with no stated total** | New; synthetic t08/t09 give computable ground truth |
| D4 · Anomaly or inconsistency, unprompted | Find what does not fit (a value against a total, a gap, a break in a series) | New. Natural cases where they exist; constructed ones need a decision (§4.4) |
| D5 · Whole table | What the table shows, its structure, its trend | New, on large tables |
| D6 · Across tables, one document | Join or compare 2+ tables | Reuse the 15 multi-table questions, and add more |
| D7 · Across documents | Same quantity in several documents | New; needs related documents (§4.4) |
| Controls | Absent and unanswerable; "completeness traps" whose stated total contradicts the rows, or which ask about rows that do not exist | Reuse, and new |

Indicative size: about 8 questions per class, roughly 70 questions, a third reused. Questions should come from an
independent, blind writer, as in the expansion. Every ground truth is verified deterministically where the table is
synthetic.

### 4.2 Measures, kept separate

| | Measure | How |
|---|---|---|
| **A · Correctness** | correct, partial, wrong or not found | Blind judge, the existing rubric (as in repeat-001) |
| **B · Acquisition** | Coverage = required evidence shown ÷ required; *sufficient* = one sufficient set fully shown; the path (search hit, reading tool, prose) and the call | Mechanical, from the session trace: `analyse_sessions.py facts` extended to sufficient sets |
| **C · Support** | Whether the answer's claims rest on acquired evidence. Completeness claims ("all", "the highest", "the total", "none") are checked against coverage | Judge, with B's facts; mechanical checks where possible |
| **D · Effort** | Tool and model calls, tokens, duration, steps, resumes, step-limit and budget stops, curator use | Mechanical (as in repeat-001) |

**The main reading is A × B:**

| | Sufficient evidence acquired | Insufficient |
|---|---|---|
| **Correct** | well-founded | unfounded (luck, prose, a stated total, prior knowledge) |
| **Not correct** | comprehension or reasoning failure | acquisition failure |

**Calibration** is effort by class, set against D0. D0 effort and accuracy should match repeat-001's Raw figures.

### 4.3 Runs

- **Models:** Qwen3.6 and Gemma 4, both on the 32k profile, as in repeat-001.
- **Sampling:** one sample per question, plus a repeat of a subset (for example D2/D3) to estimate variance, given
  what repeat-001 showed.
- **Before the full run:**
  1. Agree classes and measures.
  2. Recompute production distribution labels for the reused questions (deterministic).
  3. Write, verify and freeze the new questions and sufficient sets.
  4. Record the criteria before execution.
  5. Pilot about 10 sessions to validate the trace measures.
  6. Full run.
  7. Blind judging.
- **Time, rough:**
  - About 140 sessions in all.
  - Qwen3.6 D0 sessions ran a median 25–34 s, Gemma 4's 83–142 s.
  - D2–D7 sessions are likely longer; how much longer is unknown.
  - The full run would take about 4–8 hours. To be firmed up by the pilot.

### 4.4 Decisions for the reviewers

1. **Objectives:** **approved 2026-12-18 with refinements** (§1.1, J-055).
2. **Corpus:** **approved 2026-12-18 (Decision 2, J-056):** staged. Existing corpus; constructed records of a coherent
   fictional organisation, with prose-only twins in separate libraries; real multi-year records later. Text
   comparator: the 10 ground-truth questions plus A3, F2, N3. The Privacy Act–Acts Interpretation Act link was
   checked (`checks/ACTS-CROSS-DOCUMENT.md`). NIST deferred. The constructed corpus's design, size and inventory are
   pending (`CONSTRUCTED-CORPUS-DESIGN.md`).
3. **Limits:** hold production agent limits fixed (recommended, as the baseline). Possibly add a second arm with a
   larger context window, to tell budget limits from investigative behaviour; that arm is a configuration change only.
4. **Models and sampling:** as in §4.3, or another choice.
5. **Reuse of the stopped expansion:** this baseline would take the place of `PROPOSALS.md` A's 287-session
   single-fact run. A D0 subset would carry its comparison forward.
