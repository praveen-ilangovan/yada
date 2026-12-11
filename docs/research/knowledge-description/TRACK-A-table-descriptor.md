# Track A: the standalone table descriptor — research plan (draft for review)

Status: **draft for joint review, 2026-12-11.** Nothing here is approved or running. It revises the Phase 1 plan
(`eval/experiments/table-semantics/PLAN-phase1.md`, kept as written) in the light of the literature review (J-006),
Experiment 02 (J-008) and the alignment decisions (J-011).

## 1. The capability under study

**A table descriptor** takes a table, optional context and a generation configuration, and returns a description of
the knowledge the table contains. It is stateless: each request is independent, with no awareness of other requests,
other tables, collections or investigative objectives.

| | |
|---|---|
| **Input** | The table, as some representation of it (the research question of §3); optional context (caption, notes, headings, surrounding text, document-level information), assembled by the caller; a generation configuration |
| **Output** (conceptual, not a schema) | Structural facts; a first-class natural-language semantic description; terminological enrichment; provenance; uncertainties and limitations; generation and reproducibility metadata |
| **Not its responsibility** | Choosing or assembling context; extracting the table from a document; knowing other tables; queries, search, embeddings, the investigator; canonical storage |

**Principles** (J-011): statelessness; input-dependent richness (better input, richer description); descriptive
richness (the most meaningful, faithful information, not brevity; richness from understanding and coverage, never
from verbosity or inference). Describe the knowledge represented; do not investigate to establish new knowledge.
Direction or magnitude the table itself represents may be described; derived trends, comparisons, findings and
conclusions may not. Enrichment expresses the same knowledge in other words; it never widens its factual scope.

## 2. What a good table knowledge description is

Three dimensions (J-009), each evaluated on its own:

