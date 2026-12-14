# Section association of the BERT tables, and the integrity of the Raw baseline

Status: **investigation only, for joint review.** No production code, descriptor, embedding, retrieval run or analyser
session was added. The evidence comes from:
- `trace.py` and `trace.json`, read-only over run-001's Raw library and the saved descriptor records;
- YADA's source;
- the saved traces of the 90 analyser sessions (Base, Raw, Descriptor).

## 1. The cause

### 1.1 Per table

Pages are 1-based. Regions are PDF points (A4 page, 595 × 842; columns judged from the regions). "Order" is the block's index in YADA's reading order (239 blocks).
"Discussed in" is every section whose body text names the table ("Table N").

| Table | Physical place | Order | YADA's section (structural) | Discussed in | Descriptor context | Aligned? |
|---|---|---|---|---|---|---|
| T1 GLUE | p.6, full width, top (y 62–224) | 57 | 4.1 GLUE | 4.1 GLUE | 4.1 | yes |
| T2 SQuAD 1.1 | p.7, left column, top (62–286) | 67 | 4.2 SQuAD v1.1 | 4.2 | 4.2 | yes |
| T3 SQuAD 2.0 | p.7, left column, below T2 (298–471), above "4.3 SQuAD v2.0" (532) | 68 | 4.2 SQuAD v1.1 | 4.3 SQuAD v2.0 (p.7 right) | 4.2 | **no** |
| T4 SWAG | p.7, right column, top (62–214), above the end of 4.3 and "4.4 SWAG" (416) | 73 | 4.3 SQuAD v2.0 | 4.4 SWAG (p.7 right, 625–691) | 4.3 | **no** |
| T5 pre-training tasks | p.8, left column, top (63–239), above "5.1" (290) | 82 | 5 Ablation Studies | 5.1 Effect of Pre-training Tasks | 5 (whole chapter, 5.1–5.3) | partly: the parent of its section |
| T6 model size | p.9, left column, bottom (604–762), below the start of 5.3 (266) | 100 | 5.3 Feature-based Approach | 5.2 Effect of Model Size (p.8 right, twice) | 5.3 | **no** |
| T7 NER | p.9, right column, top (63–284) | 101 | 5.3 Feature-based Approach | 5.3 | 5.3 | yes |
| T8 masking | p.16, right column (182–316) | 235 | C.2 Ablation for Different Masking Procedures | C.2 | C.2 | yes |

### 1.2 Where the discrepancy originates

- **Parsing (detection and extraction): no evidence of a defect.**
  - Every table is detected as one block with the right region on the right page.
  - The caption is inside the block.
  - The content holds the table's cells (Track B1: 97% of real PDF cells found).
- **Block ordering: consistent with the page.**
  - YADA's order runs down the left column, then the right, page by page.
  - Sentences of the body text continue across the table blocks exactly as they do on the paper: "Without TriviaQA
    ﬁne-" (block 66, end of p.6) → T2, T3 (p.7 left) → "tuning data, we only lose…" (69).
  - "…do not use a CRF" (99) → T6, T7 → "layer in the output" (102).
  - "Additional" (81) → T5 → "ablation studies can be found in Appendix C" (83).

  The tables sit in the text flow where LaTeX floated them. The order is the physical reading order, not an
  ordering error.
