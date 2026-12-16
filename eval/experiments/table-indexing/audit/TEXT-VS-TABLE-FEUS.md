# Text FEUs and table FEUs side by side, from the investigator's perspective (2026-12-16)

**Question.** Are identification, provenance and navigation generic for FEUs and blocks, or do tables behave
differently? Read-only: no code, prompt or retrieval change; no proposals.

**Method.** As in `INVESTIGATOR-EXPERIENCE.md`: `probe.py` runs the investigator's production tools on a copy of
run-001's Corpus A library. Three pairs, each a text FEU and a table FEU found by the same two searches:

| Format | Text FEU | Table FEU |
|---|---|---|
| PDF (BERT) | 5.2 Effect of Model Size: `packed`, 4 blocks (section heading + 3 body) | Table 6: `block`, 1 table block |
| DOCX (Privacy Act) | s 16A prose: `packed`, 5 blocks (section heading + 4 body) | Permitted general situations: `split` (1 of 2), 1 table block |
| Markdown (Node fs) | File modes, "For example, the octal value…": `packed`, 4 body blocks | file-mode table: `block`, 1 table block |

Plus split FEUs of both kinds (`responses/compare-split.md`):
- the second half of a long wellbeing PDF paragraph;
- a fragment of a Node fs HTML table, which is stored as a body block;
- a fragment of the DOCX amendment history.

Full responses: `responses/compare-pdf.md`, `compare-docx.md`, `compare-md.md`, `compare-split.md`.

## Summary

