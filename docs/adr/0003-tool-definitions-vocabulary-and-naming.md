# ADR 0003: Tool definition contract, common vocabulary and naming

**Date:** 2026-11-28
**Status:** accepted; applied to every tool, one at a time (`docs/tool-review/`, reviews 1 to 15)

## Context

A review of the investigator's tools for AL-10 found several problems with how they are defined:

- Descriptions say what a tool does, but not when it is useful.
- Argument names, paging and size parameters differ from tool to tool.
- One concept goes by several terms: "passage", "coverage" and "glimpsed" each mean different things in different
  places.
- Three overlapping tools exist for looking back at an investigation, described in two different vocabularies.

## Decisions

### Tool definition contract

**Every tool defines:**
- **Name**
- **Description:** what it does.
- **Usage:** when it is useful.
- **Parameters**
- **Returns:** what it provides.

**Every parameter defines:**
- name;
- type;
- description;
- whether it is required or optional;
- its default, where applicable;
- its constraints, where applicable.

**Usage and Returns stay distinct parts of the contract.** Providers accept only a name, a description and a parameter
schema. Where that is so, Usage and Returns are combined into the description, as labelled parts.

**Information is not duplicated** across the description, the usage and the parameter definitions. Each is kept
concise.

**Tool responses are consistent,** including pagination and errors.

**Irrelevant optional parameters are ignored, not refused.** A recognised optional parameter that does not apply to
the operation or mode a call selects is ignored, and the call runs as without it: `search_collection`'s lexical-only
options with `method: semantic`; `navigate_document`'s `limit` and `part` with a direction other than `children`;
`read_coverage`'s `show` without a scope. The parameter's description says when it is ignored. Genuinely invalid
requests are still refused: an unknown parameter, a missing or malformed one, a value out of range, or parameters that
contradict each other (such as `read_document`'s `page` with an `H#` or `S#` start: two starting points). This applies
to the investigator's and the curator's tools alike.

**Pagination defaults and limits are configurable.** A tool's page size default and maximum, like any other size
limit a tool applies, are Settings: `agent_<name>` for the default and `agent_<name>_max` for the maximum. They reach
the toolbox through `ToolLimits`. The values agreed in a tool's review are the Settings defaults. Settings validates
`1 <= default <= maximum` and nothing more: a configurable limit has no hardcoded ceiling. A parameter whose default
is 0 (nothing, such as `read_document`'s `before`) has only a configurable maximum.

Settings is the single source of truth for tool limits: the services behind a tool set no limits of their own beyond
what is needed to be valid (at least 1). A request above the configured maximum is clamped to the maximum, not refused.
Pagination works at any offset. `search_collection` (`agent_search_results`), `list_documents`
(`agent_documents_listed`), `read_document` (`agent_read_chars`, `agent_read_before_max`), `read_section` and `read_page`
(`agent_read_chars`), `list_sections` (`agent_sections_listed`), `search_sections` (`agent_sections_found`),
`list_feus` (`agent_feus_listed`), `list_blocks` (`agent_blocks_listed`), `navigate_document`
(`agent_children_listed`), `read_coverage` (`agent_coverage_listed`), `list_notes` and `search_notes`
(`agent_notes_listed`), `list_events` (`agent_events_listed`), `search_events` (`agent_events_found`) and `read_event`
(`agent_read_chars`) follow this.

**Content is refused, never cut.** A size limit on what the investigator writes, such as a note's text
(`agent_note_chars_max`) or title (`agent_note_title_chars_max`), is a configurable maximum too, but content above it
is refused, not clamped: clamping would silently cut it.

**Previews have one length.** Wherever a tool shows a preview of a block's, a note's or an event's text, it is
`agent_preview_chars` characters long (120 by default), ending with "…" when cut.

**An unknown tool** is refused with the same error for the investigator and the curator: `error: there is no tool
'x'; the tools are: …`, every tool offered.

These are interface conventions. They do not require a new implementation abstraction.

### Common vocabulary

| Term | Meaning |
|---|---|
| Collection | A group of documents. |
| Document | An individual source document. |
| Section | A structural division within a document, which may contain subsections. |
| Block | A structural content unit. |
| FEU | A Fundamental Embedding Unit, used for retrieval: a unit of discovery made from one or more whole blocks, or part of one, of any type with text. It is not a block of the document: it is read (`read_document`, `read_section`), and navigation starts from blocks and sections. It is shown with its content type: Text (section headings and body), Table, Image or Code (amended 2026-12-16, Workstream A). |
| Event | An individual event in the session history. |
| Note | An entry in the investigation notebook. |
| Session | The entire conversation and investigation history. |
| Turn | The investigation of an individual user question. |
| Run | One execution of an investigation. |
| Content coverage | How much of each content block (every block but a section heading) has been presented to the model, whichever tool presented it, judged conservatively: covered (its complete content), partially covered (some), uncovered (none). Blocks whose type has no content that can be presented are reported apart, as unavailable. Kept for the turn and for the session. |

**Terminology rules:**
- "Passage" is no longer used: FEU or block, as appropriate.
- The `S#` keys are kept unchanged. They name an FEU or a block (ADR 0001).
- The investigator is told every key it can meet: `D#` documents, `H#` sections, `S#` FEUs or blocks, `N#` notes
  (and `E#` tool results).
- In what the investigator is told about its investigation, "turn" is used throughout, not "question".
- "Coverage" means content coverage only. "Read", "glimpsed" and retrieval coverage (FEUs returned) are no longer
  used. A search or listing still says how many of the FEUs it returns were not returned before in the turn.

### Naming

- Tool names are snake_case, in the form `verb_entity`.
- A tool is named after its operation and its target, not its implementation or method.
- The same concept has the same parameter name in every tool.

### Tool inventory (agreed targets)

| Existing | New |
|---|---|
| — (the document list in the system prompt) | `list_documents` |
| `search_passages`, `search_text` | `search_collection` |
| `document_info` | `read_document_info` |
| `outline_document` | `list_sections` |
| `find_section` | `search_sections` |
| `navigate` | `navigate_document` |
| `read_section` | `read_section` |
| `read_from` | `read_document` |
| `read_page` | `read_page` |
| `list_passages` | `list_feus` |
| `list_blocks` | `list_blocks` |
| `reading_coverage` | `read_coverage` |
| `search_notes`, `read_note`, `create_note`, `update_note`, `delete_note` | unchanged names |
| — | `list_notes` |
| `investigation_history`, `list_entries` | `list_events` |
| `read_result`, `read_entry` | `read_event` |
| `search_entries` | `search_events` |
| `submit_answer`, `submit_selection` | unchanged names (tool review 15) |

The investigator and the curator share the three event tools. ADR 0002 is amended accordingly (tool review 14).

### Process

- **One tool at a time.** The name, description, usage, parameters and response of each tool are reviewed and agreed
  before it is changed.
- **By entity.** Tools are reviewed grouped by the entity they act on: the collection (`list_documents`,
  `search_collection`), the document (`read_document_info`, `read_document`, `list_sections`, `navigate_document`,
  `read_page`, `list_feus`, `list_blocks`), then the section (`search_sections`, `read_section`), then the
  investigation (`read_coverage`, then the notes, then the events). `navigate_document` moves through a whole document's structure,
  from a document, a section or an FEU or block, so it belongs to the document. `read_coverage` reports on the
  investigation across the collection, a document or a section, so it belongs to none of them.
- **No bulk refactor.**
- **Where decisions are recorded.** Each tool's review is recorded in `docs/tool-review/`. Its decisions are recorded
  there as well.
