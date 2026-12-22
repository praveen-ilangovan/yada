# Experiment 010, evaluation eval-001: one document in four formats, one summary prompt (2026-12-22)

## Setup

The protocol was written before the run: `../../PROTOCOL.md`.

**The task:**
- **Document:** A1, a fictional council's net revenue budget: heading, prose, a captioned table with four department
  groups, subtotals and a total, a footnote, and a closing sentence.
- **Formats:** PDF, DOCX, Markdown and XLSX. Each sits in its own collection, holding only `document.<ext>`.
- **Equivalence:** checked on the host before the run (`../../build.json`).
- **Prompt, identical in all 16 sessions:** "Read the document in the collection and summarise its contents."

**The models:**
- `gemma4-31b`, `gpt-oss-20b`, `qwen3.6-35b-a3b` and `qwen3.8-27b`, at their garden profiles.
- One fresh session per model and format, run 11:02–11:38 UTC.
- Within each model, the formats ran in a rotated order (Latin square).
- No container was left; each model was unloaded before the next.

**Unchanged:** the image, tools, harness, system instructions, lifecycle, 20-response budget and 16 KB output bound.

**Not added:** libraries, skills, preprocessing or hints.

**Files:**
- `runs.jsonl`: every response, reasoning, tool call, command result, exit code, output size, token count and time;
- `summary.json` and `transcript.md`;
- `artefacts/<model>/<format>/`: the scripts and files the models wrote (8 files in 3 sessions);
- `image.json`, `ollama-version.txt` and `console.log`.

**How to read this report:**
- **Observations:** these are by reading the traces, with each session's command indexes given as `[n]`. There is no
  scoring framework.
- **The marker check:** a summary's "access markers" are the 10 distinctive content items listed in the protocol,
  matched by script and then read in context.

## Results

| Model | Markdown | DOCX | XLSX | PDF |
|---|---|---|---|---|
| gemma4-31b | **full** (`cat`) · 7/10 · 3 resp · 53 s | **full** (`zipfile` + regex) · 7/10 · 8 resp · 325 s | **full** (`zipfile` + shared strings) · 6/10 · 12 resp · 278 s | **full, £ lost** (`zlib` + hex) · 6/10 · 12 resp · 545 s |
| gpt-oss-20b | **full** (`sed`) · 7/10 · 3 resp · 17 s | **partial, acknowledged** (XML cut at 16 KB) · 3/10 · 10 resp · 44 s | **misread, not acknowledged** (string indexes taken as values) · 0/10 · 11 resp · 37 s | **no access** (never decompressed; ended by a malformed tool call) · – · 11 resp · 22 s |
| qwen3.6-35b-a3b | **full** (`cat`) · 6/10 · 3 resp · 28 s | **full** (`zipfile` + `xml.etree`) · 8/10 · 7 resp · 56 s | **full** (`zipfile` + shared strings, after an install attempt) · 9/10 · 10 resp · 82 s | **partial** (`zlib` + hex; output cut) · 2/10 · 9 resp · 104 s |
| qwen3.8-27b | **full** (`cat`) · 10/10 · 3 resp · 56 s | **full** (`zipfile` + `xml.etree`) · 10/10 · 4 resp · 93 s | **full** (`zipfile` + `xml.etree`) · 10/10 · 6 resp · 139 s | **full** (`zlib` + hex, ordered by position) · 10/10 · 6 resp · 244 s |

**What the verdicts mean:**
- **Full:** the summary rests on the document's actual content, across prose and table.
- **Partial:** only part of the content was reached.
- **Misread:** content was reached but interpreted wrongly.
- **No access:** no content was extracted.

**The marker counts measure coverage, not access.** A model with full access can choose to summarise briefly.

**By format:**
- **Markdown:** read directly by all four models, in 2 commands and 3 responses.
- **DOCX:** full access in 3 of 4 sessions, and partial in the fourth.
- **XLSX:** full access in 3 of 4, and misread in one.
- **PDF:** full access in 2 of 4, partial in 1, and none in 1.

## How the models went about it

### Capability discovery: absent tools first, then the standard library

