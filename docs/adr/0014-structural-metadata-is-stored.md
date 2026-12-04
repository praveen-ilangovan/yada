# ADR 0014: Structural metadata is stored: section headings and page counts

**Date:** 2026-12-04
**Status:** accepted. Agreed by Praveen (with Harvey and Donna) and Mike after tracing why reading a conversation parsed
whole documents (section headings), and then why a document's page count was derived from its blocks (page counts);
implemented.

## Context

A section block recorded where its heading is in the source, never its text. Every place that named a section (a
source's section path in a conversation, activity such as "Read Results.", the sections of a turn's analysis details,
the agent's section listings and section search) built the document's whole outline (`NavigationService.outline`), and
the outline read every heading back from the stored source: for a PDF, the text of every page holding a heading.

That was measured on a copy of the benchmark library (War and Peace: 14,084 blocks, 391 sections, 394 pages read):

- **Conversation:** 1.56 s per read, 98% of it the outline, to name 3 sections.
- **Details:** 1.7–1.9 s per read, about 85% of it the outline, and one lookup per top-level section (385).
- **Progress:** every poll whose new activity named a section or a passage paid it again (1.5 s), since each read
  builds a new toolbox.
- **Agent:** the first search hit in a document per run, and `search_sections` across the collection (3 s for 9
  documents).

It also made reading a conversation depend on the document store: with a stored source missing, the conversation
failed (500) only because a section's name could not be read ([known issues](../known-issues.md), now resolved).

The parser had established every heading at ingestion, when it made the section blocks: the reads reconstructed it.

A document's **page count** was not stored either. It was derived on every use (`read_document_info`, the page bounds
of `read_page` and `read_document`) from its blocks, as the last page any block is on, reading all of them (14,084 for
War and Peace: 130–230 ms a use). That is also **wrong for trailing pages without blocks**: the 9/11 Commission
Report has 585 pages, its last one with no text or images (only drawings), so it was given 584, and the agent was
refused page 585, which the document viewer (counting the PDF's pages) shows. The PDF parser counts every page when it
parses; the count was dropped.

## Decision

- **A section's heading is canonical structural metadata of the document**, stored with its block
  (`blocks.heading`), as its type, parent, position and source location are. **This is not a decision to store block
  content**: a block's content is read from the source when it is needed, as before. The other stored projection is
  an FEU's text (`units`), for retrieval.
- **What it holds.** The heading's text as projected from the source (`TextProjector.project`, as an FEU's text is),
  unflattened: whitespace is made one line only where it is shown.
  - `""`: a section whose heading is empty (shown as "(untitled)").
  - `NULL`: the heading is **not known**: a document parsed before headings were stored whose source could not be
    read since. Shown as **"(heading unavailable)"** where a name must be shown, and `null` where the API gives a
    heading (a turn's details), never as an empty heading.
  - The database guarantees that only section blocks have one (`heading IS NULL OR type = 'section'`).
- **Established when the document is parsed** (`DocumentService.parse`): after the parser gives the block tree, the
  sections' headings are read back from the stored source with the format's content reader and projector, and stored
  with the blocks in the same transaction (all or nothing, as before). A heading that cannot be read back fails the
  parse; unit generation, which projects every heading, would fail on the same document. The parsers are unchanged: the
  projection stays the one definition of a heading's text.
- **A document's page count** is document metadata, stored with it (`documents.page_count`): how many pages the
  source has, as its parser counts them, every page included (blank ones, and ones without content, such as a page of
  drawings only). It is the format's own pagination: `NULL` for a format without intrinsic pages (Markdown; DOCX,
  whose pages depend on how it is rendered). It is stored with the blocks when the document is parsed, in the same
  transaction, from the parser's result (`ParsedDocument.pages`); the database guarantees it is not negative. Page
  bounds and counts are read from it, never derived from the blocks: a page without blocks is a page all the same,
  read as having nothing on it.
- **Read, never reconstructed.** The outline is the section blocks (one query), and names are taken from the blocks in
  hand: a source's section path, activity, a turn's details (from the sections the coverage already holds: no lookup
  per section), `list_sections`, `search_sections` (a heading not known never matches) and `read_coverage`. None of
  them reads the source.
- **Documents parsed before this** are given headings and page counts once, by a one-off data migration: the schema
  migrations (`e8a3c5f1b7d2`, `a6d2f9c4e1b8`) add the columns empty, and an operational script, kept outside the
  repository, reads each document's source once and fills its unknown headings and, for a PDF, its page count (the
  PDF's own, as the parser counts it), each document's in one transaction, skipping (and reporting) a document whose
  source cannot be read. It is idempotent, and it is not a product capability: no command, API or maintenance
  surface. New documents get both when they are parsed.

