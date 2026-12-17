# What the existing evaluations say about answering from tables (2026-12-17)

Read-only review of evidence already collected. No session was run or re-run, no answer was judged or re-judged, and
no code was changed. Each statement is marked **[measured]** (in a judged result or a recorded trace) or
**[interpretation]** (an inference from one).

## Answer in brief

- **Judged answers to table-dependent questions exist in one evaluation only:** the raw-table baseline on BERT,
  `table-raw-baseline/runs/bert/run-001`.
  - Format: PDF.
  - Questions: 24 with a gold table.
  - Model: one analyser, `qwen3.6:35b-a3b`, one sample per question.
  - Conditions: Base (tables readable, not searchable) and Raw (tables also searchable as flat text).
- **On those 24 questions [measured]:**
  - Base: 24 correct.
  - Raw: 18 correct and 6 partial.
  - No answer to a table question was judged wrong.
- **A table comprehension problem is demonstrated, but it is narrow [interpretation]:**
  - It occurs when the analyser answers from flattened PDF table text in a search hit, without the surrounding prose.
  - Evidence: three or four of the six partial answers, from one document and one model.
  - When the analyser read the same text through `read_section`, together with the prose, it answered correctly.
- **The evidence cannot separate representation from investigator behaviour.** Raw and Base gave the same table text;
  the difference was where it was read and when the analyser stopped.
- **None of these representations has a judged answer:** Markdown tables, DOCX tables (Raw XML, Docling HTML, Docling
  Markdown, D or E), the approved Milestone 1 representations, and generated descriptors.
  - For DOCX, investigators have never been given anything but Word XML to read.
  - No production or benchmark session has read a table block.
- **So whether DOCX or Markdown tables cause a comprehension problem is unknown, not shown to be absent.** The same
  applies to whether a Docling-derived reading representation would help.

## 1. Which evaluations hold table-dependent questions with judged answers?

| Evaluation | Table-dependent questions | Sessions with answers | Judged? | Model(s) |
|---|---|---|---|---|
| **BERT raw-table baseline, run-001** (`table-raw-baseline/runs/bert/run-001`) | 24 of 30 (plus 4 absent, 2 prose controls) | 60 (Base and Raw) | **Yes**: blind, independent agent, with a sufficiency rating per table (`judgements.json`) | `qwen3.6:35b-a3b` |
| BERT descriptor condition (`runs/bert/descriptor-001`) | same 24 | 30 | **No**, by decision (J-026) | `qwen3.6:35b-a3b` |
| Discovery-001, D against E (`table-ter/discovery-001/runs/run-001`) | 14 on 3 tables (PGS, T03, T05), plus 2 negative controls | 36 | **Only "table found"**: Mike read each answer for discovery; correctness was not scored | `qwen3.6:35b-a3b` |
| Cross-document analyser, expansion-001 (`runs/expansion-001/analyser`) | 8 (C-01 concrete DOCX; B-R01–B-R07 BERT again in the combined library) | 15 (one more interrupted) | **No**: stopped at 15 of 574 (J-031) | `qwen3.6:35b-a3b` |
| Main benchmark: eval-2026-11-29, regression-2026-12-16, Workstream A (7 configurations) | **None.** C8 (status code 418) has a secondary table row, but its answer is the prose section 15.5.19 (`ground_truth/C8.json`) | 10 per configuration per run | Yes (hybrid rubric) | 3 local, 4 frontier |
| Track A descriptor validations, table-semantics smoke test | Not question answering: descriptions of tables | — | Qualitative reviews, plus a 10-description plumbing check | `qwen3.6:35b-a3b`, `gpt-oss:20b` |
| B1 fidelity audit, Experiment 02, TER, docx-ter-001, docling-exports-001, table-indexing acceptance | Retrieval or extraction only | none | — | — |

**[measured]** Only BERT run-001 combines table-dependent questions, completed answers and correctness judgements.
Three further sets of answers exist but are unscored: 30 descriptor, 36 D/E and 15 expansion sessions.

## 2. Answer quality on the table-dependent questions

### BERT run-001: 24 questions, one model **[measured]**

| | Correct | Partial | Wrong |
|---|---|---|---|
| Base (tables read, not searched) | 24 | 0 | 0 |
| Raw (tables searched as flat PDF text) | 18 | 6 | 0 |

- **Controls:** on the 6 absent and prose-control questions, Base had 5 correct and 1 wrong (A03, WNLI: it reported the
  majority-class baseline from the prose); Raw had 6 correct.
