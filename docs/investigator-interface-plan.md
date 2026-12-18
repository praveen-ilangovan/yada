# Workstream A, the generic investigator interface: implementation plan (revision 2, 2026-12-16)

Status: **closed 2026-12-16.** Approved (final decisions §11), implemented and evaluated (§12); closure approved by the
reviewers (§13). Revision 2 follows the reviewers'
decisions on FEU identification and navigation (§1); revision 1's composition line, FEU navigation semantics and
block-to-FEU listing are withdrawn.

## 0. Scope agreed on 2026-12-16

The reviewers separated the phase after Milestone 1 (closed) into two workstreams, in order.

**Workstream A: generic investigator interface** (this plan). FEUs are units of discovery derived from source
blocks; the investigator should identify and navigate the underlying knowledge in the same way whether it holds text,
tables, images or code. Knowledge type affects interpretation, not navigation.
- **A1, knowledge identification:** expose what YADA already retains about an FEU: its blocks' types, whether it is a
  whole block, several blocks or part of a block, its relation to its source blocks, and its position where
  applicable. An FEU may hold several block types.
- **A2, navigation and provenance:**
  - link FEU and block keys;
  - read a split FEU from its own fragment;
  - make parent and child navigation consistent for multi-block FEUs (resolved in §1: no FEU navigation; navigation
    is through blocks and sections);
  - expose provenance and position.
- **A3, tool contracts and descriptions:** correct the descriptions against actual behaviour (including the claims
  that tables are not in FEUs), and describe the generic knowledge model.
- **Constraints:**
  - no table-specific navigation tools;
  - no duplicated functionality;
  - prefer exposing existing information and correcting existing behaviour over new abstractions or tools.

**Workstream B: table retrieval and investigation research** (after A; not started). Having discovered a relevant
table, what is the most effective way for an investigator to retrieve, understand and use its contents as evidence?
- **Principle:** the representation used for discovery need not be the one used for investigation; the investigation
  representation is not yet established.
- **Candidates, not decisions:**
  - the indexed representation;
  - structured representations (Docling-derived HTML or others);
  - whole tables or relevant portions;
  - original visual content for a multimodal investigator;
  - delegation to a specialist table or visual model;
  - combinations, where the evidence justifies them.
- **Known limitations it starts from:**
  - DOCX search shows HTML while reads show Word XML: to be investigated, without presuming HTML;
  - headerless continuation fragments;
  - imperfect PDF table parsing (columns, merges, captions, footnotes; previously acknowledged, deliberately not
    prioritised in Milestone 1);
  - the importance of extraction quality for understanding is now to be investigated.
- **Goal:** empirical evidence of how well investigators interpret tables, answer questions, investigate and cite.
- **Boundaries:**
  - Milestone 1 stays closed;
  - embedding, ingestion and discoverability are not reopened without new evidence;
  - no premature fragmentation tuning;
  - no specialist tools or models before their necessity is evaluated;
  - the 20-session pilot and the full table investigation evaluation are not started.

Workstream A completes before B, so that generic navigation limitations do not confound the table research.

## 1. The model, as decided on 2026-12-16

**FEUs facilitate discovery; blocks facilitate reading and navigation.**

An FEU is an embedding and discovery unit, not a structural entity in a document. YADA keeps one natural document
order: blocks and sections, as parsed, with tables in their natural positions. FEUs are derived from blocks without
rearranging them.

The intended workflow:
1. Discover relevant knowledge through an FEU.
2. Read the underlying source knowledge using the FEU reference.
3. Navigate from the resulting document blocks.

**Decisions:**
- **FEU identification:**
  - a concise content type (Text, Table, Image or Code; section headings and body are Text);
  - no source block keys, character offsets or fragment counts in search responses;
  - the FEU reference mechanism and citation behaviour are unchanged.
- **Navigation:**
  - no parent, child or sibling semantics for FEUs, and no FEU-level navigation;
  - existing block and section navigation is preserved;
  - reading from a split FEU enters its source block at the relevant position;
  - review whether `navigate_document` should accept FEU references (the reviewers' preference: document-level
    structural references only), after checking investigator usage and compatibility.
- **No additional navigation abstractions.**

## 2. Current behaviour and causes

From the audits (`eval/experiments/table-indexing/audit/`: `INVESTIGATOR-EXPERIENCE.md`, `TEXT-VS-TABLE-FEUS.md`,
`responses/navigation-order.md`).

