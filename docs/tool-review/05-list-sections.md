# Tool review 5: list_sections

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

`outline_document` is renamed `list_sections`. It belongs to the document entity.

## Decisions

- **Name:** `list_sections`.
- **Scope:** one required `scope`, a `D#` or an `H#` key, as `search_collection` takes. It replaces `document` and
  `section`.
- **Pagination:** `limit` and `part`, as `list_documents` and `search_collection` have. `limit` defaults to 120, with
  a maximum of 240. Both are Settings (`agent_sections_listed`, `agent_sections_listed_max`). Above the maximum is
  taken as the maximum.
- **Positions:** each section keeps its position in the document's outline, also in a section's subtree.
  `search_sections` shows the same positions (review 6).
- **A part past the end** gives zero results, not an error.
- **Headings are shown whole.** Since review 6, section paths in every tool show them whole too.

## Definition

**Name:** `list_sections`

**Description:** Lists a document's sections, or a section's subsections, as a numbered tree.

**Usage:** to see how a document is organised and get its sections' keys, to read or search one of them.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `scope` | string | yes | — | a `D#` or `H#` key shown in this session | A document, or a section with its subsections. |
| `limit` | integer | no | 120 | ≥ 1; above the maximum (240) is taken as the maximum | Sections per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the list. |

**Returns:**
- **A header:** the scope; how many sections there are in all; the part, how many it returns and their positions in
  the list; whether more follow.
- **Each section,** one per line, indented by depth: its position in the document's outline, its key `[H#]`, its
  whole heading and its pages.
- **The call for the next part,** when more follow.

**Examples:**

```
list_sections [D1] bert.md: 4 section(s) in all; part 1: 2 returned (1-2); more follow
1. [H1] BERT
  2. [H2] Results
(more: list_sections with the same arguments and part 2)
```

```
list_sections [D1] bert.md: 4 section(s) in all; part 2: 2 returned (3-4); no more
    3. [H3] SQuAD
  4. [H4] Limits
```

A section's subtree keeps the outline's positions:

```
list_sections [H2] Results: 2 section(s) in all; part 1: 2 returned (1-2); no more
2. [H2] Results
  3. [H3] SQuAD
```

No sections, or a part past the end, state the facts only:

```
list_sections [D4] plain.md: 0 section(s) in all; part 1: 0 returned; no more
list_sections [D1] bert.md: 4 section(s) in all; part 9: 0 returned; no more
```

Errors keep the common form `error: <what was wrong>`. For example:

```
error: 'S1' is not a D# or H# key shown in this session
error: 'limit' must be a whole number from 1
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## Other tools

`find_section`'s description said its positions were those `list_sections` numbers. `search_sections` replaced it
in review 6.

## Previous definition

### outline_document

> List a document's sections [H#] as a numbered tree (every section, in parts), or one section's subsections. Numbers
> are positions, usable with find_section.

Its parameters were `document` (required), `section` (optional, its subtree) and `part`. Each part held
`agent_outline_sections` (120) sections, with no `limit`. A part past the end was an error. Headings were cut at 80
characters.

```
outline_document [D1] bert.md: 4 section(s), part 1
1. [H1] BERT
  2. [H2] Results
(more: outline_document document "D1" part 2)
```
