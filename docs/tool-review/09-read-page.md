# Tool review 9: read_page

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

`read_page` keeps its name. It belongs to the document entity. It follows `read_document`'s and `read_section`'s
reading parameters, pagination, limits and response conventions (reviews 4 and 7).

## Decisions

- **Parameters:** `document` and `page`, both required, as before.
- **Page selection, unchanged:** exactly the blocks with content on the page, in reading order, section headings
  included. A block that runs over several pages is shown whole.
- **Pagination as the other reads':** sequential and cursor-based, with no total part count. A block too large for
  one part continues in the next parts, so the whole page is read with `read_page`. The pointer to `read_document`
  for the rest of a block is gone.
- **Shared with `read_document`:** `part`, `chars` and `mode`; `chars`' default and maximum are Settings
  (`agent_read_chars`, `agent_read_chars_max`), and above the maximum is taken as the maximum.
- **Responses as `read_document`'s:** the header says whether more follow; a part that begins inside a section starts
  with its section path; blocks are indented from the part's shallowest block; the next part is asked for with the
  same arguments; there is no "end of" line.
- **Recording as the other reads' (content coverage, review 12):** a block shown whole, or to its end, is recorded as presented
  completely; a block whose parts are still to come, partially.
- **Facts, without suggestions:** an empty page says so; a document without source pages is refused, saying so.

## Differences from read_document with a page

- **Extent:** `read_page` stops at the end of the page. `read_document` reads on to the document's end.
- **Selection:** `read_page` shows only the blocks with content on the page. `read_document` reads on in reading order
  from the page's first block.
- **No `before`.**
- **An empty page** is a result here. `read_document` refuses it, having nowhere to start.

## Definition

**Name:** `read_page`

**Description:** Reads one source page of a document: every block with content on it, in reading order, a part at a
time. A block that runs over several pages is shown whole. Only for documents with source pages, such as PDFs.

**Usage:** to read what is on a page, such as a page a search result or a citation points to, without reading on past
it.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `document` | string | yes | — | a `D#` key shown in this session | The document. |
| `page` | integer | yes | — | ≥ 1; a page the document has | The source page (1 first). |
| `part` | integer | no | 1 | ≥ 1; parts are read in order | Which part of the read. |
| `chars` | integer | no | 6000 | ≥ 1; above the maximum (24000) is taken as the maximum | How many characters this part may hold. |
| `mode` | string | no | `text` | `text` or `source` | Readable text, or each block's stored source. |

**Returns:**
- **A header:** the document, the page, the part, and whether more follow.
- **Where the part begins:** the section path, when it begins inside a section.
- **Each block in reading order:** a section as its heading `[H#]`; any other block as `[S#]` with its type, pages
  and content. A block shown in part says which characters.
- **The call for the next part,** when more follow.

**Examples:**

```
read_page [D3] paper.pdf page 2, part 1; no more
[H1] Method
  [S1] body · p.2-3
The model is trained in two stages.
```

```
read_page [D3] paper.pdf page 3, part 1; more follow
(in [H1] Method)
[S1] body · p.2-3
The model is trained in two stages.
[S2] body · p.3 (part: characters 0-6000 of 9000, continues)
…
(more: read_page with the same arguments and part 2)
```

```
read_page [D3] paper.pdf page 4, part 1; no more
(nothing on this page)
```

Errors keep the common form `error: <what was wrong>`. For example:

```
error: D3 has pages 1 to 4, not 5
error: D1 has no source pages
error: read part 1 first (or the read has no part 2)
error: 'H1' is not a D# key shown in this session
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## Previous definition

> Read one page of a document [D#] as printed in its source (page 1 first): every block whose content is on that
> page, in document order, each as a passage [S#] you can cite. A block that runs over several pages is shown whole.
> Only for documents with pages (e.g. PDF).

Its parameters were the same. Whole blocks were laid out in parts before the first was returned, so the header gave a
total (`part 1 of 2`) and any part could be asked for. A block longer than `chars` showed only its first `chars`
characters, with `read the rest with read_document start "S7"`, and was recorded as glimpsed. Blocks were not
indented, and no section path was shown. It ended with `(more: read_page document "D3" page 3 part 2)` or
`(end of page 3)`; an empty page gave `nothing on it`, a part past the end `there is no part 3`, and a document
without pages `D1 has no source pages: read it by section or with read_document`.

```
read_page [D3] paper.pdf page 2: 2 block(s), part 1 of 1
[H1] Method
[S1] body · p.2-3
The model is trained in two stages.
(end of page 2)
```