- **Section construction: expected structural behaviour.**
  - YADA nests each block under the most recent heading before it in reading order. The parser's tree and the units'
    section ancestry use this rule (`units.py`: a unit's scope is "the section's heading and the body blocks
    directly in it").
  - A floated table is therefore contained by whichever section was running where it landed. Structurally that is
    correct: T3 does sit inside 4.2's run of text on page 7.
- **Descriptor input assembly: where the discrepancy becomes an error.**
  - validation 011's assembler takes the table's structural section as the context that explains it (`run.py`
    `assemble`: the chain of ancestor sections, then that section's blocks).
  - For T3, T4 and T6 that is a section that never mentions the table. For T5 it is the whole chapter.
- **The underlying assumption: structural association implies semantic association.** It holds for 4 of 8 tables
  (T1, T2, T7, T8), partly for T5, and fails for T3, T4 and T6.
  - The failure follows a pattern: in a two-column paper, LaTeX floats a table to the top or bottom of a column,
    often after the next section's heading has started. The table then belongs structurally to the section running
    there, and semantically to the section that refers to it ("Table N").

## 2. Impact on Raw

**Classifications:**
- *Unaffected:* section association plays no part.
- *Expected structural behaviour:* section association is used and behaves as designed.
- *Semantic association limitation:* the structural answer differs from the section that discusses the table.
- *Confirmed defect:* none found.
- *Unverified:* not established either way.

### 2.1 Direct retrieval integrity

| Component | Does section association enter? | Evidence | Classification |
|---|---|---|---|
| Raw table representation | No. The unit text is the block's content from the content reader, byte for byte. | `run.py` `table_units` (text = `content.data`; `content_sha256` recorded); `run.json` checks | **Unaffected** |
| Embedding input and vector | No. Only the unit text, after YADA's document instruction, is embedded. Section headings are never prefixed. | `embedding_service.py:79` (`self._instruction + unit.text`); `units.py` docstring ("no unit is prefixed with its ancestors' headings"); stored vectors equal fresh embeddings of the text (cosine 1.0) | **Unaffected** |
| Lexical index | No. FTS5 stores unit ID, document ID and text. | `providers/search/fts5.py:38,54` | **Unaffected** |
| The experiment's direct search | No. Semantic: `ExactCosineSearch` over every unit. Lexical: `Fts5LexicalSearch` with no section. | `run.py` `retrieval` (`section` argument `None`) | **Unaffected** |
| Hit → canonical table block | No. A table unit's span names its table block. | `precheck.json` (`describe` → the table block's ID); `run.py` `table_units` | **Unaffected** |

### 2.2 Downstream investigation integrity (the analyser)

| Component | Does section association enter? | Evidence | Classification |
|---|---|---|---|
| Section path shown with a search hit | Yes: from the unit's `section_ids`. The harness set a table unit's `section_ids` to its block's section ancestry, the rule YADA applies to text units. | `precheck.json`: Table 3 listed under "[H4] 4.2 SQuAD v1.1"; `run.py` `table_units` | **Expected structural behaviour**; **semantic association limitation** for T3, T4, T5, T6 |
| Section-scoped search (semantic and lexical) and `list_feus` in a section | Yes: only units whose section ancestry includes the section are searched. | `retrieval_service.py:9–11, 149`; `fts5.py:97–98`; `toolbox.py:1055`. Trace: Descriptor N08 searched within "5.2 Effect of Model Size" ("2 FEU(s) in all", Table 6 absent), then `list_blocks` in 5.2 for tables ("0 block(s)"), and found Table 6 only by `read_page` on page 9. No Raw session used a scoped search. | **Semantic association limitation** (observed once, Descriptor) |
| Outline and navigation (`list_sections`, `list_blocks`, `navigate_document`) | Yes: the structural tree. | Same N08 trace (`list_blocks` 5.2 → 0 tables) | **Expected structural behaviour**; **semantic association limitation** |
| `read_section` from a table's key, or of a section | Yes: returns the table's structural section ("the section of [S#]"), with the other blocks there. | `toolbox.py` (`_path`, navigation ancestors). Traces: reads that showed T2 and T3 together: Base 8, Raw 6, Descriptor 9. T6 and T7 together: Base 7, Raw 2, Descriptor 6. Raw R04 read "4.2 SQuAD v1.1" and gave SQuAD 2.0's human scores as SQuAD 1.1's (judged partial in run-001). | **Semantic association limitation**; one partial answer traced to it |
| `read_page` | No: physical pages. | Shows T2, T3 and T4 together on p.7, which is correct | **Unaffected** |
| Citation resolution and provenance | The block ID and pages are exact. The label shows the structural section. | Raw R03 cites Table 3's block, p.7, labelled "document-001.pdf > 4.2 SQuAD v1.1". Raw N01 cites Table 4, labelled "> 4.3 SQuAD v2.0". No answer to a T3, T4 or T6 question repeated a wrong section name (scan of all 24 such answers). | Block and page provenance **unaffected**; label **expected structural behaviour** |
| Text FEUs around tables | Tables end the unit before them (by design). Sentences interrupted by a floated table are split across two FEUs. | `units.py` docstring ("A block that is not projected (a table …) ends the unit before it"). Base units 20/21 ("…Without TriviaQA ﬁne-" / "tuning data…"), 25/26, 31/32. N10's prose evidence ranked 14 in Base. | **Expected structural behaviour**. The retrieval cost is identical in all three conditions; its size is **unverified**. |

### 2.3 Is the comparison between conditions fair?

Yes.
- **Same structure everywhere.** The parse, block tree, section ancestry and text FEUs are identical across Base, Raw
  and both Descriptor libraries (checked: text FEUs identical, same document hash).
- **The same rule for table units.** Raw's and the Descriptor's table units take the same structural section
  ancestry as each other.
- **Equal exposure.** The section limitation therefore applies equally to every condition. It does not favour Raw.

## 3. Conclusions

| Use of the Raw baseline | Trustworthy? | Why |
|---|---|---|
| Direct semantic and lexical retrieval | **Yes** | Section association is not an input to the raw representation, the embedding, the index, the unscoped ranking or the hit-to-block resolution (§2.1). run-001's and the descriptor runs' retrieval results stand. |
| End-to-end analyser evaluation | **Yes, as a comparison between conditions, with a recorded limitation** | The analyser works through YADA's structural navigation, which misplaces 3 of 8 tables semantically and 1 partly, identically in every condition (§2.3). It contributed to one Raw partial answer (R04) and to one Descriptor detour (N08). Absolute answer quality includes this limitation; differences between conditions are not caused by it. |
| Expansion to more documents | **Yes for retrieval. For the analyser, after each table's alignment is recorded.** | Markdown tables sit in their author's section, and DOCX tables are inline in the text flow. Both are likely aligned, but this is unverified. Floated tables in PDFs, two-column ones especially, are where misalignment occurs. |

## 4. Remediation scope (identified, not implemented)

- **For the experiments (no product change):**
  1. Record each table's alignment when a document is added: its structural section, and the sections that name it.
     `trace.py` already does this for BERT. A per-format version would be a small harness addition.
  2. Tag analyser results by alignment, so that failures caused by navigation are separable from failures of the
     representation.
  3. Keep using unscoped direct retrieval as the primary measure.
- **For descriptor research (if resumed):** assemble context from the section(s) that reference the table, not its
  structural section. This is a change to the approved descriptor method, so it is a decision.
- **For the product (a separate decision, not part of the baseline):** a semantic link from a table to the passages
  that name it ("Table N", or the caption's label) would let `read_section`, scoped search and the outline lead to the
  discussing section. It touches parsing or ingestion, units' section ancestry, and the agent's tools, and is beyond
  this investigation.

## Limitations of this investigation

- **One document.** The float pattern is typical of LaTeX papers, and other layouts are not examined.
- **"Discussed in" is lexical.** It counts sections that name "Table N". A section that discusses a table without
  naming it would be missed.
- **No new analyser sessions.** The trace evidence is limited to what the 90 existing sessions happened to do.
