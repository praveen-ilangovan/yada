# Tool review 4: read_document

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

**Amended 2026-12-16** (Workstream A, `docs/investigator-interface-plan.md`): From an FEU, the read enters the FEU's first block where the FEU's text starts (its first span), so a split FEU is read from its fragment; with `before`, from whole blocks. In `source` mode, a block with readable text is entered at its beginning, and the header says so.

`read_from` is renamed `read_document` and can also start at a source page. It belongs to the document entity.

## Decisions

- **Name:** `read_document`.
- **Where reading starts:** `start` (formerly `ref`) takes a `D#`, `H#` or `S#` key. `page`, with a `D#` start only,
  starts at that source page.
- **`before`:** defaults to 0. Its maximum is configurable (`agent_read_before_max`, 20). Above the maximum is taken
  as the maximum.
- **`chars`:** no floor of 1000: at least 1. Its default and maximum are Settings (`agent_read_chars`,
  `agent_read_chars_max`). Above the maximum is taken as the maximum.
- **`read_page` is kept** as a separate operation, bounded to one page.
- **Pagination:** sequential and cursor-based, as before. Part N follows part N−1. No total part count.
- **Responses:** the header says whether more follow; the call for the next part uses "the same arguments", as
  `search_collection` and `list_documents` do. There is no "end of" line.

## Definition

**Name:** `read_document`

**Description:** Reads a document in order from where you choose: its beginning, a section, an FEU or block, or a
page. It reads on across sections to the document's end, a part at a time.

**Usage:** to read a document continuously beyond one section: from the start, from a search result, or from a page.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `start` | string | yes | — | a `D#`, `H#` or `S#` key shown in this session | Where to start: a document from its beginning, a section from its heading, or an FEU or block. |
| `page` | integer | no | — | ≥ 1; with a `D#` start only; a page the document has | Start at this source page instead. |
| `before` | integer | no | 0 | ≥ 0; above the maximum (20) is taken as the maximum | Blocks of preceding context to start with. |
| `part` | integer | no | 1 | ≥ 1; parts are read in order | Which part of the read. |
| `chars` | integer | no | 6000 | ≥ 1; above the maximum (24000) is taken as the maximum | How many characters this part may hold. |
| `mode` | string | no | `text` | `text` or `source` | Readable text, or each block's stored source. |

The maximum for `chars` is also held to about half an investigator call's prompt budget, as before.

**Behaviour:**
- **The start:**
  - `D#`: the document's first block.
  - `D#` with `page`: the first block in reading order with content on that page. A block that began on an earlier
    page is shown whole.
  - `H#`: the section's heading. The read goes on past the section's end.
  - `S#`: a block from its beginning; an FEU where its text starts in its first block.
  - `before` moves the start that many blocks earlier, as far as the document's start.
- **Parts:** the read goes on in reading order to the document's end. A part ends when it is full. A block too large
  for one part is split across parts by characters.
- **Recording (content coverage, review 12):** a block shown whole, or to its end, is recorded as presented completely; a block whose
  parts are still to come, partially.

**Returns:**
- **A header:** the document, where the read starts, any preceding context, the part, and whether more follow.
- **Where the part begins:** the section path, when it begins inside a section.
- **Each block in reading order:** a section as its heading `[H#]`; any other block as `[S#]` with its type, pages
  and content. A block shown in part says which characters.
- **The call for the next part,** when more follow.

**Examples:**

```
read_document [D1] bert.md from the beginning, part 1; more follow
[H1] BERT
  [S1] body
BERT is pre-trained with masked tokens.
  [H2] Results
(more: read_document with the same arguments and part 2)
```

```
read_document [D1] bert.md from the beginning, part 2; more follow
(in [H1] BERT > [H2] Results)
[S2] body
BERT results on GLUE are strong.
[H3] SQuAD
(more: read_document with the same arguments and part 3)
```

```
read_document [D3] paper.pdf from page 3, part 1; no more
(in [H1] Method)
[S7] body · p.2-3
…
```

```
read_document [D1] bert.md from [S3], starting 1 block(s) before it, part 1; no more
(in [H1] BERT > [H2] Results)
[H3] SQuAD
  [S3] body
On SQuAD, BERT answers questions well.
…
```

Errors keep the common form `error: <what was wrong>`. For example:

```
error: 'page' applies to a D# start only
error: D3 has pages 1 to 4, not 5
error: D1 has no source pages
error: D3 has nothing on page 2
error: read part 1 first (or the read has no part 2)
error: 'N1' is not a D# or H# or S# key shown in this session
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## Other tools

`read_section` and `read_page` take `chars` as `read_document` does: at least 1, the default and maximum from
Settings, and above the maximum taken as the maximum. The floor of 1000 is gone from all three.

Other tools' responses that named `read_from` now name `read_document`, with `start` for its key:
`read_section`, `read_page`, `list_passages`, `reading_coverage`, the reading-in-context note and `read_result`.
Those tools have since been reviewed: see reviews 7, 9, 10, 12 and 14.

## Previous definition

### read_from

> Read on in document order from a passage [S#], a section [H#] or the start of a document [D#], across section
> boundaries to the end of the document, in parts: continue as far as you need, a whole document if necessary.
> 'before' starts that many blocks earlier, for preceding context.

Its parameters were:
- `ref` (required);
- `before` (0–20, a fixed limit);
- `part`;
- `chars` (1000–24000, refused outside them);
- `mode`.

It had no page start. Its header named the part only, and it ended with `(more: read_from ref "D1" part 2)` or
`(end of [D1] bert.md)`.
