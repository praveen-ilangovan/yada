# Decision 2, the corpus: options and trade-offs (2026-12-18)

> **Decided 2026-12-18 (J-056):** Option 4, staged, with refinements: a coherent fictional organisation (D2.2);
> prose-only twins with evidential equivalence, in separate libraries (D2.3); text comparator plus A3, F2, N3 (D2.4);
> the Acts link verified (D2.5, `checks/ACTS-CROSS-DOCUMENT.md`); NIST deferred (D2.6). The design of the constructed
> corpus is not yet approved.

For discussion. Read-only: nothing was run, ingested, downloaded or changed. It follows Decision 1 (`REVIEW.md` §1.1,
J-055): tables are the subject; text is the comparator; one framework applies to any evidence. Each statement is
**[measured]** (from a file or database named) or **[interpretation]**.

## Summary

- **The existing corpus can support a credible first baseline** for most capabilities:
  - single and distributed facts;
  - distant rows (tables up to 859 rows, split into up to 23 retrieval units);
  - complete-coverage aggregation;
  - whole tables;
  - relationships across tables within a document;
  - a ready text comparator: the benchmark, with 10 ground-truth questions and 24 tables of its own.
- **It cannot properly support three things:**
  - **unprompted discrepancy detection** with known answers (we do not know where natural anomalies are);
  - **relationships across documents** (one candidate pair, unverified);
  - **a controlled table-versus-text comparison**, the same facts as a table in one place and prose in another.
  These are the parts of the reviewers' "accountant" ambition that the corpus lacks.
- **Additional documents would enable those three:**
  - Constructed documents give known ground truth and control.
  - Real multi-year records give realism, but unknown ground truth.
- **Options, from least to most new material:**
  - (1) existing only;
  - (2) existing plus a constructed records set;
  - (3) existing plus real multi-year documents;
  - (4) all three, staged.
  My recommendation, for discussion, is **(2), staged so that (3) can follow** once the baseline shows what matters.

## 1. What the existing corpus holds

| Set | Documents | Tables | Largest tables (production units) | Ground truth | Licence and storage |
|---|---|---|---|---|---|
| **Text benchmark** (`eval/corpus/benchmark/`) | 9 PDFs, 4,046 pages, 2 collections | **24 table blocks** [measured, `yada-benchmark-tables-20261215` library]: RFC 9110 18 (registries), 9/11 Report 4, Darwin 1, Russell 1 | small registries | 10 of 50 questions, verified quotes, claim-level components | PDFs not in Git (redistribution not established) |
| **Corpus A, real** (`expansion/`, Corpus A) | BERT (PDF), Wellbeing guidance (PDF, 90 pp), Privacy Act (DOCX), concrete appendices (DOCX), Node.js fs and GitHub Markdown (MD) | 70 table blocks | Privacy T10 (859 rows, 23 units), T8 (113 rows, 11 units); Wellbeing 33 blocks, 13 of them continuations; concrete B-tables, 12 of one family | Answer-cell annotations for 131 questions; BERT 24 judged | In Git; OGL, CC BY 4.0 and others (`eval/corpus/*/README.md`) |
| **Corpus B, synthetic** (Experiment 01, `table-semantics/`) | 12 tables × Markdown, DOCX, PDF | 36 blocks (more in PDF) | t08 260 rows (DOCX 17 units, MD 10, PDF 6 blocks); t09 147 rows (DOCX 10, MD 6) | **Every cell known by construction** (seeded generator) | Generated; in Git |
| **Other corpus documents** (unused in table questions) | Acts Interpretation Act 1901 (DOCX and PDF, 98 pp); Privacy Act PDF (472 pp); Surveillance camera self-assessment (DOCX, 123 layout tables); assurance review guide; AIDAinnova deliverable; seaborn paper | Acts 1901 DOCX: 7 tables, 451 rows [measured from the XML] | Acts 1901 legislation history (multi-page) | none for tables | In Git (CC BY 4.0, OGL…) |
| **Local only** (`pdf-local/`) | NIST SP 800-53 Rev. 5 (492 pp); an 1861 catalogue scan | not measured | not measured | none | Not in Git (no licence statement) |
| **Real Library** | personal documents | – | – | – | **Excluded**: personal |

