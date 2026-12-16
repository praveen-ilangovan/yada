# Workstream A, the generic investigator interface: implementation and evaluation (2026-12-16)

**Plan:** `docs/investigator-interface-plan.md` (revision 2, final decisions §11). **Acceptance:** `ACCEPTANCE.md`.

**Answer: implemented and accepted, and the local regression found no regression.**
- **Retrieval:** unchanged, with the same FEUs in the same order on all 298 replayed calls.
- **Quality:** the blind end-to-end means held or rose for all three local models.
- **Behaviour:** the changed reading and navigation paths were barely used by the investigators:
  - one navigation recovery;
  - three reads started from an FEU, none from a split FEU.

  Their effect on investigations is therefore not yet measured.

## What changed

All changes are in `src/yada/agent/toolbox.py` and `src/yada/services/reading_service.py`, plus tests and
documents. No data model change, no re-ingestion, no change to retrieval, embeddings, ingestion or table
representations.

1. **Content type:** each FEU in `search_collection` and `list_feus` carries its content type (Text, Table, Image
   or Code; section headings and body are Text) in its metadata line: `· p.9 · Table · score 0.72`.
   `read_document_info` counts FEUs by content type (`61 FEU(s) of up to 512 tokens: 53 Text, 8 Table`).
2. **Navigation recovery:** `navigate_document` given an FEU key moves nowhere (a failed call).
   - It explains that an FEU is a unit of discovery, not a block of the document.
   - It lists the FEU's first source block with its key and preview, saying when the FEU starts part-way into that
     block.
3. **Reading from a split FEU:** `read_document` from an FEU that starts part-way into its block (an earlier FEU
   holds the block's text before it) enters the block at that position.
   - For a byte source such as a DOCX table, the position is converted from the span's characters to the stored
     bytes.
   - In `source` mode a block with readable text is entered at its beginning, and the header says so.
   - `read_section` and `read_document` keep accepting FEU references; `ReadingService.read_on` takes an offset.
4. **Descriptions:**
   - `search_collection`, `list_feus`, `read_document`, `navigate_document`, `list_blocks` and
     `read_document_info` describe FEUs as units of discovery, read from blocks and sections.
   - The claims that tables are in no FEU are gone.
   - Tool reviews 01, 03, 04, 07, 08, 10 and 11 and ADR 0003's FEU entry are amended.

**Tests:** 1,312 pass: 12 new for these behaviours (one replacing the "spans several blocks" test), 4 updated for the content type. Lint, formatting, types and the lockfile check are
clean.

## Retrieval: replay of the recorded searches (`replay-summary.json`)

The 298 `search_collection` and `list_feus` calls of the 2026-11-29 evaluation (all seven configurations) were
replayed on the re-ingested benchmark copy, back to back with the original and the changed code: 298 of 298 return
the same FEUs, in the same order, with the same text apart from the content type.

- **Size:** the content type adds 7 characters per FEU (12,315 characters over 1,756 FEUs).
- **Labels:** 1,733 Text and 23 Table.
- **Run-to-run variation:** the original code itself, run an hour apart, differed in one call, where two FEUs tied
  at a score of 0.57 swapped. Ollama's embeddings of a query vary slightly between runs.

## Local regression (`run-local.sh`)

The 2026-11-29 `run.sh local` configuration, unchanged, on the same re-ingested benchmark copy as the 2026-12-16 table
regression. The comparison is with that regression's answers (`regression-20261216-tables-*`, the code before
Workstream A).

| | Qwen3.6 | Gemma 4 | Qwen3.8 |
|---|---|---|---|
| Answered | 10 → 10 | 10 → 10 | 10 → **9** (N1 interrupted) |
| Model time (s) | 1,009 → 857 | 3,016 → 2,953 | 4,294 → 10,608 |
| Processes | 18 → 17 | 12 → 13 | 11 → 16 |
| Model / tool calls | 121/132 → 106/125 | 65/58 → 69/60 | 52/87 → 55/128 |
| Input / output tokens | 1.96M/43k → 1.55M/37k | 707k/25k → 825k/22k | 683k/36k → 1.55M/41k |
| Largest prompt | 42,516 → 30,116 | 23,267 → 31,336 | 36,864 → **112,166** |
| Failed tool calls | 6 → 9 | 0 → 0 | 2 → 2 |
| Ground truth read / shown (of 114) | 34/73 → 59/84 | 30/68 → 28/62 | 25/68 → 43/95 |

**Failed calls:** Qwen3.6's 9 are reads of part 2 before part 1, unknown keys and an unknown argument, the same kinds
as before. None involves a changed behaviour.

**Qwen3.8 N1:**
- **The route:** this sample ran wide searches (20 results) and long `list_feus` listings, about 409,000 characters of
  tool output, until its prompt reached 112,166 tokens.
