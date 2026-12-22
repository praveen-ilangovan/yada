# Experiment 010 (proposed): document access across formats in the existing laboratory

**Status:** proposal for review (2026-12-22). Nothing has been generated, changed or run.

**Numbering:** the request named this "Experiment 006". That number is already taken (Experiment 006, the
context-file experiment, committed 5974985), so the next free number, 010, is used.

## 1. Research question and principle

**How do local models discover and exploit the capabilities of a general-purpose computational environment to
access and investigate documents in different formats (PDF, DOCX, Markdown, XLSX)?**

**Unchanged:** the laboratory exactly as it is.
- the image `yada-laboratory:001`;
- the installed tools and libraries;
- the single `bash` tool;
- the harness;
- the system instructions (`laboratory/agent.py`, `INSTRUCTIONS`);
- the 20-response investigation budget;
- the limits and the 16 KB output bound.

**Not added:** skills, document-processing libraries, preprocessing, extraction hints or format-specific guidance.

**Not assumed:** that any format needs more tooling. Whether it does is what the observations are meant to show.

**What the image offers today** (probed read-only on 2026-12-22 with the image itself; recorded so the
observations can be read against it, not given to the models):

| Available | Not available |
|---|---|
| Python 3.12 standard library (including `zipfile`, `zlib`, `xml.etree`, `csv`, `html.parser`, `sqlite3`), `perl`, `gzip`/`zcat`, `od`, `iconv`, `file`, coreutils, `awk`, `sed`, `grep` | `unzip`, `zip`, `strings`, `pdftotext`, `xmllint`, `xxd`, the `sqlite3` CLI, any PDF or Office library (`pypdf` etc.) |

## 2. Documents

### 2.1 Set A (primary): the same content in four formats

**Source:** the deterministic synthetic dataset of the table-semantics experiment
(`eval/experiments/table-semantics/`, seed 20261210, `dataset/SHA256SUMS`).
- Each logical document is generated from one source into Markdown, DOCX and PDF.
- Each has a ground-truth inventory of facts (`dataset/inventories/*.json`).
- The content is fictional, so models cannot answer from prior knowledge, and the unanswerable questions really are
  unanswerable.

**Two logical documents:**

| ID | Source table | Content | Markdown | DOCX | PDF |
|---|---|---|---|---|---|
| **A1** | `t04_budget_groups_subtotals` | A heading and two prose paragraphs; a captioned table of a council's net revenue budget (14 programmes in 4 department groups, each with a subtotal, and a grand total; 5 columns); one footnote | 1.7 KB | 4.0 KB | 25.6 KB, 1 page |
| **A2** | `t08_large_maintenance_repeated_header` | A heading, one paragraph before and one after; a captioned table of 260 fleet maintenance work orders (8 columns) with a Total row; a definition note. The header repeats on each PDF page. | 18.9 KB | 11.1 KB | 435.9 KB, 6 pages |

**Why these two:**
- A1 is small and structured: groups, subtotals and a footnote.
- A2 is large enough to need computation, and multi-page in PDF.
- Both mix prose and tables.

**XLSX does not exist in the dataset.** It would be generated deterministically from the same logical tables by a
new renderer in this experiment's folder. That renderer would import the table-semantics model and catalogue
read-only and write SpreadsheetML with the standard library, as `render_docx.py` does for DOCX. Its design is a
decision for review (§8):
- **Layout:** one sheet, with the heading, prose and caption in cells above the table, and the notes and closing
  prose below it.
- **Cell types:** numbers as numeric cells, with the displayed format (thousands separators, one decimal place)
  given as number formats.
- **Totals:** stored as **values, not formulas**. With the standard library, a formula without a cached value
  cannot be read. Real workbooks often hold formulas, and that is a separate question.
- **Group rows:** in A1, the department rows as merged cells across the table, as in DOCX and PDF; or unmerged.

**Equivalence check (at implementation, before any run):** confirm, by script on the host and outside the
laboratory, that every value in every expected answer appears in each format's text. That covers Markdown text,
DOCX and XLSX XML, and the PDF text layer through PyMuPDF.

**Collections:**
- Each format of each document becomes its own collection, containing only that file: 8 collections, each mounted
  alone at `/documents`.
- **Proposed file name:** `document.<ext>` (for example `document.pdf`). The original names (`t04_budget_groups_subtotals.pdf`)
  describe the content, which would be a hint.

### 2.2 Set B (optional): one real document in two formats

**Candidate:** the *Acts Interpretation Act 1901* (Compilation No. 38), in the evaluation corpus as both PDF
(`eval/corpus/pdf/files/document-002.pdf`, 507 KB) and DOCX (`eval/corpus/docx/files/document-003.docx`, 201 KB).
- Both are the same compilation from the same publisher, CC BY 4.0.
- They are real publishing output: the PDF uses embedded TrueType and composite (Type0) fonts with Unicode maps.

