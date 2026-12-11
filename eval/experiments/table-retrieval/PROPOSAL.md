# Experiment 02: Table descriptions for retrieval (exploratory) — revised proposal for review

Status: **prepared, not run.** The raw tables, the descriptions and the verified queries are ready for review. No
search has been run. Production code, model defaults, the Phase 1 plan (`../table-semantics/PLAN-phase1.md`) and its
dataset are untouched. This folder is untracked.

## 1. Question

Do knowledge descriptions of tables improve table discovery with YADA's existing search, compared with indexing the
table's raw content?

| Condition | What is indexed for each table |
|---|---|
| **A** | Raw table content: caption or label, headers with units, rows, notes (Markdown) |
| **B** | The knowledge description: what information the table contains, not its findings |
| **C** | The description followed by the raw content, as **one** item |
| **D** | The raw content and the description as **two** items, both resolving to the same table |

Out of scope: automated description generation (Phase 1), chunking strategies, table reasoning, ranking or hybrid
search, production architecture. Results are exploratory: 15 tables and 42 queries show tendencies, not proof.

## 2. Tables (15, real, from the evaluation corpus)

| Id | Source (format, licence) | Table | Prepared by |
|---|---|---|---|
| BT1 | BERT paper (`pdf/document-001`, CC-BY-4.0), p. 6 | Table 1: GLUE test results | hand transcription |
| BT2 | BERT, p. 7 | Table 2: SQuAD 1.1 results | hand transcription |
| BT3 | BERT, p. 7 | Table 3: SQuAD 2.0 results | hand transcription |
| BT6 | BERT, p. 9 | Table 6: ablation over model size | hand transcription |
| BT8 | BERT, p. 16 | Table 8: ablation over masking strategies | hand transcription |
| WF1 | Wellbeing guidance (`pdf/document-006`, HM Treasury, OGL-UK-3.0), p. 34 | Estimated impact on wellbeing of flooding incidents | hand transcription |
| WF2 | Wellbeing guidance, p. 34 | Estimated impact of flooding impacts in monetary terms (per property) | hand transcription |
| WA1 | Wellbeing guidance, pp. 52–53 | Table A1.1: ONS4, the national measures for subjective wellbeing | hand transcription |
| CB2 | Concrete appendices (`docx/document-006`, CC-BY-4.0) | Table B-2: compressive strength, OPC 350 kg/m³ | deterministic conversion |
| CB3 | Concrete appendices | Table B-3: compressive strength, OPC 400 kg/m³ | deterministic conversion |
| CB5 | Concrete appendices | Table B-5: compressive strength, PPC 350 kg/m³ with superplasticizer 1.3% | deterministic conversion |
| CB8 | Concrete appendices | Table B-8: compressive strength, PPC 350 kg/m³ without superplasticizer | deterministic conversion |
| PGS | Privacy Act 1988 (`docx/document-004`, CC-BY-4.0) | Permitted general situations | deterministic conversion |
| PRP | Privacy Act 1988 | Retention period (credit information) | deterministic conversion |
| MDS | GitHub writing guide (`markdown/document-005`, CC-BY-4.0) | Text styles: syntax, keyboard shortcut, example | verbatim source lines |

**Files.** `tables/<id>.md` holds each table, with a provenance comment at the top (source, page or position, how it
was prepared, what Markdown could not express). `context/<id>.md` holds the document text around it (section heading,
nearby paragraphs), used only by the description author.

**How they were prepared.**
- DOCX: `tools/docx_tables.py` reads the corpus file read-only and writes the table as the document holds it (a
  vertically merged continuation is blank, as displayed); the caption is the paragraph before the table (concrete) or
  the table's own spanning title row (Privacy Act).
- PDF: transcribed by hand from the rendered page; header levels are joined into leaf headers, row-group labels are
  rows of their own, bold is dropped, subscripts are written "BERT BASE". `tools/verify_pdf_tables.py` checks every
  number written against the page's text layer: all 234 numbers in the 8 transcriptions are found there.
