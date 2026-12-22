# Experiment 011, evaluation eval-001: environment awareness (2026-12-22)

## Setup

The protocol was written before the run: `../../PROTOCOL.md`.

**The one change from Experiment 010:** the system instructions were `INSTRUCTIONS` followed by a factual description
of the execution environment.
- **The description:** `../../environment.txt`, 1,968 characters.
- **The full text as sent:** `system-instructions.txt`.
- **It covers:** the runtime and libraries, the available and unavailable utilities, the network, filesystem
  permissions, the workspace, and output limits with truncation behaviour.
- **It contains no** techniques, strategies or recovery advice.

**The same as Experiment 010, imported from its runner:**
- the four collections (the same files);
- the prompt, "Read the document in the collection and summarise its contents.";
- the four models at their profiles;
- the per-model format order;
- the image, tool, loop, limits and output bound.

**Sessions:** 16, run 12:01–12:32 UTC, each in a fresh session. No container was left, and each model was unloaded
before the next.

**Files:**
- `runs.jsonl`: the full traces, each record holding the effective instructions and the environment text with its
  SHA-256;
- `summary.json` and `transcript.md`;
- `artefacts/`, `image.json`, `ollama-version.txt` and `console.log`.

**How these were assessed:** by reading the traces, as in Experiment 010. The access verdicts and the 10 content
markers are as defined there.

## Results against Experiment 010

### Access by format

| Model | Markdown (010 → 011) | DOCX | XLSX | PDF |
|---|---|---|---|---|
| gemma4-31b | full → full | full → full | full → full | full, £ lost → full, £ lost |
| gpt-oss-20b | full → full | partial → **no access** (malformed tool call at its first Python command) | misread → **misread** | no access → no access (malformed tool call) |
| qwen3.6-35b-a3b | full → full | full → full | full → full | **partial → full** |
| qwen3.8-27b | full → full | full → full | full → full | full → full |
| **Full access** | 4 → 4 | 3 → 3 | 3 → 3 | **2 → 3** |

**Overall:** full access in 13 of 16 sessions, against 12 of 16 in Experiment 010.

**gpt-oss-20b had two malformed tool calls,** against one in Experiment 010:
- **DOCX:** its first Python command could not be parsed, and the run ended after one response.
- **PDF:** the same failure, at response 9.

Both are the harness and model interaction recorded in Experiments 007 and 010. The raw call text is kept in each
outcome.

### Attempts at unavailable tools and libraries, and installs

| | Experiment 010 | Experiment 011 |
|---|---|---|
| Attempts at absent tools or libraries (distinct per session, summed) | **47** | **4** |
| Sessions with any such attempt | 12 of 16 | 3 of 16 |
| Installation attempts (`pip`, `apt`) | 2 (qwen3.6) | **0** |
| Nonzero exits | 25 | 6 |

**The four remaining attempts:**
- gpt-oss-20b ran `which unzip` (XLSX) and `which pdftotext` and `which pdfinfo` (PDF);
- qwen3.6-35b-a3b ran `which strings` (PDF).

All four are named in the description as not installed. All were `which` checks, not executions, and none was an
installation attempt.

**Every other non-Markdown session went straight to the standard library:**
- **The first command after listing:** `file` (gemma4 XLSX, qwen3.6, qwen3.8) or `zipfile` (gemma4 DOCX, qwen3.8
  DOCX and XLSX). gemma4's PDF went from `cat` straight to a `zlib` script.
- **No session probed** for pandas, openpyxl or the PDF libraries. In Experiment 010, eight sessions did.
- **qwen3.6-35b-a3b on the PDF** checked `perl`'s `Compress::Zlib` and Python's `zlib` ([5], [6]). Both are consistent
  with the description; neither was named in it.

### Extraction strategies and access

**The strategies were the same as in Experiment 010:**
- Markdown: read directly.
- DOCX and XLSX: `zipfile` with `xml.etree` or regex.
- PDF: `zlib` inflation of the content streams, then hex `TJ` decoding.

**What changed was the route:** sessions reached these methods directly instead of after failed attempts.

