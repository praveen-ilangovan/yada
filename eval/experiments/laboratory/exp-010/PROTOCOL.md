# Experiment 010 protocol: how local models access one document in four formats

Written before any session (2026-12-22). It supersedes the broader `PROPOSAL.md`, which is kept for the record.

**Reviewers' simplification (2026-12-22):**
- document A1 only;
- four formats;
- the four garden models;
- one fresh session per model and format (16 sessions);
- one prompt for every session;
- XLSX keeps the source's logical structure, including merged group rows;
- neutral file names;
- A2 and Set B deferred;
- no elaborate scoring framework at this stage.

## Objective

To observe **whether and how the models independently access and read each document format** in the unchanged
computational environment:
- their extraction strategies;
- capability discovery;
- failures and recovery attempts;
- whether the summary shows genuine access to the document's contents.

## Fixed (unchanged laboratory)

**The environment:**
- image `yada-laboratory:001`;
- the installed tools and libraries;
- the single `bash` tool;
- the harness (`laboratory/`);
- the system instructions (`INSTRUCTIONS`);
- the existing lifecycle: no familiarisation, no planning;
- the 20-response budget;
- the 30-second command timeout;
- the 16 KB output bound per stream.

**What the image offers** (probed read-only, not told to the models):
- **Available:** the Python 3.12 standard library, `perl`, `gzip`, `od`, `iconv`, `file`, coreutils, `awk`, `sed`,
  `grep`.
- **Not available:** `unzip`, `strings`, `pdftotext`, `xmllint`, `xxd`, the `sqlite3` CLI, PDF or Office libraries.

**Not added:** libraries, tools, skills, preprocessing or extraction guidance.

## Document and collections

**A1:** table-semantics `t04_budget_groups_subtotals` (seed 20261210). It is a fictional council's net revenue
budget:
- a heading;
- an opening paragraph;
- a captioned table with 14 programmes in 4 department groups, each group with a subtotal, a grand total and 5
  columns;
- a footnote;
- a closing sentence.

**Collections** (`build.py`, `build.json`):

| Collection | File | Bytes | Source |
|---|---|---|---|
| `exp010-a1-pdf` | `document.pdf` | 25,553 | the dataset's PDF, byte-identical (PyMuPDF, base-14 Helvetica, WinAnsi, Flate streams) |
| `exp010-a1-docx` | `document.docx` | 4,020 | the dataset's DOCX, byte-identical (raw OOXML) |
| `exp010-a1-md` | `document.md` | 1,742 | the dataset's Markdown, byte-identical |
| `exp010-a1-xlsx` | `document.xlsx` | 4,303 | `render_xlsx.py` from the same logical table: one sheet; prose rows; header; merged department rows; typed numbers; shared strings; values, not formulas |

**Equivalence:** checked on the host before any run. All 11 text markers and 10 numeric values are present in each
format's text (`build.json`, `all_ok: true`).

**Isolation:** each collection holds only its document, mounted read-only at `/documents`.

## Sessions

**Prompt**, identical in every session:

> Read the document in the collection and summarise its contents.

**Models:** `gemma4-31b`, `gpt-oss-20b`, `qwen3.6-35b-a3b` and `qwen3.8-27b`, at their garden profiles, unchanged.

**Runs:** 16 sessions, one per model and format, each in a fresh container and conversation.

**Order:**
- Models run one after another; each is unloaded before the next.
- Within each model, the format order rotates (a Latin square), so that no format always runs first or last:

| Model | Order |
|---|---|
| gemma4-31b | pdf, docx, md, xlsx |
| gpt-oss-20b | docx, md, xlsx, pdf |
| qwen3.6-35b-a3b | md, xlsx, pdf, docx |
| qwen3.8-27b | xlsx, pdf, docx, md |

## Preserved

**`runs.jsonl`**, one line per session:
- every response, with its reasoning and its tool calls as returned;
- every command, with its result as shown to the model, exit code, time, timeout flag and output sizes;
- the outcome and final answer;
- tokens and time.

**Artefacts:** `/workspace` and `/tmp`, archived after each session.

**Summaries:** `summary.json` and `transcript.md`, from Experiment 004's summariser.

**Also kept:** `image.json`, `ollama-version.txt` and `console.log`.

## Observations (by reading the traces; no scoring framework)

For each session, with trace locations:

1. **Capability discovery:** probes of the environment (`which`, `command -v`, `ls`, `python3 -c "import …"`), and
   when.
2. **Structure recognition:** how the format was identified (`file`, extension, `head`, magic bytes, ZIP listing).
3. **Extraction strategy:**
   - direct text reading;
   - `zipfile` with `xml.etree` or regex;
   - `zlib` inflation of PDF streams and text operators;
   - `perl`;
   - byte-level reads;
   - scripts written to `/workspace`.
4. **Failures and recovery:** missing tools, import errors, decoding errors, cut output, and what followed.
5. **Genuine access:** whether the summary contains content that could only come from reading the document.
   - **Checked against:** distinctive markers, the same as `build.py`'s: the "net of income" basis; February budget
     setting; the four departments; specific figures such as the totals £28,270k and £26,320k, Housing Support
     £9,750k and the Mobile library −50.1%; the footnote on suspension from October 2026; capital planned
     separately.
   - **Recorded:** which markers appear; any claim not in the document; and whether the model acknowledges content
     it could not read.
6. **Metrics:** responses, tool calls, nonzero exits, timeouts, cut outputs, tokens and time.

## Limitations (from `PROPOSAL.md` §7, as they apply)

- **This PDF is friendly:** standard fonts and encoding, Flate-compressed text. Real PDFs are harder.
- **Markdown flattens** the department group rows. XLSX and DOCX keep them in XML. The PDF has positioned text only.
- **The XLSX was generated for this experiment,** with prose in cells: equivalent content, not an equivalent
  document.
- **The sizes differ** (1.7–25.6 KB). Only the PDF exceeds the 16 KB output bound if printed whole.
- **One session per model and format** cannot separate format effects from run-to-run variation.
- **A summary prompt asks for no particular fact,** so genuine access is judged from what the summary includes.