- Markdown: the pipe table copied verbatim. It has no caption; that is how the source is.

## 3. Descriptions (B), authored independently

The descriptions are drafted by an **independent agent** that was given only the tables, their context files and a
description rubric (`descriptions/RUBRIC.md`), in a folder of their own. It was not given this proposal, the queries
or the gold labels. It wrote, for each table, the description and a provenance file stating where each sentence comes
from and every term added from general knowledge (for example what an acronym stands for).

**Rules the rubric imposes** (in line with your refinements):
- describe what information the table contains: subject, entities, attributes and measurements with units,
  relationships between dimensions, coverage, conventions, categories and terminology by name, scope and
  qualifications, special values and notation, organisation where it affects meaning;
- no findings, extremes, trends, comparisons, computed totals or conclusions; no data values except those defining the
  table's scope;
- **this table alone**: no companion tables, and no attributes, measurements or categories found only elsewhere in the
  document;
- grounded in the table, caption, notes or context that applies to it; any general-knowledge addition listed for review.

**Your review:** you read each description against its table and provenance, and edit or strike anything you
disagree with. The reviewed text is what the experiment indexes; the agent's drafts are kept unchanged for the record.

## 4. Corpus and indexing

**Passages:** every FEU (unit) that YADA's real parsers and unit builder make from the five source documents, in a
scratch library: their prose, headings and lists, including the paragraphs that discuss these tables and every
Privacy Act provision. Tables are not FEUs today, so nothing is duplicated. The passages are identical in every
condition.

**Tables:** all 15 in every condition (so each table competes with the others, notably the near-miss groups BT2/BT3,
WF1/WF2 and CB2/CB3/CB5/CB8), as one item per table in A, B and C, and two items per table in D.

**One complete item per table; no splitting.** The 512-token FEU budget governs how YADA builds units from prose; it
does not apply here. What bounds an item is the embedder's input limit.

