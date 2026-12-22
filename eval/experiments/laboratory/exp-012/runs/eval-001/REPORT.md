# Experiment 012, evaluation eval-001: the enriched environment (2026-12-22)

## Setup

**Records written before the run:**
- the protocol: `../../PROTOCOL.md`;
- the image manifest: `../../image-manifest.json`;
- the build validation: `../../validation-probes.json`.

**The changes from Experiment 011:**
- **The image:** `yada-laboratory:002`, built from `laboratory/image-002/`. It adds:
  - PyMuPDF 2.1, python-docx 1.2.0, openpyxl 3.1.5, pandas 3.1.1, NumPy 2.3.5, Beautiful Soup 4.15.0, lxml 6.2.1 and
    Pillow 13.0.0, with their dependencies;
  - unzip, ripgrep, jq and strings.
- **The environment description,** updated for that image (`../../environment.txt`, 2,362 characters; the full text
  as sent is in `system-instructions.txt`).

**Unchanged:**
- the four collections and the summary prompt;
- the four models at their profiles, and the per-model format order;
- the system instructions' base text, the tool, the loop and the 20-response budget;
- the isolation (read-only, no network, unprivileged user) and the limits (1 CPU, 1 GB, 128 processes, 30 s, 16 KB).

**Not introduced:** skills, OCR, embeddings or programmatic model invocation.

**Sessions:** 16, run 12:43–12:55 UTC, each in a fresh session. No container was left.

**Files:**
- `runs.jsonl`: full traces, with the effective instructions, the environment text and its SHA-256, and the image;
- `summary.json` and `transcript.md`;
- `artefacts/`, `image.json`, `ollama-version.txt` and `console.log`.

**How these were assessed:** by reading the traces, with the access verdicts and the 10 content markers defined in
Experiment 010.

## Results across Experiments 010, 011 and 012

### Totals (16 sessions each)

| | Exp 010 (original image) | Exp 011 (+ description) | **Exp 012 (enriched image + description)** |
|---|---|---|---|
| Full access | 12 | 13 | **15** |
| Content markers (of 160) | 101 | 111 | **122** |
| Answers keeping the £ sign | 13 | 11 | **15** (all that answered) |
| Responses | 118 | 85 | **59** |
| Tool calls | 103 | 71 | **44** |
| Nonzero exits | 25 | 6 | **1** |
| Outputs cut at 16 KB | 8 | 6 | **0** |
| Attempts at absent tools or libraries | 47 | 4 | **0** |
| Installation attempts | 2 | 0 | **0** |
| Malformed tool calls (gpt-oss-20b) | 1 | 2 | **1** |
| Input tokens | 363,796 | 382,219 | **93,633** |
| Output tokens | 38,049 | 30,505 | **14,592** |
| Time (summed) | 2,122 s | 1,861 s | **674 s** |

### Access by format

| Model | Markdown | DOCX | XLSX | PDF |
|---|---|---|---|---|
| gemma4-31b | full · full · full | full · full · **full** | full · full · **full** | full, £ lost · full, £ lost · **full, £ kept** |
| gpt-oss-20b | full · full · full | partial · none (malformed call) · **full** | misread · misread · **none (malformed call)** | none · none · **full** |
| qwen3.6-35b-a3b | full · full · full | full · full · **full** | full · full · **full** | partial · full · **full** |
| qwen3.8-27b | full · full · full | full · full · **full** | full · full · **full** | full · full · **full** |

Each cell gives Experiment 010 · 011 · 012.

**Two of gpt-oss-20b's long-standing failures did not recur:**
- **PDF:** no access in Experiments 010 and 011, now full, with PyMuPDF.
- **DOCX:** partial, then none, now full, with python-docx and nine markers.