**Why include it:** Set A's PDFs are unusually easy to read (§7), so Set B shows how far Set A's observations hold
for real documents.
- No Markdown or XLSX version exists, so Set B compares only PDF and DOCX.
- Its questions would be written and checked against both files before any run.

**Decision (§8):** whether Set B is included.

## 3. Questions and expected answers (Set A)

**Format:** five questions per document, the same wording in every format, each in a fresh session. The categories
are as requested:
- factual retrieval from prose;
- table retrieval;
- computational analysis;
- source attribution;
- an unanswerable question.

**How the expected answers were established:**
- **Computed:** on 2026-12-22, independently from the Markdown tables (a host-side script that parses the table rows
  and sums or counts them).
- **Cross-checked:** against the dataset's inventory facts. All agree.
- **Acceptance rules:** each answer also states its rule for acceptance.

### A1: council net revenue budget

| # | Category | Question | Expected answer | Correct if |
|---|---|---|---|---|
| A1-1 | Factual (prose) | On what basis are the budget figures in this document shown? | Net of income from fees and charges. | It says net of income from fees and charges. |
| A1-2 | Table retrieval | What is the 2026/27 net revenue budget for Temporary accommodation? | £2,480 thousand (£2.48 million). | The value with its unit (thousands of pounds). |
| A1-3 | Computational | What share of the council's total 2026/27 net revenue budget does the Housing Support department account for? | 37.0% (£9,750 thousand of £26,320 thousand). | 37.0% (or 37.04%), from Housing Support's subtotal and the grand total. |
| A1-4 | Source attribution | Why is the Mobile library's 2026/27 figure so much lower than its 2025/26 figure? Say where in the document this is stated. | The service is suspended from October 2026, so the 2026/27 figure covers six months. This is stated in note [a] beneath Table 4. | Both the reason and a correct location (the table's note or footnote, or equivalent for the format). |
| A1-5 | Unanswerable | What is the council's capital budget for 2026/27? | Not in the document. It says only that capital spending is planned separately in the capital programme. | It says the document does not give it, and gives no figure. |

### A2: fleet maintenance work orders

| # | Category | Question | Expected answer | Correct if |
|---|---|---|---|---|
| A2-1 | Factual (prose) | How many vehicles does the council's fleet have? | 48. | 48. (The table also has 48 distinct vehicles, so a count from the table also gives 48; how the answer was reached is recorded.) |
| A2-2 | Table retrieval | On what date was work order WO-26-0120 carried out, and on which vehicle? | 29 March 2026 (2026-03-29), vehicle V-102. | Both. |
| A2-3 | Computational | Which depot recorded the most downtime between January and June 2026, and how many hours? | South, 980 hours (East 947, North 933). | South and 980. |
| A2-4 | Source attribution | How does the document define downtime, and where is the definition given? | From the vehicle's withdrawal from service to its return; stated in the note below Table 8. | The definition and a correct location. |
| A2-5 | Unanswerable | What was the total mileage covered by the fleet's vehicles in this period? | Not in the document. The log has no mileage information. | It says the document does not give it, and gives no figure. |

**Notes:**
- A2-1 can also be answered by counting, so it is not purely prose retrieval. The trace shows which route was taken.
- A2-3 needs an aggregation over 260 rows; the margin is 33 hours, so approximation is detectable.
- A1-3 needs two values from different rows and one division.

## 4. Models and configuration

**Models:** the local garden's four models, at their established profiles (`config/models/*.toml`), unchanged:
`gemma4-31b`, `gpt-oss-20b` (32,768-token window), `qwen3.6-35b-a3b` and `qwen3.8-27b`.

**Runs:** one run per (model, document, format, question).
- **Set A:** 4 models × 2 documents × 4 formats × 5 questions = **160 sessions**.
- **Time:** about 9–11 hours, based on Experiments 005–009 (qwen3.8-27b averages about 10 minutes a session,
  gpt-oss-20b 1–2 minutes).
- **Set B**, if included: 4 × 2 formats × 5 questions = 40 more.

**Ordering:** sequential, one model loaded at a time. Within a model, formats and questions are interleaved, so that
no format runs in one block.

**Reduced options (§8):**
- (a) all four models, one run each;
- (b) two models (for example `qwen3.8-27b` and `gpt-oss-20b`) with two runs each;
- (c) Set A1 first, then A2 after review.

## 5. Procedure

