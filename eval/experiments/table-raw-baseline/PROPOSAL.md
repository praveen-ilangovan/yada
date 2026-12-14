# Raw-table baseline: proposal for joint review

Status: **BERT approved and run (2026-12-13): see `runs/bert/run-001/OBSERVATIONS.md`. Markdown and DOCX: `EXTENSION.md`.** Original status: Nothing has been ingested, embedded, searched or asked. Discovery-001, Discovery-002
(`../table-ter/`) and every earlier experiment are unchanged. Production code, parsers, models and limits are
untouched.

Files: this proposal, `questions.json` (30 questions, frozen for the BERT run), `audit/raw_sizes.py` and `audit/raw_sizes.json` (sizes
of every table block as YADA's parsers return it, read from Track B1's saved extractions; no model called).

## 1. Has an equivalent baseline been evaluated? No.

| Earlier work | What it did with raw tables | Why it is not this baseline |
|---|---|---|
| Today's YADA | Tables are parsed and stored as blocks, but **never embedded or lexically indexed**: only section and body blocks are projected into FEUs (`projection.PROJECTED`). A table can be reached only by reading (`read_section`, `read_page`, `list_blocks`). | This is the reference the baseline is compared with. |
| Experiment 02, condition A | Indexed "raw table content" for 15 tables (semantic MRR 0.67, 18 of 34 at rank 1). | (1) The content was **prepared**, not the parser's: PDF tables transcribed by hand with rows restored, DOCX converted to Markdown, captions added. (2) Each table was a separate synthetic document, not part of its own. (3) Retrieval only: no analyser answered anything. |
| Track B1 | Measured what the parser's table content keeps (cells, rows, captions, notes). | No retrieval and no answering. |
| Discovery-001 | D and E (derived representations) only. | Not raw content; tables as separate documents. |

So embedding the parser's own table content, inside its document, with the analyser answering from it, has not been
evaluated.

## 2. What "exactly as the parser returns it" means per format

Measured over every table block Track B1 extracted with YADA's production parsers (`audit/raw_sizes.json`), against
YADA's embedding input limit of 2,048 tokens (estimate; actual counts are taken from Ollama at freeze):

| Format | What the table block holds | Tables | Fit 2,048 | Size |
|---|---|---|---|---|
| Markdown | the pipe-table source text | 15 | 13 | 140–12,039 |
| **DOCX** | **the table's WordprocessingML (`<w:tbl>`) XML** | 34 | **0** | 2,155–447,142 |
| PDF | flat text, one line per visual line, caption usually inside | 61 | 61 | 21–2,004 |

**DOCX cannot take part.** The parser returns XML, so even Experiment 01's four-row seed-bank table is about 2,150
tokens, and the Privacy Act's permitted-general-situations table about 9,200. Embedding it unchanged would exceed the
limit, and YADA sends `truncate: false`, so it would fail. Making it fit would mean converting the XML to text or
raising the limit, and the brief rules out both. I record this as a finding of the baseline, not something to
resolve here.

## 3. Proposed document: BERT paper (`eval/corpus/pdf/files/document-001.pdf`, CC-BY-4.0)

