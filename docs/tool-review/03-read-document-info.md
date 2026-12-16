# Tool review 3: read_document_info

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

**Amended 2026-12-16** (Workstream A, `docs/investigator-interface-plan.md`): The FEU line counts FEUs by content type, from the stored units: `61 FEU(s) of up to 512 tokens: 53 Text, 8 Table` (it said "from section and body blocks", the types reading projects, not those FEUs are made from).

`document_info` is renamed `read_document_info`. It belongs to the document entity.

## Decisions

- **Name:** `read_document_info`.
- **`document` is required.** Without it, the old tool described every document in the collection. `list_documents`
  now lists the documents.
- **Terminology:** FEU, not "passage".
- **No embedding model name.**
- **Search availability as facts:** whether each search method can search the document, and why not. The response
  does not say which tools to use.
- **Semantic availability under the current embedding settings (correction):** only embeddings under the spec a
  semantic search uses count. Embeddings under other settings, or an embedding model that cannot be reached, make it
  not available, with that reason.

## Definition

**Name:** `read_document_info`

**Description:** Describes a document: what it is, its size and structure, its FEUs and how it can be searched.

**Usage:** to learn what a document is and how its content can be reached, before investigating it.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `document` | string | yes | — | a `D#` key shown in this session | The document to describe. |

**Returns:**
- **A header:** the document's key `[D#]` and name.
- **What it is:** its file type, source and date added.
- **Its size and structure:** its pages, or "no source pages"; its blocks, in total and by type.
- **Its FEUs:** how many, their maximum size in tokens and how many hold each content type.
- **Search availability:** for each search method, `available`, or `not available` with the reason.
- **Its collections.**

**Examples:**

```
read_document_info [D1] bert.md
file type md; source file; added 2026-11-28
no source pages; 9 block(s): 4 section, 4 body, 1 code
4 FEU(s) of up to 512 tokens: 4 Text
lexical search: available; semantic search: available
collections: Research
```

```
read_document_info [D3] paper.pdf
file type pdf; source file; added 2026-11-28
4 page(s); 5 block(s): 1 section, 2 body, 1 table, 1 image
0 FEU(s)
lexical search: not available (no FEUs); semantic search: not available (not embedded)
collections: Research
```

The reasons semantic search can be not available:

```
semantic search: not available (not embedded)
semantic search: not available (not embedded with the current embedding settings)
semantic search: not available (the embedding model is unavailable)
```

Errors keep the common form `error: <what was wrong>`. For example:

```
error: 'document' must be a non-empty string
error: 'S1' is not a D# key shown in this session
```

A document no longer in the collection is refused, as before.

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## Previous definition

### document_info

> Describe a document [D#], or every document of the collection: file type, pages, sections, blocks by type (body
> text, tables, images, code...), passages and whether each search can search it, and the collections it belongs to.

Its one parameter, `document` (D#), was optional. Its response, per document:

```
[D1] bert.md (md, file, added 2026-11-28)
  no source pages; 9 block(s): 4 section, 4 body, 1 code
  4 passage(s) of up to 512 tokens (from section headings and body text only): search_collection (lexical) and list_passages can search and list them; search_collection (semantic) can search it (embedded with keywords)
  collections: Research
```