- **Sufficiency:** the judge rated the gold table's parsed text alone sufficient for 21 of 24 questions and partly
  sufficient for 3 (R08, R13 and N06, where a needed link is in the prose).
- **Discovery:** Raw showed the gold table for 24 of 24 questions (21 through search), Base for 23 of 24.
- **Efficiency:** Raw reached the table sooner (median call 3 against 6).

### Main benchmark, C8 (table-touching, not table-dependent) **[measured]**

- **Retrieval:** table FEUs were returned in C8 by every frontier model and by two local models.
- **Citations:** the frontier models Astra, Sol and GPT-5.6 Luna cited the table row and scored 1.00.
- **Scores across all seven configurations:** 0.94–1.00, except Qwen3.6 in Workstream A at 0.64 (no citations, and a
  blockquote not in the source; not about the table).
- **What C8 cannot show:** C8 is answerable without the table, so it is not evidence about table comprehension.

### Per configuration

- **Table-dependent questions:** there is a quality figure for one configuration only, `qwen3.6:35b-a3b` on BERT.
- **Other models:** there is none for any frontier model, Gemma 4 or Qwen3.8.

## 3. Why the partial answers fell short: the traces

All six non-correct answers are Raw's.

| Q | Judge's deduction | Trace | Cause class |
|---|---|---|---|
| R10 | Feature-based values labelled as MNLI; the MNLI column omitted | 3 calls: `list_documents` and two lexical searches; answered from the hit. The flattened header reads "MASK SAME RND MNLI NER Fine-tune Fine-tune Feature-based" | **Comprehension of flat PDF text** [measured trace; class an interpretation] |
| R09 | Table 6 rows misassigned (80.6 for #L=3; 85.7 for 24 layers) | 4 calls, ending with a semantic and a lexical search; answered from hits | **Comprehension of flat PDF text** |
| R08 | Wrong NER range (94.6–95.4; the minimum is 94.8) | Answered from a search hit | **Comprehension of flat PDF text**; the judge rated this table only partly sufficient here, because the interpretation is in the prose |
| R05 | 12/768 called BERT-Large's settings | 2 calls; lexical hit on T6 | **Ambiguous:** a row or label misreading, or model knowledge. The run's observations classed it as not table-specific |
| R04 | SQuAD 2.0 human scores given as SQuAD 1.1; the BERT-Base row omitted | Read section "4.2 SQuAD v1.1", which the parser gave both Table 2 and Table 3 | **Structure and navigation:** the parser placed T3 under the wrong section, and the analyser attributed the neighbouring table's rows |
| R12 | Human EM omitted; an expert human score of 85.0 invented | 11 calls; both tables shown | **Reasoning and faithfulness:** invention, not table reading |

**Base on the same questions [measured]:**
- R10: two semantic searches, then `read_section` (2,257 characters with the prose explaining the columns).
- R09: `read_section` twice and `list_blocks` (type table).

Both were answered correctly from the same parsed table text.

## 4. Can discoverability, navigation, comprehension and reasoning failures be told apart?

**On BERT, mostly yes, because the traces are complete and the tables are small:**

| Class | Raw (of 24) | Base (of 24) | Basis |
|---|---|---|---|
| Discoverability | 0 (gold shown 24 of 24) | 0 (23 of 24 shown; R03 answered correctly from the abstract) | `gold shown` per session [measured] |
| Navigation or structure | 1 (R04) | 0 | trace and parser placement [measured]; attribution [interpretation] |
| Table comprehension | 3, and possibly 4 (R08, R09, R10; R05) | 0 | judge's reasons and traces [measured]; class [interpretation] |
| Reasoning or invention | 1 (R12) | 0 | judge's reason |

### Limits of the separation

- **Comprehension is entangled with behaviour.**
  - Every comprehension error came from answering a search hit and stopping early (2–4 calls).
  - The same text read in context was understood.
  - Whether the cause is the representation, the missing context or the investigator's stopping rule cannot be
    separated from one sample of each [interpretation].
- **Classes are single-coder.** They come from one reading of the judge's reasons and the traces. No second classifier
  and no agreed taxonomy were used.
- **Unscored sessions show cause classes without verdicts.** They are observations, not measured failure rates:
  - **Discovery-001 (D, E):** with the caption excluded, one analyser said it could not tell what T03 counts, and the
    other accepted the question's premise unsupported. Both read "[p]" as "provisional" from convention. These are
    missing-context failures, recorded as source limitations rather than failures of D or E.
  - **Expansion C-01 (concrete, DOCX):** "What was the slump of the OPC 470 kg/m3 mix?" went unanswered in both
    conditions; each used all 24 steps.
    - Lexical "OPC 470" matched nothing.
    - Both read Appendix B, where tables are returned as Word XML.
    - Raw triggered the context curator (about 1,000 s).
    - The trace suggests discovery and reading of XML failed together, but the pilot was never analysed [interpretation].

## 5. Evidence on representations for answering, not only discovering

| Representation | Discovery evidence | Answer evidence |
|---|---|---|
| PDF flat text (parser output; Raw, about today's PDF table FEU) | Strong on BERT (gold top 5, 24 of 24) and Corpus A (44 of 50) | **Judged, BERT only:** sufficient to a careful reader (21 of 24); misread by the analyser when read without context (3 or 4 of 24) |
| Markdown pipe source | 19 of 22 Corpus A; 47 of 47 Corpus B | **None.** The expansion analyser stopped before any Markdown question |
| DOCX Raw XML (what investigators read today) | Weakest (25 of 43 Corpus A) | **None judged.** One unanalysed pilot (C-01) with no answer in either condition |
| Docling HTML (DOCX search representation since Milestone 1) | Best DOCX semantic (30 of 43); 28 of 29 on the D/E subset | **None.** Searchable, never read: reads return XML (Audit 1) |
| Docling Markdown | 28 of 43 combined; strongest lexical (21) | **None** |
| **D** (header-bound records) | Discovery-001 16 of 16; docx-ter-001 combined 27 of 29 | **36 unscored sessions** on 3 tables, only "table found" verdicts (all found; negative controls rejected). Correctness not judged; caption-loss observations only |
| **E** (value statements) | Same as D (27 of 29) | Same as D |
| Generated descriptors | Below Raw semantically (top 5, 16–17 of 24) | **30 unscored sessions** (BERT) |

**Measured:**
- No representation other than PDF flat text has a judged answer.
- D and E have answers but no correctness judgement.
- On their three tables, discovery was saturated and reading three documents was enough, so those sessions show
  reading, not discovery among many tables (discovery-001 observations).

**Interpretation:** the case for D, E or Docling HTML as reading representations rests on retrieval results and
structural reasoning (headers bound to values; spans kept), not on answers.

## 6. What remains genuinely unknown

1. **Whether DOCX tables cause a comprehension problem:**
   - Investigators read Word XML (up to 900,766 characters).
   - No judged answer exists, and Audit 1 found no production session that read a table block.
2. **Whether any Docling-derived representation (HTML, Markdown, D, E) improves answers** over today's reading of XML,
   PDF flat text or Markdown source.
3. **Whether the BERT comprehension errors are a representation problem or an investigator-behaviour problem.**
   - The same text in context gave correct answers.
   - A single sample cannot separate the flat text, the missing context and early stopping.
4. **Model dependence:** table answers are judged for one local model only. Frontier models, Gemma 4 and Qwen3.8 have
   no table-dependent questions anywhere.
5. **Stability:** with one sample per question, the 6-answer Base/Raw difference may be partly variance (run-001
   observations).
6. **Harder table shapes in question answering**, all untested:
   - multi-level headers (Docling marks only row 0);
   - spans;
   - headerless tables;
   - very large tables (legislative history);
   - multi-page continuations without headers;
   - notes and footnotes (dropped for half the real PDF tables in B1).
7. **Scale:** BERT has 61 units, so Base could read everything. Whether comprehension holds when the investigator must
   find a table in a large library, and reads a fragment, is unmeasured.
8. **The approved Milestone 1 ingestion end to end** (row-aware table FEUs, Docling HTML for DOCX, Workstream A
   reading): no table-dependent question has been asked of it (decision record §4, "No approved representation has
   been evaluated end to end").

## Gaps that existing material could close without running sessions (for discussion, not done)

**Unscored answers that could be judged blind:**
- the 36 D/E sessions (discovery-001);
- the 30 descriptor sessions;
- the 15 expansion sessions.

Only the D/E sessions bear on reading representations, and on three small tables with discovery saturated.

**Limits:**
- Judging them is still an evaluation, and needs your decision.
- It would not answer items 1, 2 or 8: no existing session read Docling HTML, and no session asked a DOCX question
  under today's ingestion.
