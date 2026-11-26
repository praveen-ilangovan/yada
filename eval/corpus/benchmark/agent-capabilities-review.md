# Review of the agent's tools and YADA's navigation capabilities (2026-11-25)

**Diagnosis only:** what exists today and its limits; no proposals. "The agent" means what the model can do through
its three tools; "YADA" means what the services provide, whether or not the agent can reach it.

The agent has three tools (`agent/toolbox.py`): `search_passages(query, limit)`, `read_section(ref, part)`,
`outline_document(document)`. They name things by session keys: `D#` documents, `H#` sections, `S#` passages.

## 1. Discovery through semantic search

**The agent can:** search the session's collection with a natural-language query and get the top 1-5 FEUs (passages
of up to about 512 tokens, about 2,000 characters), each with its document, section path, pages and similarity
score. Retrieval is exact cosine over the stored vectors (`RetrievalService`), scoped to the whole collection;
documents without comparable vectors are reported as not searched.

**Limitations:**
- **At most 5 results per search** (the service allows up to 100). The agent asked for 10 three times in run-001 and
  was refused.
- **No scope narrower than the collection.** The agent cannot search within a document or section; a `document`
  argument the model passed in every R4 search was silently ignored (unknown arguments are not rejected).
- **Ranking follows the query's wording.** Passages that mention the query's words outrank those about its subject
  (W3's recollection of the Austerlitz sky over the battle scene, which never names the battle).
- **Heading-only FEUs compete with content.** A section's heading is an FEU of its own when it has no content to
  pack with (for example the Federalist's empty "FEDERALIST 78" sections); such two-word units ranked in 25 of
  X3's 30 results.
- **Numbers and exact names barely discriminate:** "FEDERALIST 7, 74, 78, 79" scored almost alike.
- **Only text that is embedded is searchable:** section headings and body blocks. Tables, images, charts, code,
  contents and furniture are not embedded, so their content cannot be found by search.
- **Each search is independent:** no deduplication across searches, no exclusion of passages already seen.

## 2. Locating through exact references or text

**The agent can:** use keys it has been shown (`H#`, `S#`, `D#`) to read or outline. Nothing else is exact.

**YADA has, not exposed:** `NavigationService.blocks_on_page(document, page)` (PDF documents), and the outline's
headings (which the agent sees only as a listing).

**Limitations:**
- **No exact-text or lexical search** anywhere in YADA (neither a tool nor a service): a citation string ("The
  Federalist No. 78"), a quotation, a name or a term cannot be looked up.
- **No lookup of a section by its heading** ("FEDERALIST 78", "Chapter V", "Book Six"): the agent must find its key
  in an outline or a search result.
- **No lookup by page**, although YADA can list a PDF page's blocks.
- **No lookup by position** (the Nth chapter, the last section).

## 3. Navigation through document and section structure

**The agent can:** list a document's section tree with `outline_document`: headings with their `H#` keys and pages,
nested by level.

**YADA has, not exposed** (`NavigationService`): a block's parent and ancestors, children, previous and next siblings,
next and previous block in reading order, the block after a section, top-level blocks, and the location of an FEU
(its blocks and section path).

**Limitations:**
- **The outline is capped at 120 sections, with no way to see the rest** (no paging, no outline of one section). The
  Federalist's outline (200 sections) stopped before essay 78; War and Peace has 391 sections.
- **The outline is whole-document only:** the agent cannot ask for one section's subsections.
- **No movement from a passage or section:** not to its parent, its siblings, the previous or next section or chapter.
- **The structure the agent sees is the parse's, flaws included:** War and Peace's books and chapters are at one level
  (385 top-level sections; 17 named "Chapter III"), so a chapter's book is not shown; each Federalist essay is three
  sibling sections (an empty heading, the body under its subtitle, a signature).

## 4. Reading in context

**The agent can:** read a section, with its subsections, in reading order, in parts of 6,000 characters, continuing
part by part (`read_section`); every block shown becomes a citable `S#` passage, with its type and pages. Given a
passage (`S#`), it reads that passage's enclosing section.

**YADA has, not exposed:** reading any block (not just a section) and resuming from any position (`ReadingService`),
the source form of content (Markdown, DOCX XML), and moving to neighbouring blocks.

**Limitations:**
- **Reading from a passage starts at the beginning of its section, not at the passage.** In a long section the passage
  may be several parts in; the agent must read through to reach it.
- **No neighbouring content:** the agent cannot read the blocks just before or after a passage, or across a section
  boundary (an objection's answer in the next passage, the next chapter of a story).
- **No partial reads within a section's parts:** parts are sequential; part N needs parts 1 to N-1 read first.
- **Sections with no content of their own read as a heading alone** (Federalist "FEDERALIST 78"; War and Peace's
  books, whose chapters are not their children): the read says "(end of H#)" with no hint where the content is.
- **Size is fixed** (6,000 characters a part); M4's reads ended before the pages it needed.

## 5. Tracking evidence and investigation coverage

**YADA tracks** (`agent/events.py`, `agent/refs.py`, sessions): every tool call and result, before and after it runs
(the event log, durable and replayable); every document, section and passage shown, with its key, blocks, unit and
pages (the reference registry); reading cursors; the model's responses and token usage; and, at the end, the final
answer's findings with their citations, validated against the registry. Across turns, earlier findings and recent
answers are given to the model as memory.

**Limitations:**
- **The model is told nothing about coverage:** which documents, sections or pages it has examined, how much of a
  section it has read, or what it has not looked at. The registry knows which blocks were shown; it is not used for
  this.
- **No distinction between seen in a search result and read in context:** both create passage keys.
- **No intermediate findings or notes.** Findings exist only in the final answer; nothing records what the model has
  established, or still has to establish, during the investigation.
- **What the model sees shrinks; what is kept is not evidence.** Under context pressure older tool results are
  replaced by one-line stubs (keys kept); only the latest model message keeps its reasoning (U4). The log retains
  everything, but nothing selects what should be retained as evidence for the final answer.
- **Citations are validated for existence, not support** (known limitation).
- **No notion of completion:** the agent decides alone when it has investigated enough (W3 drafted after four
  searches, noting it lacked evidence).

## Summary

| Capability | Agent today | In YADA, not exposed | Main limits |
|---|---|---|---|
| Semantic discovery | top 1-5 FEUs, collection-wide | up to 100 results | wording-driven ranking; heading-only units; no scope; non-text not searchable |
| Exact location | keys already shown | page lookup | no text, name, citation, heading or position lookup |
| Structure | whole-document outline (120 cap) | parent, children, siblings, next/previous, locate FEU | no paging or subtree outline; no movement; parse flaws visible |
| Reading in context | section from its start, 6,000-character parts | any block, any position, source form, neighbours | not from a passage; no neighbours; empty sections |
| Evidence and coverage | full log and key registry (not shown to the model) | (all internal) | no coverage, no notes, no retained evidence; existence-only validation |
