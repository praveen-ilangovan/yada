# Tool review 2: list_documents

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

`list_documents` is a new tool. Before it, the investigator was given every document, with its key, in the system
prompt (layer 2), and `document_info` without a document described every document in full.

## Decisions

- **New tool:** `list_documents` enumerates the collection's documents. It belongs to the collection entity, with
  `search_collection`.
- **System prompt:** the list of documents is replaced by the collection's name and how many documents it holds. The
  documents' keys are given only by the tools that show them.
- **Fields:** each document's key `D#`, name and file type. Anything more is `read_document_info`'s.
- **Pagination:** `limit` defaults to 20, from 1 to 100; `part` defaults to 1. The default and the maximum are
  Settings, `agent_documents_listed` and `agent_documents_listed_max`, as ADR 0003 requires. A `limit` above the
  maximum is clamped to it.
- **No filtering.**
- **No count of documents returned before.**
- **Ordering:** unchanged, the order in which documents were added to the collection.
- **`read_document_info`:** its `document` parameter will be required. This is settled in its own review.

## Definition

**Name:** `list_documents`

**Description:** Lists the documents in the collection, with their keys.

**Usage:** to see which documents the collection holds and get their `D#` keys, to search or read one of them.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `limit` | integer | no | 20 | ≥ 1; above 100 is taken as 100 | Documents per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the list. |

**Returns:**
- **A header:** the total number of documents in the collection; the part, how many it returns and their positions;
  whether more follow.
- **Each document,** one per line: its key `[D#]`, name and file type, in the order they were added.
- **The call for the next part,** when more follow.

**Examples:**

```
list_documents: 3 document(s) in all; part 1: 2 returned (1-2); more follow
[D1] bert.md (md)
[D2] privacy.md (md)
(more: list_documents with the same arguments and part 2)
```

```
list_documents: 3 document(s) in all; part 2: 1 returned (3-3); no more
[D3] paper.pdf (pdf)
```

A part past the end states the facts only:

```
list_documents: 3 document(s) in all; part 9: 0 returned; no more
```

Errors keep the common form `error: <what was wrong>`. For example:

```
error: 'limit' must be a whole number from 1
error: 'part' must be a whole number from 1
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## The system prompt

Layer 2 (Working Environment) was:

```
The collection's documents:
[D1] bert.md (md)
[D2] privacy.md (md)
[D3] paper.pdf (pdf)
```

It is now:

```
The collection: Research (3 document(s))
```

It is followed, as before, by how everything is keyed. A turn's `TurnStarted` event records this text in its
`documents` field, which keeps its name so that older logs still load.
