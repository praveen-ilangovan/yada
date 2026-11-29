# Tool review 13: the note tools

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

The note entity has six operations: `list_notes` (new), `search_notes`, `read_note`, `create_note`, `update_note` and
`delete_note`. They belong to the investigation, with `read_coverage`. Notes stay session-scoped. They are recorded in
the log and replayed on resume, and a note enters the context only when the investigator reads it.

## Decisions

- **Listing is separate from searching.** `list_notes` lists every note. `search_notes` requires `query`.
- **`sources` replaces `passages`** in `create_note` and `update_note`, and `read_note` lists "Sources:". The `S#`
  keys name FEUs or blocks.
- **Limits are Settings:**
  - `agent_notes_listed` (20) and `agent_notes_listed_max` (100), for `list_notes` and `search_notes`. Above the
    maximum is taken as the maximum.
  - `agent_note_chars_max` (4000) and `agent_note_title_chars_max` (120). A longer text or title is refused, never cut.
- **An empty `text` in `update_note` is refused.** A `title` of `""` removes the title, and `sources` of `[]` removes
  the sources.
- **Responses follow the conventions:** the list header; a part past the end gives zero results; no "(end of the
  list)"; and no suggestions, such as "create one with create_note" or "split it, or say it shorter".
- **The key vocabulary** given to the investigator names `[N#] notes`, beside `[D#]`, `[H#]` and `[S#]` (now "FEUs or
  blocks", not "passages").

## Definitions

### list_notes

**Description:** Lists your notes for this session in the order you created them, a part at a time.

**Usage:** to see what you have noted, and the notes' keys.

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `limit` | integer | no | 20 | ≥ 1; above the maximum (100) is taken as the maximum | Notes per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the list. |

**Returns:** how many notes there are in all, how many this part returns and their positions, the part, and whether
more follow; then each note with its key `[N#]`, title, the beginning of its text (`agent_preview_chars`) and the keys
`[S#]` of its sources.

```
list_notes: 3 note(s) in all; part 1: 2 returned (1-2); more follow
[N1] Scope: The Act protects personal information. [S1]
[N2]: BERT is pre-trained with masked tokens. [S2]
(more: list_notes with the same arguments and part 2)
```

### search_notes

**Description:** Searches your notes for the words given, in their titles and text: notes with more of the words
first, then the most recent.

**Usage:** to find what you noted about something.

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `query` | string | yes | — | not empty | Words to look for. |
| `limit` | integer | no | 20 | ≥ 1; above the maximum (100) is taken as the maximum | Notes per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the results. |

**Returns:** the query, then as `list_notes`.

```
search_notes "personal": 1 note(s) in all; part 1: 1 returned (1-1); no more
[N1] Scope: The Act protects personal information. [S1]
```

### read_note

**Description:** Reads one note in full, with its sources.

**Usage:** to recall a note's whole content and what it refers to.

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `note` | string | yes | — | an `N#` key of a note not deleted | The note. |

**Returns:** its key and title; its text; then each source with its key `[S#]`, place, pages and its content coverage
in the session.

```
read_note [N1] Scope
The Act protects personal information.
Sources:
  [S1] privacy.md > Privacy Act (covered)
```

### create_note

**Description:** Creates a note for this session: any text you want to keep, with an optional title and the FEUs or
blocks it refers to. Notes last for the whole session, also when older tool results are left out of the conversation
to save space; you see one only when you read it.

**Usage:** to keep findings, open questions or plans you need later in the session.

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `text` | string | yes | — | not empty; at most 4000 characters | The note. |
| `title` | string | no | none | at most 120 characters | A short title. |
| `sources` | array of strings | no | none | `S#` keys shown in this session | The FEUs or blocks the note refers to. |

**Returns:** its key and title; then, as facts, any source not covered in the session, with its coverage.

```
create_note: created [N2]
(note: S2 is partially covered)
```

### update_note

**Description:** Changes a note: what you give is replaced, the rest kept.

**Usage:** to correct or extend a note, or change what it refers to.

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `note` | string | yes | — | an `N#` key of a note not deleted | The note. |
| `text` | string | no | kept | not empty; at most 4000 characters | The new text. |
| `title` | string | no | kept | at most 120 characters; `""` removes it | The new title. |
| `sources` | array of strings | no | kept | `S#` keys shown in this session; `[]` removes them | The new sources. |

At least one of `text`, `title` and `sources` is given.

**Returns:** as `create_note`, with `updated`.

### delete_note

**Description:** Deletes a note.

**Usage:** to remove a note that is wrong or no longer needed.

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `note` | string | yes | — | an `N#` key of a note not deleted | The note. |

**Returns:** `delete_note: deleted [N2] Title`. A deleted note's key is never reused.

### Errors

```
error: note N9 does not exist
error: note N2 was deleted
error: 'text' is 4001 characters; at most 4000
error: 'title' is 121 characters; at most 120
error: 'text' must be a non-empty string
error: 'query' must be a non-empty string
error: give what to change: 'text', 'title' or 'sources'
error: 'H1' is not a S# key shown in this session
```

**As the provider receives them:** the description, then "Use it: …", then "Returns: …". The parameter descriptions
go in the schema.

## Previous definitions

- **`search_notes`:** an optional `query` and `part`. Without a query it listed every note. Parts were a fixed 20
  notes; a part past the end was an error, and lists ended with `(end of the list; read_note shows a note in full)`.
  An empty notebook said `(create one with create_note)`.
- **`create_note` and `update_note`:** took `passages`. A text over 4000 characters, or a title over 120, was refused
  with "split it, or say it shorter"; both limits were fixed. An empty `text` in `update_note` was taken as not
  given.
- **`read_note`** listed "Passages:".
- **The key vocabulary** named `[D#] documents, [H#] sections, [S#] passages`, without notes.