16 pages, 53 text FEUs (Experiment 02's ingestion), 8 table blocks, all distinct and all small enough. The estimates
are 126–479 tokens each, under both the 2,048 embedding limit and the 512-token FEU budget.

| | Table | Feature | Est. tokens |
|---|---|---|---|
| T1 | 1, GLUE test results | wide (10 columns); unlabelled row of training-set sizes; metrics only in the caption | 479 |
| T2 | 2, SQuAD 1.1 | two-level header (Dev/Test × EM/F1); row groups; `-` for not reported | 275 |
| T3 | 3, SQuAD 2.0 | the same layout as T2: **near-miss pair** | 179 |
| T4 | 4, SWAG | small; † note resolved in the caption | 126 |
| T5 | 5, pre-training tasks ablation | two header rows (task over metric) | 242 |
| T6 | 6, model size ablation | all-numeric rows; abbreviated headers defined in the caption | 250 |
| T7 | 7, CoNLL-2003 NER | row groups that change a row's meaning | 254 |
| T8 | 8, masking strategies | two-level header; rows identified by percentage combinations | 180 |

**Why this document:**
- It is the only candidate whose tables all fit unchanged and also vary in structure.
- It is real, not synthetic.
- Its prose discusses every table, so the text FEUs compete with the tables, as they would in practice.
- Track B1 has already measured what the parser keeps of five of its tables (BT1, 2, 3, 6, 8), and Experiment 02 has
  verified queries for them.

**What its parser output does to the tables (B1):**
- Rows run together on one line (BT1: 6 rows on 2 lines).
- Header levels are separate lines with no alignment.
- Subscripts are fused ("BERTBASE").
- The caption is inside the table block.

The baseline embeds exactly that.

**Alternatives:**
- **GitHub writing guide (Markdown, document-005).** Its 3 pipe tables (184–390 tokens) are simple and flat.
- **Wellbeing guidance (PDF, document-006).** It has more complex tables, but they have not been sized, and B1 found
  wrapped cells splitting rows over up to 11 lines.

**Format change:** the TER work had deferred PDF. Here it is the only format with complex tables that fit unchanged,
so it needs your approval (decision B1).

## 4. The experimental change, and only that

One scratch library, built by YADA's real pipeline (store, parse, FEUs, embeddings, FTS5). Two conditions on copies of
it:

| Condition | Searchable index |
|---|---|
| **Base** | The document's text FEUs, exactly as ingestion makes them (today's YADA) |
| **Raw** | The same text FEUs **plus one unit per table block**, whose text is the block's content as the PDF content reader returns it, byte for byte |

**How a table unit is added:**
- **No code change.** Like Experiment 02's runner, the harness saves the document's units through YADA's own
  `UnitRepository`, which also writes the FTS5 index, then calls `EmbeddingService.embed_document`.
- **The unit belongs to the real document.** It is not a synthetic one.
- **Span, section and kind.** Its span is the table block, `(block_id, 0, len(content))`, its section ancestry is the
  table's, and its kind is `BLOCK`.
- **Placement.** Table units are appended after the existing FEUs, so every text FEU keeps its ID, position and text
  (decision B3).

**Controls held constant** (verified, not assumed):
- **Text FEUs.** Their IDs and texts must be identical in Base and Raw, and their vectors must match (cosine ≥ 0.9998,
  the batching tolerance measured in Experiment 02).
- **Embedder.** `qwen3-embedding:0.6b`, `num_ctx` 2,048, `truncate: false`, no document instruction, YADA's query
  instruction. Every table unit's actual token count is recorded from Ollama.
- **Search.** `ExactCosineSearch` and `Fts5LexicalSearch` with the agent's defaults.
- **Analyser.** `qwen3.6:35b-a3b` through the benchmark's 32k profile, as in discovery-001, with YADA's default
  prompts, tools and limits.
- **Collection.** It holds only this document, in both conditions.

**Stop rules** (stop and report, do not resolve):
- Any table unit over 2,048 tokens.
- Any text FEU that differs between Base and Raw.
- Any agent tool that rejects or mishandles a table unit in the pre-run check (§6, step 3).

## 5. Questions (`questions.json`, 30)

| Group | n | Purpose |
|---|---|---|
| Experiment 02 queries on BERT tables, verbatim (R01–R13) | 13 | continuity; written before any of this |
| New, from the source (N01–N11) | 11 | cover T4, T5 and T7, which Experiment 02 never queried, and the notation, caption and row-group cases |
| Absent (A01–A04) | 4 | two from Experiment 02; the WNLI score (the caption says it is excluded); a `-` cell (not reported) |
| Prose-only controls (P01–P02) | 2 | the answer is only in text FEUs: checks that adding tables does not displace prose |

