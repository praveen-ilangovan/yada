# Tool review 8: navigate_document

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

**Amended 2026-12-16** (Workstream A, `docs/investigator-interface-plan.md`): `start` takes a document, a section or a block. An FEU is a unit of discovery, not a block of the document: given one, the tool moves nowhere (a failed call) and lists the FEU's first source block with its key and preview, saying when the FEU starts part-way into it. The error "spans several blocks, so it has no children" no longer exists.

`navigate` is renamed `navigate_document`. It moves through a whole document's structure, so it belongs to the
document entity (proposed as `navigate_section`).

## Decisions

- **Name:** `navigate_document`.
- **Start:** `start` (formerly `ref`), a `D#`, `H#` or `S#` key. From a `D#`, only `children` (its top-level blocks).
- **Directions, explicit:** `parent`, `children`, `previous_sibling`, `next_sibling`, `previous_block`, `next_block`
  (formerly `previous`, `next`, `preceding`, `following`). `to` is described in the schema.
- **Pagination:** `limit` and `part`, for `children`; ignored for the other directions (ADR 0003). `limit` defaults to 120, with a maximum of 240. Both are Settings
  (`agent_children_listed`, `agent_children_listed_max`). Above the maximum is taken as the maximum. A part past the
  end gives zero results.
- **Previews in Settings:** `agent_preview_chars` (120), the same length in every tool that shows a preview:
  `navigate_document`, `list_blocks` and `search_notes` (since review 13, `list_notes` too; since review 14,
  `list_events` and `search_events`). `search_notes`' previews were 160 characters.
- **Responses:** the header has the list tools' shape; when nothing is reached, the reason is stated as a fact.
  There is no "(end of the list)" line, and errors carry no suggestions.

## Definition

**Name:** `navigate_document`

**Description:** Moves through a document's structure from a section, a block or a document: to its parent, its
children, its sibling before or after it, or the block before or after it in reading order. An FEU is a unit of
discovery, not a block of the document: it is not a start (given one, it moves nowhere and shows the FEU's first block
instead); read from it with read_document or read_section, and move from the blocks they show.

**Usage:** to see what surrounds a block or section, such as the section a block is in, a section's subsections and
content, or what comes next, without reading it all.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `start` | string | yes | — | an `H#`, `S#` or `D#` key shown in this session; a `D#` with `children` only | Where to move from. |
| `to` | string | yes | — | `parent`, `children`, `previous_sibling`, `next_sibling`, `previous_block`, `next_block` | Siblings are at the same level in the same parent; `previous_block` and `next_block` are the adjacent blocks in reading order, at any level. |
| `limit` | integer | no | 120 | ≥ 1; above the maximum (240) is taken as the maximum | Blocks per part, for `children`; ignored otherwise. |
| `part` | integer | no | 1 | ≥ 1 | Which part, for `children`; ignored otherwise. |

**Returns:**
- **A header:** where it moved from and in which direction; how many blocks there are in all, and why none when there
  are none; the part, how many it returns and their positions; whether more follow.
- **Each block:** a section as `[H#] section: heading` with its pages; any other block as `[S#] type · pages:
  preview`. A preview is recorded as presenting its block completely when it holds the block's whole text, partially
  otherwise (content coverage, review 12).
- **The call for the next part,** when more follow.

**Examples:**

```
navigate_document [H1] BERT to children: 3 block(s) in all; part 1: 3 returned (1-3); no more
[S1] body: BERT is pre-trained with masked tokens.
[H2] section: Results
[H4] section: Limits
```

```
navigate_document [H1] BERT to children: 3 block(s) in all; part 1: 1 returned (1-1); more follow
[S1] body: BERT is pre-trained with masked tokens.
(more: navigate_document with the same arguments and part 2)
```

Nothing to reach, or a part past the end, states the facts only:

```
navigate_document [H1] BERT to previous_sibling: 0 block(s) in all (it has no previous sibling); part 1: 0 returned; no more
navigate_document [S5] bert.md > Limits to next_block: 0 block(s) in all (it is at the end of the document); part 1: 0 returned; no more
```

The reasons for each direction: `parent`: it is at the top level; `children`: it has none; `previous_sibling` and
`next_sibling`: it has no previous (next) sibling; `previous_block`: it is at the start of the document;
`next_block`: it is at the end of the document.

Errors keep the common form `error: <what was wrong>`. For example:

```
error: from a document, only 'children' can be reached
error: 'to' must be one of parent, children, previous_sibling, next_sibling, previous_block, next_block
error: 'limit' must be a whole number from 1
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## Previous definition

### navigate

> Move through a document's structure from a section [H#], a passage [S#] or a document [D#]: to its parent, its
> children (subsections and content blocks, with previews), its previous or next sibling, or the block just before
> (preceding) or after (following) it in document order.

Its parameters were `ref`, `to` (without a description) and `part`. Children came in parts of
`agent_outline_sections` (120), with no `limit`; a part past the end was an error. Previews were cut at a fixed 120
characters.

```
navigate [H2] Results to children: 2 block(s), part 1
[S1] body: BERT results on GLUE are strong.
[H3] section: SQuAD
(end of the list)
navigate [H4] Limits to next: none (it has no such sibling)
```