| Dimension | Covers | Ground truth from |
|---|---|---|
| **Structural understanding** | Row and column dimensions; headers and their hierarchy; units and scales; how observations and variables are organised (wide, long, transposed); groups, subtotals, totals; captions, annotations, notes | The logical table (Experiment 01 ground truth; Experiment 02 transcriptions); mostly checkable deterministically |
| **Semantic understanding** | Subject; entities and attributes; measurements and observations; relationships between dimensions; scope, period, place; qualifications; meaning of special values and notation | Per-table rubric targets (from the Experiment 01 inventories, relabelled, plus targets they lack); reviewed by the reviewers |
| **Semantic enrichment** | Abbreviation expansions, synonyms, domain terminology, conceptual relationships the table supports | Each term checked for correctness and support (as in Experiment 02's verification) |

And across all three: **faithfulness** (every claim supported by the input), **honest uncertainty** (what is not
stated is said to be not stated, without guessing), and **no investigation** (no derived findings).

## 3. Research questions

| | Question | Builds on |
|---|---|---|
| A-Q1 | What constitutes a good table knowledge description, and can the three dimensions be measured reliably (judge against people)? | J-004, J-005, J-006 |
| A-Q2 | Which input representations produce the best descriptions: extracted text, Markdown, HTML, structured JSON, DOCX XML, images, and hybrids of image or text with deterministic structure? | Phase 1 I1–I9; J-006 |
| A-Q3 | Does deterministic structural information improve the description, and which parts of it? | Phase 1 I8, I9 |
| A-Q4 | How much context is needed, and how well does the descriptor do without any (stating its limits)? | Phase 1 Run 2; J-011 decision 1 |
| A-Q5 | Must the whole table be presented? Which bounded representations (headers, rows, profiles, distinct values) keep descriptions complete, towards 1,000 × 100? | Phase 1 Run 3; J-006 (TableRAG, SpreadsheetLLM, AutoDDG) |
| A-Q6 | Which models, and which modalities, are needed? Can smaller or local models do it? | J-006 shortlist |
| A-Q7 | Is enrichment faithful, and does it add value beyond deterministic text (caption, headers, notes, Docling-style triplets)? | Experiment 02 methodological note 1 |
| A-Q8 | Do faithful, complete descriptions naturally distinguish similar tables? (An external property, not a descriptor goal.) | J-011 decision 3; Experiment 02 near misses |
| A-Q9 | What does description cost (tokens, time), and how should it be versioned and reproduced? | J-011 decision 7 |
| A-Q10 | Downstream: how do generated descriptions do on the frozen Experiment 02 benchmark, against the reviewed references and raw content? | J-008; J-011 decision 6 |

## 4. Evaluation

**Three kinds of fidelity, kept apart** (J-013). A gap in a description is attributed to where it arises:

| | Question | Compared | Measured by |
|---|---|---|---|
| **Input fidelity** | What of the artefact's knowledge reaches the descriptor? | The input representation (with its context) against the logical table and its document | Per rubric target, whether the input carries the information it needs (deterministic where possible: the input manifests already record what each representation carries) |
| **Description fidelity** | How faithfully does the descriptor represent what it was given? | The description against its input | Coverage of the targets the input carried; faithfulness of every claim to the input |
| **End-to-end coverage** | How much of the artefact's knowledge ends up in the description? | The description against the logical table and its document | Coverage of all targets, whatever the input carried |

A target the input did not carry counts against input fidelity and end-to-end coverage, never against description
fidelity. A claim not supported by the input is a description-fidelity error even if it happens to be true of the
artefact (it was not grounded in what the descriptor was given).

Per description:
- **Structural coverage:** structural facts stated correctly, checked against the logical table; deterministic where
  possible (header paths, units, groups, notes), judged otherwise.
- **Semantic coverage:** rubric targets conveyed, partly conveyed or missing.
- **Enrichment:** each added term or relationship classified as faithful or unsupported, and verified.
- **Faithfulness:** the description decomposed into atomic claims (TabEval-style), each supported, unsupported or
  contradicted, with an error category (number, name, unit, context, not checkable). Derived findings flagged as
  investigation, whether right or wrong.
- **Uncertainty:** whether the limitations that materially affect understanding are acknowledged (an unstated unit or
  period, an unexplained symbol), and whether each stated limitation is correct. Exhaustive lists of what the table does
  not contain are not sought and earn nothing.
- **Content that adds nothing:** statements that are neither supported nor informative are counted, as a quality
  problem in their own right.
- **Efficiency, reported separately:** input and output tokens, latency, cost, and coverage per token. Coverage and
  faithfulness are judged on their own, independently of efficiency: no length limit is imposed, and a shorter
  description is never preferred at the expense of coverage.

Across descriptions:
- **Discrimination (A-Q8):** for the near-miss groups (Experiment 01 has few; Experiment 02 has BT2/BT3, WF1/WF2,
  CB2/CB3/CB5/CB8), whether a reader, or a judge given two tables and one description, can tell which table it
  describes; and how far apart the descriptions are, against the raw tables.
- **Downstream retrieval (A-Q10):** generated descriptions in conditions B, C and D of the frozen benchmark, reported
  beside the reference descriptions and raw content. Run at milestones only; never used to choose between variants
  during development, so it stays a test, not a target.

Instruments: deterministic checks first; a cross-family judge (the generator's family never judges itself); human
calibration on a stratified sample, with agreement reported separately for coverage verdicts and claim labels.

## 5. Data

- **Development:** Experiment 01's 12 synthetic tables (controlled, full ground truth, invented vocabulary so models
  cannot lean on world knowledge).
- **Real-document check:** Experiment 02's 15 tables. Their reviewed descriptions are reference material, not gold.
  Because their queries are the frozen benchmark, these tables are used for milestone evaluation only.
- **Later:** a held-out set of real tables and queries (J-011 decision 6).

Input provenance is recorded per arm: observed (today's extraction), derived deterministically, inferred, or ground
truth (controlled; never presented as extracted by YADA). Realistic inputs from real documents wait for the shared
grid recovery (integration point I1).

## 6. Runs (each reviewed before the next is designed in detail)

| Run | Varies | Holds constant | Answers |
|---|---|---|---|
| A1 · Representation | 9 inputs (Phase 1 I1–I9) and 4 deterministic baselines (caption; + headers; + notes; Docling-style triplets) | 4 synthetic tables (T02, T03, T05, T09), full context, whole table, one model, prompt and settings | A-Q1 (first rubric and judge calibration), A-Q2 and A-Q3 for this model only, A-Q7 (first) |
| A2 · Context | None; caption; + notes; + headings; + surrounding text; + document-level | The best 2 inputs; tables + T06, T11 | A-Q4 |
| A3 · Size | Whole table; headers only; head and tail rows; samples; deterministic column profiles; bounded combinations | The best input and context; T08, T09 and larger generated variants | A-Q5 |
| A4 · Models and breadth | A second local model (`gemma4:31b`), a text-only model on text arms, one hosted reference; all 12 tables; and a small set of promising, meaningfully different representations from A1 (not only A1's best), to study model–representation interactions | Prompt, context and size strategy | A-Q6, A-Q2 (does A1's best input generalise?), A-Q1 (generality) |
| A5 · Real tables and downstream | Generated descriptions on Experiment 02's 15 tables | The chosen configuration | A-Q8, A-Q10 |
| A6 · Scale and efficiency | Generated tables towards 1,000 × 100; batching; model size | Bounded strategies only | A-Q5, A-Q9 |

Changes from the Phase 1 plan:
- The output is a structured record with a first-class description, not prose alone; the prompt asks for each part.
- The rubric covers the three dimensions explicitly; enrichment is its own dimension, with provenance per term.
- The describe-not-investigate boundary follows decision 4: represented direction or magnitude may be described.
- Descriptions are judged by atomic claims with error categories (literature review).
- B4 (Docling-style triplets) added as a deterministic baseline; image resolution and image tokens, and the model's
  build, recorded per call (literature review).
- Extraction fidelity moves to Track B; Track A reports, per arm, which information its input carried.
- A context-free arm is added in A2; downstream retrieval and discrimination are added as A5.
- Run 3 is built around deterministic profiles, with row sampling as a comparator (literature review).

## 7. Considerations assigned to Track A

- **Description provenance and versioning:** each description records the model and its build, prompt version,
  generation settings, input representation and its provenance, and the context supplied, so it can be regenerated and
  compared.
- **Generation efficiency at ingestion scale:** cost and latency per table, as a measured outcome (A6); the corpus has
  168 DOCX tables, and one document alone has 123 (mostly layout, see Track B).
- **Tables that carry no knowledge:** identifying them is Track B's; the descriptor, if given one, should say what it
  is (for example a layout or form table) rather than invent knowledge.

## 8. Out of scope for Track A

Context selection and input-bundle assembly (the caller's); extraction and grid recovery (Track B, shared later);
canonical storage; embedding and indexing design; ingestion integration; other artefact types.

## 9. First proposed step

Design A1 in detail for review: the structured output's first draft (as an experimental format, not a schema), the
revised prompt, the rubric for the four tables, the judge prompt with claim decomposition, and the estimate (Phase 1's
was about 2–2.5 hours of machine time and $2.50–4 for judging). No model is run before that review.