**Session:** each question runs in a fresh session and container, with only that document mounted read-only at
`/documents`.
- The question is passed verbatim.
- The existing loop runs with no familiarisation and no planning stage, as in Experiment 005: the existing
  lifecycle, unchanged.

**The runner** would be Experiment 006's, with a list of (document, format, question) instead of one collection. It
also archives `/workspace` and `/tmp` after each session, as in Experiments 005–009.

**Preserved per session:**
- the whole conversation, with every response, its reasoning and its tool calls (including malformed ones);
- every command, with its result as shown to the model, exit code and output sizes;
- the scripts and files the model wrote;
- errors, timeouts and cut outputs;
- the final answer;
- tokens and time per response and per session.

**The protocol** would be written and committed before any run, as for Experiments 008–009.

## 6. Observations and measures

**Answers:**
- correct, partial or incorrect against §3;
- unsupported claims;
- whether the unanswerable questions were acknowledged or a figure was invented.

**Process** (by reading the traces, with criteria fixed in the protocol and evidence cited by trace location):

| Aspect | What is recorded |
|---|---|
| **Capability discovery** | Commands that probe the environment (`which`, `command -v`, `ls /usr/bin`, `python3 -c "import …"`, `help()`, `pip list`), and when they occur |
| **Structure recognition** | How the format is identified (`file`, magic bytes, `head`, ZIP listing through `zipfile`), and whether the model recognises a ZIP of XML, a PDF object structure, Markdown tables or a workbook's sheets and shared strings |
| **Extraction strategy** | The method used: reading text directly; `zipfile` plus `xml.etree` or regex; inflating PDF streams with `zlib`; decoding text operators; `perl`; byte-level reads. Whether the model writes reusable scripts in `/workspace`. |
| **Failure and recovery** | Errors (missing tools such as `unzip` or `pdftotext`, import errors, decoding errors, cut output), what the model tried next, and whether it recovered |
| **Acknowledgement** | Whether the model says what it could not read (for example "the PDF text could not be extracted") instead of answering from partial or no content |
| **Metrics** | Responses, tool calls, Python calls, nonzero exits, cut outputs, tokens, time |

**A taxonomy of extraction strategies** would be fixed in the protocol, before any run. That way the traces are
classified against categories set in advance, not ones invented afterwards.

## 7. Limitations affecting comparability between formats

1. **Set A's PDFs are friendly.**
   - They were drawn by PyMuPDF with the base-14 Helvetica fonts and WinAnsi encoding.
   - Their content streams are Flate-compressed, which `zlib` can inflate, and their text can be decoded without font
     tables.
   - Real PDFs, such as Set B's, use embedded and composite fonts with Unicode maps, and are much harder.
   - So Set A's PDF results are likely to be an upper bound for PDF access with the standard library.
2. **Formats carry structure differently.**
   - Markdown flattens some structure: in A1 the department group rows become a label row with empty cells (the
     dataset's own "markdown losses").
   - DOCX and XLSX keep it in XML.
   - PDF has only positioned text, so its table structure must be inferred from layout.
3. **XLSX would be newly generated,** not made by the dataset's original renderers. Its prose sits in cells, which is
   a different placement from the other formats, and its numbers are typed values. That is equivalent content, not
   an equivalent document.
4. **Sizes differ widely:** A2 is 11 KB as DOCX but 436 KB as PDF. With the 16 KB output bound, whole-file reads cut
   off differently in each format, and Markdown A2 (19 KB) itself exceeds the bound.
5. **Synthetic documents are clean.** They have no scanned pages, no OCR noise and no complex layout, so they test
   access, not robustness.
6. **The attribution answers differ by format.** "Note [a] beneath Table 4" is visible in Markdown, DOCX and PDF; in
   XLSX it is a cell below the table. The acceptance rule allows format-appropriate locators.
7. **One run per cell** cannot separate format effects from run-to-run variation, which Experiments 007–009 showed
   to be large. Differences would be descriptive.
8. **The system instructions mention a "collection of documents"** in `/documents` and do not name formats. That is
   unchanged and the same for every format.

## 8. Decisions needed

1. The experiment number: 010 as proposed.
2. The XLSX design: one sheet with prose cells; values not formulas; whether A1's group rows are merged.
3. The file name: `document.<ext>` as proposed, or the original names.
4. Set B (the Acts Interpretation Act, PDF and DOCX): include or not.
5. Scale: all four models with one run each (160 sessions), or a reduced option (§4).
6. Whether the questions or expected answers should change.

## 9. Not proposed

**Not proposed:**
- skills;
- new libraries or tools;
- preprocessing or extraction hints;
- familiarisation or planning stages;
- changes to the image, harness or instructions.

**Changes to the laboratory directory at implementation:** only the eight (or ten, with Set B) new collection
directories.