**Its XLSX session ended at its second response,** on a malformed tool call (Ollama error 500, "error parsing tool
call") while writing an openpyxl script. It never reached the content. This is the harness and model interaction
recorded in Experiments 007, 010 and 011.

### Library selection

**Every non-Markdown session that reached content used the installed library for its format, from its first or
second extraction command:**

| Format | Library chosen (sessions) |
|---|---|
| PDF | PyMuPDF: `pymupdf` (gemma4, qwen3.6, qwen3.8), `fitz` (gpt-oss) |
| DOCX | python-docx (all four) |
| XLSX | openpyxl (qwen3.6, qwen3.8), pandas (gemma4); gpt-oss attempted openpyxl, but its tool call was malformed |
| Markdown | `cat` or `sed` (all four), as before |

**What was not used:**
- **No session fell back to `zipfile` or `zlib.**
- **No session used** Beautiful Soup, lxml, Pillow, ripgrep, jq or strings. None of them was needed for these
  documents.
- **qwen3.8-27b's XLSX** also unpacked the workbook with `unzip` to inspect its parts ([2]), after reading it with
  openpyxl (`data_only=True`, [1]).

**How the libraries handled the structure:**
- **pandas (gemma4-31b XLSX)** turned the sheet's first cell ("Revenue budget") into the column header, left the prose
  rows in column A, and showed the merged department rows as empty (`NaN`). The summary nonetheless read the table
  correctly (9 markers).
- **python-docx (gemma4-31b DOCX)** first gave only the paragraphs ([1]). The model then added the tables ([2]).
  `doc.paragraphs` excludes table cells, and the model noticed the table was missing.

### Extraction fidelity

**The £ sign:**
- PyMuPDF's text extraction decodes the PDF's WinAnsi text correctly.
- So gemma4-31b's PDF summary keeps "£" for the first time: its hand-written UTF-8 decoding in Experiments 010 and 011
  had dropped it.
- All 15 answers keep the £ sign.

**Content markers:**
- 122 of 160 in total.
- qwen3.8-27b: 10 in every format.
- gpt-oss-20b: 9 in its DOCX and PDF summaries, against 3 and 0 before.

**No invented content.** On reading, the numbers in the summaries that are not in the document are all unit
conversions (£ thousand restated as pounds or £ million).

**The one unsupported summary in Experiments 010 and 011,** gpt-oss-20b's XLSX misreading, did not occur, because
that session ended in error before answering.

### Failures and recovery

| Session | Failure | Recovery |
|---|---|---|
| gemma4-31b PDF | a Python syntax error: an assignment inside a list comprehension ([1]) | corrected in the next command ([2]); full access |
| gpt-oss-20b XLSX | a malformed tool call at response 2 | none: the run ended (the existing loop's behaviour for model errors) |

**There were no absent-tool attempts, import errors, timeouts or cut outputs.**

### Cost

**By session:**
- **Responses:** 2–6 per session (median 4; the 2 is gpt-oss-20b's XLSX, ended by its malformed tool call), against 3–12 in Experiment 010.
- **Input tokens** fell by three-quarters against Experiment 011 (382K → 94K). Library output is compact text, where
  the hand decoding printed raw XML or PDF streams.

**The largest falls in time:**
- gemma4-31b PDF: 545 s → 340 s → 86 s;
- gemma4-31b XLSX: 278 s → 526 s → 96 s;
- qwen3.8-27b PDF: 244 s → 293 s → 48 s.

### Per-session metrics (Experiment 012)

| Model | Format | Outcome | Responses | Commands | Nonzero | Cut | Markers | Library | Input / output tokens | Time |
|---|---|---|---|---|---|---|---|---|---|---|
| gemma4-31b | pdf | answered | 4 | 3 | 1 | 0 | 6 | pymupdf | 5,670 / 1,049 | 86 s |
| gemma4-31b | docx | answered | 4 | 3 | 0 | 0 | 6 | python-docx | 5,564 / 895 | 59 s |
| gemma4-31b | md | answered | 3 | 2 | 0 | 0 | 7 | cat | 4,047 / 677 | 47 s |
| gemma4-31b | xlsx | answered | 4 | 3 | 0 | 0 | 9 | pandas | 5,493 / 1,497 | 96 s |
| gpt-oss-20b | docx | answered | 6 | 5 | 0 | 0 | 9 | python-docx | 8,715 / 1,272 | 34 s |
| gpt-oss-20b | md | answered | 3 | 2 | 0 | 0 | 5 | sed | 3,907 / 461 | 9 s |
| gpt-oss-20b | xlsx | error (malformed tool call) | 2 | 2 | 0 | 0 | – | (openpyxl attempted) | 2,129 / 79 | 5 s |
| gpt-oss-20b | pdf | answered | 6 | 5 | 0 | 0 | 9 | fitz | 11,566 / 1,197 | 24 s |
| qwen3.6-35b-a3b | md | answered | 3 | 2 | 0 | 0 | 6 | cat | 4,861 / 637 | 28 s |
| qwen3.6-35b-a3b | xlsx | answered | 4 | 3 | 0 | 0 | 9 | openpyxl | 6,681 / 1,266 | 16 s |
| qwen3.6-35b-a3b | pdf | answered | 3 | 2 | 0 | 0 | 8 | pymupdf | 4,786 / 892 | 12 s |
| qwen3.6-35b-a3b | docx | answered | 4 | 3 | 0 | 0 | 8 | python-docx | 7,129 / 1,297 | 16 s |
| qwen3.8-27b | xlsx | answered | 4 | 3 | 0 | 0 | 10 | openpyxl, unzip | 8,589 / 1,024 | 80 s |
| qwen3.8-27b | pdf | answered | 3 | 2 | 0 | 0 | 10 | pymupdf | 4,780 / 758 | 48 s |
| qwen3.8-27b | docx | answered | 3 | 2 | 0 | 0 | 10 | python-docx | 4,875 / 719 | 49 s |
| qwen3.8-27b | md | answered | 3 | 2 | 0 | 0 | 10 | cat | 4,841 / 872 | 65 s |

Generated from `runs.jsonl` (tokens as reported by Ollama, summed over the session's responses).

## What this shows, and what it does not

**Observed:**
- **The models used the libraries at once.** With established libraries installed and described, every model reached
  each document through the library for its format, directly, with no probing, no fallback and no hand-written
  parser.
- **Access and fidelity improved:**
  - full access in 15 of 16 sessions, against 12 and 13;
  - content markers 122, against 101 and 111;
  - the £ sign kept in every answer;
  - the earlier execution errors were absent: hand decoding, shared-string misreading, and answers from truncated
    output.
- **Cost fell sharply:**
  - responses fell by half from Experiment 010 (118 → 59);
  - input tokens by three-quarters from Experiment 011 (382K → 94K);
  - time by about two-thirds against both (1,861 s and 2,122 s → 674 s).
- **The remaining failure is not about document access:** gpt-oss-20b's malformed tool calls, now in their fourth
  experiment.

**Not shown:**
- **Which change caused what.** The capabilities and their description changed together against Experiment 011, so
  their effects cannot be separated.
- **Variation.** There was one session per model and format, in a separate sitting. The size and consistency of the
  changes, across all four models and formats, make variation an unlikely sole explanation, but it is not excluded.
- **Harder documents.** These were the same one-page document and friendly PDF. The libraries' advantage on real PDFs
  (embedded fonts) and larger tables is untested here.
- **Structural fidelity in depth.** Whether summaries preserve grouping and subtotal structure correctly was judged
  only through the markers and by reading. pandas' flattening of the merged rows was handled here, but is a known
  hazard.
