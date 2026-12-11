# Track B: reliable tabular knowledge access — research plan (draft for review)

Status: **draft for joint review, 2026-12-11.** Nothing here is approved or running. It starts from the read-only
investigation of today's pipeline (`docs/table-extraction-findings.md`, J-002) and does not depend on Track A.

## 1. The capability under study

How YADA should extract, preserve and represent tabular knowledge so that its tools can access and operate on it
faithfully, predictably and programmatically: cells with their identities and positions, spans, headers and header
paths, original values, annotations and notes, captions, and source provenance. A format-independent canonical
representation may serve this; a pandas DataFrame may be a computational view of it, not necessarily its storage.

Consumers: YADA's investigator tools (reading, selective access, citation, highlighting, computation). Not the table
descriptor, which may share the grid-recovery layer (integration point I1) but is not required to consume this
representation.

## 2. Research questions

| | Question | Starts from |
|---|---|---|
| B-Q1 | **What kinds of tables are there, and what knowledge do they carry?** Data tables, and layout or form tables (the corpus has a DOCX with 123 "tables" used as form layout): layout and form tables are not assumed to be empty of knowledge; their label–value relationships (a field and its answer) and other information may need preserving and describing. And how good is today's table detection (PDF layout labels, false positives)? | Findings §5, §9.7 |
| B-Q2 | **How faithful is today's extraction?** Per format: cells, positions, spans, header rows and hierarchy, row roles, empty cells, notes, caption linkage, continuation across pages | Findings §2–§5; Experiment 01 records YADA's extraction of all 36 documents |
| B-Q3 | **How should a table's grid be recovered?** Deterministic parsing for Markdown (pipe tables, HTML tables) and DOCX (`gridSpan`, `vMerge`, `tblHeader`, nested tables); for PDF, the options (PyMuPDF's own table finder, line and span geometry YADA discards today, local structure-recognition models such as TATR, TableFormer, SLANet/PP-StructureV3, compact document models), by fidelity, licence, size and speed | Findings §10.3; literature review (RQ3b) |
| B-Q4 | **How are logical multi-page tables reconstructed?** Linking per-page blocks, repeated and missing headers, tables split across columns or panels | Findings §5, §9.4; Experiment 01 T08, T09 |
| B-Q5 | **What must a canonical representation hold?** Stable cell identities, positions, spans, header paths, original strings and parsed values side by side (">400", "<1.0", "20 (High)", "-" versus "0"), notes and their markers, captions, source regions, and the parser and version that produced it | Findings §10 |
| B-Q6 | **Store or re-read?** YADA re-reads content from the source today and stores none; PDF content is version-sensitive (refused after a PyMuPDF/MuPDF change). Should table content be stored, and how are existing documents migrated? | Findings §3, §9.8, §10.4, §10.11 |
| B-Q7 | **How do tools access tables?** Selective reading by rows, columns or header paths without cutting rows; a pandas view that keeps original values; cell- and range-level citation and highlighting | Findings §6, §7, §10.9, §10.10 |
| B-Q8 | **How does it scale?** Towards 1,000 × 100 and 100+ page tables: extraction time and memory, addressability | Methodology review §11 |

## 3. Evaluation

Deterministic first; no model needed to measure extraction:
- **Ground truth, with its verification level recorded** (J-013). Verified numbers are not verified structure:

  | Set | Level | What is established | What is not |
  |---|---|---|---|
  | Experiment 01, 12 synthetic tables × 3 formats | **Constructed** | Every cell, span, header path, row role, note and caption, by construction: the documents were rendered from the logical tables | That each renderer expressed the structure as a reader would perceive it (DOCX never opened in a word processor); Markdown cannot express spans or header levels, so its ground truth is the flattened form |
  | Experiment 02, 8 PDF tables | **Reference (transcribed)** | Every number written verified against the PDF text layer (234 of 234) | Non-numeric cell text checked by eye only; row and column assignment, header levels and row groups read from the page image by one transcriber, not independently checked; flattening choices (joined header levels, group labels as rows) are the transcriber's |
  | Experiment 02, 6 DOCX tables | **Reference (converted)** | Cells, spans and title rows as the document's XML encodes them, converted deterministically | That the XML's structure matches the visual table; blank continuation cells kept blank (a choice); captions identified by position |
  | Experiment 02, 1 Markdown table | **Reference (verbatim)** | The source lines | — (no caption exists) |

  Every result says which set and level it rests on; a structural measure is reported only where the structure is
  established at that level.
- **Measures:** cell text accuracy; grid topology and content similarity (GriTS-style, TEDS for HTML outputs);
  header-path accuracy per cell; span recovery; row-role recovery; empty cells kept; note linkage (marker to note);
  caption linkage; continuity across pages; original value preserved exactly.
- **Access measures (later):** whether selective reads return whole rows with their header paths; whether a pandas
  view and the canonical record agree on every original value.

## 4. Stages

| Stage | Work | Needs |
|---|---|---|
| B1 · Fidelity audit | Measure today's extraction on both ground-truth sets, per format and per structural feature | Nothing new; deterministic |
| B2 · Kinds of tables | Survey the corpus's tables (Markdown, DOCX, PDF): data, layout and form tables; what knowledge each kind carries (including label–value pairs in forms); detection errors; candidate signals | Corpus; deterministic |
| B3 · Grid recovery options | Desk evaluation of PDF options (licence, size, local feasibility), then a measured comparison on the ground truth | Approval before any tool or model is downloaded or installed |
| B4 · Multi-page tables | Methods to link and merge per-page blocks; measured on T08, T09 and corpus cases (`acts1901` endnotes) | B1, B3 |
| B5 · Canonical representation | Requirements and options (cell model, identities, values, provenance), and the store-or-re-read question, written up for an architecture decision (ADR) | B1–B4 findings |
| B6 · Access patterns | Selective reading, pandas view, citations and highlighting below block level: designs, then prototypes after approval | B5 decision |

B1 and B2 can start at once and run beside Track A's first run (they use no model and no Ollama time).

## 5. Considerations assigned to Track B

- Kinds of tables, including layout and form tables and the knowledge they carry, such as label–value relationships
  (B2).
- Reconstructing logical multi-page tables (B4).
- Preserving original values in computational representations (B-Q5, B-Q7; stages B5, B6).
- Resolving canonical storage and content retention (question B-Q6, answered in stage B5): left open until the evidence is in;
  it will need an ADR, and it touches the earlier note that the backfill of PDF regions waits for an ingestion and
  information-retention review.

## 6. Integration points

- **I1 · Grid recovery** (to Track A): once B3 yields a reliable recovery, Track A builds realistic inputs from it
  instead of from ground truth.
- **I2 · The descriptor's input bundle:** caption and note linkage (B1, B5), multi-page reconstruction (B4) and
  knowledge-bearing detection (B2) are what an ingestion-side caller needs to assemble a good bundle.
- **I4 · Table identity:** a table referred to by document and source location, shared with Track A.

## 7. Out of scope for Track B

Descriptions, embeddings, retrieval and indexing design; changes to production ingestion or tools before an approved
design; downloading or installing models without approval.

## 8. First proposed step

B1: a deterministic fidelity audit of today's extraction on Experiment 01 and Experiment 02 ground truth, with the
measures above, written up for review. No model, no production change.
