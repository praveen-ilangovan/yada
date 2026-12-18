# D2.5: the Privacy Act and the Acts Interpretation Act as a cross-document case (2026-12-18)

Approved check (Decision 2, D2.5): verify the relationship, and include it only if it supports a meaningful,
independently verifiable cross-document investigation.

**Method.**
- `acts_join.py` reads the two compilations' DOCX files directly. It does not go through YADA.
  - Acts Interpretation Act 1901: `eval/corpus/docx/files/document-003.docx`, Compilation No. 38.
  - Privacy Act 1988: `document-004.docx`, Compilation No. 104.
- It extracts each Act's legislation-history and amendment-history tables, and joins the amending Acts by number and
  year.
- Output: `acts_join.txt`. Read-only; no session run.

## Findings [measured]

| | Acts Interpretation Act | Privacy Act |
|---|---|---|
| Legislation-history tables | 1 table, 75 Acts | 2 tables (to 2019, and from 2019 with Register ID), 116 Acts |
| Amendment-history table | 320 rows | 859 rows (Privacy T10, 23 production units) |
| Mentions of the other Act in the text | "Privacy Act": 1 | "Acts Interpretation Act": 14 |

- **14 amending Acts appear in both legislation histories.** Their names and assent dates agree exactly across the
  two documents.
- **Their weight is very uneven:**
  - The Acts Interpretation Amendment Act 2011 (No. 46, 2011) is cited by 113 amendment-history rows of the AIA, and
    5 of the Privacy Act.
  - The Privacy Amendment (Enhancing Privacy Protection) Act 2012 (No. 197, 2012) is cited by 291 rows of the Privacy
    Act, and 1 of the AIA.
- **The Territories Legislation Amendment Act 2016 (No. 33, 2016)** is listed in the Privacy Act's legislation
  history (Sch 2), but no row of its amendment history cites it. This may be legitimate, for example amendments to
  provisions since repealed, or application provisions. It is **not established as a discrepancy** without legal
  reading.

## Assessment [interpretation]

**It supports a meaningful, verifiable cross-document investigation.**
- The relationship is substantive: shared amending legislation, consistent across the documents, with prose links.
  It is not a shared word or a format duplicate.
- Answering needs:
  - complete coverage of four tables (two legislation histories, and amendment histories of 320 and 859 rows,
    several of them split across retrieval units);
  - an entity join the question need not supply.
- The ground truth is deterministic from the source XML.

**Example question shapes** (not yet written or frozen):
- Which Acts amended both statutes, and which provisions did each change in each?
- Did the 2011 reform of the Acts Interpretation Act reach the Privacy Act?
- Is every Act in the Privacy Act's legislation history reflected in its amendment history? That last one is a
  negative or positive completeness check, which depends on resolving No. 33, 2016.

**Limits:**
- It tests relationships and coverage, not financial-style discrepancies.
- Its interpretation is legal. Counts of "provisions affected" need care: rows such as "rs" and "rep", and
  multi-Act rows.
- The extraction is to be checked by hand before any question is frozen.
- One pair of documents.

**Recommendation:** include it in the existing-corpus part of the baseline as a cross-document, complete-coverage
case, subject to a manual check of the extracted joins.