| # | Behaviour | Cause |
|---|---|---|
| C1 | Search results and `list_feus` never say what kind of knowledge an FEU holds | `CollectionToolbox._passage_lines` prints document, section path, pages, score and text; the FEU's blocks and their types are already loaded (`locate_unit`) |
| C2 | `read_document(start=S#)` on a split FEU reads its block from character 0 (the wellbeing paragraph's second FEU holds characters 1468–2420; the read shows 0–600) | `_read_start` resolves the FEU to `block_ids[0]`; `ReadingService.read_on` starts at offset 0, though its own cursors start pages at a `(block, offset)` position |
| C3 | `navigate_document` accepts FEU keys and treats an FEU as its first block (`parent`, `previous_sibling`, `previous_block`) or last block (`next_sibling`, `next_block`); `children` errors for several blocks | The tool takes any `S#` key; the contract (tool review 08) defines directions over blocks and is silent on FEU starts, apart from the `children` error |
| C4 | `read_document_info` says FEUs are made "from section and body blocks" | It prints `projection.PROJECTED`, the types reading projects to text, not the types FEUs are made from |
| C5 | `list_blocks` says tables, images or code "are not in any FEU" and covers "content the searches don't cover" | Tool text not updated at Milestone 1 (`toolbox.py` lines 633–635; module docstring line 43) |

Out of scope (Workstream B): what a read returns for a table (Word XML for DOCX), and the empty preview of DOCX tables.

## 3. Investigator usage of `navigate_document` from FEU keys

Every recorded session was scanned, with each call's `start` resolved through the session's own key log (`changes.refs`,
which records each key's entity):
- the repository's 326 session files (benchmark results, experiments);
- the benchmark libraries' session logs (`~/.local/share/yada-benchmark*`);
- the archived evaluation evidence (224 files);
- the real Library (counts only).

| Source | Sessions | `navigate_document` calls | From an FEU key |
|---|---|---|---|
| Repository session files | 326 | 6 | 2: `parent` (BERT run-001, Base R06 and Raw R07) |
| Benchmark session logs (2026-11-29 to 2026-12-16, overlapping copies) | 119–195 each | 7–12 each | 2: `next_block` (2026-11-29 overnight: W3 and X3) |
| Archived evidence (older `navigate` tool) | 224 | 10 | none resolvable (keys before entities were logged) |
| Real Library | 2 | 0 | 0 |

**What these four calls did, and how they would be served without FEU starts:**
- **The two `parent` calls** asked for the section of a found FEU. That section is already on the FEU's passage line
  (`[H#]` path), and `read_section(S#)` reads it.
- **The two `next_block` calls** asked what follows the FEU. `read_document(start=S#)` continues there, in the natural
  order.

**Restricting the tool removes nothing that has no other route.**

**Compatibility implications:**
- **Investigator:** an FEU key given to `navigate_document` becomes an error, stated as a fact (tool review 08: errors
  carry no suggestions). The descriptions must say that navigation starts from documents, sections and blocks, and
  that `read_document` or `read_section` from an FEU gives the blocks. Keys look alike (`S#` names an FEU or a block),
  so the risk is calls rejected in the first sessions; the regression run measures it.
- **Stored sessions:** unaffected. Their logs are kept as recorded; nothing replays them in the product.
- **Evaluation tooling:** tool replays of old sessions (`results/regression-20261205-gemma4-31b/replay_tools.py`
  style) would get errors for those 4 calls. `replay_searches.py` replays only searches and is unaffected.
- **Other code:** the progress line ("Moved through …", `conversation.py`) is unaffected; nothing in the API or the
  app calls the tool.
- **Tests:** the error "spans several blocks, so it has no children" becomes unreachable and is removed; tests that
  navigate from FEU keys are changed to block keys.

**Recommendation:** restrict `navigate_document` to `D#`, `H#` and block `S#` keys, as the reviewers prefer.

## 4. Proposed changes

No new tools, no new navigation. Four changes.

### 4.1 Content type of each FEU (A1, C1)

Each FEU's passage line, in `search_collection` and `list_feus`, gains its content type, derived from its blocks'
types:

| Block types | Content type |
|---|---|
| `section`, `body` | Text |
| `table` | Table |
| `image`, `chart` | Image |
| `code` | Code |

(`furniture` and `contents` are in no FEU.)

- **Placement:** after pages: `· p.9 · Table · score 0.72`.
- **Mixed FEUs:** both types are named, in order (`Text, Table`). None exists today (a table's FEUs are its own), but
  the rule does not assume one type.
- **Coverage today:** only Text and Table FEUs exist (FEUs are made from section, body and table blocks); Image and
  Code are defined so that the label set does not change when they gain FEUs.
- **Blocks keep their block types** in reads and listings (`body`, `table`, `section` …). These are the document's
  structure, which navigation works with.

### 4.2 Reading from an FEU enters its block at the FEU's position (A2, C2)

`read_document(start=S#)` with an FEU starts at the FEU's first span offset.
- **What the investigator sees:** the read's existing part line shows the position, as for any partial block
  (`(part: characters 1468-2068 of 2420, continues)`). Nothing is added to search responses.
- **Why the offsets line up:** a span's offsets are in the text the read returns in `text` mode, the default.
  - For text blocks, the projected text.
  - For tables, the stored content, which is what `text` mode returns for a table.
- **In `source` mode,** a projected block's source has other offsets, so the read starts at the block's beginning.
  The header says so, in the form the header already uses for its origin.
- **With `before`,** the read starts that many whole blocks earlier, as today, so the FEU's block is then read from
  its beginning.
- **The whole block** remains reachable by its block key: the read shows it (`[S#] table …`), and
  `read_document(start=<block key>)` reads it from its beginning.
- **From there, navigation is block navigation,** in the natural order.

**Service change:** `ReadingService.read_on(block_id, …, offset=0)`, building the `_Position` its cursors already use,
with the offset validated against the block's content.

**Not changed:**
- `read_section(S#)` keeps reading the FEU's section from its heading (reading, not navigation);
- `read_page` keeps reading a source page.

### 4.3 `navigate_document` takes documents, sections and blocks (A2, C3)

`start` accepts `D#`, `H#` and `S#` keys that name blocks. An FEU key is refused: `error: S1 is an FEU;
navigate_document moves from a document, a section or a block`.

Block and section navigation is unchanged. With single blocks only, the "spans several blocks" error disappears.

### 4.4 Descriptions (A3, C4, C5)

Corrected against the behaviour above, describing one model: FEUs for discovery, blocks for reading and navigation.

| Tool | Description changes |
|---|---|
| `search_collection`, `list_feus` | Returns: each FEU's content type. That an FEU is a unit of discovery, to be read with `read_document` or `read_section`. |
| `read_document` | From an FEU, it starts at the FEU's text in its block and goes on in document order. |
| `read_section` | From an FEU, it reads the FEU's section. |
| `navigate_document` | It moves from a document, a section or a block (blocks are shown by reads and listings), in the document's structure and reading order. |
| `list_blocks` | Drop "which are not in any FEU" and "content the searches don't cover". It lists every block, of every type. |
| `read_document_info` | Reports FEUs by content type, from the stored units: `61 FEU(s) of up to 512 tokens: 53 Text, 8 Table`. |

**Also updated:**
- the toolbox module docstring;
- tool reviews 01, 03, 04, 07, 08, 10 and 11;
- the FEU entry in ADR 0003's vocabulary: an FEU is a unit of discovery made from one or more whole blocks, or part of
  one, of any type with text.

The system prompt is unchanged.

## 5. Before and after

Before: actual responses. After: the proposed form, built from the same data. **The "after" text is a design, not
output.**

**Search, a table FEU and a text FEU** (`audit/responses/compare-pdf.md`, step 1)

```text
BEFORE
[S1] [D1] document-001.pdf > […] > [H3] 5.3 Feature-based Approach with BERT · p.9 · score 0.72
[S2] [D1] document-001.pdf > […] > [H4] 5.2 Effect of Model Size · p.8 · score 0.60
AFTER
[S1] [D1] document-001.pdf > […] > [H3] 5.3 Feature-based Approach with BERT · p.9 · Table · score 0.72
[S2] [D1] document-001.pdf > […] > [H4] 5.2 Effect of Model Size · p.8 · Text · score 0.60
```

**Reading from a split text FEU** (`compare-split.md`, S2: the wellbeing paragraph, FEU at characters 1468–2420)

```text
BEFORE
read_document [D1] document-006.pdf from [S1], part 1; more follow
[S2] body · p.44 (part: characters 0-600 of 2420, continues)
taking part in the programme. […]
AFTER
read_document [D1] document-006.pdf from [S1], part 1; more follow
[S2] body · p.44 (part: characters 1468-2068 of 2420, continues)
Monetised benefit of improved employment opportunities after the programme: […]
```

**Reading from a split table FEU** (`compare-split.md`, S6–S7: amendment history, FEU at characters 219325–260927)

```text
BEFORE
read_document [D3] document-004.docx from [S6], part 1; more follow
[S7] table (part: characters 0-300 of 900766, continues) (application/xml-external-parsed-entity source)
<w:tbl><w:tblPr>[…]
AFTER
read_document [D3] document-004.docx from [S6], part 1; more follow
[S7] table (part: characters 219325-219625 of 900766, continues) (application/xml-external-parsed-entity source)
<w:tr […]
```

(The read still returns Word XML; the representation is Workstream B.)

**Then navigating from the block** (unchanged; `navigation-order.md`, O3–O5)

```text
navigate_document {"start": "S3", "to": "previous_block"} → [S2] body · p.8: In this section, we explore […]
navigate_document {"start": "S3", "to": "next_block"}     → [S4] body · p.8: It has long been known […]
navigate_document {"start": "S3", "to": "parent"}         → [H3] section: 5.2 Effect of Model Size · p.8-9
```

**Navigating from an FEU key** (`navigation-order.md`, O10–O11)

```text
BEFORE
navigate_document {"start": "S1", "to": "parent"}   → [H2] section: 5 Ablation Studies · p.7-9
navigate_document {"start": "S1", "to": "children"} → error: S1 spans several blocks, so it has no children
AFTER
navigate_document {"start": "S1", "to": "parent"}   → error: S1 is an FEU; navigate_document moves from a document, a section or a block
```

**`read_document_info`** (`compare-pdf.md`, step 12)

```text
BEFORE  61 FEU(s) of up to 512 tokens, from section and body blocks
AFTER   61 FEU(s) of up to 512 tokens: 53 Text, 8 Table
```

## 6. Data model and re-ingestion

**None.** The content type comes from the FEU's blocks' stored types. The FEU's position comes from its stored spans.
Reading at an offset uses the reading service's existing cursor positions.

No migration, no re-ingestion, no embedding or unit change. Stored session logs are unaffected.

## 7. Acceptance criteria

Checked in unit tests and by re-running the audit probes (`audit/probe.py`, the same scripts), for every FEU shape:
whole block (text and table), several blocks (with and without a section heading), part of a block (text and table),
and a part packed with other blocks.

1. **Content type:** every FEU in `search_collection` and `list_feus` shows it:
   - Text for section and body content, Table for tables;
   - mixed types named in order, by a fixture;
   - nothing else added to search responses (no block keys, offsets or counts);
   - keys and citation behaviour unchanged.
2. **Reading from a split FEU:** `read_document(start=S#)` in `text` mode starts at the FEU's first span offset, for
   split text and split table FEUs.
   - For a whole block, or an FEU of several whole blocks, it starts at the first block's beginning, as today.
   - `source` mode starts at the block's beginning and says so.
   - `before` starts whole blocks earlier.
   - Reading on continues in document order.
3. **The block is reachable from the read:** the block's key in the read gives, with `read_document`, the block from
   its beginning, and with `navigate_document`, its neighbours, section and document, unchanged.
4. **FEU keys in `navigate_document`:** refused with the stated error for every direction.
5. **Unchanged navigation:** from documents, sections and blocks, every existing navigation test passes unmodified.
6. **`read_document_info`:** counts FEUs by content type from the stored units.
7. **Descriptions:**
   - no description claims tables are outside FEUs;
   - every description matches 1–6;
   - the tool reviews and ADR 0003 are updated;
   - schema tests pass.
8. **Retrieval unchanged:** replaying the recorded searches returns the same FEUs, in the same order, with the same
   scores.

## 8. Regression evaluation

1. **Checks:** unit tests for 1–7, plus the full suite, lint, types, lockfile and app checks.
2. **Tool replay** of the 298 recorded searches of 2026-11-29: the same FEUs and order; the growth of each search
   result measured (a word per FEU).
3. **Audit probes re-run:** before and after, as acceptance evidence.
4. **Main evaluation, local configurations:**
   - the 2026-11-29 `run.sh local` unchanged, on the re-ingested benchmark copy (about 2.5 h unattended);
   - judged blind with the 2026-12-16 answers;
   - compared for quality, tokens and tool use, including `navigate_document` errors on FEU keys and reads started
     from FEUs.
5. **Frontier configurations:** only with approval (about $5 billed on the 2026-12-16 figures).
6. **Analysis scripts that parse tool output** (`benchmark_metrics.py`, revalidation): checked on the new run.

## 9. Effort

| Part | Estimate |
|---|---|
| Content type, `read_document_info`, descriptions and tool-review documents (4.1, 4.4) | 0.5 day |
| Reading from an FEU's position (service and tool) (4.2) | 0.5 day |
| `navigate_document` restriction (4.3) | 0.25 day |
| Tests, new and updated | 0.5 day |
| Regression: replay, probes, local evaluation, blind judging | about 0.5 day, mostly unattended |
| **Total** | **about 2 working days** |

## 10. Open points for the reviewers

1. The content type's placement and wording on the passage line (`· Table ·`).
2. The error text for an FEU key in `navigate_document`.
3. `read_section(S#)` from an FEU stays (it reads, it does not navigate). Recommended.

## 11. Final decisions (approved 2026-12-16)

1. **Content type:** the proposed concise placement in the FEU's existing metadata line (`· p.9 · Table · score
   0.72`). Text, Table, Image or Code as applicable; section headings and body content are both Text. Whether the
   investigator uses it effectively is an evaluation question.
2. **Navigation recovery.** When `navigate_document` receives an FEU reference, it reuses existing mechanisms:
   - it explains that an FEU is a unit of discovery, not a navigable document entity;
   - it returns the FEU's first source block reference with the existing block preview;
   - it does not carry out the requested direction;
   - it keeps the source block distinct from a split FEU's entry position, saying when the FEU starts part-way into
     that block.

   This replaces 4.3's bare error. The call counts as a failed tool call (it moved nowhere). Its source block key is
   assigned and its preview recorded as presented, as any block listing does.
3. **Reading:** `read_section` and `read_document` keep accepting FEU references. Reading from a split FEU enters
   the underlying block at the fragment's position (4.2).

Also approved: the evaluation of §8 without the paid frontier run. Navigation recovery events and changes in
investigator behaviour are to be recorded. Workstream B remains out of scope until Workstream A is closed; table
representations, ingestion, embeddings and retrieval ranking are not changed.

## 12. Implementation notes (2026-12-16)

- **Part-way entry:** an FEU enters its first block part-way only when an earlier FEU holds that block's text before
  it (`CollectionToolbox._part_way`). A block's first FEU is read from the block's beginning even where its span
  skips content no FEU holds (a Word table's properties before its first row). The same rule decides the recovery's
  "(the FEU starts part-way into it)".
- **Byte sources:** for a block read as stored bytes (a DOCX table), the span's character offset (in the decoded
  text, as the unit builder decoded it) is converted to a byte offset with the content's recorded encoding.
- **Evidence:** `eval/corpus/benchmark/evaluations/workstream-a-2026-12-16/` (`ACCEPTANCE.md`, `REPORT.md`).

## 13. Closure (approved 2026-12-16)

Workstream A is approved and closed. The implementation satisfies the agreed scope:
- FEU content-type labelling;
- navigation through the canonical document structure;
- FEU navigation recovery;
- fragment-aware reading.

The acceptance tests, the search replay and the local regression are sufficient evidence; no frontier evaluation is
required.

**Verified, not demonstrated.** Implementation correctness is verified. Investigator benefit is not demonstrated and
remains unmeasured: no evaluation has shown that the content type, the recovery or fragment-aware reading improves
investigations.

**Remaining limitations:**
1. **DOCX offset labelling:** for a block read as stored bytes (DOCX tables), read positions are byte offsets, but
   the part line calls them characters. Entering a split DOCX table FEU converts the span's character offset to
   bytes, so the position shown differs from the span by the multi-byte characters before it. Recorded in
   `docs/known-issues.md`.
2. **Limited investigator usage:** in the 30 sessions of the local regression there was one navigation recovery and
   three reads from FEUs, none from a split FEU. The new paths are exercised by tests and probes, barely by
   investigators.
3. **An isolated Qwen3.8 observation:** in one sample, Qwen3.8 ran wide searches (20 results in 40 of 64) and long
   FEU listings until its prompt reached 112,166 tokens, and lost N1 to the 600-second Ollama timeout. Other models
   were unchanged, and nothing changed concerns result limits; it is not attributed to Workstream A without a repeat.
4. **Recovery scope:** the recovery shows only an FEU's first source block (a section, for an FEU that starts with a
   heading).
5. **Keys:** FEU and block keys share the `S#` form.
6. **Workstream B:** DOCX table reads return Word XML, and DOCX table previews are empty.

Workstream B is not begun; its scope is to be discussed separately.

**Update (2026-12-18):** Workstream B's objectives were revised and approved (Decision 1): see
`docs/research/knowledge-description/TABLE-DISCOVERABILITY.md` §1.9 and `eval/experiments/table-evidence/REVIEW.md`
§1.1. They supersede the scope in §0.