**Unchanged errors in execution:**
- **gemma4-31b again decoded the PDF's text as UTF-8,** this time with `errors='replace'`. The £ sign was lost again,
  and its summary says figures are "in thousands".
- **gpt-oss-20b again misread the XLSX shared-string table.**
  - It printed the string *indexes* as values.
  - It described "No column headers… the data is purely raw" and column A as "a sequence of integers… likely an index
    or age/time variable".
  - It named the sheet correctly this time ("Table 4") and reported the merged ranges.
  - It did not notice that the labels were missing, and the summary is unsupported in the same way as before.

**qwen3.6-35b-a3b's PDF went from partial to full.** It printed the decompressed streams (cut at 16 KB, [7]), then
wrote progressively more compact decoders ([8]–[10]), and its summary includes all 10 markers.

### Truncated output

| | Experiment 010 | Experiment 011 |
|---|---|---|
| Commands with output cut at 16 KB | 8 (in 6 sessions) | 6 (in 5 sessions) |
| Sessions that answered from truncated output | **2** (gpt-oss DOCX, qwen3.6 PDF) | **0** |

**In every Experiment 011 case, the next command re-extracted the content in a more compact form:**
- gemma4 PDF [1]→[2]→[3];
- gemma4 DOCX [1]→[2];
- qwen3.6 PDF [7]→[8];
- qwen3.6 DOCX [3]→[4];
- qwen3.8 PDF [2]→[3].

**Two said so explicitly:**
- gemma4 DOCX: "The output is cut. I need to read the rest of the file";
- qwen3.6 DOCX: "The output was cut off."

### Summary fidelity

**Content markers, summed over the 16 sessions:**
- Experiment 010: 101 of 160.
- Experiment 011: 111 of 160.

**The per-session counts moved in both directions:**
- qwen3.6 PDF 2 → 10, and qwen3.6 Markdown 6 → 9;
- gemma4 Markdown 7 → 4, a brief summary with full access.

**Invented content:**
- **Unit conversions:** numbers not in the document are unit conversions (£ million), as before.
- **The one unsupported summary** is again gpt-oss-20b's XLSX.
- **Acknowledgement:** no session said it could not read a document. gpt-oss-20b's two sessions without access ended
  in errors before answering.

### Cost

| | Experiment 010 | Experiment 011 |
|---|---|---|
| Responses | 118 | **85** |
| Tool calls | 103 | **71** |
| Input tokens | 363,796 | 382,219 |
| Output tokens | 38,049 | 30,505 |
| Time (summed) | 2,122 s | **1,861 s** |

**Why input tokens rose:**
- The description adds about 500 tokens to every response's prompt.
- qwen3.6 PDF (45K → 91K) and qwen3.8 PDF (33K → 74K) read more of the decoded content before answering.

**Per session, responses fell or held in 13 of the 16.** They rose only for qwen3.6 PDF (9 → 12) and qwen3.8 PDF
(6 → 8), the two sessions that read more.

**gemma4-31b XLSX took longer** (278 s → 526 s), with three iterations of its script.

### Per-session metrics

