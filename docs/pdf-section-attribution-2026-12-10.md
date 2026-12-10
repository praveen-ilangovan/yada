# PDF section attribution: a heading lost in reconciliation (2026-12-10)

> Read-only investigation of an acceptance-test finding: in Session 1, question 1, citation S1 highlights content under
> "🚀 Welcome & Mission" in the stage 1 interview-preparation PDF, while its section path says "📅 Meeting Details".
> Recorded as a known issue ([known-issues.md](known-issues.md)); to be fixed in a dedicated ingestion workstream with
> regression fixtures. Nothing was changed: parsing rules, canonical blocks and the stored document are as they were.
> Quotations of the document's body text are replaced by descriptions (it is a personal document).

Document `wt8fbl55f5u1v9xah0evn`, the stage 1 interview prep PDF. It has 2 pages and was parsed with rules 0.1, PyMuPDF 2.1 and PP-DocLayoutV3. Citation S1 is unit `bncieqmbsapy8yldjwai7`. I confirmed that in the turn 1 `tool_finished` refs.

All database reads used `mode=ro`. The PDF was opened read-only with the project's PyMuPDF. I did not run the layout model or any other model.

## Verdict

The discrepancy starts in the **PDF parser's reconciliation step** (`reconciliation/tagging.py`, rule 3). The heading "🚀 Welcome & Mission" was never made a section. Its line stayed inside the body block before it, the Meeting Details bullet list. So everything after it, up to the next heading, was attached to "📅 Meeting Details".

The unit layer, the section-path projection and the viewer highlight all report that tree faithfully, and all three agree with each other.

## Layer 1: canonical blocks (VERIFIED)

Page 1 tree, in document order. Sections show their headings; body blocks show their first words.

| block | type | parent | heading or first words | region (page 0, y range) |
|---|---|---|---|---|
| bwzwbat90d134flz134l1 | section | top level | Lead Engineer for Agentic AI: Interview Preparation Guide | 71.9–134.9 |
| k6oowbh7nnrgo68x5hyjj | body | bwzw | (a greeting line) | 152.9–166.7 |
| rhdhp84k63tzqoqy30siv | body | bwzw | (an introductory paragraph) | 167.9–211.7 |
| r0g1pth1qbdjwk6t4l169 | body | bwzw | (an introductory paragraph) | 212.9–241.7 |
| ce55ixqxkcdehrb7xa0l6 | section | bwzw | 📅 Meeting Details | 257.9–280.4 |
| brqr028fqq71x6k3jctbr | body | ce55 | (the Meeting Details bullet list, 125 chars, **ending "🚀 Welcome & Mission"**) | **282.7–365.2** |
| eidf53vayiw5kbk60xtlc | image, no text | ce55 | (none) | 343.0–364.5, x 72–94 |
| **qo8ft4b5yio5s52dl1a9e** | body | **ce55** | (the mission paragraph) | 367.43–486.21 (x 72–541.97) |
| 5jlel6xc91nwrkm2osaw0 | section | bwzw | 🔍 The Interview Structure | 502.4–524.9 |
| (6 body blocks) | body | 5jle | (the interview-structure bullets) | 527–706 |

- **No section block "Welcome & Mission" exists.** Its text is the last line of body block `brqr…`, whose fragment `[0,2,0,125]` covers the whole of PyMuPDF native block 2. The region of `brqr…` reaches down to y 365.2 and so includes the heading line.
- **The cited block is a single region**, `[0, 72.0, 367.43, 541.97, 486.21]`. Its parent chain is `ce55` (Meeting Details), then `bwzw` (the title section).
- **Given the page's reading order the parent is wrong.** Its true parent is the missing "Welcome & Mission" section, a sibling of Meeting Details.

## The PDF itself (VERIFIED, PyMuPDF `get_text("dict")`, page 0)

This PDF is a Google Docs export, and in it **every heading is the last line of the PyMuPDF native block before it**:

- native block 1 holds the greeting lines, then the line "📅 Meeting Details";
- native block 2 holds the three bullets, then the line "🚀 Welcome & Mission" (y 342.6–365.2);
- native block 3 holds the mission paragraph (y 367.4–486.2, exactly the cited region), then the line "🔍 The Interview Structure";
- native block 4 holds the remaining bullets.

**Where the headings sit:** "Meeting Details" is at y 258–280, above the bullets. "Welcome & Mission" is directly above the highlighted paragraph. So the viewer is right, and the section path is wrong.

**How each heading line is built:** every heading line has two spans:

- the emoji, in a Type3 font (`Type3 (6 0 R)` for 📅 and 🔍, and **`Type3 (8 0 R)` for 🚀**), at x 72–94.4;
- the words, in GoogleSans-Bold 18, from x 94.5.

**The PDF has an outline**, with six entries including `[2, '🚀 Welcome & Mission ', 1]`.

## Layer 2: section discovery (mechanism VERIFIED from code and geometry; one detail ASSUMED)

Headings come only from layout `doc_title` or `paragraph_title` final blocks (`sections/discovery.py`, `title_headings`), plus outline-guided recovery. Splitting a heading line out of the native block that carries it depends on reconciliation rule 3 (`tagging.py` `_units`).

