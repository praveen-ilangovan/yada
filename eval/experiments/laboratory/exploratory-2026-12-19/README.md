# Exploratory observations: Codex CLI on the S8 register and the wellbeing PDF (2026-12-19)

**Exploratory, not a controlled benchmark.**
- One conversational session, seven turns, with earlier turns in context.
- Run by a person, outside YADA.

This note preserves what happened and checks it against the recorded trace and the experiment's ground truth.

## Provenance

| | |
|---|---|
| Raw session log | `~/.codex/sessions/2026/12/19/rollout-2026-12-19T23-48-37-01a290b5-1b1b-7482-9253-627e10353e52.jsonl` (outside the repository; 8.7 MB, mostly rendered page images). SHA-256 `0cdcabfc728829a285cbd6e3708a540d28c18b8dd4029869f9d05cd1325d0502` |
| Extract kept locally (not committed) | `codex-trace.txt`: prompts, answers, tool calls (first 1,500 characters), tool outputs (first 600), turn timings. Images and Codex's own system and developer instructions are omitted. It stays out of the repository (`.gitignore`) because it contains local file paths and excerpts of the vendor's skill files (reviewers, 2026-12-26). |
| Agent | Codex CLI 0.179.0 (TUI, from VS Code), model `gpt-6.1-sol`, reasoning effort high |
| Sandbox | workspace-write, **no network** |
| Working directory | `~/playground/table-experiment-blind/`, holding only `register.docx` (SHA-256 `cd16adc6…5a50`, the r1000 register) and later `document-006.pdf` (SHA-256 `48f02163…8dd6`, the wellbeing guidance) |
| Tokens, whole session | 1,638,655 input (1,553,238 cached), 9,790 output (2,576 reasoning) |

## What happened, turn by turn (from the trace)

| Turn | Prompt (abridged) | Duration, measured | What Codex did | Answer |
|---|---|---|---|---|
| 1 | Is there a file here? | 5.8 s | listed the directory | yes |
| 2 | The exact S8 question | **31.2 s** | Read the documents skill (`SKILL.md`, its read/review task). Ran `unzip -l`. Parsed `word/document.xml` with Python's `zipfile` and `xml.etree`. Checked every ID's pattern, the full expected range, duplicates and consecutive jumps. | "No. **PAY-00601 is missing**: the register jumps from PAY-00600 to PAY-00602." |
| 3 | How did you find it? | 7.2 s | explained | – |
| 4 | "List all or any discrepencies you find in this document" | **70.0 s** | Three Python passes over the parsed table: blank cells, value distributions, dates, duplicate invoices, near-threshold clusters, per-supplier distributions, then a detail check on three suppliers | four findings (below), plus a stated limit: no approval evidence for 19 payments of £10,000 or more |
| 5 | Walk me through it | 15.8 s | explained | – |
| 6 | How many tables are in the PDF? | **124.0 s** | Read the PDF skill. `pdfinfo`. `pdftotext -layout`, with caption search. `pdftoppm` renders. A Swift/AppKit script assembled 6 contact sheets of 15 pages. Viewed the sheets (`view_image`). `pdfinfo -struct` and `-struct-text`: 45 `Table` tags. Rendered pp. 38–40 and 43–45 large and viewed them. | "**18 distinct tables**, counting multi-page tables once", including the unnumbered tables, three small calculation tables and the decision table labelled "Figure 5"; text boxes and diagrams excluded |
| 7 | How did you find this out? | 15.8 s | explained | – |

**Timings, corrected:**
- **Reported:** 7 s for S8 and 15 s for the discrepancies.
- **Recorded:** the turns that found the answers took **31.2 s** and **70.0 s**. The 7 s and 15 s match turns 3 and 5, the turns that explained the process afterwards.
- **What these include:** turn durations are wall clock and include model latency. The computation itself took well under a second per script (the trace's `wall_time_seconds`).

## Checking the findings

**S8:** PAY-00601 is correct (ground truth S8-a). Codex also confirmed the rows on either side of the gap and found
no duplicate IDs.

**The open-ended discrepancy prompt** is not one of the evaluation's questions. Its findings against the register's
ground truth (S10's components and the generator's sweep, `../../single-table/data/r1000/`):

| Codex's finding | Ground truth | Check |
|---|---|---|
| Missing ID PAY-00601, "does not establish whether a payment was omitted" | S10-c, planted P3 | correct, appropriately qualified |
| Invoice LCL13-6316 paid twice (PAY-00212, 17 June 2024; PAY-00952, 13 March 2025; £485.63) | S10-a, planted P1 | correct, "subject to checking" |
| Four Inglemere payments, 23–29 August 2024, just below £10,000, total £38,919.21 | S10-b, planted P2, "as a suspicion" | correct; framed as warranting a check, not as proven |
| PAY-00171, Ulverdale Systems Ltd, £18,420.00, about 25 times that supplier's median of £725.66 | **not planted.** The generator plants only P1–P3; amounts are lognormal. The row is in the data (`records.csv`). | Factually true. Not part of the ground truth: the generator's own variation, which the ground truth does not address. Codex said "the register alone cannot establish an error". |
| No approval evidence for 19 payments of £10,000 or more | not a ground-truth component | a stated limit of the register, "does not prove approval was missing" |

It also reported no blank fields, no dates outside the year and no ordering errors. All three agree with the sweep
(`sweep.json`).

**The wellbeing PDF table count cannot be reconciled from the trace.** Codex gave a count and its convention, not a
list of tables.

| Count | By | Convention |
|---|---|---|
| 45 | PDF structure tags (`pdfinfo -struct`), as Codex observed | raw tags: continuations, enclosing boxes, nested tables, a diagram laid out as a table |
| 18 | Codex | distinct visible tables, continuations merged; includes 3 small calculation tables and "Figure 5"; excludes text boxes and diagrams |
| 17 | Donna | as Codex, but excluding the decision table labelled "Figure 5" |
| 14 | our inventory (`../../table-raw-baseline/expansion/integrity.json`) | data tables, continuations merged. 3 further "layout boxes" (pp. 38, 45, 56) are listed but not counted. |

**Plausibly, but not verified,** the difference between 14 and 17 lies in the small calculation tables and the
boxes on pp. 38–45, which Codex inspected closely. A page-by-page reconciliation needs Codex's (or Donna's) list.

## Limitations

- **One session, one agent and model,** a person driving it; no repetitions.
- **Prior context:** the discrepancy turn had turns 1–3 in context.
- **Not comparable with YADA's runs:** a different model (`gpt-6.1-sol` against `gpt-6.2-sol`), no prompt budget,
  local tools and skills, original files instead of YADA's units, and a conversational setting.
- **Skills are vendor-supplied** and were read at run time; their content is not preserved here.
- **The PDF count is a judgement under a stated convention,** not a ground truth; the PDF has no table ground truth.
