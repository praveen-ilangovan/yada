# Tool review 14: the event tools

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003; ADR 0002 is amended.

Five tools become three, shared by the investigator and the curator:

| Removed | New |
|---|---|
| `investigation_history`, `list_entries` | `list_events` |
| `read_result`, `read_entry` | `read_event` |
| `search_entries` | `search_events` |

They belong to the investigation, with `read_coverage` and the notes. The harness runs them for the investigator; the
curator runs them through `EventLog.run`.

## Decisions

- **Readable text by default, the stored form on request.** Each event's text:

  | Event | Text |
  |---|---|
  | `tool_finished` | its result, exactly as recorded; its call is named apart |
  | `model_responded` | its reasoning, message and tool calls |
  | `turn_started` | the question |
  | `turn_finished` | the answer, findings and citation problems |
  | harness messages | their text |

  `mode` `source` gives the event's stored form (JSON), whole, so access to the stored events stays lossless. The
  curated history is still built from the selected events' stored form, unchanged.
- **Search matches the text form,** and the call of a tool result.
- **A turn overview is a filtered listing:** `list_events` with `kinds` `turn_started`, `turn_finished` and
  `turn_paused`. The per-turn counts of model and tool calls, and the FEUs returned per document, are no longer given.
- **`read_event` reads any event** from an `offset`, at most `chars` characters (since ADR 0004 no longer limited
  by a share), and within the call's share of the
  context. A read is recorded as which event, form and characters it showed (`EventRead`), never as a copy, and is
  rebuilt from the event. Continuation keeps every other argument: `(more: read_event with the same arguments and
  offset N)`.
- **Coverage:** a tool result read again with `read_event` counts toward the turn's content coverage (review 12):
  as its call recorded it when read whole, its blocks partially when read in part.
- **A result shown in part** ends with a fact: `([E6] continues at character 3000 of 12480)`. Removed by ADR 0004:
  every result is shown whole.
- **Curation records stay out** of all three tools, for the investigator too. Their keys stay unused, and reading one
  says what it is.
- **Limits are Settings:** `agent_events_listed` and `agent_events_found` (20/100); `read_event` uses
  `agent_read_chars` and `agent_read_chars_max`; previews use `agent_preview_chars`.
- **Logs from before** keep working: `read_result`'s recorded reads read back as text-mode reads of the result, whose
  text is unchanged.

## Definitions

### list_events

**Description:** Lists the session's events in order, a part at a time: questions, model responses, tool calls and
results, what the harness said, answers.

**Usage:** to see what the investigation has done, in one turn or the whole session, and find events to read, including
results left out of the conversation to save space.

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `turn` | integer | no | every turn | ≥ 1; a turn of the session | Only this turn's events. |
| `kinds` | array of strings | no | every kind | event kinds | Only events of these kinds. |
| `limit` | integer | no | 20 | ≥ 1; above the maximum (100) is taken as the maximum | Events per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the list. |

```
list_events: 3 event(s) in all; part 1: 3 returned (1-3); no more
[E1] turn 1 · turn_started · 13 chars: What about a?
[E11] turn 1 · turn_finished · 43 chars: Answer (answered): A and B. - A holds. [S1]
[E12] turn 2 · turn_started · 6 chars: And c?
```

### read_event

**Description:** Reads one event in full, from a character offset, a part at a time.

**Usage:** to see an event whole, such as a tool result shown in part or left out of the conversation, or a turn's
answer.

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `event` | string | yes | — | an `E#` key of an event | The event. |
| `offset` | integer | no | 0 | ≥ 0; within its content | The first character to read. |
| `chars` | integer | no | 6000 | ≥ 1; above the maximum (24000) is taken as the maximum | How many characters this part may hold. |
| `mode` | string | no | `text` | `text` or `source` | Its readable content, or its stored form (JSON), whole. |

```
read_event [E6] turn 1 · tool_finished · lookup {"passage": "a"}, characters 0-100 of 36400; more follow
…
(more: read_event with the same arguments and offset 100)
```

### search_events

**Description:** Searches the session's events for the words given: those whose text contains every word (case
ignored), in order, a part at a time.

**Usage:** to find where something was looked up, found or said.

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `query` | string | yes | — | not empty | Words that must all appear. |
| `turn` | integer | no | every turn | ≥ 1; a turn of the session | Only this turn's events. |
| `limit` | integer | no | 20 | ≥ 1; above the maximum (100) is taken as the maximum | Events per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the results. |

```
search_events "first text" in turn 1: 2 event(s) in all; part 1: 2 returned (1-2); no more
[E6] turn 1 · tool_finished · 26 chars: …ookup {"passage": "a"} → lookup a: [S1] First text.
```

### Errors

```
error: there is no event E99
error: E7 is not an event of the log (a curation record)
error: there is no turn 9: the turns are 1 to 2
error: 'offset' 999 is past E6's 26 characters
error: 'mode' must be one of text, source
error: 'query' must be a non-empty string
error: 'kinds' must be some of turn_started, model_responded, …
```

**As the provider receives them:** the description, then "Use it: …", then "Returns: …". The parameter descriptions
go in the schema.

## Other changes

- **Harness notes:** the note ending a compacted context and the curated history's notice name the three tools. Result
  stubs name `read_event`.
- **The key vocabulary** given to the investigator says every event has a key `[E#]` that `read_event` reads.

## Previous definitions

- **`investigation_history`** (`turn`, `part`, `chars` from 1000): without a turn, each turn's question, outcome,
  call counts, answer and findings; with one, the turn's calls with their whole results, the harness's messages, the
  FEUs returned per document, and the answer.
- **`read_result`** (`result`, `next`): a result's text, from its start or on from where it was last shown, within the
  call's share. Results shown in part ended with "To read on: read_result …".
- **`list_entries`** (`start`, `count` 20/100), **`read_entry`** (`reference`, `offset`, `length` 8000) and
  **`search_entries`** (`query`, `limit` 20/100, no paging): the events' stored JSON, with 160-character previews.
