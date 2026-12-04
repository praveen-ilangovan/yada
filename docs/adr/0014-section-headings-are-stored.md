# ADR 0014: Section headings are stored

**Date:** 2026-12-04
**Status:** accepted. Agreed by Praveen (with Harvey and Donna) and Mike after tracing why reading a conversation parsed
whole documents; implemented.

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
- **Read, never reconstructed.** The outline is the section blocks (one query), and names are taken from the blocks in
  hand: a source's section path, activity, a turn's details (from the sections the coverage already holds: no lookup
  per section), `list_sections`, `search_sections` (a heading not known never matches) and `read_coverage`. None of
  them reads the source.
- **Documents parsed before this** are given headings once, by a one-off data migration: the schema migration
  (`e8a3c5f1b7d2`) adds the column empty, and an operational script, kept outside the repository, reads each
  document's source once and fills its unknown headings, each document's in one transaction, skipping (and reporting)
  a document whose source cannot be read. It is idempotent, and it is not a product capability: no command, API or
  maintenance surface. New documents get their headings when they are parsed.

## Measured (copy of the benchmark library, warm process)

| Path | Before | After |
|---|---|---|
| Conversation (War and Peace, 12 sources) | 1,563–1,615 ms | 14–24 ms |
| A turn's details | 1,685–1,943 ms; 514–542 SQL statements | 158–338 ms; 125–153 statements |
| A progress poll naming a section | 1,540–1,561 ms | 0–1 ms |
| `search_sections`, 9 documents | 3,047 ms | 23 ms |
| First search hit in War and Peace in a run | +1,527 ms | none |

What the details still read from the source is the cited blocks' text, for their excerpts (block text is not stored).
Every outline heading (1,684) and every readable conversation and turn's details were the same before and after.

## Consequences

- Reading a conversation, its progress and its sections' names no longer needs the document store: with a source
  missing, the conversation is returned with its sources described; only their text (excerpts) is marked unreadable.
- Parsing reads the stored source once more, for the headings (1.5 s for War and Peace, 4.7 s for the 9 benchmark
  documents), against a parse that runs layout detection on every page.
- A document whose source was missing when the existing libraries were filled keeps its headings unknown; restoring
  its source does not fill them, since the script is not part of YADA. Ingesting it again does.
- Not decided here: other metadata ingestion establishes and does not store (a document's page count is derived
  from its blocks' locations).