- **Navigation and provenance are generic.**
  - Every operation that works from a text FEU works from a table FEU, through the same code: `describe` →
    `_describe_unit`, then the unit's `block_ids`, `section_ids` and pages.
  - Several generic limitations apply to both. Neither an FEU's own block type nor its blocks' keys are shown. A split
    FEU's reads start at the start of its block. Parent and siblings are taken from the FEU's first or last block.
  - Where text and table FEUs differ in navigation, the cause is how text FEUs are packed (several blocks, often
    starting with the section's heading block), not tables.
- **Table indexing introduced two kinds of inconsistency, both about what a table "is" textually.**
  - The FEU text of a table comes from a new representation path (`yada.tables`, used by `build_units(tables=)`).
    Reads and previews still come from the projection layer (`projection.PROJECTED` = section and body). So for DOCX,
    search shows HTML, a read shows Word XML, and a preview shows nothing.
  - Two tool texts still describe tables as outside the FEUs.
- **Capabilities that exist but are not exposed or described:** FEU spans (the exact character ranges, rows for
  tables), FEU kind, block type in search results, and how `navigate_document` treats multi-block FEUs.

## The operations

✓ succeeds, ✗ fails, ~ succeeds with a caveat. "Same" means the same code path and the same form of response.

### 1. Semantic and lexical search

Both FEUs come back in both searches, in the same passage format: `[S#] [D#] document > [H#] path · p.N · score`, then
the FEU's text (`compare-pdf.md`, steps 1–2):

```text
[S1] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.3 Feature-based Approach with BERT · p.9 · score 0.72
Hyperparams Dev Set Accuracy
[…]
[S2] [D1] document-001.pdf > [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H4] 5.2 Effect of Model Size · p.8 · score 0.60
5.2 Effect of Model Size
[…]
```

| | Text | Table |
|---|---|---|
| Semantic | ✓ | ✓ same |
| Lexical | ✓ | ✓ same |

**Why the same:** `_search` → `_passage_lines`, which knows only units, not block types.

### 2. Identifying the underlying block type

| Route | Text FEU | Table FEU |
|---|---|---|
| Search result | ✗ no type shown | ✗ no type shown |
| `navigate_document` from the FEU | ✗ lists the *neighbours'* types, never the start's own | ✗ same |
| `read_document(start=S#)` | ~ shows the first block's type, under a new key: `[H4] 5.2 Effect of Model Size`, `[S5] body · p.8` | ~ same: `[S8] table · p.9 (text/plain source)` |
| `list_blocks(types=[…])` | ~ lists blocks of a type, not linked to the FEU | ~ same |

**Generic.** `_passage_lines` prints no type for any FEU. A packed text FEU has several types (here a section and
three body blocks), and nothing names them.

### 3. Accessing the FEU itself

| Route | Text | Table |
|---|---|---|
| Again under the same key | ✓ `list_feus` over its section lists `[S2]` again (step 11) | ✓ `[S1]` again |
| A tool that reads an FEU by its key | ✗ none: reads read blocks | ✗ same |

**Generic.** References give an FEU and a block different identities (`Entity.UNIT` and `Entity.BLOCK`), so keys
differ (`refs.add`). The only FEU-returning tools are `search_collection` and `list_feus`.

### 4. From the FEU to its source block or blocks

`read_document(start=S#)` starts at the FEU's first block (`_read_start` uses `ref.block_ids[0]`).

| | Text | Table |
|---|---|---|
| Reach the source blocks | ✓ the heading and body blocks, as `[H4]`, `[S5]`, `[S6]`… | ✓ the table block, as `[S8]` |
| Know which blocks belong to the FEU | ✗ reading goes on past the FEU's blocks, and nothing marks where they end | ✗ same (one block) |
| For a split FEU, reach its part | ✗ wellbeing paragraph: `[S2] body · p.44 (part: characters 0-600 of 2420, continues)` although the FEU holds characters 1468–2420 | ✗ amendment history: `[S7] table (part: characters 0-300 of 900766, continues)` although the FEU holds a later range |
| `navigate_document(to=children)` | ✗ `error: S2 spans several blocks, so it has no children` | ✓ `0 block(s) in all (it has none)` |

```text
read_document [D1] document-001.pdf from [S1], part 1; more follow
(in [H1] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > [H2] 5 Ablation Studies > [H3] 5.3 Feature-based Approach with BERT)
[S8] table · p.9 (text/plain source)
Hyperparams Dev Set Accuracy
```

- **Generic.** Split FEUs of either kind read from character 0. YADA stores the exact range in the unit's spans: for
  the DOCX table FEUs these are the XML character ranges of their rows, e.g. `[["ikykcw6ci52qaof3ovbbv", 15251, 19710,
  []]]`. But the read tools start only at a block.
- **The `children` difference** is packing: the text FEU spans four blocks, the table FEU one.

**Table-specific, from the representation path.** What the investigator reaches is not what it found:
- PDF and Markdown: the table block's source equals the FEU text, so they match.
- DOCX: the FEU is Docling HTML and the block is Word XML (`compare-docx.md`, TABLE 3).

### 5. Preceding and succeeding blocks

| | Text (packed) | Table |
|---|---|---|
| `previous_block` | ✓ from the FEU's **first** block (PDF: the body block before the 5.2 heading) | ✓ the body block before the table |
| `next_block` | ✓ from the FEU's **last** block | ✓ the block after the table |
| `previous_sibling` / `next_sibling` | ~ computed from **different** blocks at different levels. PDF: previous sibling of the heading = section 5.1; next sibling of the last body = a body block | ✓ the neighbours at the table's level |
| Preview of a neighbouring **table** | PDF and Markdown ✓ (`[S12] table · p.9: System Dev F1 Test F1 …`); **DOCX ✗** `[S7] table: (no text available)` | same |

- **Generic.** `_navigate` takes the first block for parent, previous sibling and previous block, and the last for
  next sibling and next block. A multi-block FEU's neighbours therefore come from different blocks.
- **Pre-existing, now inconsistent.** The DOCX table preview is empty because `_listing` previews only `str` content.
  A DOCX table's stored source is XML bytes, which reading does not project (`reading_service._readable`: section and
  body only). The table now has a text representation, its FEUs, but previews and reads do not use it.

### 6. Upwards: section and document

