# 0002. Source identity and incremental processing

**Status:** Accepted

## Context

YADA's answers must be grounded in, and traceable to, the original source documents. That needs a stable way to say *which* document a piece of evidence came from. Documents may be very large, may arrive from different places (local files now; cloud storage, URLs and uploads later), and may be processed in collections. The original source must stay immutable and independently accessible, and parsing must stay separate from storage.

## Decision

**Source identity**
- Source identity is the SHA-256 hash of the original bytes, written as `sha256:<64 lowercase hex digits>`.
- Identical bytes produce identical identities, regardless of filename or location.
- Source identity is distinct from ingestion-instance identity (a particular upload or processing run). Ingestion identity is not modelled yet.

**Source types**
- `LocalFileSource` is the first concrete source type. It records a resolved absolute path, a media type and the content identity.
- It never stores file contents, and it never parses, persists, modifies or fetches anything.
- Future source types may include cloud object storage, remote URLs and in-memory uploads. None are implemented.

**Incremental processing**
- Source hashing reads data in fixed-size chunks (1 MiB by default), never the whole file at once.
- Parsing should emit results incrementally where practical.
- Large documents must not require building the whole canonical document tree; see [0001](0001-canonical-document-representation.md).

**Responsibilities**
- Each parser processes one document. Coordinating collections of documents is a separate responsibility, which is not implemented yet.
- Parsing does not handle persistence.