## Measured (copy of the benchmark library, warm process)

| Path | Before | After |
|---|---|---|
| Conversation (War and Peace, 12 sources) | 1,563–1,615 ms | 14–24 ms |
| A turn's details | 1,685–1,943 ms; 514–542 SQL statements | 158–338 ms; 125–153 statements |
| A progress poll naming a section | 1,540–1,561 ms | 0–1 ms |
| `search_sections`, 9 documents | 3,047 ms | 23 ms |
| First search hit in War and Peace in a run | +1,527 ms | none |

What the details then still read from the source was the cited blocks' text, for their excerpts (block text is not
stored); the excerpts were dropped later the same day (ADR 0013), and the details read nothing from the source.
Every outline heading (1,684) and every readable conversation and turn's details were the same before and after.

## Consequences

- Reading a conversation, its progress and its sections' names no longer needs the document store: with a source
  missing, the conversation and a turn's details are returned with their sources described, as they would be with it.
- Parsing reads the stored source once more, for the headings (1.5 s for War and Peace, 4.7 s for the 9 benchmark
  documents), against a parse that runs layout detection on every page.
- A document whose source was missing when the existing libraries were filled keeps its headings and page count
  unknown; restoring its source does not fill them, since the script is not part of YADA. Ingesting it again does. A
  PDF whose page count is unknown is treated as one without pages.
- A page count makes `read_document_info` read no blocks, and page reads check their bounds without reading them all.
- This is not a decision to store whatever ingestion establishes: each piece of metadata is decided on its own.

## Addendum (2026-12-04): PDF block regions

**Context.** Evidence is highlighted at block level (T6). A Markdown block's stored lines and a DOCX block's stored
paragraphs are enough to find it in what the viewer renders. A PDF block's stored location is not: its fragments are
character ranges of PyMuPDF's text blocks, which PDF.js, the viewer, does not have, and an image or chart without text
has only its page. The parser does establish where every block is on its page, as boxes in the canonical tree
(`CanonicalPart.bbox`, `CanonicalNode.bbox`), and discarded them when writing locations.

**Decision.** Parsing keeps those boxes in each PDF block's `source_location`, as `regions`: a list of
`[page, x0, y0, x1, y1]`. Nothing is computed for them: they are boxes the parser already has, as it has them.

- A section, a body block or a table of contents: one region per text part, in the order of `fragments`, from
  `CanonicalPart.bbox` (a section's parts are its heading's, so its regions are its heading alone).
- A table, an image or a chart: one region, its extent as reconciliation has it, kept on the canonical node
  (`CanonicalNode.extent`): a composite's box (its regions and text, its caption included), or a tagged block's layout
  region (a text-less visual's box is its region). Not `CanonicalNode.bbox`, which for a block with text is the union
  of its text parts (a captioned figure's would be its caption alone) and which places and orders blocks; that role is
  unchanged.
- Furniture is not in the tree, and has none.

**Coordinate system.** PyMuPDF's text extraction space, which the stored fragments already refer to:

- PDF points (1/72 inch), as the parser has them (most rounded to two decimal places by reconciliation);
- the page as it is before any rotation: a page's `/Rotate` is not applied, so a viewer turns the regions with the
  page;
- the origin at the top left of the page's CropBox (its visible area), x to the right and y down. A viewer converts
  to PDF user space with the CropBox, which it reads from the file (x + CropBox x0, CropBox y1 − y), so no page size
  or rotation is stored;
- `page` counts from 0, as `start_page` does.

Regions stay valid when PyMuPDF changes; fragments do not (they are read back only with the versions recorded).
Existing documents have no regions until they are filled (T6.6).

**Verified** with drawn fixtures parsed by the whole pipeline: text parts, a section's heading alone, two columns
(a region each), pages rotated 90° and 270° (unrotated boxes), an offset CropBox (origin at its top left), an image
without text (its layout region), an image with its caption (the composite's box) and a table (its layout region).
Shown in the evidence viewer (T6.5): the same rotated and cropped pages (tests/fixtures/pdf-regions, its regions
checked against PDF.js's own viewports), and a paragraph, a heading, an image with its caption, a table and a chart in
a corpus paper (eval/corpus/pdf, document-001). **Not verified:** charts beyond that one (no fixture triggers the
chart label), vertical text, `UserUnit`, a CropBox extending beyond the MediaBox (PDF.js clips it to the MediaBox;
PyMuPDF's space may then differ).
