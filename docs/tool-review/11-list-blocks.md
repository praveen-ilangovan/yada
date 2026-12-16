# Tool review 11: list_blocks

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

**Amended 2026-12-16** (Workstream A, `docs/investigator-interface-plan.md`): The description no longer says tables, images or code are in no FEU, or that the tool shows what searches don't cover: it lists every block, of every type, whether or not an FEU holds it.

`list_blocks` keeps its name. It belongs to the document entity.

## Decisions

- **Scope:** one required `scope`, a `D#` or an `H#` key, as `list_sections` and `list_feus` take. It replaces `ref`.
- **Pagination:** `limit` and `part`. `limit` defaults to 120, with a maximum of 240, as `navigate_document`'s
  children, which show the same lines. Both are Settings (`agent_blocks_listed`, `agent_blocks_listed_max`); above
  the maximum is taken as the maximum. `list_blocks` no longer uses `agent_outline_sections`.
- **Indentation** from the part's shallowest block, as in the reads.
- **Section paths for filtered results:** with `types`, each block shows the sections it is in, from the top, since
  the tree no longer shows them.
- **Block types:** all kept.
- **Responses:** the list tools' header; a part past the end gives zero results; there is no "(end of the list)"
  line; the next part is asked for with the same arguments.

## Definition

**Name:** `list_blocks`

**Description:** Lists every block of a document, or of a section with its subsections, in document order and at every
depth, a part at a time. You can keep only some block types, such as tables, images or code.

**Usage:** to see everything a document or section holds, every block of every type, whether or not an FEU holds it,
and get each block's key.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `scope` | string | yes | — | a `D#` or `H#` key shown in this session | A document, or a section with its subsections. |
| `types` | array of strings | no | all types | `section`, `body`, `table`, `image`, `chart`, `code`, `furniture`, `contents` | Only blocks of these types. |
| `limit` | integer | no | 120 | ≥ 1; above the maximum (240) is taken as the maximum | Blocks per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the list. |

**Returns:**
- **A header:** the scope and any types; how many blocks there are in all; the part, how many it returns and their
  positions; whether more follow.
- **Each block, indented by depth:** a section as `[H#] section: heading` with its pages; any other block as
  `[S#] type · pages: preview`. With `types`, each also shows its section path, `(in [H#] heading > …)`. Previews are
  `agent_preview_chars` long; a preview is recorded as presenting its block completely when it holds the block's
  whole text, partially otherwise (content coverage, review 12).
- **The call for the next part,** when more follow.

**Examples:**

```
list_blocks [D1] bert.md: 9 block(s) in all; part 1: 9 returned (1-9); no more
[H1] section: BERT
  [S1] body: BERT is pre-trained with masked tokens.
  [H2] section: Results
    [S2] body: BERT results on GLUE are strong.
    [H3] section: SQuAD
      [S3] body: On SQuAD, BERT answers questions well.
      [S4] code: ```python print('bert') ```
  [H4] section: Limits
    [S5] body: None known.
```

```
list_blocks [D1] bert.md (code): 1 block(s) in all; part 1: 1 returned (1-1); no more
[S4] code (in [H1] BERT > [H2] Results > [H3] SQuAD): ```python print('bert') ```
```

```
list_blocks [D1] bert.md: 9 block(s) in all; part 1: 2 returned (1-2); more follow
[H1] section: BERT
  [S1] body: BERT is pre-trained with masked tokens.
(more: list_blocks with the same arguments and part 2)
```

No match, or a part past the end, states the facts only:

```
list_blocks [D1] bert.md (table): 0 block(s) in all; part 1: 0 returned; no more
list_blocks [D1] bert.md: 9 block(s) in all; part 9: 0 returned; no more
```

Errors keep the common form `error: <what was wrong>`. For example:

```
error: 'types' must be among section, body, table, image, chart, code, furniture, contents, not poem
error: 'N1' is not a D# or H# key shown in this session
error: 'limit' must be a whole number from 1
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## Other changes

The retrieval coverage shown to the investigator said "for this turn", not "for this question" (ADR 0003's
terminology rules). Review 12 replaced it with content coverage.

## Previous definition

> List every block of a document [D#] or section [H#] in document order, at every depth: sections [H#] and content
> blocks [S#] with their type, pages and a short preview, a part at a time. Optionally only some types, e.g. table,
> image, code (which the searches do not search).

Its parameters were `ref`, `types` and `part`. Parts held `agent_outline_sections` (120) blocks, with no `limit`.
Indentation was each block's depth in the scope, also in a filtered list, and filtered blocks had no section path.
A part past the end was an error (`there is no part 2`), and a list ended with `(end of the list)` or
`(more: list_blocks ref "D1" types ["code"] part 2)`.

```
list_blocks [D1] bert.md (code): 1 block(s); part 1: 1-1
      [S4] code: ```python print('bert') ```
(end of the list)
```
