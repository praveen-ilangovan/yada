# The investigator's experience of tables: a read-only audit (2026-12-16)

**Question.** What does the investigator actually receive when it discovers and reads tables, in PDF, Markdown and
DOCX, under the implementation closed in Milestone 1? Nothing was changed: no code, prompt, representation or
retrieval behaviour. The 20-session pilot was not started.

**Method.** `probe.py` sends tool calls through YADA's production toolbox (`yada.agent.toolboxes`, the investigator's
own tool code, default limits) on copies of run-001's production libraries, and records each response exactly as
returned. The scripts are in `scripts/`; the full, unedited responses are in `responses/`. Excerpts below are cut
only where marked `[…]`. Queries are the research questions (expansion study, `questions/corpusA.json`,
`corpusB.json`) or terms from them. Investigation traces come from the 2026-12-16 regression
(`eval/corpus/benchmark/results/regression-20261216-tables-*`) and BERT run-001
(`eval/experiments/table-raw-baseline/runs/bert/run-001/`).

| Format | Examples | Library |
|---|---|---|
| PDF | BERT Table 6 (one FEU); Corpus B t09 (180 rows over four pages), t10 (three-level header), t05 (merged cells) | A, B-pdf |
| DOCX | Privacy Act T1, "Permitted general situations" (2 FEUs; merged title row, header rows, multi-paragraph cells); T10, amendment history (23 FEUs); Corpus B t09, t10, t05 | A, B-docx |
| Markdown | Node fs file-mode table; GitHub "Styling text" table; Corpus B t09, t10, t05 | A, B-md |

## Summary

- **Discovery works and is uniform.** A table FEU arrives in search results exactly like a text FEU: key, document,
  section path, pages, score, then its text. Nothing says it is a table. The investigator can only infer that from
  the text's shape: pipes (Markdown), `<table>` HTML (DOCX), runs of numbers (PDF).
- **Reading diverges by format.**
  - Markdown: reading returns the same pipe text as the FEU.
  - PDF: reading returns the same flattened text.
  - DOCX: reading returns the raw WordprocessingML of the whole table. That is 19,725 characters for a 7-row table and
    900,766 for the amendment history, against a default read of 6,000 characters and a maximum of 24,000.
  - The Docling HTML the investigator saw in the search result cannot be read back as a table. It exists only in the
    FEUs.
- **Structure survives best in DOCX FEUs.** They keep `rowspan`/`colspan`, header rows and multi-paragraph cells.
  Markdown keeps rows and columns, but cannot express merges. PDF loses row boundaries in places, column alignment,
  and spanning headers; in t09 it also lost the caption and the notes that define the flags.
- **Large tables arrive as headerless fragments.** Continuation FEUs carry no header (header repetition is off),
  nothing marks a fragment's position ("part 3 of 23"), and no tool goes from a fragment to "the table" under the same
  key.
- **Citations work, at FEU or block granularity.**
- **Traces:** table FEUs reached investigators in 17 search calls of the 2026-12-16 regression (C8, H3, U2) and were
  cited in C8. No session read a table block.

## 1. What the investigator receives when a search returns a table FEU

The same passage format for every FEU (`toolbox._passage_lines`): `[S#] [D#] document > [H#] section path · p.N ·
score`, then the FEU's text. PDF FEUs carry pages; DOCX and Markdown have none.

**PDF** (`responses/pdf-bert.md`, P1; research question B-R02, first result):

```text
search_collection "language model perplexity of the 24-layer BERT" (semantic): 1289 FEU(s) in all; part 1: 4 returned (1-4), 4 not returned before in this turn; more follow

[S1] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.3 Feature-based Approach with BERT · p.9 · score 0.72
Hyperparams Dev Set Accuracy
#L #H #A LM (ppl) MNLI-m MRPC SST-2
3 768 12 5.84 77.9 79.8 88.4 6 768 3 5.24 80.6 82.2 90.7 6 768 12 4.68 81.9 84.8 91.3 12 768 12 3.99 84.4 86.7 92.9 12 1024 16 3.54 85.7 86.9 93.3 24 1024 16 3.23 86.6 87.8 93.7
Table 6: Ablation over BERT model size. #L = the number of layers; #H = hidden size; #A = number of at- tention heads. “LM (ppl)” is the masked LM perplexity of held-out training data.
```