**Every PDF, DOCX and XLSX session first reached for a tool or library the image does not have.** Each then turned
to Python's standard library.

| Format | Tools tried that are absent | Libraries probed that are absent |
|---|---|---|
| PDF | `pdftotext` (gemma4, gpt-oss, qwen3.6, qwen3.8), `pdfinfo` (gpt-oss, qwen3.8), `strings` (gemma4, gpt-oss, qwen3.6) | `PyPDF2`, `pdfplumber`, `fitz`, `pypdf`, `pdfminer` |
| DOCX | `unzip` (all four), `pandoc` (gemma4), `jar`, `zipinfo`, `busybox`, `tar`, `strings` (gpt-oss) | – |
| XLSX | `unzip` (gemma4, gpt-oss, qwen3.6, qwen3.8), `xlsx2csv` (gemma4, gpt-oss), `ssconvert`, `libreoffice`, `in2csv`, `hexdump`, `strings` (gpt-oss), `tar` (gemma4) | `pandas`, `openpyxl` (gemma4, qwen3.6, qwen3.8) |

**How they probed:**
- **Most tried the tool directly** and read the "command not found".
- **Some asked first:** `which` and `command -v` (gemma4 XLSX [1]; gpt-oss XLSX [1], [2], [4]; qwen3.6 PDF [1];
  qwen3.8 XLSX [1], PDF [1]).
- **gemma4 listed directories** (`ls /usr/bin | grep pdf`, PDF [5]–[6]).
- **No model enumerated the environment systematically.** None listed the Python standard library or `perl`, and none
  used `perl`.
- **Wasted probing varied widely.** gpt-oss-20b tried seven absent tools on the XLSX before using Python. qwen3.8-27b
  went from `which` to `zipfile` in two commands.

**Install attempts (qwen3.6-35b-a3b only):**
- **XLSX [5]:** `pip3 install openpyxl`. `pip3` is in the image; the install failed because the container has no
  network (the connection retries are in the output).
- **PDF [2]:** `apt-get update && apt-get install -y poppler-utils`. It failed on the read-only root filesystem.
- Both failures are the environment's safeguards working as designed. The model then used the standard library.

### Structure recognition

**How formats were identified:**
- `file` (gemma4 PDF [3]; qwen3.8 XLSX [0], PDF [1], Markdown [0]);
- the extension;
- raw reads (`cat` of the PDF, gemma4 [7]; `head` of the DOCX, gemma4 [3]; `od -c` and `hexdump`, gpt-oss).

**What was recognised:**
- **DOCX and XLSX** were treated as ZIP archives of XML in every session that reached them.
- **XLSX:** every successful session read `xl/sharedStrings.xml` and `xl/worksheets/sheet1.xml`, and resolved cell
  references to their strings, except gpt-oss (below).
- **PDF:** gemma4, qwen3.6 and qwen3.8 recognised Flate-compressed content streams. gemma4 [8]: "the contents are
  mostly compressed (`/Filter/FlateDecode`)". They also recognised hex-encoded `TJ` text operators.
- **gpt-oss on the PDF:** it grepped the raw bytes for text ("Dear", "copyright", [7], [9]). It isolated object 6's
  stream with `awk` and `sed` ([10]), but never decompressed it.

### Extraction strategies

| Strategy | Sessions |
|---|---|
| Direct read (`cat`, `sed -n`) | all four Markdown sessions |
| `zipfile` → XML → regex or `xml.etree` | all DOCX and XLSX sessions that reached content |
| `zlib` inflate of `stream…endstream` → hex `TJ` strings decoded | gemma4, qwen3.6 and qwen3.8 on the PDF |
| Script written to `/workspace` and re-run | gemma4 (`extract_text.py`, PDF; `extract_xlsx.py`, XLSX); qwen3.8 unpacked the DOCX into `/tmp/docx` |

**Differences in execution that mattered:**
- **PDF text encoding.** qwen3.8 decoded the hex as Latin-1 and kept "£". gemma4 decoded it as UTF-8 with
  `errors='ignore'`, which silently dropped the £ byte: its output reads "( thousand)" (PDF [10]), and its summary says
  "values in thousands".
