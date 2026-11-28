# Tool review 6: search_sections

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

`find_section` is replaced by `search_sections`. It is the first tool of the section entity, with `read_section` and
`navigate_section`.

## Decisions

- **Name:** `search_sections`.
- **No position lookup.** `list_sections` numbers sections by outline position; `list_sections` with `limit` 1 and
  `part` N reaches position N.
- **Scope:** optional, a `D#` or `H#` key. Without it, the whole collection is searched.
- **Matching:** unchanged. A heading matches when it contains the query, ignoring case and runs of whitespace.
- **Pagination:** `limit` and `part`. `limit` defaults to 20, with a maximum of 100. Both are Settings
  (`agent_sections_found`, `agent_sections_found_max`). Above the maximum is taken as the maximum. The fixed limit of
  40 matches, and the instruction to give more of the heading, are gone.
- **Headings are never shortened.** Section paths in every tool show headings whole; the cut at 80 characters is
  gone.

## Definition

**Name:** `search_sections`

**Description:** Searches section headings for the text given, in the collection, a document or a section's
subsections.

**Usage:** to find a section by its title (a chapter, part or named section) when you know some of its heading's
words.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `query` | string | yes | — | not empty | Text the heading contains (case and spacing ignored). |
| `scope` | string | no | the whole collection | a `D#` or `H#` key shown in this session | A document, or a section with its subsections, to search instead. |
| `limit` | integer | no | 20 | ≥ 1; above the maximum (100) is taken as the maximum | Sections per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the results. |

**Behaviour:** matches come in outline order, each document's in turn, in the collection's order. Pagination works
at any offset.

**Returns:**
- **A header:** the query and the scope; how many sections match in all; the part, how many it returns and their
  positions in the results; whether more follow.
- **Each section:** its document `[D#]` and section path `[H#]`, its key and whole heading, its position in its
  document's outline, and its pages.
- **The call for the next part,** when more follow.

**Examples:**

```
search_sections "squad" in [D1] bert.md: 1 section(s) in all; part 1: 1 returned (1-1); no more
[D1] bert.md > [H1] BERT > [H2] Results > [H3] SQuAD · position 3
```

```
search_sections "i": 2 section(s) in all; part 1: 2 returned (1-2); no more
[D1] bert.md > [H1] BERT > [H2] Limits · position 4
[D2] privacy.md > [H3] Privacy Act · position 1
```

No match, or a part past the end, states the facts only:

```
search_sections "nothing" in [D1] bert.md: 0 section(s) in all; part 1: 0 returned; no more
search_sections "i": 2 section(s) in all; part 2: 0 returned; no more
```

Errors keep the common form `error: <what was wrong>`. For example:

```
error: 'query' must be a non-empty string
error: 'S1' is not a D# or H# key shown in this session
error: 'limit' must be a whole number from 1
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## Previous definition

### find_section

> Find a document's sections by heading text (case-insensitive, matching part of the heading) or by position in its
> outline (as list_sections numbers it). Returns their keys [H#], paths and pages.

Its parameters were `document` (required), and one of `heading` or `position`. It listed at most 40 matches, then
`(N more; give more of the heading to narrow it)`, with no paging.

```
find_section [D1] bert.md, heading containing "squad": 1 section(s)
3. [H3] SQuAD (in [H1] BERT > [H2] Results)
```
