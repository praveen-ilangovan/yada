# Tool review 7: read_section

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

**Amended 2026-12-16** (Workstream A, `docs/investigator-interface-plan.md`): Unchanged in behaviour; FEU references are kept (an FEU's section is read).

`read_section` keeps its name. It belongs to the section entity. It follows `read_document`'s reading parameters,
pagination, limits and response conventions (review 4).

## Decisions

- **Parameter:** `section` (formerly `ref`).
- **Resolution, unchanged:** an `H#` is read from its heading. An `S#` selects the section that contains it, which is
  read from its heading.
- **Shared with `read_document`:** `part`, `chars` and `mode`; `chars`' default and maximum are Settings
  (`agent_read_chars`, `agent_read_chars_max`), and above the maximum is taken as the maximum. Pagination is
  sequential and cursor-based, with no total part count.
- **Responses as `read_document`'s:** the header says whether more follow; a part that begins below the section's top
  level says where; the next part is asked for with the same arguments; there is no "end of" line. Blocks are
  indented from the part's shallowest block.
- **Facts, without suggestions:** a section with nothing beyond its heading says so; an `S#` outside every section is
  refused, saying so.

## Differences from read_document

- **Extent:** `read_section` stops at the section's end, subsections included. `read_document` goes on to the
  document's end.
- **An `S#`:** selects the section containing it; `read_document` starts at it. An `S#` outside every section is an
  error here.
- **No `page` and no `before`.**

## Definition

**Name:** `read_section`

**Description:** Reads a section with its subsections, in order, a part at a time. Given an FEU or block, it reads the
section that contains it.

**Usage:** to read one section completely, such as a chapter or part found by a search or a list.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `section` | string | yes | — | an `H#` key, or an `S#` key inside a section, shown in this session | The section to read, or an FEU or block whose section to read. |
| `part` | integer | no | 1 | ≥ 1; parts are read in order | Which part of the read. |
| `chars` | integer | no | 6000 | ≥ 1; above the maximum (24000) is taken as the maximum | How many characters this part may hold. |
| `mode` | string | no | `text` | `text` or `source` | Readable text, or each block's stored source. |

**Returns:**
- **A header:** the section and its document, the `S#` it was reached from (if any), the part, and whether more
  follow.
- **Where the part begins:** the section path from the section read, when the part begins below its top level.
- **Each block in reading order:** a section as its heading `[H#]`; any other block as `[S#]` with its type, pages
  and content. A block shown in part says which characters.
- **The call for the next part,** when more follow.

**Examples:**

```
read_section [H2] Results ([D1] bert.md), part 1; more follow
[H2] Results
  [S1] body
BERT results on GLUE are strong.
  [H3] SQuAD
(more: read_section with the same arguments and part 2)
```

```
read_section [H2] Results ([D1] bert.md), part 2; more follow
(in [H2] Results > [H3] SQuAD)
[S2] body
On SQuAD, BERT answers questions well.
(more: read_section with the same arguments and part 3)
```

```
read_section [H1] Privacy Act ([D2] privacy.md), the section of [S1], part 1; no more
[H1] Privacy Act
  [S1] body
The privacy principles. Privacy of personal information.
```

```
read_section [H5] ESSAY 1 ([D3] essays.md), part 1; no more
[H5] ESSAY 1
(nothing beyond its heading)
```

Errors keep the common form `error: <what was wrong>`. For example:

```
error: S1 is not in any section
error: read part 1 first (or the read has no part 2)
error: 'D1' is not a H# or S# key shown in this session
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## Previous definition

> Read a section [H#] with its subsections, or the section around a passage [S#], in document order. A long read
> comes in parts: part 1 first, then part 2 and so on, as the result says. Every block shown gets a passage key [S#]
> you can cite.

Its parameters were `ref`, `part`, `chars` and `mode`. It ended with `(more: read_section ref "H2" part 2)` or
`(end of H2)`. A section with only a heading ended with a suggestion to navigate to the next section or read on with
`read_document`, and an `S#` outside every section was refused with a suggestion to read on.