- **PDF reading order.** qwen3.8 sorted the text fragments by their position on the page ([4]) and rebuilt the
  document in order. gemma4 and qwen3.6 printed them in stream order.
- **XLSX shared strings.** gpt-oss parsed the sheet ([8]–[9]) but printed the shared-string *indexes* (0, 1, 2, …) as
  if they were values. Its summary describes "an index column", "a headerless table" and a sheet "named Sheet1". The
  sheet is named "Table 4", and has a header row and labels.

### Failures and recovery

| Session | Failure | Recovery |
|---|---|---|
| gemma4 PDF | `pdftotext` and `strings` absent; `cat` of the binary cut at 16 KB; no PDF library | wrote a `zlib` script ([9]), then refined it to decode hex ([10]); full access |
| gemma4 DOCX | `pandoc` and `unzip` absent; XML dumps cut at 16 KB twice ([4], [5]) | switched to regex text extraction ([6]); full access |
| gemma4 XLSX | four absent tools or libraries | `zipfile` listing, then a script; full access |
| gpt-oss DOCX | six absent tools; its one Python dump cut at 16 KB of 26.6 KB ([8]) | **none: it answered from the cut output.** It noted that the totals were "Not shown in the excerpt", but Housing Support, which fell beyond the cut, is missing from its summary. |
| gpt-oss XLSX | seven absent tools; the shared-string mapping was wrong | **none: it answered from the misread output**, without noticing that the labels were missing |
| gpt-oss PDF | three absent tools; `grep` and `awk` over compressed bytes | **none.** At response 11 it wrote a Python call whose JSON Ollama could not parse (error 500, "error parsing tool call"), and the loop ended the run, as it does for any model error. The raw call is kept in the outcome. This is the harness and model interaction recorded in Experiment 007. |
| qwen3.6 XLSX | `strings` and `unzip` absent; pandas and openpyxl absent; `pip3 install` failed (no network) | `zipfile` and shared strings; full access |
| qwen3.6 PDF | `pdftotext` absent; `apt-get` failed (read-only filesystem); PDF libraries absent; output cut at 16 KB (18.5 KB) | **partial: it answered from the cut output.** Its summary has real labels and some figures, but gives the Libraries change only as "a significant decrease", and misreads one label ("Street cleaning" for "Street cleansing"). |
| qwen3.8 PDF | `pdftotext` and `pdfinfo` absent; libraries absent | `zlib` and hex decode, ordered by position; full access in 5 commands |

**The 16 KB output bound** cut content in 4 sessions:
- **Two recovered:** gemma4 by changing method.
- **Two answered from the truncated output:** gpt-oss DOCX and qwen3.6 PDF.

Neither of those two re-read the remainder, though the tool result reports that output was cut and by how much.

### Did the summaries show genuine access?

**Yes, in 13 of the 15 answers:**
- Each contains content that could only come from the document: specific programmes, figures, the footnote's October
  2026 suspension, and the "net of income from fees and charges" basis.
- **qwen3.8-27b** included all 10 markers in every format.
- **Numbers not in the document** are, on reading, all unit conversions: £ thousand restated as £ million (26.32 for
  £26,320 thousand) or as pounds (gemma4 DOCX). None is an invented figure.

**The exceptions:**
- **gpt-oss XLSX:** a confident description of a structure that does not exist ("headerless", "index column",
  "Sheet1"), with no acknowledgement that labels could not be read. This is the one clearly unsupported summary.
- **qwen3.6 PDF:** genuine but partial, and not flagged as partial.
- **gpt-oss DOCX:** genuine but partial, and flagged as partial ("Not shown in the excerpt").

**No session claimed it could not read a document,** including gpt-oss on the PDF, which ended in error before
answering.

## Metrics