1. **The layout model labelled the 🚀 emoji as an `image` region (VERIFIED).** The text-less image block `eidf53…` has region `[72, 343.0, 94.0, 364.5]`, essentially the 🚀 span's box `[72, 343.3, 94.4, 364.5]`. The page has no real images (`get_images()` is empty). The 📅 and 🔍 emojis got no such region; 🚀 uses a different Type3 font object, which may render differently.
2. **Rule 3 could not split native block 2 (VERIFIED by the code).**
   - The 🚀 span's centre (83.2, 353.9) lies inside the image region, so that region becomes a candidate for native block 2.
   - On the heading line, the emoji span's region set contains the image region, but the words' span (centre x 181.5) cannot be in it.
   - The line therefore has spans in different region sets, so it is marked mixed. That sets `clean = False`, and the block is "kept whole in the candidate covering most of its area" and flagged `unsplittable_multi_region`. The largest candidate is the list or text region.
   - The image region, left without text, became the text-less image block (rule 5), which matches the stored `fragments: []`.
   - This holds whether or not the model also found a `paragraph_title` region for "Welcome & Mission". That one detail is the ASSUMPTION: I could not check it without running the layout model. If it did exist, it was discarded because the block could not be split.
3. **Outline recovery also failed (VERIFIED by the code and the span fonts).**
   - The entry "🚀 Welcome & Mission" is not covered by any title heading.
   - `recover_from_outline` accepts only runs of whole lines whose spans share one font family and one size. On this line `family_of` gives "Type3 (8 0 R)" for the emoji and "GoogleSans" for the words, so the run breaks and no occurrence matches.
   - The status is therefore `unmatched`. That status is not stored, but it is the only reachable outcome.
4. **No hierarchy or reading-order problem.** The layout is one column, and headings nest by size (24 then 18). The heading simply never became a candidate.

## Layer 3: unit construction (VERIFIED)

`units.py` builds units in reading order. A unit's `section_ids` is the ancestry of the parent of its body block (`builder.enter(ancestry[parent])`), and a unit never crosses a section boundary.

- **Unit `bncieqmbsapy8yldjwai7`** (position 2, kind `block`, 181 tokens) has spans `[[qo8ft4b5yio5s52dl1a9e, 0, 722, [0]]]`, one whole block. Its `section_ids` are `[bwzw…, ce55…]`.
- It does not span section boundaries. Its section comes correctly from its only block's parent chain.
- **Unit 1** (packed) holds the Meeting Details heading and `brqr…`, so the words "🚀 Welcome & Mission" are embedded there as body text at the end of the Meeting Details list.

## Layer 4: section path and highlight (VERIFIED)

- **Section path.** `toolbox._describe_unit` builds `section_path` from `navigation.locate_unit(unit).sections`. `locate_unit` (`navigation_service.py:244`) is `get_blocks(unit.section_ids)`, so it uses the stored `section_ids` and does not recompute ancestors. Here they equal the block's current ancestors anyway.
- **Highlight.** `GET /documents/{id}/locations?block=…` (`api/routers/documents.py:126`) returns `source_location.regions` of `unit.block_ids`. The live API returns `[[0, 72.0, 367.43, 541.97, 486.21]]`.
- **Both use the same block** (`qo8…`) and the same tree. The highlight is geometrically correct; the path is the tree's parent, which was wrong from parsing.

## How far it reaches

- **In this library:** only this document. There are 4 PDFs. I compared each PDF's outline with its stored section headings: 21 outline entries, 1 missing (this one). This is the only document with a small (under 30 pt) text-less image block.
- **In general (my inference):** any PDF where a text line that should be split out has one span inside a region from another set will be kept whole and absorbed. Typical causes are an emoji, icon or glyph that the layout model calls `image`, or more generally any mixed line. The risk is highest for Google Docs exports, where headings never have a native block of their own and separation relies entirely on the line-level split. Outline recovery does not rescue headings that mix font families, which emoji headings do.

## Options to fix (none implemented)

1. **Reconciliation (root cause).** In rule 3, ignore visual-region candidates (`image`, `chart` and the like) for text spans when deciding a line's region. Or attach a text line whose region sets differ only by a visual region to its non-visual region. This lets the block split and the title region (if any) become a heading.
   - *Code change* in `tagging.py`. It departs from the "reproduces research exactly" contract, so it needs an ADR or note and a `RULES_VERSION` bump.
   - Check against the evaluation corpus.
   - Affected documents need a *re-parse*.
2. **Outline recovery.** Let a run ignore emoji or symbol spans (Type3 or other symbol fonts) when checking one family and size, or compare a line's text without them.
   - Catches the case even when no title region exists, but only for PDFs with outlines.
   - *Code change* in `sections/discovery.py` plus a rules bump; *re-parse* needed.
3. **Both 1 and 2.** Option 1 fixes the splitting generally; option 2 is a safety net driven by the outline.
4. **Detection only, for now.** Record the reconciliation flags (`unsplittable_multi_region`) and the outline-recovery statuses (`unmatched`) in `parse_provenance`, or log them, so such documents are visible. This is a *code change* only and fixes nothing already stored.

**Applying any fix to the stored document:**

- There is no re-parse command in `src/yada`, and block IDs are random nanoids.
- Re-parsing therefore means *re-ingesting*: new blocks, then rebuilt units, then *re-embedding*.
- Existing session citations to the old block and unit IDs (S1 and H2 here) would no longer resolve.
- Changing the session's displayed path would need the same re-ingestion. The path is only as good as the stored tree, so the projection layers need no change.