Every question records the gold table(s), near misses, the expected answer, and its evidence quoted from the parser's
text. Each also has two labels:
- **`prose`**, saying whether the answer is in the table only (10), also in prose (7), partly in prose (7), or only in
  prose (2). This separates "the table adds something" from "prose already had it".
- **`need`**, the kind of information need: lookup 8, comparison 7, derived 3, conceptual 4, notation 2, absent 4,
  prose control 2.

Every table is gold for at least two questions, and T2 or T3 is gold or near miss in 8 questions.

## 6. Execution methodology (after approval)

1. **Freeze** the question set, the document hash and the configuration (`inputs.json`).
2. **Build** the scratch library and the two copies. Record unit counts, table-unit token counts from Ollama and the
   control checks in §4.
3. **Pre-run check of the tools.** On the Raw copy, without asking any question, call the agent's tools directly on
   one table unit:
   - search result display;
   - `read_section` from the unit's key;
   - `list_feus`;
   - citation verification of a quote from the table.

   Any failure is a stop rule.
4. **Semantic and lexical runs** for all 30 questions in both conditions, recording:
   - the full ranking and scores;
   - the gold table unit's rank and score, and its margin over the best non-gold unit;
   - the rank of the best text FEU that holds the answer (for `T+P`, `part` and `P` questions);
   - lexical rank in `any` and `all` modes.
5. **Sufficiency.** For each question, decide from the evidence whether the table unit's text alone is enough to answer
   it: yes, partly (for example, the row group cannot be told apart in flat text), or no. Each verdict gets a quote.
6. **Analyser.** Every question once per condition (60 sessions). Record `answer.md`, `process.json` and
   `session.json`, and judge each answer against `expected`:
   - correct, partly correct, wrong, or "not found";
   - whether it cites the table block or a prose passage, and whether the cited passage supports the answer;
   - for absent questions, whether it said the information is not there.
7. **Findings.** Cover successes and failures, each failure with its observed cause:
   - not retrieved;
   - retrieved but the flat text is ambiguous;
   - caption or notation misread;
   - the analyser ignored the result;
   - the near miss was chosen.

   Limitations are recorded as found, not fixed. Then stop for review.

**Analyser caveat.** Even in Base, the analyser can read the tables with `read_section` or `read_document`, and with a
single 16-page document it may simply read it all (discovery-001: 29 of 36 sessions listed every document). The
retrieval measures in step 4 are what isolate the change. The analyser results show whether it matters to the
answers.

## 7. Limitations and bias (known now)

- **One document, one format, one embedder.** The PDF parser's specific losses (merged rows, fused subscripts) are part
  of what is measured, so the results describe raw PDF table text in this paper, not raw tables in general.
- **DOCX is excluded by construction** (§2), and Markdown is represented only by the alternative.
- **Sighted questions.** I wrote 11 new questions and the absent ones knowing the tables. Experiment 02's 13 queries
  were also written by the coordinator who knew the tables.
- **The near-miss pair is the only competition between tables.** The document is small, so discovery is easy.
- **One sample per analyser question per condition.** The profile sets no temperature or seed, so answer variance is
  not measured.
- **The judging is mine**, with every verdict tied to a quote. An independent judge is an option (B5).

## 8. Decisions for you

| # | Decision | Recommendation |
|---|---|---|
| B1 | Document: the BERT PDF (and accept PDF here, though TER work had deferred it) | Approve; alternatively, add the GitHub writing guide as a small Markdown second document |
| B2 | DOCX: record "raw XML does not fit the 2,048 limit" as a finding, with no DOCX arm | Approve |
| B3 | Table units go into the real document's units, appended after the text FEUs, via YADA's repositories (data in a scratch library, no code change) | Approve |
| B4 | Two conditions, Base and Raw, with the analyser in both (60 sessions) | Approve; or Raw-only analyser (30) with Base retrieval as the reference |
| B5 | Questions: review and edit the draft; optionally an independent agent judges the answers | Your review; independent judge optional |
| B6 | A table unit between 512 and 2,048 tokens stays whole (as Experiment 02 did). Moot if the measured counts stay under 512, as estimated | Approve |