## 2. What the existing corpus can support, by question class

Classes as in `REVIEW.md` §4.1. Under Decision 1 each applies to text as well as tables.

| Class | Tables: what exists | Text comparator | Supportable now? |
|---|---|---|---|
| D0 single-unit fact | ample (BERT, Corpus A/B) | benchmark factual controls (C1–C8; ground truth for C8 only) | **Yes** |
| D1 multi-row within a unit | ample | – | **Yes** |
| D2 distant rows | Privacy T10/T8, t08, t09 | distant-connection questions (W3, N1, M4…) | **Yes** (few large tables, two real) |
| D3 complete-coverage aggregation | t08/t09: computable ground truth. Privacy T10: countable from its XML (e.g. amendments by an Act), deterministic but laborious | A3, F2, N3 (no ground truth yet) | **Yes, narrowly**. Real aggregates exist on one document only |
| D4 discrepancy, unprompted | Natural anomalies unknown. Explanation of *flagged* gaps exists (t02 WQ-07, t07 bus station) | contradiction questions (W4, R2, R4, M3) | **Weakly**. No known, unflagged discrepancy in any table |
| D5 whole table | Privacy T10, t08, t09, Wellbeing tables | synthesis questions | **Yes** |
| D6 across tables, one document | concrete family, Privacy T8–T10, Wellbeing continuations, RFC 9110 registries with their prose | multi-evidence questions | **Yes** |
| D7 across documents | **One unverified candidate:** the Privacy Act's and Acts Interpretation Act's legislation histories may share amending Acts. The Privacy Act in DOCX and PDF is the *same* document, not two | X1–X4 (ground truth for X2, X3) | **Barely** |
| Mixed table + prose evidence | RFC 9110 (C8 already cites an IANA table row; H3's status codes), Wellbeing, BERT N06 | – | **Yes** |
| Table vs text, matched | None: no fact appears once as a table and once as prose in a controlled way | – | **No** |

**Measured limits of what exists:**
- Distant-row and aggregation material rests on **three large tables**: one real (Privacy T10) and two synthetic.
- Among tables already used in questions, only Privacy T10 exceeds 300 rows.
- Production splits only 5 of 114 tables into 10 or more units.

**Confounds [interpretation]:**
- PDF parsing quality varies; t08 in PDF breaks into 6 blocks. A failure on a PDF may be extraction, not
  investigation.
- Corpus B's topics are unrelated by design, so it cannot carry cross-document questions.

## 3. The options

### Option 1: existing corpus only

- **Enables:** D0–D3, D5, D6, mixed evidence, and the text comparator, all on material whose quirks are documented.
- **Trade-offs:**
  - Cheapest and fastest. No new licensing or ingestion questions, and comparable with every earlier run.
  - Discrepancy detection (D4) and cross-document work (D7) are thin. There is no matched table-versus-text
    comparison, so "table-specific or fundamental" can only be inferred across different questions on different
    material.
  - Aggregation rests on one real table.
- **Work:** questions and claim-level ground truth only. Distribution labels are recomputed on production FEUs.

### Option 2: existing plus a constructed records set

A generated set of related documents built for investigation, using the existing generator and renderers
(`table-semantics/generate.py`, `render_markdown.py`, `render_docx.py`, `render_pdf.py`).
- **For example:** several years of one organisation's records in one schema, such as annual reports, each with
  narrative prose and tables of hundreds of rows.
- **Known planted features:**
  - a total that does not equal its rows;
  - a prose figure contradicting its table;
  - a duplicated entry;
  - a break in a series;
  - an entity renamed between years.
- **Questions:** clean controls, and cross-document joins.

**Enables:**
- D4 with known answers, and D7 at any scale.
- Exhaustive-coverage questions whose sufficient set is computable.
- **Matched table-versus-text pairs:** the same fact rendered as a table in one document and as prose in another. This
  is the cleanest test of whether a difference is specific to tables.
- Control of size, distance (rows, units, documents) and format, independently.
- Parsing can be separated from investigation by running Markdown or DOCX against PDF.

**Trade-offs:**
- **Deterministic ground truth,** including the sufficient sets, and full control. The plant can be validated before
  any run.
- **Synthetic:**
  - invented vocabulary;
  - simpler layouts;
  - possibly regular, guessable structure;
  - plants that could betray themselves by form (to be guarded against: blind review that the planted documents are
    indistinguishable).
  Results generalise to real records only by argument.
- **Design risk:** the set encodes our own idea of an investigation.
- **Work:** extending the generator from single tables to related multi-document sets with prose, plus an
  independent review of the set before freezing. Moderate; it is evaluation code, not production code.

### Option 3: existing plus real multi-year documents

Public documents with natural multi-year tabular records of one subject. Examples: a public body's annual reports or
statistical releases over several years; filings where prior-year figures are restated (natural discrepancies).
Candidates and licences are to be identified; none is chosen here.

**Enables:**
- D4 and D7 on genuine material, with realistic layout and wording.
- Natural cross-document relationships, such as restatements and series continuing across reports.

**Trade-offs:**
- Realistic, and closest to the stated ambition.
- **Ground truth is expensive and uncertain:**
  - discrepancies must be found by hand first;
  - exhaustive sufficient sets must be transcribed;
  - "no discrepancy" cannot be proven.
- **PDF extraction variability confounds results.**
- **Licensing must be established** before anything enters Git. The benchmark's PDFs already stay local for this
  reason.
- **Work:** sourcing, licence checks, ingestion, and a heavy ground-truth effort.

### Option 4: all three, staged

Start with Option 1 plus Option 2. Add Option 3 as a realism check once the baseline shows which capabilities fail.

**Trade-offs:**
- Keeps the first baseline controlled.
- Defers the most expensive annotation until we know which capability it would test.
- Two stages to plan and review.

## 4. Comparison

| | 1 Existing | 2 + Constructed | 3 + Real multi-year | 4 Staged |
|---|---|---|---|---|
| D0–D3, D5, D6 | yes | yes, at controlled scale | yes | yes |
| D4 discrepancy with known answers | weak | **yes** | partly (hand-found) | yes |
| D7 across documents | barely | **yes** | yes | yes |
| Matched table vs text | no | **yes** | no | yes |
| Separating parsing from investigation | partly (format duplicates) | **yes** | no | yes |
| Realism | real, varied, unrelated | synthetic | **highest** | both |
| Ground-truth cost and certainty | low, mostly deterministic | low, deterministic | **high, uncertain** | staged |
| Licensing | settled | none needed | to establish | staged |
| Comparability with earlier runs | **full** | full for the reused part | full for the reused part | full |

## 5. Recommendation, for discussion [interpretation]

**Option 4, beginning with Options 1 and 2.**
- **Existing documents** carry the factual, distant-row, whole-table and cross-table classes, and the text
  comparator.
- **A small constructed records set** adds three things:
  - known discrepancies;
  - cross-document relationships;
  - matched table-versus-text pairs.
  These are what Decision 1's "specific to tables or more fundamental?" needs.
- **Real multi-year documents** follow if the baseline shows these capabilities matter and work on constructed data.

**Points for the reviewers alongside the option:**
1. **Whether the constructed set should include prose-only twins** of its tables (matched pairs). They are what makes
   the text comparator controlled rather than incidental.
2. **Whether the text comparator** is the 10 ground-truth questions unchanged, or also adds ground truth for the
   complete-coverage text questions (A3, F2, N3).
3. **Whether the Privacy Act–Acts Interpretation Act link** should be verified as a natural cross-document case.
   That check is a deterministic read of the two DOCX files; it is not an experiment.
4. **Whether NIST SP 800-53** (local only, 492 pages) is in scope. It may hold large real tables, but cannot be
   committed.
