# Markdown parser evaluation: M1

- **Date:** 2026-11-09
- **Parser:** `MarkdownParser` at commit `6f9a89e`, with default configuration (`window_chars=65_536`, `max_buffer_chars=1_048_576`)
- **Corpus:** [`eval/corpus/markdown`](../corpus/markdown/README.md): 8 public documents, plus 3 of YADA's own documents
- **Method:** temporary evaluation scripts at the time. The corpus part of the evaluation is now reproducible with `make eval-markdown` (see [Reproducing this evaluation](#reproducing-this-evaluation)). The parser was not modified for, or during, this evaluation.

## Summary

| | |
|---|---|
| External documents evaluated | 8 (490,096 bytes, 13,340 lines) |
| YADA documents evaluated | 3 (47,800 bytes) |
| Sections extracted | 534 = 500 external + 34 YADA (ADR 0001: 7, ADR 0002: 12, journal: 15) |
| Successful / failed parses | 11 / 0 |
| Diagnostics emitted | 0 |
| Matches whole-document markdown-it-py parse | 11 of 11 documents (level, title, line range, order) |
| Section start lines matching an ATX heading line of the same level (automated check) | 534 of 534 |
| **Confirmed extraction defects** | **None found** under our agreed CommonMark rules |
| Limitations observed | Heading attribute lists left in titles (MkDocs), HTML headings invisible, document titles held only in front-matter metadata, TOML front matter not recognised |

No document exposed a parser bug. Every finding is either correct CommonMark behaviour that matters in practice, or a Markdown extension or authoring convention we don't yet handle. See [Findings](#findings).

## Per-document results

Times are the median of 5 runs **without** `tracemalloc`. Peaks are `tracemalloc` measurements in a separate run, so they cover Python allocations only, not process RSS. (Running under `tracemalloc` slowed parsing about 10×; for example, `fs.md` took 1.15 s traced versus 113 ms untraced.)

| ID | Document | Size (bytes) | Lines | Sections | Max depth | Max level | Diagnostics | Time (ms) | Peak traced (MiB) | Result |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 001 | requests README | 2,906 | 76 | 4 | 2 | 2 | 0 | 1.0 | 1.01 | OK |
| 002 | KEP-753 sidecar containers | 90,893 | 2,012 | 102 | 4 | 6 | 0 | 28.1 | 1.31 | OK |
| 003 | Rust book ch. 8.2 | 17,635 | 447 | 12 | 3 | 4 | 0 | 4.8 | 1.02 | OK |
| 004 | Node.js `fs.md` | 317,956 | 9,799 | 325 | 5 | 5 | 0 | 112.5 | 2.50 | OK |
| 005 | GitHub Docs formatting guide | 24,659 | 481 | 27 | 2 | 3 | 0 | 6.2 | 1.03 | OK (16-line YAML front matter) |
| 006 | FastAPI "Request Body" | 6,611 | 166 | 11 | 2 | 2 | 0 | 2.3 | 1.01 | OK, but titles contain `{ #anchor }` |
| 007 | tldr README | 8,469 | 181 | 8 | 2 | 3 | 0 | 3.1 | 1.01 | OK, but HTML `<h1>` title not extracted |
| 008 | Rust blog post | 20,967 | 178 | 11 | 1 | 2 | 0 | 3.6 | 1.03 | OK; TOML front matter treated as a paragraph |
| — | `docs/decisions/0001-…md` | 7,802 | 89 | 7 | 3 | 3 | 0 | 2.5 | 1.01 | OK |
| — | `docs/decisions/0002-…md` | 9,261 | 113 | 12 | 3 | 3 | 0 | 3.1 | 1.01 | OK |
| — | `docs/journal/2026-11-09.md` | 30,737 | 335 | 15 | 2 | 2 | 0 | 8.4 | 1.04 | OK |

## Structural review

### What was checked, and how

- **Whole-document comparison (all 11 documents):** the parser's output was compared with an independent whole-document markdown-it-py parse using the same CommonMark preset. All 11 matched exactly. This confirms that windowing and two-pass processing changed nothing. It does *not* independently check front-matter detection or title rendering, because the comparison reused the parser's own `_front_matter_end` and `_visible_text` helpers.
- **Line numbers (all 534 sections):** a regular-expression check, independent of markdown-it, confirmed that each section's start line is an ATX heading with the same number of `#`s as its level. (There are no setext headings in the corpus.)
- **Missed headings:** every source line that *looks* like a heading but wasn't extracted was listed and inspected: lines starting with `#`, `#text` without a space, or HTML `<h1>`–`<h6>`. There were 11 such lines in total, each explained below. A separate search for heading syntax after list or blockquote markers found none.
- **Manual reading:**
  - documents 001, 003, 005, 006, 007, 008 and the three YADA documents: the full hierarchies were read against their source outlines;
  - document 002: the first 40 sections in full, plus every section whose level and depth differ;
  - document 004: the top two levels, plus a sample of deeper sections.
- **Titles:** eight titles were compared character by character with their source lines, and all 534 were scanned for leftover markup (braces, brackets, angle brackets, `%`, newlines, surrounding whitespace).
- **Not done:** not every one of the 427 sections in documents 002 and 004 was compared individually with its source.

### Per document

- **001 (requests README):** 4 sections, as expected (`# Requests` plus 3 × `##`). Badges and HTML `<p>` blocks are correctly ignored.
- **002 (KEP-753):**
  - Lines 1–60 are an HTML-comment block of template instructions. Lines 63–77 hold two more template comments, followed from line 79 by a generated table of contents (a link list between `<!-- toc -->` markers). None of these produce sections, which is correct.
  - **Skipped levels** occur repeatedly. `##### Unit tests` sits under `### Test Plan`, and the KEP questionnaire uses `######` questions directly under `###` subsections. As agreed, these become direct children with no invented intermediate sections, so `level − depth` is 0, 1 or 2.

  ```text
    s1.5.8    h3 d3 L1043  Test Plan
      s1.5.8.1  h5 d4 L1060  Prerequisite testing updates
      s1.5.8.2  h5 d4 L1067  Unit tests
  ...
    s1.6.1    h3 d3 L1337  Feature Enablement and Rollback
      s1.6.1.1  h6 d4 L1343  How can this feature be enabled / disabled in a live cluster?
  ```
- **003 (Rust book):** starts at `##`, which is mdBook's chapter convention, so the top-level sections are depth 1, level 2. Inline code in headings renders correctly, e.g. ``#### Appending with `push_str` or `push` `` becomes `Appending with push_str or push`. mdBook `{{#rustdoc_include …}}` directives are treated as ordinary text, which is harmless for sections.
- **004 (Node `fs.md`):** a clean 5-level API hierarchy (`# File system` → API family → class → member) with `level == depth` throughout. Brackets in titles are real content: method signatures written in code spans, such as `filehandle.read([options])`. Its 247 `<!-- YAML … -->` version-history blocks are HTML comments and correctly not sections.
- **005 (GitHub Docs):**
  - The 16-line YAML front matter is excluded, with no diagnostic: it has no heading-like lines.
  - All 10 heading-like lines that weren't extracted are inside three ```` ```markdown ```` fences (lines 21–25, 143–168 and 188–199) that *demonstrate* Markdown headings. Excluding them is correct.
  - Liquid tags (`{% data … %}`, `{% ifversion %}`) appear only in body text and around one paragraph, never around a heading.
  - The page's real title, `title: Basic writing and formatting syntax`, exists only in the front matter, so the document has no `#` heading and 25 top-level sections.
- **006 (FastAPI):** structure correct, **titles not**. MkDocs/Pandoc-style heading attribute lists stay in every title:

  ```text
  s1        h1 d1 L1   Request Body { #request-body }
    s1.1      h2 d2 L21  Import Pydantic's BaseModel { #import-pydantics-basemodel }
  ```
  `/// note` admonitions and `{* path *}` code includes are treated as ordinary paragraphs, which is harmless for sections.
- **007 (tldr README):** the document's visible title is `<h1><a …><img alt="tldr-pages" …></a></h1>` inside `<div align="center">` (line 4). CommonMark treats this as an HTML block, so **it is not a section**. Extraction starts at `## What is tldr-pages?`.
- **008 (Rust blog):** lines 1–9 are TOML front matter between `+++` lines. YADA recognises only YAML-style `---`, so the TOML becomes an ordinary paragraph. No spurious section results (it contains no heading-like lines), but the post title (`title = "…"`) is only in metadata. 11 flat `##` sections.
- **YADA's own documents:** hierarchies match their outlines (full tables in the appendix). One authoring observation: our journal uses bold paragraphs (`**Implemented:**`) as visual sub-headings. These are correctly *not* sections, but a reader may see them as structure.

## Findings

### 1. Confirmed extraction defects

None found in the evaluated documents. All 534 sections passed the automated line-number check and agreed with whole-document CommonMark parsing. The 500 corpus sections also passed the hierarchy-invariant checks in `make eval-markdown`. The parts reviewed by hand showed no errors. This is not a claim that every section was independently verified; see [Evaluation limitations](#evaluation-limitations).

### Known limitations (summary)

- MkDocs-style heading attribute lists (`{ #anchor }`) leak into titles (006).
- HTML headings (`<h1>`–`<h6>`) are not recognised as sections, and their loss is silent (007).
- Document titles that exist only in front matter are not surfaced (005, 008).
- TOML (`+++`) front matter is not recognised (008).
- Other extension and template syntax (mdBook, Liquid, MkDocs admonitions and includes) is treated as plain text (003, 005, 006).

Sections 2–5 below give the detail.

### 2. Expected CommonMark behaviour that matters in practice

- Headings inside fenced code are not sections (005); this is correct.
- HTML-comment blocks are not sections (002, 004); this is correct, though 004's YAML-in-comments carries version metadata we'll eventually want.
- Skipped levels attach to the nearest shallower section (002); this is as agreed.
- **HTML headings (`<h1>`–`<h6>`) are not sections** (007). This is correct CommonMark, but the document's title disappears *silently*, contrary to our "report limitations explicitly" principle.

### 3. Unsupported Markdown extensions

- **Heading attribute lists** `{ #id .class }` (MkDocs `attr_list`, Pandoc, kramdown) leak into titles (006, in all 11 titles). This is the most visible quality problem found.
- **TOML `+++` front matter** (Hugo, Zola) isn't recognised (008). That's harmless for sections today, but it will become a spurious paragraph once paragraphs are extracted.
- **Template and preprocessor syntax** stays as literal text in body content: mdBook `{{#…}}` (003), Liquid `{% … %}` (005), MkDocs `///` admonitions and `{* … *}` includes (006). None appeared in headings in this corpus.

### 4. Ambiguous document structure

- **Titles held in metadata:** documents 005 and 008 keep their title only in front matter, so they yield several top-level sections and no document title.
- **Documents without `#`:** documents that start at `##` (003, 005, 007, 008) produce several top-level sections. That's correct, but downstream features shouldn't assume a single root.
- **Bold paragraphs used as headings** (YADA's journal) aren't structure under CommonMark.

### 5. Needs further investigation

- **Memory with the default window:** `fs.md` peaks at 2.28–2.50 MiB of traced allocations, against about 1 MiB elsewhere. A follow-up run put this mostly down to the default 64 Ki-character window on token-dense text: 2.26 MiB with a 64 Ki window versus 0.29 MiB with a 4 Ki window and 64 KiB hash chunks. That's bounded and not a concern at this scale, but worth remembering when choosing defaults.
- **Constructs not covered by the corpus:** setext headings, headings inside lists or blockquotes, CRLF files, non-English text, and book-length (multi-MB) Markdown are only covered by unit, fixture and fuzz tests.
- **No document triggered a front-matter ambiguity diagnostic**, so that path is untested on real data.

### Memory concerns

None observed. All peaks were 2.5 MiB or less, for sources up to 318 KB. The accepted growth factors (an unresolved block, reference definitions) weren't significant here: the most reference definitions in one document was 91, in `fs.md`.

## Evaluation limitations

- **Not every heading was reviewed by hand.** All 534 sections passed the automated checks described above, but manual reading covered the full hierarchies of 9 documents (corpus documents 001, 003, 005, 006, 007 and 008, plus YADA's three) and only samples of the 427 sections in documents 002 and 004.
- **The reference comparison isn't fully independent.** It parses whole documents with markdown-it-py directly, but shares YADA's front-matter convention and visible-title rendering. Agreement shows that windowing and two-pass processing change nothing; it doesn't show the structure is what authors intended.
- **The corpus is small** (8 external documents) and not representative of Markdown in general. It lacks setext headings, headings inside containers, CRLF files, non-English text and book-length documents.
- **Some structures are genuinely ambiguous:** titles in metadata, documents without a `#` heading, bold paragraphs used as headings. Treating these as "correct" reflects our agreed CommonMark rules, not certainty about authors' intent.
- **YADA's own documents aren't in the baseline.** They change over time, so their results here are a snapshot taken at commit `6f9a89e`.

## Recommendations

These are ordered by their impact on correctness; none are implemented.

1. **Report HTML headings explicitly.** When an HTML block contains `<h1>`–`<h6>`, emit a diagnostic (for example `markdown.html_heading_ignored`) with its span, so a missing title is never silent. Treating it as a section is a larger decision, because HTML isn't Markdown structure.
2. **Handle heading attribute lists.** Either strip a trailing `{ … }` attribute list from titles, as an explicitly enabled extension with the raw title still traceable through the span, or emit a diagnostic when one is detected. A full implementation would probably mean adopting `mdit-py-plugins`' `attrs` plugin, which is a dependency decision.
3. **Plan front-matter metadata.** Recognise TOML `+++` front matter alongside YAML. When the metadata-extraction milestone arrives, expose `title` so documents without a `#` heading still have a document title.
4. **Broaden the corpus:** add setext-heavy documents, headings in containers, CRLF files, non-English content, and at least one book-length Markdown document to test the large-document claims on real data.
5. **Revisit the default window size** with real-world measurements: 64 Ki characters versus about 16 Ki, trading memory against speed.
6. **Keep the evaluation runnable:** promote the temporary evaluation script into the repository (for example `eval/scripts/`) so it can be rerun against this corpus after parser changes.

## Reproducing this evaluation

`make eval-markdown` runs [`eval/scripts/evaluate_markdown.py`](../scripts/evaluate_markdown.py) over the eight corpus documents. For each one it:
- checks that the stored file exists and matches the SHA-256 in the manifest;
- parses it with `MarkdownParser` using the default configuration;
- validates the canonical hierarchy: unique IDs, parents before children, valid parent references, consecutive `order`, depth consistent with the parent;
- compares heading levels, titles, line ranges and order with the whole-document reference parse;
- compares per-document metrics and a structural fingerprint with [`markdown-m1-baseline.json`](markdown-m1-baseline.json).

The fingerprint is a SHA-256 over each section's ID, parent ID, order, level, depth, title and line span, serialised deterministically. Timings aren't included.

The command exits non-zero on any difference. The baseline is only rewritten by an explicit `--update-baseline`, and only after every other check passes.

## Appendix: YADA's own documents

#### `docs/decisions/0001-canonical-document-representation.md`

7 sections, 0 diagnostics.

```text
ID          Parent   Lvl Dep Lines      Title
s1          -        1   1   1-1        0001. Canonical document representation
  s1.1      s1       2   2   5-5        Context
  s1.2      s1       2   2   13-13      Decision
    s1.2.1  s1.2     3   3   42-42      Implementation status (as of 2026-11-09, updated after M1 / Step 2.3f)
  s1.3      s1       2   2   63-63      Alternatives considered
  s1.4      s1       2   2   74-74      Rationale
  s1.5      s1       2   2   81-81      Consequences
```

#### `docs/decisions/0002-source-identity-and-incremental-processing.md`

12 sections, 0 diagnostics.

```text
ID          Parent   Lvl Dep Lines      Title
s1          -        1   1   1-1        0002. Source identity and incremental processing
  s1.1      s1       2   2   5-5        Context
  s1.2      s1       2   2   9-9        Decision
    s1.2.1  s1.2     3   3   33-33      Implementation status (as of 2026-11-09, updated after M1 / Step 2.3f)
  s1.3      s1       2   2   46-46      Alternatives considered
  s1.4      s1       2   2   55-55      Rationale
  s1.5      s1       2   2   62-62      Consequences
  s1.6      s1       2   2   73-73      Amendment 2026-11-09: windowed Markdown parsing
    s1.6.1  s1.6     3   3   77-77      What we learned
    s1.6.2  s1.6     3   3   91-91      Decision (Markdown section extraction)
    s1.6.3  s1.6     3   3   101-101    Why
    s1.6.4  s1.6     3   3   107-107    Limitations
```

#### `docs/journal/2026-11-09.md`

15 sections, 0 diagnostics.

```text
ID          Parent   Lvl Dep Lines      Title
s1          -        1   1   1-1        2026-11-09 — Project kickoff
  s1.1      s1       2   2   3-3        Why YADA
  s1.2      s1       2   2   15-15      Agreed requirements
  s1.3      s1       2   2   33-33      Open design proposals (not yet agreed)
  s1.4      s1       2   2   46-46      Process
  s1.5      s1       2   2   50-50      Milestone: repository scaffolding (M1 / Step 1)
  s1.6      s1       2   2   62-62      Architecture agreed: section discovery (M1 / Step 2)
  s1.7      s1       2   2   80-80      Milestone: domain models (M1 / Step 2.1)
  s1.8      s1       2   2   103-103    Developer workflow
  s1.9      s1       2   2   107-107    Milestone: SectionBuilder (M1 / Step 2.2)
  s1.10     s1       2   2   134-134    Spike: Markdown parsing with markdown-it-py (M1 / Step 2.3a)
  s1.11     s1       2   2   171-171    Spike: incremental Markdown parsing (M1 / Step 2.3b)
  s1.12     s1       2   2   224-224    Step 2.3d: Diagnostics and Error Hierarchy
  s1.13     s1       2   2   241-241    Step 2.3e: Incremental Markdown Windowing
  s1.14     s1       2   2   289-289    Step 2.3f: First End-to-End Markdown Parser
```
