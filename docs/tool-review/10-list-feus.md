# Tool review 10: list_feus

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

**Amended 2026-12-16** (Workstream A, `docs/investigator-interface-plan.md`): Each FEU is shown with its content type, as `search_collection` shows one.

`list_passages` is renamed `list_feus`. It belongs to the document entity.

## Decisions

- **Name:** `list_feus`.
- **Scope:** one required `scope`, a `D#` or an `H#` key, as `list_sections` takes. It replaces `document` and
  `section`; a section from another document can no longer be given.
- **Pagination:** `limit` and `part`. `limit` defaults to 5, with a maximum of 20, kept from before because each FEU
  carries its whole text. Both are now `list_feus`' own Settings (`agent_feus_listed`, `agent_feus_listed_max`), not
  `search_collection`'s. Above the maximum is taken as the maximum, not refused.
- **New FEUs this turn:** the header says how many of the FEUs returned no search or listing returned before in this
  turn, as `search_collection`'s does.
- **No position on each line.** The header gives the part's range and the total; "passage N of M" is gone.
- **A document without stored FEUs** gives zero results with the reason, not an error. The suggestion to read it with
  `read_document` is gone.
- **Unchanged:** document order; the keys shared with the searches; each FEU shown as `search_collection` shows one;
  listed FEUs recorded as returned this turn, for the count of those not returned before. Their blocks are recorded
  as presented (content coverage, review 12): completely for an FEU of whole blocks, partially for one that splits a block.

## Definition

**Name:** `list_feus`

**Description:** Lists a document's FEUs, or a section's with its subsections, in document order, with their text, a
part at a time.

**Usage:** to go through a document or section FEU by FEU, with the same keys the searches return.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `scope` | string | yes | — | a `D#` or `H#` key shown in this session | A document, or a section with its subsections. |
| `limit` | integer | no | 5 | ≥ 1; above the maximum (20) is taken as the maximum | FEUs per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the list. |

**Returns:**
- **A header:** the scope; how many FEUs there are in all (and why none, when the document has no stored FEUs); the
  part, how many it returns and their positions, and how many of them no search or listing returned before in this
  turn; whether more follow.
- **Each FEU:** as `search_collection` shows one: its key `[S#]`, document and section path, pages and text.
- **The call for the next part,** when more follow.

**Examples:**

```
list_feus [D1] bert.md: 4 FEU(s) in all; part 1: 2 returned (1-2), 2 not returned before in this turn; more follow

[S1] [D1] bert.md > [H1] BERT
BERT is pre-trained with masked tokens.

[S2] [D1] bert.md > [H1] BERT > [H2] Results
BERT results on GLUE are strong.

(more: list_feus with the same arguments and part 2)
```

No FEUs, or a part past the end, state the facts only:

```
list_feus [D3] paper.pdf: 0 FEU(s) in all (it has no stored FEUs); part 1: 0 returned, 0 not returned before in this turn; no more
list_feus [D1] bert.md: 4 FEU(s) in all; part 9: 0 returned, 0 not returned before in this turn; no more
```

Errors keep the common form `error: <what was wrong>`. For example:

```
error: 'N1' is not a D# or H# key shown in this session
error: 'limit' must be a whole number from 1
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## Previous definition

### list_passages

> List a document's passages [S#] (the same passages the searches return) in document order, all of them, a part at a
> time; optionally only one section's [H#] (with its subsections). For going through a document passage by passage:
> each comes with its section path, pages and text.

Its parameters were `document` (required), `section` (optional) and `part`, and `limit`, which used
`search_collection`'s settings (5, at most 20) and refused more than 20.

```
list_passages [D1] bert.md: 4 passage(s); part 1: 1-2

[S1] [D1] bert.md > [H1] BERT · passage 1 of 4
BERT is pre-trained with masked tokens.

(more: list_passages document "D1" limit 2 part 2)
```

A part past the end gave `part 9 is past them`; a document without stored FEUs gave
`error: D4 has no stored passages: read it with read_document`; a section from another document,
`error: H2 is not in D2`.