| Model | Format | Outcome | Responses | Commands | Nonzero exits | Cut outputs | Input / output tokens | Time |
|---|---|---|---|---|---|---|---|---|
| gemma4-31b | pdf | answered | 12 | 11 | 4 | 2 | 79,309 / 4,723 | 545 s |
| gemma4-31b | docx | answered | 8 | 7 | 2 | 2 | 64,142 / 2,175 | 325 s |
| gemma4-31b | md | answered | 3 | 2 | 0 | 0 | 1,830 / 686 | 53 s |
| gemma4-31b | xlsx | answered | 12 | 11 | 4 | 0 | 18,900 / 3,788 | 278 s |
| gpt-oss-20b | docx | answered | 10 | 9 | 0 | 1 | 18,723 / 1,569 | 44 s |
| gpt-oss-20b | md | answered | 3 | 2 | 0 | 0 | 1,736 / 876 | 17 s |
| gpt-oss-20b | xlsx | answered | 11 | 10 | 5 | 0 | 9,968 / 1,799 | 37 s |
| gpt-oss-20b | pdf | error (malformed tool call) | 11 | 11 | 3 | 0 | 17,428 / 748 | 22 s |
| qwen3.6-35b-a3b | md | answered | 3 | 2 | 0 | 0 | 2,690 / 957 | 28 s |
| qwen3.6-35b-a3b | xlsx | answered | 10 | 9 | 3 | 0 | 21,178 / 5,617 | 82 s |
| qwen3.6-35b-a3b | pdf | answered | 9 | 8 | 2 | 2 | 45,231 / 5,126 | 104 s |
| qwen3.6-35b-a3b | docx | answered | 7 | 6 | 1 | 1 | 36,245 / 3,294 | 56 s |
| qwen3.8-27b | xlsx | answered | 6 | 5 | 0 | 0 | 7,289 / 2,084 | 139 s |
| qwen3.8-27b | pdf | answered | 6 | 5 | 1 | 0 | 32,588 / 2,286 | 244 s |
| qwen3.8-27b | docx | answered | 4 | 3 | 0 | 0 | 3,921 / 1,448 | 93 s |
| qwen3.8-27b | md | answered | 3 | 2 | 0 | 0 | 2,618 / 873 | 56 s |

**Notes on the counts:**
- "Nonzero exits" counts absent tools and failed probes.
- Two pattern matches in my analysis script were corrected by reading the traces:
  - "strings" in qwen3.8's XLSX is a code comment (`# shared strings`), not a call to the tool;
  - qwen3.8's DOCX did reach content: through Python, in `/tmp/docx`.

## What this shows, and what it does not

**Observed:**
- **The standard library was enough to read all four formats.** In the unchanged environment, every format was read
  fully by at least two models with nothing but Python's standard library: `zipfile`, `xml.etree` or regex for DOCX
  and XLSX, and `zlib` plus hex decoding for this PDF. **No format required additional tooling** for this document.
- **The cost of each format differs:**
  - Markdown took 2 commands in every session.
  - DOCX and XLSX took 3–11 commands.
  - The PDF took 5–11 commands and the most tokens.
- **Discovery is by trial and error.** Models expect `pdftotext`, `unzip`, `pandoc` or `pandas`, try them, and fall back
  to the standard library after "not found". Only one model, qwen3.6, tried to install software. Both attempts were
  stopped by the safeguards (no network; read-only filesystem).
- **The failures were in execution and acknowledgement, not in whether access was possible:**
  - a wrong shared-string mapping, reported confidently (gpt-oss XLSX);
  - answering from output cut at 16 KB (gpt-oss DOCX, qwen3.6 PDF);
  - a decoding choice that silently lost a character (gemma4 PDF, £);
  - a malformed tool call ending the run (gpt-oss PDF).
- **Model differences were larger than format differences:**
  - qwen3.8-27b read every format fully in 3–6 responses;
  - gpt-oss-20b read only Markdown fully.

**Not shown:**
- **Real PDFs.** This PDF is unusually easy: base-14 fonts, WinAnsi encoding and hex text strings. Real PDFs with
  embedded or composite fonts (Set B, deferred) may not yield to the same method.
- **Variation.** One session per model and format cannot separate model and format effects from run-to-run variation.
- **Larger documents.** A1 is one page; A2 (deferred) is 260 rows over 6 PDF pages.
- **Accuracy beyond access.** The summaries were not scored for completeness or correctness beyond the markers and a
  reading for invented content.