The section path is wrong: Table 6 belongs to 5.2 Effect of Model Size, but the parser placed it under 5.3 (a
two-column layout effect, BERT run-001).

**DOCX** (`responses/docx-pgs.md`, D2; research question D1-P1, second result; the first is the provision's prose):

```text
[S7] [D1] document-004.docx > [H7] Part III—Information privacy > [H8] Division 2—Australian Privacy Principles > [H9] 16A Permitted general situations in relation to the collection, use or disclosure of personal information · score 0.68
<table><tbody><tr><th colspan="4">Permitted general situations</th></tr><tr><td>Item</td><td><h2>Column 1</h2>
<h2>Kind of entity</h2></td><td><h2>Column 2</h2>
<h2>Item applies to</h2></td><td><h2>Column 3</h2>
<h2>Condition(s)</h2></td></tr><tr><td>1</td><td>APP entity</td><td><p>(a) personal information; or</p>
<p>(b) a government related identifier.</p></td><td><p>(a) it is unreasonable or impracticable to obtain the individual’s consent to the collection, use or disclosure; and</p>
[…]
```

**Markdown** (`responses/md.md`, M1; research question D2-FSC.1, first result):

```text
[S1] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · score 0.72
| Constant               | Octal   | Description              |
| ---------------------- | ------- | ------------------------ |
| `fs.constants.S_IRUSR` | `0o400` | read by owner            |
[…]
| `fs.constants.S_IWGRP` | `0o20`  | write by group           |
```

Not every table question surfaces a table FEU. Research question X-C7 ("conditions under which an organisation may
use personal information without consent") returned five prose FEUs of APPs 3, 6 and 7 and no table
(`docx-pgs.md`, D1).

## 2. What tells the investigator that a result belongs to a table

| Signal | Search results | Reads, `list_blocks`, `navigate` |
|---|---|---|
| Block type | **Absent** | `table` (e.g. `[S7] table · p.9 (text/plain source)`) |
| Text shape | Pipes (MD); `<table>` (DOCX); numbers in runs (PDF) | Same, or Word XML for DOCX |
| Caption | Only if the parser put it in the table block: BERT ("Table 6: …") and PDF t10 yes; Markdown and DOCX captions are separate body blocks; PDF t09's caption is lost (§5) | Caption block adjacent, where it exists |
| Whole table or fragment | **Absent** (the unit's kind, `block`/`split`, is not shown) | Character offsets of a partial read: `(part: characters 0-1500 of 900766, continues)` |

The investigator's own tool descriptions contradict the implementation, and nothing was changed here:
- `list_blocks` says it can keep "tables, images or code, which are not in any FEU", and lets the investigator see
  "content the searches don't cover" (`toolbox.py`, lines 633–635).
- `read_document_info` still reports `FEU(s) of up to 512 tokens, from section and body blocks` (`pdf-bert.md`, P7;
  `docx-pgs.md`, D8). It reads `projection.PROJECTED`, which lists section and body only. BERT run-001 noted this
  on 2026-12-13 for the Raw library; it now describes production.

## 3. From a table FEU to the original table

There is no direct route under the same key. The FEU is `S1`; the table block it came from gets a new key when a read
shows it, and nothing links the two:

- **`read_section(S#)`** reads the FEU's *section* from its heading, so the table appears only after the section's
  earlier blocks. In BERT, the FEU `[S1]` returned the section 5.3, where the same table reappears as `[S7] table`
  next to Table 7 (`pdf-bert.md`, P3).
- **`read_document(start=S#)`** starts at the FEU's first block, i.e. at the table, optionally with `before` blocks of
  context (P4, D6, D12, B2). This is the closest route.
- **`navigate(S#, …)`** works from the FEU's blocks (parent, siblings, previous and next block) and lists them with
  previews.
- **`list_blocks(scope, types=["table"])`** lists a document's table blocks with section paths and a 120-character
  preview (P6).

For a split FEU, every route reaches the table's start or its section, never the rows the FEU held. That holds for
DOCX, for Markdown, and for PDF where a page holds several FEUs.

## 4. What reading the table returns

In `text` mode, which is the default, only section and body blocks are given as readable text. Tables are given as
their stored source (`reading_service.ReadMode`). So `text` and `source` modes return the same thing for a table.

| Format | Read returns | Same as the FEU? | Example size |
|---|---|---|---|
| Markdown | `table (text/markdown source)`: the pipe table as written | Yes, whole | t09: 10,201 characters (2 parts at 6,000) |
| PDF | `table · p.N (text/plain source)`: the parser's text | Yes, per page block | t09: four blocks, one per page |
| DOCX | `table (application/xml-external-parsed-entity source)`: the `<w:tbl>` WordprocessingML | **No** | PGS 19,725; t09 251,259; amendment history 900,766 characters |

DOCX, as received (`docx-pgs.md`, D5, the PGS table read through its section):

```text
  [S17] table (part: characters 0-5425 of 19725, continues) (application/xml-external-parsed-entity source)
<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblInd w:w="113" w:type="dxa"/><w:tblBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/>[…]<w:tr w:rsidR="007E70E1" w:rsidRPr="00241558" w14:paraId="58146DA4" w14:textId="77777777" w:rsidTr="00D875AA"><w:trPr><w:tblHeader/></w:trPr><w:tc><w:tcPr><w:tcW w:w="7086" w:type="dxa"/><w:gridSpan w:val="4"/>[…]<w:t>Permitted general situations</w:t>[…]
```

The text is in the XML: the investigator could recover cells, `gridSpan`, `vMerge` and `tblHeader` from it.
- **Cost:** most of each part is formatting and revision IDs.
- **Reading the whole table takes:**
  - the amendment history: 151 parts at the default size, 38 at the maximum (D12);
  - t09: 42 parts at the default size.

## 5. What each representation preserves

The same Corpus B tables, as each format's search returns them (`responses/b-md.md`, `b-docx.md`, `b-pdf.md`, B3 and
B4).

| | Markdown FEU and read | DOCX FEU (Docling HTML) | DOCX read (Word XML) | PDF FEU and read |
|---|---|---|---|---|
| Header text | Yes (one row) | Yes | Yes | Yes |
| Multi-level headers | Flattened into one row by the source ("Share of respondents (%) Q1. Opening hours meet my needs Agree") | Kept: `<th rowspan="3">`, `colspan="6"`, then `colspan="3"` | In `gridSpan`/`vMerge` | Lines in sequence; levels not tied to columns |
| Header marked as header | Yes (pipe header row) | First header row `<th>`; later header rows `<td><strong>` (t10, t05) or `<td><h2>` (PGS) | `w:tblHeader` on rows | No |
| Rows | One line per row | `<tr>` | `w:tr` | Usually one line per row. But in t05 two rows share a line ("Harbour Gate … 18:00 Market Square 06:48 …"), and in BERT Table 6 all six rows run on one line |
| Columns | Pipes | `<td>` | `w:tc` | Whitespace only; empty cells vanish |
| Merged cells | Not expressible: t05's Sunday cell appears in the first row only, its other rows empty | Kept: `<td rowspan="6">Replacement bus…`, `<td colspan="2">Does not call…` | Kept | Lost: "Does not call (road closure)" with no column scope |
| Multi-paragraph cells | As written in the source (Markdown has no cell paragraphs) | Kept: `<p>(a) …</p><p>(b) …</p>` | Kept | Joined |
| Caption | Separate body block after the table (t09) | Separate body block (t09) | Not in the table | In the block for BERT and t10; **lost** for t09 |
| Footnotes and notes | Separate body block (t09 `[LOQ]`, `[H]`) | Separate body block | Not in the table | **Lost** for t09: no FEU or block holds "action level" (`b-pdf-t09.md`, B5–B7) |
| Surrounding prose | Neighbouring blocks, by reading | Same | Same | Same; in t09 the first table block absorbed the introduction sentence |

Two parsing losses need the reviewers' attention:
- **PDF t09:** the caption and the notes that define `LOQ` and the action levels were lost. Research question S-08
  ("What is the action level for lead…") has no evidence anywhere in the PDF library (B5: `0 FEU(s) … no FEU contains
  the phrase: action level`). The same notes are body blocks in Markdown and DOCX.
- **Node fs Markdown:** 5 of its 9 tables are written as HTML `<table>` in the Markdown source. They are not table
  blocks: they reach the investigator inside text FEUs (`md.md`, M1 `[S3]`), and `list_blocks types=["table"]` does
  not list them.

## 6. Large tables split across FEUs

- **No header on continuations:** continuation FEUs start mid-table.
  - Markdown t09, second fragment: `| S-0035 | B03 | 2026-07-21 | Nitrate | 39.1 | mg/L |  |`.
  - DOCX: `<table><tbody><tr><td>S-0150</td><td>B10</td>…`.
  - PDF continues on new page blocks with no header (B1).
  - The investigator must find the header elsewhere: the first FEU, `list_feus`, or a read.
- **The top hit may not hold the asked-for row.** For research question S-07 (sample S-0146):
  - Markdown's top table FEU was the first fragment (rows S-0001 to S-0034);
  - DOCX's top two were fragments starting at S-0150 and S-0036;
  - PDF's second result, the page-4 block, held the row.
  - Semantic similarity to an identifier in a long table is weak, which matches the retrieval baseline (answer FEU in
    the top 5 for 37 of 51 multi-FEU cases).
- **Continuation rows lose their key.** In the amendment history, continuation rows have an empty first cell
  (`<tr><td></td><td>am No 5, 2021</td></tr>`). A fragment can begin with such rows, separated from the provision they
  belong to (`docx-t10.md`, D11 `[S7]`).
- **Enumerating fragments is possible but costly.** `list_feus` over the section lists them all, in order (24 for the
  amendment-history section, D11).
- **Multi-table answers.** Research question I12 needs two DOCX tables: the amendment history for "am No 5, 2021" and
  the legislation history for its assent date. Semantic search returned three legislation-history FEUs (D10). Lexical
  `s 20W` returned one amendment-history FEU with 27 occurrences (D9).

## 7. Citation information

- **What the investigator can cite:** any `S#` key, whether an FEU (search, `list_feus`) or a block (reads,
  `list_blocks`).
- **What the session records for a cited FEU:** `unit_id`, `block_ids`, the section label, and pages for PDF.
- **Granularity:** the whole FEU or block. Rows and cells cannot be cited, though FEU spans record rows internally.
- **DOCX and Markdown citations carry no page.**
- **Coverage:** a split FEU, once shown, counts as only partial coverage of its table block.

Example, GPT-6.2 Astra on C8 (2026-12-16), citing a PDF table FEU as `[S2]`:

```text
[S2] [D1] rfc9110-http-semantics.pdf > [H1] RFC 9110 HTTP Semantics > [H5] 18. IANA Considerations > [H6] 18.3. Status Code Registration · p.163 · score 10.50 · 1 occurrence(s)
Value Description Section
417 Expectation Failed 15.5.18
418 (Unused) 15.5.19
421 Misdirected Request 15.5.20
[…]
Table 8
```

The answer: "418 is **reserved** in the IANA HTTP Status Code Registry … [S1, S2]". The recorded source is `{"key":
"S2", "label": "… 18.3. Status Code Registration", "block_ids": ["7y9ezgolrl5il2vp5hxkf"], "pages": [163],
"unit_id": "dj5e4j9olhkxjd0dbgr93"}`.

## 8. Evidence from investigation traces

- **2026-12-16 regression, production FEUs, 70 sessions:**
  - Table FEUs were returned in 17 search calls:
    - C8 in six configurations;
    - H3 in Qwen3.6 and GPT-5.6 Luna, 5 calls each;
    - U2 in GPT-6 Luna.
  - Every one was a lexical search except U2's.
  - They were cited in C8 by Astra, Sol, GPT-5.6 Luna and Gemma 4.
  - **No session read a table block**: no read, `navigate` or `list_blocks` result in the 70 sessions shows one.
    Every table use was from the search result alone.
- **BERT run-001** (Raw = the parser's text, which is byte-identical to today's production FEU for BERT Table 8):
  - In R10 the investigator answered from the search hit after 3 calls, without reading.
  - It took the flattened header `MASK SAME RND MNLI NER Fine-tune Fine-tune Feature-based` and gave the
    feature-based values as "a score of 94.9 on the MNLI dataset". Judged partial.
  - R09 and R08 misassigned rows or ranges the same way.
  - In Base the same questions reached the table through `read_section`, with the prose explaining the columns, and
    were answered correctly.
- **Not observed anywhere:** an investigator reading DOCX table XML, following a split table across FEUs, or using
  `list_blocks types=["table"]` in a production session.

## 9. Classification

| | PDF | DOCX | Markdown |
|---|---|---|---|
| **Available to the investigator** | Table text per page block, in search and reads; caption when inside the block; pages | Docling HTML in FEUs (headers, spans, paragraphs); whole table only as Word XML; `table` type in reads | Pipe table in FEUs and reads; `table` type in reads |
| **Retained by YADA, not accessible** | Fragment geometry (`source_location` fragments); FEU kind and row spans; per-table outcome (`TablesIndexed`) | Docling HTML as a whole-table read (it exists only split across FEUs); FEU-to-row spans; the `verified` association; paragraph range | FEU row spans and kind; table outcome |
| **Lost during parsing** | Row boundaries in places; column alignment; header levels and merges; t09 caption and notes; table split into page blocks; wrong section placement (BERT Tables 4, 6) | Little of the content. In the Docling HTML, later header rows become `<td>` | Merges (source format); HTML tables in Markdown not recognised as tables |
| **Tool texts misleading the investigator** | `read_document_info`, `list_blocks` (tables "not in any FEU") | Same | Same |

## 10. Usability limitations not yet evaluated empirically

Open questions for designing the evaluation; none has been measured:

1. **Recognising tables:** whether investigators notice that a result is a table, and a fragment of one, without a
   type or position marker.
2. **Headerless fragments:** whether investigators answer from them without fetching the header, and how often that
   misassigns columns (seen in Raw PDF; not tested on DOCX or Markdown fragments).
3. **Word XML:** whether investigators can read a DOCX table as Word XML at all, and what it costs in context and
   parts.
4. **Two keys for one table:** whether the FEU key versus the block key confuses citation or coverage ("have I read
   this?").
5. **Misleading tool descriptions:** the effect of `list_blocks` and `read_document_info` describing tables as
   unsearched.
6. **Flattened PDF tables:** answer accuracy on PDF tables with spanning headers or multiple rows per line, beyond
   BERT.
7. **Cross-table and table–prose questions:** e.g. I12, or definitions in notes (S-08), especially where parsing lost
   the notes.
8. **Wrong section paths:** whether they mislead navigation (BERT: Table 6 under 5.3, Table 4 under 4.3).
9. **Search versus reading:** whether answering from the search hit alone (all production traces so far) is
   adequate, or whether reading the table changes accuracy.