| | Text (packed, starts with its heading) | Table |
|---|---|---|
| `navigate_document(to=parent)` | ~ PDF: `[H2] 5 Ablation Studies`: the parent of the FEU's first block, which is the 5.2 heading, so it **skips the FEU's own section**. Markdown (starts with body): `[H4] File modes` ✓ | ✓ `[H3] 5.3 Feature-based Approach with BERT`: its own section |
| `read_section(S#)` | ✓ reads `section_id` (`location.scope`): "the section of [S2]" = 5.2 | ✓ "the section of [S1]" = 5.3 |
| Document | ✓ `[D1]` in every passage line; `read_document_info D1` | ✓ same |
| Section path | ✓ in the passage line | ✓ same; **but it is the parser's placement** (BERT Table 6 belongs to 5.2) |

`read_document_info` (`compare-pdf.md`, step 12):

```text
16 page(s); 239 block(s): 33 section, 193 body, 8 table, 4 image, 1 chart
61 FEU(s) of up to 512 tokens, from section and body blocks
```

- **Generic.** `parent` of a packed FEU starting with a heading block is that section's parent. `read_section` uses
  the unit's innermost section, so the two disagree for such FEUs and agree for table FEUs.
- **Inconsistency introduced by table indexing.** "from section and body blocks" is built from `PROJECTED`; the 61
  FEUs include the 8 tables' FEUs. The `list_blocks` description says tables "are not in any FEU"
  (`toolbox.py`, lines 633–635).

## Classification

| Finding | Generic limitation | Introduced by table indexing | Exists, not exposed or described |
|---|---|---|---|
| Search results show no block type, for any FEU | ✓ | | ✓ (types are stored; `list_blocks` and reads show them) |
| One passage, two keys: FEU `S1`, its block `S8`, with nothing linking them | ✓ | | ✓ (`unit.block_ids` is known to the tool) |
| No tool reads an FEU by its key; only search and `list_feus` re-show it | ✓ | | |
| A split FEU (text or table) reads from the start of its block, not its own range | ✓ | | ✓ (exact ranges stored in spans; row ranges for tables) |
| FEU kind (`block`, `packed`, `split`) and position ("part k of n") not shown | ✓ | | ✓ |
| Multi-block FEUs: parent and siblings from first or last block; parent can skip the FEU's own section; `children` errors | ✓ (packing) | | ✓ (the behaviour is not described in the tool text) |
| Section path is the parser's placement, possibly wrong (BERT Table 6) | ✓ (parsing) | | |
| DOCX: search shows HTML, reads show Word XML, previews show nothing | | ✓ (a second representation used only by the unit builder; reads and previews use projection) | ✓ (the HTML exists, but only in FEUs) |
| DOCX table preview "(no text available)" | ✓ (pre-existing for non-projected byte sources) | made inconsistent: the table now has text, but not for previews | |
| `read_document_info`: FEUs "from section and body blocks" | | ✓ (reads `PROJECTED`, which tables did not join) | |
| `list_blocks`: tables "are not in any FEU" | | ✓ (tool text not updated) | |
| Markdown HTML tables are body blocks, split mid-cell by the generic splitter (`compare-split.md`, S4) | ✓ (parsing) | | |

## Conclusion against the reviewers' expectation

- **Generic, as expected:** identification of the document and section, provenance (`unit_id`, `block_ids`, pages)
  and structural navigation from an FEU. Table FEUs use exactly the code text FEUs use, and nothing in navigation or
  citation branches on block type.
- **Gaps that already existed for every FEU:**
  - the block type is not exposed;
  - the FEU and its blocks have unlinked keys;
  - a split FEU's own range cannot be reached;
  - multi-block FEUs navigate from their edges.
- **Introduced by table indexing:** a block's searchable text and its readable text came apart, because the table
  representation was added to the unit builder and not to the projection layer that reads, previews and
  `read_document_info` rely on. Visible in DOCX, invisible in PDF and Markdown, where the two happen to coincide.