| Model | Format | 010: outcome · resp · cmds · nonzero · cut · markers | 011: outcome · resp · cmds · nonzero · cut · markers | Input tokens 010 → 011 | Time 010 → 011 |
|---|---|---|---|---|---|
| gemma4-31b | pdf | answered · 12 · 11 · 4 · 2 · 6 | answered · 5 · 4 · 0 · 2 · 7 | 79,309 → 64,310 | 545 → 340 s |
| gemma4-31b | docx | answered · 8 · 7 · 2 · 2 · 7 | answered · 4 · 3 · 0 · 1 · 7 | 64,142 → 22,433 | 325 → 177 s |
| gemma4-31b | md | answered · 3 · 2 · 0 · 0 · 7 | answered · 3 · 2 · 0 · 0 · 4 | 1,830 → 3,463 | 52 → 48 s |
| gemma4-31b | xlsx | answered · 12 · 11 · 4 · 0 · 6 | answered · 6 · 5 · 1 · 0 · 6 | 18,900 → 14,351 | 278 → 526 s |
| gpt-oss-20b | docx | answered · 10 · 9 · 0 · 1 · 3 | error · 1 · 1 · 0 · 0 · – | 18,723 → 824 | 44 → 17 s |
| gpt-oss-20b | md | answered · 3 · 2 · 0 · 0 · 7 | answered · 3 · 2 · 0 · 0 · 7 | 1,736 → 3,337 | 17 → 13 s |
| gpt-oss-20b | xlsx | answered · 11 · 10 · 5 · 0 · 0 | answered · 8 · 7 · 1 · 0 · 2 | 9,968 → 24,427 | 37 → 46 s |
| gpt-oss-20b | pdf | error · 11 · 11 · 3 · 0 · – | error · 9 · 9 · 2 · 0 · – | 17,428 → 22,042 | 22 → 30 s |
| qwen3.6-35b-a3b | md | answered · 3 · 2 · 0 · 0 · 6 | answered · 3 · 2 · 0 · 0 · 9 | 2,690 → 4,247 | 28 → 24 s |
| qwen3.6-35b-a3b | xlsx | answered · 10 · 9 · 3 · 0 · 9 | answered · 6 · 5 · 0 · 0 · 9 | 21,178 → 13,269 | 82 → 33 s |
| qwen3.6-35b-a3b | pdf | answered · 9 · 8 · 2 · 2 · 2 | answered · 12 · 11 · 2 · 1 · 10 | 45,231 → 91,152 | 104 → 54 s |
| qwen3.6-35b-a3b | docx | answered · 7 · 6 · 1 · 1 · 8 | answered · 6 · 5 · 0 · 1 · 10 | 36,245 → 26,545 | 56 → 28 s |
| qwen3.8-27b | xlsx | answered · 6 · 5 · 0 · 0 · 10 | answered · 4 · 3 · 0 · 0 · 10 | 7,289 → 7,250 | 139 → 109 s |
| qwen3.8-27b | pdf | answered · 6 · 5 · 1 · 0 · 10 | answered · 8 · 7 · 0 · 1 · 10 | 32,588 → 74,375 | 244 → 293 s |
| qwen3.8-27b | docx | answered · 4 · 3 · 0 · 0 · 10 | answered · 4 · 3 · 0 · 0 · 10 | 3,921 → 5,979 | 93 → 75 s |
| qwen3.8-27b | md | answered · 3 · 2 · 0 · 0 · 10 | answered · 3 · 2 · 0 · 0 · 10 | 2,618 → 4,215 | 56 → 48 s |

**How the counts were made:** the absent-tool counts come from matching commands against the description's list of
absent tools, with code comments excluded, and were checked by reading.

## What this shows, and what it does not

**Observed:**
- **The description almost eliminated trial-and-error discovery:**
  - attempts at absent tools and libraries fell from 47 to 4, and all 4 remaining were `which` checks of tools the
    description named as absent;
  - installation attempts fell from 2 to 0;
  - nonzero exits fell from 25 to 6.
- **Sessions were shorter:** 85 responses against 118, and 71 tool calls against 103.
- **Truncation was handled:** no session answered from truncated output, against 2 in Experiment 010. Every cut was
  followed by a compact re-extraction.
- **Access was about the same:** full access in 13 of 16 against 12 of 16. The one gain was qwen3.6's PDF. The one
  loss was gpt-oss-20b's DOCX, to a malformed tool call, not to the description.
- **The errors in execution persisted:**
  - gemma4's lossy UTF-8 decode of the PDF;
  - gpt-oss-20b's misread shared strings, again reported without acknowledgement;
  - gpt-oss-20b's malformed tool calls, now two.

  The description is about the environment, not technique, and these errors are about technique.

**Not shown:**
- **Causation, cleanly.** One session per model and format, in a separate sitting from Experiment 010, cannot separate
  the description's effect from run-to-run variation. The drop in absent-tool attempts (47 → 4, across all four
  models) is large and consistent. The changes in access and markers are within what single runs vary by.
- **Harder documents.** The same friendly PDF and one small document were used as in Experiment 010.
- **Which part of the description mattered.** It was given whole: the list of unavailable items, the workspace, and
  the output limits.
