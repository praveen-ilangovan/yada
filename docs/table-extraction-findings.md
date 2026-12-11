# Tables in YADA: findings (read-only investigation, 2026-12-10)

Evidence tags: [code] read in source; [test] asserted by an existing test; [observed] the Markdown and DOCX parsers were run on files in
`eval/corpus` (with two throwaway probe scripts, not kept), or the fact is in a committed report under `eval/reports/`;
[inferred] a reading of what the code would do, not exercised. The PDF pipeline was not run (it needs the PP-DocLayoutV3 weights in
the user's data directory); PDF observations come from committed reports. Nothing in the repository or the user's data was touched.

## 1. Summary

- **A table is a typed block with a location, and nothing else is stored.** All three formats produce `BlockType.TABLE` blocks
  (`src/yada/models.py:123`). The stored row has the block type, its place in the tree and a format-specific `source_location` JSON.
  No cell, row, column, header, span or caption is stored. Content is never stored: it is re-read from the original file when needed
  (`models.py:175-190`, `content.py:1-8`). [code]
- **Table text is in neither search.** Only `SECTION` and `BODY` blocks are projected to text (`projection.py:21`). A table ends the
  current unit (FEU) (`units.py:213-214`; test `tests/test_units.py:140-148`). So no table text is in the embeddings or in the FTS5
  index, which only holds unit text (`providers/search/fts5.py:38`). The unit inspection report counts 7 Markdown, 168 DOCX and 198
  PDF table blocks left out. [code, test, observed]
- **What a table "is" when read back depends on the format:**
  - Markdown: the GFM pipe-table source lines, verbatim.
  - DOCX: the raw `<w:tbl>` XML bytes, unchanged. The agent gets this even in `text` mode.
  - PDF: flat `text/plain`. Rows and columns are lost, and any grouped caption or label is mixed in. This is documented as a "Known
    limitation" at `pdf/content.py:13-19`.
- **How a table is detected:**
  - Markdown: a top-level markdown-it `table` token.
  - DOCX: a top-level `w:tbl` element, read by YADA's own Expat reader.
  - PDF: a region the PP-DocLayoutV3 layout model labels `table`. There is no OCR and no table-structure model.

## 2. Extraction per format

### Markdown

- Parser: markdown-it `gfm-like` (`markdown/parser.py:41`).
- Only top-level nodes are visited (`markdown/blocks.py:50`, `78-79`). A pipe table inside a list or blockquote stays inside that
  list's single `BODY` block (`blocks.py:76-77`; `eval/reports/markdown-blocks-inspection.md:99-104`).
- HTML `<table>` becomes a `BODY` block (`blocks.py:84-85`), so it is embedded as raw HTML. `document-004` has five; one is split
  into 3 units (FEUs) of 427, 483 and 149 tokens (`eval/reports/units-inspection.md:76`).
- Location is a line range, e.g. `{'start_line': 37, 'end_line': 46}`. Content is the exact source lines as `text/markdown`.
  [observed]

### DOCX

- A table block is emitted when a `w:tbl` opens outside any open table or paragraph (`docx/blocks.py:148-150`, `182-186`).
- Paragraphs inside a table are never top level (`docx/reading.py:16-18`, `115`). So headings in tables start no section (test
  `tests/test_docx_parser.py:41`). `docx/document-002` has 12 such headings, and as a result 0 sections and 123 tables.
- Location: `{'part': 'word/document.xml', 'start_paragraph': 53, 'end_paragraph': 64}`.
- Content: the `<w:tbl>` bytes, nested tables included, plus namespaces and encoding (`docx/content.py:11`, `207-211`; test
  `tests/test_docx_content.py:83-103`).
- Projecting a table to text raises `ProjectionNotAvailableError`. [observed]

### PDF

The pipeline is at `pdf/parser.py:42-65`.

1. **Text:** PyMuPDF `get_text("dict", sort=False)`, in content-stream order. A native block's lines are joined with spaces
   (`extractor.py:111`, `pdf/models.py:70-73`).
2. **Detection:** PP-DocLayoutV3 at threshold 0.3 (`layout/paddle.py:29-43`).
3. **Tagging:** PyMuPDF blocks are assigned to layout regions by span centres. A block straddling regions is split at line
   boundaries, or kept whole in the largest region (`tagging.py:113-138`). A `table` region with no extractable text produces **no
   block at all**: only image, chart and similar visual labels get text-less blocks (`tagging.py:48`, `242-262`).
4. **Composites:**
   - A table region is grouped with adjacent labels and a caption matching `^\s*Table\s*\d+` (case-sensitive, `composites.py:62`).
   - Grouping is same-page only (`:138`), for vertically stacked boxes with a gap of at most 40 pt (`:59`).
   - Members' text is joined with `\n` (`:339-344`).
   - Test `tests/test_pdf_reconciliation.py:141` asserts the text `"Source: survey\nYear Value\n2020 12\nTable 1: Values by year"`.
5. **Mapping to block types:** `table` becomes `TABLE` (`canonical/build.py:67`). Regions labelled `footnote`, `vision_footnote`,
   header, footer, page number and similar are dropped from the tree (`build.py:49-52`, `97-99`).
6. **Stored location:** `start_page`, `end_page`, `fragments` as `[page, page_block, start, end]`, and **one** region box for the
   table, caption included (`build.py:173-196`; test `tests/test_pdf_regions.py:132-154`).
7. **Reading back:** content is re-sliced from a fresh PyMuPDF extraction. It is refused if the PyMuPDF or MuPDF version differs
   from the one recorded (`pdf/content.py:81-89`).

## 3. Representation and persistence

- **`blocks` table:** `id`, `document_id`, `parent_id`, `type='table'`, `position`, `source_location` JSON, `assets` JSON (unused
  for tables), `heading` (NULL).
- **`units`, `unit_embeddings`, `units_fts`:** no row refers to a table block (`unit_service.py:67-74`).
- **`documents`:** `parse_provenance` (parser rules version, libraries, layout model) and `page_count`.
- **Discarded after parsing:**
  - PDF `CompositeBlock` details: member roles, caption text, caption decision, flags and composite IDs such as `ta0001`
    (`reconciliation/models.py:99-135`).
  - Layout label and score (`layout/models.py:23-32`).
  - Line and span boxes.

## 4. Structure retained, lost or reconstructed

- **Rows, columns, cells, headers:**
  - Markdown: still in the source, never parsed.
  - DOCX: still in the XML, never interpreted. Header markers (`w:tblHeader`) occur 10 times in doc-003 and 14 in doc-004. Merged
    cells (`w:gridSpan`, `w:vMerge`) occur in 5 of 6 documents; doc-006 alone has 99 and 345. [observed]
  - PDF: all lost.
- **Cell geometry:** none. A PDF table keeps one box for the whole table.
- **Order:** source order for Markdown and DOCX; extraction order for PDF.
- **Identity across pages:** none for PDF; not applicable to the other formats.
- Nothing is reconstructed anywhere.

## 5. Specific cases

- **Merged cells:** in DOCX XML only; lost in PDF; Markdown has no syntax for them.
- **Multi-row headers:** not modelled. Example: BERT Table 5 reads `'Dev Set Tasks MNLI-m … SQuAD\n(Acc) (Acc) (Acc) (Acc)
  (F1)\nBERTBASE…'` (`eval/reports/pdf-documents/acl-bert-n19-1423.md:88`).
- **Captions:**
  - PDF: an attached caption becomes part of the table's text, so the caption is not embedded either. An unattached caption becomes
    a `BODY` block and is embedded.
  - DOCX: a caption is an ordinary `BODY` block with no link to the table (14 `Caption`-style paragraphs in doc-005). [observed]
  - Markdown: no caption concept.
- **Notes:**
  - PDF: notes labelled as footnotes are dropped [outcome inferred, since it depends on the model's labels].
  - DOCX and Markdown: footnotes are separate furniture blocks, and the link from the reference is lost.
- **Continued tables (PDF):** each page is a separate block. In `acts1901`, "Endnote 3—Legislation history" is 9 blocks over pages
  79–87, and Endnote 4 is about 11 blocks over pages 88–98. Running headings are grouped into the table text, and some pieces sit at
  a different depth in the tree (`eval/reports/pdf-documents/acts1901.md:885-909`).
- **Nested tables:** DOCX keeps them inside the outer table's XML; the corpus has none.
- **Empty cells:** kept in the DOCX XML and the Markdown source; they vanish in PDF.
- **Tables inside containers:**
  - Markdown: inside a list or blockquote, the table is part of that `BODY` block.
  - DOCX: a table in a text box belongs to the anchoring paragraph [inferred].
- **PDF false positive:** `acts1901` `tb0060` "Overview…" is typed as a table (`acts1901.md:37`). Page furniture such as "Section
  19" leaks into table text (`acts1901.md:433`).

## 6. Large tables

- **No chunking or truncation applies to tables** at ingestion, because they are never in units.
- **Markdown HTML tables** are split like prose (`units.py:315-324`), so rows end up in different units without their header.
- **Reads page large blocks by offset** (`reading_service.py:24-27`, `421-436`). DOCX bytes are sliced by byte offset and decoded
  with "replace" (`toolbox.py:1505-1508`), so a part can cut mid-tag or mid-character [inferred]. The default read is 6,000
  characters, the maximum 24,000.
- **DOCX table XML sizes** [observed]:
  - Medians range from 3.9 KB to 42 KB per table; the largest is 900,766 bytes (doc-004).
  - 90 of the 168 tables exceed the 6,000 default read, and 21 exceed the 24,000 maximum.
- **Share of each DOCX document's text that sits inside tables**, all of it outside both searches [observed, approximate]:

| doc-001 | doc-002 | doc-003 | doc-004 | doc-005 | doc-006 |
|---|---|---|---|---|---|
| 32% | 52% | 18% | 8% | 3% | 81% |

## 7. How the agent and the viewer see a table

- **Search:** tables are never search hits. `read_document_info` says units are made "from section and body blocks". The agent
  prompt has no guidance about tables.
- **Discovery:** `list_blocks` with `types=["table"]`. For DOCX the preview shows "(no text available)", because the content is bytes
  (`toolbox.py:1265-1270`) [inferred outcome].
- **Reading:** `read_section`, `read_document` and `read_page` show a table as a citable passage. In `text` mode a table falls back to
  its source form: XML for DOCX, labelled with its media type (`reading_service.py:18-19`, `438-440`; tests `tests/test_reading.py:246`
  "DOCX tables are read as their XML, for now" and `tests/test_agent_toolbox.py:595`). `read_page` works for PDF only.
- **Coverage and citation:** a table counts as a content block and can be cited once shown.
- **Viewer highlighting** (`api/routers/documents.py:128-150`) is whole-table only:
  - Markdown: the line range.
  - DOCX: the `<table>` element closest to the block's first paragraph, in a bookmarked copy (`evidenceHighlight.ts:37-39`).
  - PDF: the one stored box.

## 8. Per-format comparison

| Capability | PDF | DOCX | Markdown |
|---|---|---|---|
| Detection | layout model region (`table`) | top-level `w:tbl` | top-level GFM token |
| Library | PyMuPDF + PP-DocLayoutV3 | own Expat reader | markdown-it-py |
| Stored location | pages, text fragments, one box | part + paragraph range | line range |
| Content returned | flat text | raw XML | pipe source |
| Rows / columns | lost | in XML, uninterpreted | in source, uninterpreted |
| Header rows | lost | `w:tblHeader` in XML | delimiter row in source |
| Merged cells | lost | in XML | n/a |
| Caption | concatenated into text | separate, unlinked | n/a |
| Footnotes / notes | dropped if labelled footnote | separate furniture | separate furniture |
| Continued across pages | one block per page | n/a | n/a |
| Embedded / lexical search | no | no | no (HTML tables: yes, as body) |
| Evidence highlight | one box | `<table>` element | line range |
| Scanned / no text | no block | n/a | n/a |

## 9. Limitations with evidence

1. **Table text is outside both searches.** `projection.py:21`, `units.py:213-214`, `unit_service.py:67-71`; test
   `tests/test_units.py:140-148`; unit inspection report.
2. **PDF tables are flattened.** `pdf/content.py:13-19`, `pdf/models.py:70-73`. BERT Table 1 is a single native block: "System
   MNLI-(m/mm) QQP … Average 392k 363k…" (`eval/reports/pdf-blocks/acl-bert-n19-1423.md:149`).
3. **PDF captions and labels are merged into the table text, so they are not embedded.** `composites.py:339-344`, `build.py:67`; test
   `tests/test_pdf_reconciliation.py:141`.
4. **A continued PDF table is a separate, unlinked block on each page.** `composites.py:138`; `acts1901.md:885-909`.
5. **PDF table notes may be dropped as furniture.** `build.py:49-52`, `97-99` [outcome inferred].
6. **A PDF table with no extractable text (e.g. scanned) produces no block.** `tagging.py:48`, `250-252`.
7. **PDF table typing depends entirely on the layout model,** and its label scores are discarded. False positive at `acts1901.md:37`;
   nothing of the label or score is written in `build.py:173-184`.
8. **PDF table content becomes unreadable after a PyMuPDF or MuPDF version change,** until the document is parsed again.
   `pdf/content.py:81-89`.
9. **DOCX tables reach the agent as raw XML** (up to 900 KB), split by bytes when paged. `reading_service.py:438-440`,
   `toolbox.py:1505-1508`; test `tests/test_reading.py:246`.
10. **DOCX headings inside tables start no section.** `docx/document-002` has 0 sections. `reading.py:16-18`; test
    `tests/test_docx_parser.py:41`; `eval/reports/docx-blocks-inspection.md:63-66`.
11. **Merged cells and header markers are not interpreted** in DOCX, and are lost in PDF.
12. **Markdown tables inside lists, and HTML tables, are untyped body blocks.** HTML tables are split without their header.
    `markdown/blocks.py:76-77`, `84-85`; `eval/reports/units-inspection.md:76`.
13. **DOCX table previews are empty.** `toolbox.py:1265-1270` [inferred outcome].
14. **Highlighting is whole-table only.** `evidenceHighlight.ts:37-39`, `build.py:192-193`.

**Related documents:**
- The explicit "Known limitation: tables are flattened" docstring at `pdf/content.py:13-19`.
- The ADR 0014 addendum on PDF regions (`docs/adr/0014-structural-metadata-is-stored.md:96-137`), and ADR 0016 on provenance.
- `docs/tool-review/11-list-blocks.md` and `eval/reports/*-inspection.md`.

**What does not exist:**
- No ingestion-audit document in `docs/`. The list of discarded information is only in a working note kept outside the repository.
- No table TODOs in `src/`.
- No benchmark question mentions tables.

## 10. Open questions before designing the canonical representation

1. What identifies one table across PDF pages, and across the same document in two formats (`acts1901` PDF vs
   `docx/document-003`)?
2. Should captions, labels, notes and running headings be part of a table, linked to it, or separate, and should they be embedded on
   their own?
3. Where should PDF table structure come from: a structure model, PyMuPDF `find_tables`, line and span geometry (discarded today), or
   nowhere? Should text-less table regions be OCRed?
4. Should table content be stored, which departs from "content is never stored", or keep being re-read from the source? What about PDF
   fragments that depend on exact library versions?
5. How should tables be embedded (whole, by row with the header, by cell, or as a summary)? What happens to tables over the 512-token
   budget?
6. How should DOCX features map: `gridSpan`/`vMerge`, `tblHeader`, nested tables, headings and images in cells, tracked changes?
7. Should headings inside DOCX tables start sections (the document-002 case)?
8. Should Markdown HTML tables, and tables inside lists, become table blocks?
9. What should the agent get in `text` mode for a table, and how should a large table be paged without cutting rows?
10. What should citations and highlighting address below block level (row, cell, range), and what can each viewer highlight?
11. How will existing documents be migrated? The T6.6 backfill of PDF regions is on hold until the ingestion audit.
12. How will table extraction quality be measured? There is no table ground truth and no table question in `eval/`.
