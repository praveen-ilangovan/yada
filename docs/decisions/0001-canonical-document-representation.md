# 0001. Canonical document representation

**Status:** Accepted

## Context

YADA must parse documents in several formats (Markdown first, then PDF and DOCX) into one format-independent representation. Downstream features such as grounded question answering, summarisation and narrative analysis depend on it. Three things shape it:

- Documents have logical structure (parts, chapters, sections, nested subsections), and a logical element may span physical pages.
- Some documents run to thousands of pages, so we can't assume the whole document tree fits comfortably in memory.
- Every claim should eventually be traceable to source evidence, and evidence looks different in each format: line ranges in Markdown, pages and bounding boxes in PDF, structural positions in DOCX.

## Decision

**Logical model**
- A document logically contains an ordered sequence of sections and content elements. A document may contain content directly, without a section.
- A section is a recursively nestable structural container with no maximum depth.
- There is no separate `Chapter` type. Chapters, parts, appendices and subsections are all sections.
- Sections own their titles. Headings are not duplicated as paragraph elements.
- Original reading order is preserved.

**Parser output**
- Parsers output a flat, ordered stream of records, not a nested tree. Each record carries a parent reference, and the logical hierarchy can be rebuilt downstream when needed.
- In the stream, parents come before their children. There are no "section ended" records: a section ends where the next section at the same or a shallower position starts, or at the end of the document.
- Each section record keeps two separate values: `level`, the heading level the source declares, and `depth`, its actual depth in the rebuilt hierarchy (top level = 1).
- Skipped heading levels don't create artificial sections. `# A` followed by `### B` makes `B` a direct child of `A`, with `level = 3` and `depth = 2`.

**Section IDs**
- Section IDs are deterministic, document-scoped position paths: `s1`, `s1.2`, `s2.1.3`, with positions starting at 1.
- IDs never depend on titles.
- The same source, parser version and configuration produce the same IDs.
- IDs are not guaranteed to stay the same when the source is edited or the parser changes.
- A globally unique reference is the pair `(document_id, id)`.

**Provenance**
- Source locations are format-specific. Each format has its own span type, tagged with a literal `kind`, and the domain defines `SourceSpan` as a discriminated union of them. There is no universal locator full of optional fields.
- Markdown spans use 1-based line numbers with an inclusive range at both ends.

**Dependency direction**
- The canonical models live in `yada.domain`. Format adapters (`yada.features.parser.formats.*`) depend on the domain, and the domain never depends on parser or adapter code.

### Implementation status (as of 2026-11-09, updated after M1 / Step 2.4e.2)

| Item | Status |
|---|---|
| `SectionRecord` with `kind` (`"section"`), `document_id`, `id`, `parent_id`, `order`, `level`, `depth`, `title`, `span` | Implemented |
| Record-level invariants: ID format; `parent_id` and `depth` consistent with the ID; `level >= 1` with no upper bound; empty titles allowed | Implemented |
| `MarkdownSpan`, `DocxSpan` and the `SourceSpan` discriminated union (two variants) | Implemented |
| Test enforcing that the domain doesn't import parser code | Implemented |
| `SectionBuilder` (`yada.features.parser.sections`): hierarchy construction, ordering, position-path ID assignment | Implemented |
| Incremental emission of `SectionRecord`s from heading observations, one per call | Implemented |
| Stream-level invariants (parents before children, `order` 0, 1, 2…, IDs never reused) | Implemented, enforced by `SectionBuilder` |
| `Diagnostic` record (recoverable conditions; fatal failures are exceptions) | Implemented |
| `ParseRecord` union of `SectionRecord \| Diagnostic`, discriminated by `kind` | Implemented |
| Incremental parser output stream of `ParseRecord`s (`MarkdownParser.parse`, `DocxParser.parse`) | Implemented for Markdown and DOCX |
| Shared parser protocol for multiple formats | Planned |
| Markdown windowed heading extractor (raw headings and reference definitions, no canonical records) | Implemented |
| `MarkdownParser`: canonical `SectionRecord` emission from Markdown sources | Implemented |
| `Diagnostic` emission: Markdown front-matter ambiguity (`markdown.front_matter.shadowed_headings`) | Implemented |
| `DocxParser`: canonical `SectionRecord` and `Diagnostic` emission from DOCX sources (`DocxSpan` provenance) | Implemented |
| PDF adapter | Planned |
| Paragraph, table and image records; document-tree reconstruction | Planned |

## Alternatives considered

- **Nested in-memory tree as the parser output** (`Document.children` → `Section.children` → …). It's natural to consume, but it requires the whole document in memory before anything can be used. It also doesn't fit incremental processing of very large documents.
- **A separate `Chapter` type.** "Chapter" is a matter of meaning and convention, not structure. A distinct type would force a classification decision during parsing that the source often doesn't support, for example parts versus chapters versus appendices.
- **Headings as paragraph elements alongside the section.** This duplicates content and makes it unclear which element evidence should cite.
- **Paired start/end events for sections.** An end event is redundant when every record carries a parent reference, and it adds stream-nesting rules that consumers would have to check.
- **Title-based or content-hashed section IDs.** Titles repeat ("Notes", "Introduction"), and slug-style IDs need extra rules for collisions. Hashed IDs can't be read or debugged by eye, and the parent relationship isn't visible from the ID.
- **Normalising levels by inventing intermediate sections** when a level is skipped. That invents structure the source doesn't contain.
- **A universal locator** (`page`, `bbox`, `line`, `xpath`… all optional). It's weakly typed, invalid combinations are valid by construction, and consumers can't tell which fields apply.
- **Span types defined in adapter packages.** This would make the domain depend on adapters, reversing the dependency direction.

## Rationale

- A flat stream with parent references keeps output incremental. A consumer can process, persist or index records as they arrive, and still rebuild the tree when it needs one.
- Position-path IDs are deterministic without depending on titles. They are readable, and the parent can be checked from the ID, so `SectionRecord` can validate `parent_id` and `depth` on its own.
- Keeping `level` and `depth` separate preserves what the source declared while describing the actual hierarchy honestly.
- A discriminated union of format-specific spans keeps provenance precise and type-safe, with the domain owning every type it references.

## Consequences

- **Benefit:** consumers can work incrementally, and the tree is an optional view rather than a requirement.
- **Benefit:** many invariants are checked per record, so a malformed record fails at construction time.
- **Limitation:** stream-level invariants can't be checked on a single record. They depend on the emitter (the planned builder) and on its tests.
- **Limitation:** IDs change when sections are inserted or reordered in the source, so they are not suitable as identifiers across document versions. If we need that, it will be a separate decision.
- **Limitation:** consumers that want a tree must assemble one themselves. We may provide a helper later.
- **Trade-off:** each new format adds a span type to the domain. That's a small, deliberate edit, not a plugin mechanism.
- **Trade-off:** the strict, frozen Pydantic models reject silently converted values (`"1"` becoming `1`), so adapters must build span objects explicitly.
