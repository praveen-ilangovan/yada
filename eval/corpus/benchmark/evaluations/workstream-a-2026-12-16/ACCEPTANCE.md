# Workstream A: acceptance (2026-12-16)

Plan: `docs/investigator-interface-plan.md` (revision 2, §7 criteria, §11 final decisions).

**Evidence:**
- **Unit tests:** `tests/test_agent_toolbox.py`, `tests/test_reading.py` and `tests/test_ingestion_service.py`.
- **Audit probes** (`eval/experiments/table-indexing/audit/probe.py`), re-run unchanged on the same copies of
  run-001's libraries:
  - before: `audit/responses/`;
  - after: `audit/responses-after/`.
- **Replay** of the recorded searches: `replay-summary.json`.

**Probe changes, before → after.** Normalising key numbers (a recovery assigns a block key, shifting later keys) and
semantic scores (run-to-run embedding variation, below), every changed response is one of four kinds:
- the content type on an FEU line;
- a navigation recovery;
- a read from a split FEU entering its block at its position;
- the `read_document_info` FEU line.

No other response changed. Unchanged include every navigation from a block or section (e.g. `navigation-order.md`
O3–O5, O14, O15, O18) and every read from a whole block or whole-block FEU.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Every FEU in `search_collection` and `list_feus` shows its content type; nothing else added | ✓ | 94 of 94 FEU lines in the after-probes carry `· Text` or `· Table`; `test_every_feu_shows_its_content_type`, `test_a_content_type_names_each_kind_once_in_a_fixed_order` |
| 2 | `read_document` from a split FEU enters its block at the FEU's position (text and table); whole blocks and a block's first FEU from the beginning; `source` mode from the beginning, saying so; `before` from whole blocks | ✓ | `compare-split.md` S2, S5, S7; `docx-t10.md` D12; `b-docx.md` B2; `test_reading_from_a_split_feu_enters_its_block_at_the_feus_position`, `…source_read…`, `…with_blocks_before…`, `test_an_feu_starts_part_way_into_its_block_only_after_an_earlier_feu_of_that_block`, `test_reading_from_a_docx_tables_later_feu_enters_the_stored_table_at_that_feus_first_row`, `test_a_read_on_can_enter_its_first_block_part_way_and_go_on_in_order` |
| 3 | The block entered is reachable by its own key, read whole from its beginning and navigable | ✓ | `test_the_block_a_split_feu_enters_is_read_whole_from_its_own_key`; `navigation-order.md` O13–O15 |
| 4 | `navigate_document` from an FEU key: explains, shows the FEU's first source block with its preview, does not move, says when the FEU starts part-way into that block; a failed call | ✓ | `compare-*.md` TEXT/TABLE 4–9, `navigation-order.md` O6–O11, `compare-split.md` S3; `test_navigate_document_does_not_move_from_an_feu_and_shows_its_first_block`, `test_navigate_document_says_when_an_feu_starts_part_way_into_its_first_block` |
| 5 | Navigation from documents, sections and blocks unchanged | ✓ | every existing navigation test passes unmodified; probe navigations from blocks unchanged |
| 6 | `read_document_info` counts FEUs by content type | ✓ | `pdf-bert.md` P7 (`61 FEU(s) of up to 512 tokens: 53 Text, 8 Table`), `md.md` M6, `docx-pgs.md` D8; `test_read_document_info_counts_feus_by_content_type` |
| 7 | Descriptions match the behaviour; no claim that tables are outside FEUs | ✓ | tool texts in `toolbox.py`; tool reviews 01, 03, 04, 07, 08, 10, 11 and ADR 0003 amended; `test_every_tool_follows_the_definition_contract_in_the_agreed_vocabulary` |
| 8 | Retrieval unchanged | ✓ | `replay-summary.json`: 298 of 298 calls return the same FEUs in the same order with the same text apart from the content type, run back to back with the original code |

## Before and after

**Content type** (`pdf-bert.md` P1)

```text
BEFORE  [S1] [D1] document-001.pdf > […] > [H3] 5.3 Feature-based Approach with BERT · p.9 · score 0.72
AFTER   [S1] [D1] document-001.pdf > […] > [H3] 5.3 Feature-based Approach with BERT · p.9 · Table · score 0.71
```

**Reading from a split text FEU** (`compare-split.md` S2; the FEU holds characters 1468–2420)

```text
BEFORE  [S2] body · p.44 (part: characters 0-600 of 2420, continues)
        taking part in the programme. […]
AFTER   [S2] body · p.44 (part: characters 1468-2068 of 2420, continues)
        Monetised benefit of improved employment opportunities after the programme: […]
```

**Reading from a split DOCX table FEU** (`compare-split.md` S7; amendment history)

```text
BEFORE  [S7] table (part: characters 0-300 of 900766, continues) (application/xml-external-parsed-entity source)
        <w:tbl><w:tblPr>[…]
AFTER   [S6] table (part: characters 219517-219817 of 900766, continues) (application/xml-external-parsed-entity source)
        <w:tr w:rsidR="004573C2" […]
```

**Navigation recovery, an FEU of several blocks** (`navigation-order.md` O10, O11)

```text
BEFORE  navigate_document [S1] … to parent: … [H2] section: 5 Ablation Studies · p.7-9
        error: S1 spans several blocks, so it has no children
AFTER   error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document,
        a section or a block, and did not move. The FEU's first source block:
        [H3] section: 5.2 Effect of Model Size · p.8-9
```

**Navigation recovery, a split FEU** (`compare-split.md` S3)

```text
AFTER   error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document,
        a section or a block, and did not move. The FEU's first source block (the FEU starts part-way into it):
        [S2] body · p.44: taking part in the programme. The benefits of increased employment opportunities are …
```

## Found and fixed during acceptance

1. **A Word table's first FEU entered the table at its first row,** skipping the table's property XML: its span
   starts at the first `<w:tr>` (character 308 or 564), not 0.
   - Rule adopted: an FEU starts part-way into its block only when an earlier FEU holds that block's text before it
     (`_part_way`).
   - A block's first FEU is read from the block's beginning, as criterion 2 requires.
2. **DOCX table spans count the decoded XML's characters, but a read slices the stored bytes.** With non-ASCII text
   earlier in the table (em dashes, "µ"), the read entered inside the previous row (character 219325 of the bytes,
   against 219517).
   - The entry offset is now converted to the stored bytes with the content's recorded encoding, as the unit builder
     decoded it.
   - A regression test (`…later_feu_enters_the_stored_table_at_that_feus_first_row`) fails without the conversion.

## Retrieval and run-to-run variation

- **Back to back:** the original and changed code agree on all 298 replayed calls.
- **An hour apart:** the original code itself differed in one call (qwen3.6 W3, call 1), where two FEUs tied at
  0.57 swapped places.
- The Ollama embeddings of the same query differ slightly between runs, which also explains the 0.72 → 0.71 score
  above. This is not caused by the change.