**The embedding context, verified.** Qwen3-Embedding-0.6B's context length is 32,768 tokens (`ollama show
qwen3-embedding:0.6b`: context length 32768). The 2,048 in YADA is not the model's limit: it is
`embedding_max_input_tokens`, the context YADA *runs* the model with (sent to Ollama as `num_ctx`), set when embeddings
were introduced (commit `c6b4341`) to bound the model's memory, and required to exceed the 512-token unit budget. YADA
sends `truncate: false`, so an input longer than 2,048 tokens is an error, never silently truncated.

For this experiment the existing settings suffice: the largest table is about 563 tokens by YADA's estimate (PGS), and
a description plus a table stays well under 2,048. So the experiment uses YADA's embedding settings unchanged. Every
item's actual token count is recorded from Ollama (`prompt_eval_count`). If any item exceeded 2,048 tokens, embedding
would fail loudly; the run would stop and report it, rather than raise the limit silently.

## 5. Queries (`queries.json`, 42, verified)

Seven per type: explicit, semantic equivalents, conceptual relationships, derived knowledge, specific facts, and
related but unavailable. Each query records:
- `gold`: the tables that hold the information, checked against `tables/<id>.md`, with the evidence (row, column or
  note) quoted in `evidence`;
- `needs`: `any` (one gold table suffices; several gold tables are alternatives), `all` (the answer needs every gold
  table: C2 cement content, CB2 + CB3; C3 superplasticizer, CB5 + CB8), or `none` (no table holds it);
- `near_miss`: tables that look relevant but do not hold it.

For the unavailable queries, the absence was checked in the **whole source documents**, not only the tables (for
example, "flexural", "fly ash" and "500 kg" occur nowhere in the concrete document; "GPT-2" nowhere in the BERT paper;
ImageNet only in a bibliography entry).

Changes from the draft: S3 now says "samples" instead of "cubes" (the tables never say the specimens are cubes).

## 6. Search, as YADA does it

- **Semantic:** YADA's configured embedder (`qwen3-embedding:0.6b` through Ollama, YADA's defaults: no document
  instruction, the default query instruction, `num_ctx` 2,048, no truncation), exact cosine similarity over every item.
- **Lexical:** YADA's FTS5 implementation (`Fts5LexicalSearch`: exact and stemmed indexes, BM25 relevance order), in
  both modes, `any` and `all`.
- **Isolation:** a scratch data directory and SQLite database made for the experiment (with YADA's own migrations),
  never the Library. Nothing outside `eval/experiments/table-retrieval/` is written, except that scratch directory.

## 7. Evaluation

For each condition (A, B, C, D) × method (semantic; lexical `any`; lexical `all`) × query:

| Measure | How |
|---|---|
| Rank of the first gold table | Its position among all items; "not found" beyond the top 50 |
| Top-k success, any | A gold table in the top 1, 3, 5 and 10 |
| Top-k success, all | For `needs: all` queries (and, as a secondary view, any query with several gold tables): every gold table in the top k |
| MRR | Mean reciprocal rank of the first gold table, per query type |
| Similarity scores | Cosine of the first gold table, of the best near-miss table and of the best passage; the margins between them |
| Lexical matches | Matched terms and occurrences (as YADA reports them), and whether the query matches at all |
| Items above the first gold table | Split into **near-miss tables**, **other tables** and **competing passages**. Passages are not counted as false positives: they may contain relevant evidence (the paragraph discussing a table, a Privacy Act provision). Each is listed with its text so relevance can be judged |
| Near-miss analysis | For queries with near-miss tables: whether the gold table outranks them, and by what margin |
| Unavailable queries | Their retrieval behaviour as it is: the top 10 with scores, which tables and passages rank highest, and how those scores compare with the answerable queries'. A high score is not taken to be a failure: search relevance and answerability are different things |
| Embedding tokens | Per item, Ollama's count and YADA's estimate; per condition, the tables' total and the index's total |

**Condition D** is reported twice:
- **item level:** the raw-content item and the description item rank on their own;
- **table level, deduplicated:** a table's rank is the better of its two items, and the other item is removed from the
  ranking so it does not occupy a second place.

D's extra indexing cost (twice the table items, and their tokens) is reported beside its results. D also gives each
table two chances to be retrieved, which favours it in any-of measures; the report says so wherever D is compared.

Results are reported per query and per query type, never as one score. Every search's top 20, with scores, matched
terms and each hit's text, is kept as raw JSON for examining individual outcomes together.

**What we expect to learn** (hypotheses, read against the per-query results):
1. B helps most on semantic equivalents and conceptual queries, where the query's words are not the table's.
2. A does at least as well on explicit and specific-fact queries, and lexically much better on numbers and codes.
3. C keeps A's strengths and adds B's, unless the longer text dilutes the embedding (visible in the scores).
4. D does at least as well as C at table level, at the cost of a second item per table.
5. Near-miss tables are told apart by their captions in A and by their stated scope in B.
6. On unavailable queries, B may rank tables higher for topical matches; whether that matters is a separate question
   from relevance.

## 8. Cost and time

- Model calls: local embeddings only (`qwen3-embedding:0.6b`); no hosted model; $0.
- Ingesting the five documents into the scratch library: about 5–10 minutes (the PDFs run the local layout model).
- Embedding: the passages once; the table items 15 (A) + 15 (B) + 15 (C) + 30 (D) = 75; minutes.
- Searching: 42 queries × 4 conditions × 3 methods = 504 searches; seconds.

## 9. Layout

```
eval/experiments/table-retrieval/
  PROPOSAL.md               this file
  tables/<id>.md            A: raw content with provenance
  context/<id>.md           document text around each table (for the description author only)
  descriptions/RUBRIC.md    the rubric given to the author
  descriptions/drafts/      the independent agent's drafts and provenance files, unchanged
  descriptions/<id>.md      B: the reviewed descriptions (after your review)
  queries.json              the verified queries
  tools/                    docx_tables.py (conversion), verify_pdf_tables.py (transcription check)
  run.py                    (after approval) builds the scratch index and runs every search
  results/<run>/            (after approval) raw JSON per condition, method and query; token counts; a summary
```
