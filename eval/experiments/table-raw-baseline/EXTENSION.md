# Raw-table baseline: Markdown and DOCX, proposal and decisions

Status: **proposed, not run.** Nothing for these formats has been ingested, embedded, searched or asked. The BERT run
is unchanged (`runs/bert/run-001/`).

The method is the BERT run's (`PROPOSAL.md` §4–6, `run.py`), applied to one Markdown document and one DOCX document,
and Base and Raw again with the analyser in both. Only the decisions that are new for these formats are listed here.

## 1. Can existing mechanisms take oversized table content? Yes, without code or configuration changes

The probe is `audit/split_probe.py` and its output `audit/split_probe.json`. It is read-only: YADA's production parser
and content reader extract the table, then YADA's unit builder runs on it. The builder is offered each table block's
content as a body block, with the configured 512-token budget and `approximate_tokens` counter, exactly as `run.py`
did for BERT. Each resulting unit was then counted by Ollama (YADA's model, `num_ctx` 2,048, `truncate: false`;
embedding only, nothing stored).

| Format | Tables probed | Units per table | Largest unit (characters) | Ollama tokens per unit | Over 2,048 |
|---|---|---|---|---|---|
| Markdown (2 documents) | 7 | 1 each | 1,199 | 91–401 | 0 |
| DOCX (3 documents) | 29 | 5–443 | 2,048 | 24–1,481 | 0 |

**What the builder does with DOCX XML:**
- **Order and content.** Original content and order are kept. Each unit is a contiguous slice of the XML, and only
  the whitespace at each cut is lost (checked for every table).
- **Link to the table.** Every unit keeps its table block as its span, and the table's section ancestry.
- **No transformation.** No repeated headers, context or other additions.
- **Cut points.** There are no blank lines or line breaks in the XML, so every cut is at a space, 2,048 characters
  apart.

**Limitations splitting introduces (recorded, not resolved):**
- **Cuts fall inside markup.** 1,357 of 1,455 cuts (93%; 71–100% per table) are inside an XML tag, between attributes. One cut in a
  concrete-mix table falls inside a word.
- **Units are mostly markup.** Cell text (`<w:t>`) is 1.7–10.3% of the XML in the legislation tables and 0.3–1.1% in
  the concrete-mix tables. The median unit holds 28–249 characters of cell text in the legislation tables and 2–20 in
  the concrete-mix tables.
- **Some units hold no cell text at all.** This happens in 3 of 17 legislation tables (1–6 units each) and in the 3
  largest concrete-mix tables (11–27 units each).
- **Context is cut away.** A row, and even a cell, can be split across units. Only the first unit carries the table's
  properties and first rows; later units carry no header.
- **Unit counts are large.** The Privacy Act's 10 tables make 761 units, against its 483 text FEUs. Its 3
  legislative-history tables alone make 700 of them.

So oversized tables can be included under the existing constraints. The table's searchable content becomes many
mostly-markup units, which is part of what the baseline will measure.

## 2. Proposed documents

### DOCX: Privacy Act 1988 (`docx/document-004`, CC-BY-4.0)

- **Size.** 483 text FEUs and 10 tables, which become 761 units.
- **Substantive tables (T1–T7, 6–12 units each).** These are the tables used before:
  - permitted general situations (PGS);
  - permitted credit reporting body disclosures (CRB disclosures);
  - retention periods for credit information (PRP) and for personal insolvency information (PIR);
  - permitted credit provider uses (PCU);
  - agencies;
  - the endnote abbreviation key.
- **Legislative-history tables (T8–T10).** The endnote tables listing amending Acts and provisions affected: 40, 217
  and 443 units.
- **Why this document:**
  - It is the only DOCX document whose substantive tables are the ones already studied. PGS, PRP, PIR and PCU have
    verified questions from discovery-001, Experiment 02 and the discovery-002 draft.
  - It has near-miss tables (PRP and PIR).
  - It is far too large to read whole, so discovery through search matters, unlike in BERT.
- **Alternative: Acts Interpretation Act (`docx/document-003`).** 112 text FEUs and 7 tables (313 units, of which 274
  are its two history tables). It is smaller, has fewer verified questions, and includes the "Calculating time" table.

### Markdown: Node.js File system documentation (`markdown/document-004`)

- **Size.** 400 text FEUs and 4 pipe tables, each one unit (91–222 tokens):
  - file-mode constants;
  - octal digits;
  - glob wildcards;
  - extended globs.
- **Why this document.** It has two near-miss pairs (the two file-mode tables, the two glob tables). It is large enough
  that search matters, and it is real technical documentation.
- **Limits.** Its tables are flat and simple. Markdown raw content is the author's pipe source, so the format adds no
  extraction loss.
- **Alternative: GitHub writing guide (`markdown/document-005`, CC-BY-4.0).** 51 text FEUs and 3 unrelated tables
  (141–401 tokens). It already has verified questions (Experiment 02's MDS queries), but there is little competition
  between its tables.

## 3. Method differences from the BERT run

- **Detecting that a table was shown to the analyser.** In BERT this used the caption line "Table N:". DOCX and
  Markdown tables have no such line. The proposal is to use distinctive cell strings fixed per table at freeze. For a
  DOCX table, a string counts only if it occurs in a tool result, so an XML unit shown in a search hit counts as the
  table shown only when that unit carries the string.
- **Reading DOCX tables in Base.** `read_section` and `read_page` return a table block's XML in source form, in parts
  bounded by the read limits. The largest history table is 900,234 characters. Base's access to tables is therefore
  also XML. That is today's behaviour, not a change.
- **Stop rules.** As for BERT. Because the probe already shows every unit under 2,048 tokens, a unit over the limit at
  build would mean the content changed.
- **Scale.** About 1,240 units to embed for the Privacy Act's Raw condition, against 483 for Base. Building takes
  minutes, and the analyser about as long as for BERT.

## 4. Decisions for you

| # | Decision | Recommendation |
|---|---|---|
| X1 | Treat the BERT run's mechanism as the existing splitting mechanism for oversized tables: the table block offered unchanged to YADA's unit builder, with the configured budget and counter, in the harness only | Approve (no code or configuration change; limitations in §1) |
| X2 | DOCX document: Privacy Act, alternative Acts Interpretation Act | Privacy Act |
| X3 | Include all 10 Privacy Act tables, including the three legislative-history tables (700 of 761 units) | Include, since size alone does not exclude a table, and report their effect on rankings separately |
| X4 | Markdown document: Node.js File system, alternative GitHub writing guide | Node.js File system |
| X5 | Questions: drafted after your choice of documents, from the sources, reusing verified questions where they exist (PGS, PRP, PIR, PCU; MDS if the GitHub guide is chosen). Each format gets lookup, comparison, notation, absent and prose-control questions, and questions on the history tables. Presented for review before freezing | Approve the approach |
| X6 | "Table shown" detected by distinctive cell strings fixed at freeze (§3) | Approve |
| X7 | Independent blind judging, as for BERT | Approve |