**Accepted limitation**
- ~~The initial Markdown parser (`markdown-it-py`) may load the full source into memory before emitting records.~~ *Superseded for Markdown section extraction: see the [amendment below](#amendment-2026-11-09-windowed-markdown-parsing).*

### Implementation status (as of 2026-11-09, updated after M1 / Step 2.4e.2)

| Item | Status |
|---|---|
| `DocumentId` type and SHA-256 identity | Implemented |
| `LocalFileSource.from_path` with chunked hashing | Implemented |
| Windowed Markdown heading extraction and reference-definition collection (see amendment) | Implemented |
| Complete Markdown section-discovery adapter (`MarkdownParser`), with incremental canonical record emission | Implemented (supersedes the amendment's "extractor only" status note) |
| Source validation before any record is emitted, for Markdown: identity, strict UTF-8 with optional BOM, NUL rejection, buffer limits | Implemented |
| DOCX section discovery (`DocxParser`) with incremental canonical record emission; identity, package, style and complete document validation before any record | Implemented |
| DOCX two-pass decompression-budget check before emission (reader-lifetime budget, measured from Pass 1) | Implemented |
| Incremental record output for other formats (PDF) | Planned |
| Multi-document orchestration | Planned |
| Other source types; ingestion-instance identity | Not planned yet |

## Alternatives considered

- **Path- or filename-based identity.** It's unstable when files are moved or renamed, and it gives two IDs to the same content and one ID to changed content.
- **Random IDs (UUID) per source.** These are not deterministic: parsing the same bytes twice would give different identities, which breaks reproducibility.
- **Faster non-cryptographic hashes** (xxHash and similar). They're quicker, but collisions are realistic at scale and they're not well suited as long-lived identifiers. SHA-256 is in the standard library and widely recognised.
- **A generic `Source` holding a filesystem path.** Calling it generic would be misleading once non-filesystem sources exist.
- **Hashing by reading the whole file.** It's simpler, but memory grows with document size.
- **A streaming Markdown parser now.** It would mean writing or adopting a custom parser. Markdown files are rarely huge, and correct CommonMark handling matters more at this stage. *(Revisited in the [amendment below](#amendment-2026-11-09-windowed-markdown-parsing): measurements showed that whole-document parsing costs far more memory than expected, and windowed parsing avoids writing our own grammar.)*

## Rationale

- Content hashing gives a deterministic, location-independent identity that can be recomputed and checked against the original bytes, which supports verifiability.
- Keeping source identity separate from ingestion identity avoids mixing up "these bytes" with "this upload of these bytes".
- Chunked hashing keeps memory bounded regardless of file size.
- Single-document parsers with separate orchestration keep each parser simple and pure, and they don't rule out later concurrency (for example a process pool) or isolating failures per document.

## Consequences

- **Benefit:** the same content is recognised as the same document wherever it comes from, so duplicates are detected automatically.
- **Benefit:** hashing memory stays bounded by the chunk size.
- **Limitation:** freezing the `LocalFileSource` object does not make the file immutable. Its `document_id` reflects the bytes read at creation time, and the file can be changed or replaced later. The path is also resolved before the file is opened, so the identity can only describe what was read at that moment.
- **Limitation:** constructing a `LocalFileSource` directly (for example when loading saved data) does not re-check the hash against the file. Only `from_path` computes it.
- **Limitation:** streaming *output* does not guarantee bounded *memory*. Memory use depends on each format's parser: ~~the Markdown implementation loads the full input~~ Markdown is now parsed in windows with explicit buffer limits ([amendment below](#amendment-2026-11-09-windowed-markdown-parsing)); python-docx loads the whole DOCX XML tree; PDF libraries generally allow page-by-page processing. Each adapter's memory profile must be stated explicitly.
- **Limitation:** individual very large elements (for example huge tables) may need special handling; not decided yet.
- **Trade-off:** SHA-256 costs a full read of every source before parsing. We accept this because accuracy matters more than latency.
- **Trade-off:** every content change produces a new identity, so document versions have no built-in link to each other.

## Amendment 2026-11-09: windowed Markdown parsing

*Added after research Steps 2.3a–2.3c and implementation Step 2.3e. The original decision above stays as written; this amendment refines only its Markdown-specific parts.*

### What we learned
- `tracemalloc` measurements (Python allocations, not process memory) on one generated 8.5 MiB document:

  | Approach | Peak |
  |---|---|
  | Full `markdown-it-py` parse | about 444 MiB |
  | Block-only parse | about 43 MiB |

  So "load the whole document" costs far more memory than the source size.
- No maintained Python CommonMark library we evaluated offers incremental output:
  - markdown-it-py, marko and pyromark require the complete string;
  - mistletoe turns its input into a list immediately;
  - cmarkgfm accepts input in pieces, but its syntax tree is only available after `finish`.

### Decision (Markdown section extraction)
- Use `markdown-it-py` with the CommonMark preset, block-parsing only, over **windows** of lines consumed incrementally.
- Once a new top-level block starts, every earlier top-level block is final. So:
  - emit the headings from blocks that are complete;
  - **re-parse the final unresolved top-level block** together with more input;
  - never split a block.
- Explicit **character-based limits** apply to the read window, the size of any one top-level block or line, and the whole buffer (`2 ×` the block limit). Exceeding any of them raises `BufferLimitError`; nothing is ever silently truncated.
- **Reference definitions are collected separately**, in a first pass, so heading titles can resolve links whose definitions appear later in the document.
- Correctness is checked by **differential testing against whole-document parsing**.

### Why
- Whole-document parsing used substantial memory in our experiments.
- Existing libraries don't expose suitable incremental CommonMark parsing.
- Writing our own Markdown grammar would add needless correctness risk.
- Windowing is a practical compromise between correctness, memory and complexity. On the same 8.5 MiB document, the implementation peaked at about 0.70 MiB with a 65,536-character window, again measured with `tracemalloc`.

### Limitations
- A single unresolved top-level block (an unclosed fence, a huge list or blockquote) must be buffered whole, and may need substantial memory.
- Tokenisation can allocate much more memory than the buffered text: up to roughly 160 bytes per character for nested lists in our measurements.
- Collected reference-definition metadata grows with the number of definitions in the document.
- The buffer limits may reject unusually large but valid Markdown structures, explicitly.
- Differential testing gives evidence of correctness, not a formal proof: 20,000 generated documents plus fixtures, with 0 mismatches.
- Only the windowing extractor (`yada.features.parser.formats.markdown.windowing`) is implemented. The complete Markdown adapter (`LocalFileSource` integration, identity, UTF-8 and NUL validation, front-matter detection and diagnostics, title rendering, `SectionRecord` emission) is not.