- **What happened:** Ollama's prefill then exceeded the harness's 600-second timeout three times, and the question
  was left unanswered after 63 minutes.
- **Before:** the earlier sample of the same model answered N1 with a largest prompt of 36,864.
- **Searches:** Qwen3.8 asked for 20 results in 40 of 64 searches (8 of 33 before); Qwen3.6 and Gemma 4 did not
  change.
- **Not attributable:** no changed description concerns result limits, and the content type adds 7 characters per
  FEU. With one sample, the change in Qwen3.8's search breadth cannot be attributed to the change (§ Limitations).

### Answer quality (hybrid rubric, blind; `hybrid/`)

- **Package:** the old and new answers of each question mixed and shuffled (59 items; N1 has two new answers).
- **Judges:** five fresh agent judges, two questions each, with the same prompt as the earlier regressions.
- **Sheets:** merged unchanged; `validate_assessment.py`: valid, no warnings.

| | Before (same judges) | After | After, answered only |
|---|---|---|---|
| Qwen3.6 | 0.745 | 0.766 | 0.766 |
| Gemma 4 | 0.863 | 0.884 | 0.884 |
| Qwen3.8 | 0.870 | 0.881 (N1 counted as 0) | 0.979 |

Per question, before → after:
- **Qwen3.6:** W3 0.47→0.75, R4 0.55→0.80, M4 0.80→0.69, X3 0.81→0.76, U4 0.81→1.00, N1 0.74→0.62, H3 0.79→0.86,
  X2 0.84→0.78, C8 1.00→0.64, U2 0.64→0.76.
- **Gemma 4:** M4 0.78→0.88, X3 0.81→0.84, U4 0.81→0.94, N1 0.72→0.69; the others unchanged.
- **Qwen3.8:** R4 0.66→1.00, X3 0.91→1.00, U4 0.91→0.88, H3 0.92→1.00, U2 0.78→0.94, N1 0.51→unanswered; the others
  1.00 both.

**The falls are the models' own errors in one sample each,** from the unsealed new answers:
- Qwen3.6 C8: an answer with no citations and a blockquote not in the source.
- M4, X2: quotations cited to passages that do not contain them.
- N1: misattributions.

None concerns navigation, a recovery or a read from an FEU.

## Investigator behaviour (`behaviour.json`, `analyse_behaviour.py`)

Every call resolved through the session's own key log:

| | Qwen3.6 | Gemma 4 | Qwen3.8 |
|---|---|---|---|
| `navigate_document` calls | 0 → 0 | 0 → 0 | 3 → 1 |
| from an FEU key (navigation recovery) | — | — | 0 → **1** |
| `read_document` from an FEU key | 0 → 0 | 0 → **2** | 0 → **1** |
| of those, entering a split FEU's block part-way | — | 0 | 0 |
| `read_section` from an FEU key | 0 → 1 | 0 → 1 | 0 → 0 |

**The one navigation recovery** (Qwen3.8, X3):
- **The call:** `navigate_document {"start": "S7", "to": "next_block"}`, where S7 was an FEU.
- **What it received:** the explanation and the FEU's first source block, `[H11] section: FEDERALIST 78 · p.259`.
- **What it did next:** `read_page` on page 259, reading instead of navigating, which the descriptions now point
  to.
- **Context:** the section it had just read held "nothing beyond its heading" (a parsing placement of that document,
  not a navigation effect).

**Content type:** no answer or call shows whether investigators used the label. Whether they use it effectively
remains an evaluation question (plan §11).

## Limitations

1. **The changed paths were barely exercised.**
   - In 30 sessions: one recovery, three reads from FEUs, none from a split FEU.
   - The benchmark's ten questions rarely lead investigators to navigate or to read from an FEU, and its tables are
     few.
   - Entering a split FEU at its position is verified by tests and probes, not yet by investigator use.
2. **One sample per question and configuration.** Per-question differences, and Qwen3.8's wider searches and lost N1,
   are within the spread seen between repeated runs and cannot be attributed. A repeat of Qwen3.8 would settle the
   search-breadth question.
3. **Byte sources.** For a byte source (DOCX tables), read positions are byte offsets, and a read's part line still
   calls them characters (as before Workstream A). The entry offset differs from the span's character offset by the
   multi-byte characters before it.
4. **The recovery shows only the FEU's first block.** For an FEU of several blocks that starts with a section heading,
   that block is the section, which is where navigation can start. The FEU's other blocks are reached by reading it.
5. **FEU and block keys look alike (`S#`).** The investigator learns the difference from the tool descriptions and
   the recovery message.
6. **Workstream B, untouched:** DOCX table reads return Word XML; DOCX table previews are empty.
7. **Qwen3.8's N1 exposed the existing 600-second Ollama timeout** on very long prompts, a harness limit not changed
   here.
8. **The paid frontier regression was not run** (approval required).
