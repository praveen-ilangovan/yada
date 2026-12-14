# Docling's DOCX converter on the experiment DOCX documents (for review)

## Setup

- **Environment.** Isolated in this folder: `pyproject.toml`, `uv.lock`, docling 2.154.0, docling-core 2.108.0 and
  python-docx 1.2.0, resolved with `exclude-newer = 2026-11-30`. Nothing from YADA is imported.
- **Converter.** `convert.py` runs `DocumentConverter(allowed_formats=[DOCX])`, which uses Docling's MS Word backend. It
  ran offline with no models.
- **Inputs.** The original files: the Privacy Act (`document-004.docx`), the concrete appendices (`document-006.docx`)
  and Experiment 01's twelve DOCX documents.
- **Outputs.**
  - `out/<doc>/` (gitignored, regenerable): Docling's JSON and Markdown, and each table's HTML, Markdown, CSV
    (DataFrame) and triplet exports.
  - `comparison.json`: the per-table figures.
- **References.**
  - Each file's own `w:tbl` XML, read with the standard library.
  - For the synthetic tables only, the number of header rows Experiment 01 generated (`dataset.json`), used as ground
    truth.

## Findings

1. **Docling finds every table:** 10, 12 and 12 × 1, the same counts as the XML, with identical rows × grid columns.

2. **Header rows: Docling applies a fixed rule.**
   - The MS Word backend sets `column_header = (row_idx == 0)` and `row_header = False` for every table
     (`docling/backend/msword_backend.py`). It does not read `w:tblHeader`, styles or formatting.
   - Docling marks exactly row 0 as header in all 34 tables.

   | Tables | True header | Docling (row 0) |
   |---|---|---|
   | Concrete T4–T12; synthetic t01, t02, t04, t06, t08, t09, t11 | one row | correct |
   | Synthetic t03, t05, t07, t12 | two rows | lower levels become body rows |
   | Synthetic t10 | three rows | lower levels become body rows |
   | Privacy T1, T2, T3, T5 | two or three rows (`w:tblHeader`) | only the title row is header; the column-heading row becomes body |
   | Privacy T4, T6, T8, T9, T10 | one row | correct |
   | Privacy T7 (abbreviation key) | none | first data row becomes header |
   | Concrete T1–T3 (worksheets) | none | title row becomes header |

   - Correct: 21 of 34 (all tables with a one-row header).
   - Wrong: 13. Nine multi-level headers are cut to one row (5 synthetic, 4 Privacy Act), and four headerless tables
     are given a header (Privacy T7, concrete T1–T3).

3. **Headerless tables get a header anyway.** The triplet export then pairs values with the wrong row:
   - Privacy T7: `am = amended, orig = original = p = page(s)`;
   - concrete T2: every value is keyed to the "Step 7 : …" title.

4. **Cell values, rows, columns and merges are preserved.**
   - Every cell's text is at the same grid position as in the XML.
   - The only differences are tab, line-break and non-breaking-hyphen characters, which the XML reference reader
     omits and Docling keeps (for example "Data-matching", "Self-exclusion").
   - Column spans and vertical merges match exactly.
   - Exports repeat a merged value across its cells (Markdown, CSV) or use `rowspan`/`colspan` (HTML).

5. **Native exports.**
   - **HTML:** `th` is used only in row 0; lower header rows are `td`.
   - **Markdown:** a pipe table with row 0 as the header line.
   - **CSV:** row 0 becomes the DataFrame's column names.
   - **Triplets:** `<row 0 value of column 1>, <column header> = <value>`.
   - Bold runs are written as Markdown `**…**` in the Markdown, CSV and triplet exports, split at run boundaries. For
     example, concrete T4's header renders as `**Compressive Strength (N/mm****2****)**`.

6. **Incidental: table-ter's cell reader drops non-breaking hyphens.** Its `paragraph_text` reads only `w:t`, `w:tab`
   and `w:br`, and Word stores a non-breaking hyphen as a separate `w:noBreakHyphen` element. So the D and E texts built
   for docx-ter-001 read, for example, "Datamatching" (privacy T8: 2 occurrences; T9: 1). Construction's text-coverage
   figure counted `w:t` characters only, so it did not show this.
