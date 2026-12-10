# Turn-details API contract audit (read-only)

> Approved 2026-12-10 and kept as part of the project's architectural history. Its proposals were adopted, with the
> owners' choices, by the amendment to [ADR 0013](adr/0013-sessions-and-investigation-lifecycle.md) of the same date
> ("Structured, curated facts"); where they differ, the ADR is what was decided. Code references are as of the audit.

Date: 2026-12-10. Branch `design/colour-graphite`. Scope: `GET /api/v1/sessions/{id}/turns/{n}/details`
(`TurnDetailsOut`), and where they share it, the conversation (`TurnOut.activity`, `SourceOut`) and progress
(`UpdateOut.activity`) contracts. No file in the repository was changed. The data checks used read-only SQLite
connections (`mode=ro`) to the database the running API serves (`YADA_DATA_DIR=…/scratchpad/reading-experiment`,
128 sessions, 4,192 events, 10 `session_runs`) and to `~/.local/share/yada-benchmark-head`.
`uv run pytest tests/test_turn_details.py tests/test_conversation.py` passes (26 tests).

Labels: **[V]** = VERIFIED (I read the code or the data that shows it). **[A]** = ASSUMPTION or recommendation.

## Summary

| Concern | Recorded in the log today? | Exposed by the API? | Recording change needed? | History recoverable? |
|---|---|---|---|---|
| A. Structured activity (tool, arguments, targets, outcome, failure, time) | Mostly. The tool name, raw arguments, key→entity-id changes, first-time FEUs, `Shown` blocks, the failure flag and a timestamp for each event are recorded. Totals, "more follow", full hit lists and failure categories exist only in result prose. | No. Only a sentence, plus `returned` and `curation` counts. | Optional: add a structured result summary to `ToolFinished` | Yes for logs this version reads (from about 2026-11-28), for whatever is recorded. Target *names* need the entity to still be stored. |
| B. Section path | No. Only entity IDs are recorded, and the path is resolved from the DB at read time. | No. Only a `" > "`-joined string. | No | Yes while the document is stored. None (null) once it is deleted. |
| C. Provider identity / protocol | The protocol is recorded (`ModelResponded.model.provider`; the run snapshot's `provider`). Provider *identity* is not recorded anywhere. The curator's provider is recorded nowhere in events. | The protocol is exposed as `provider`. For curating it is `null` in `models`, but hardcoded `"ollama"` in `runs[].curator`. | Yes: record the curator's provider (and revision) in curation events. Add a configured provider display name to profiles. | Protocol: yes for analysing, from each event. For the curator, only through a code invariant (it has only ever been Ollama). Provider identity: no. |
| D. Document file type | It is in the `documents` table (`file_type`), not in the log. | Not on sources or presented documents. | Only if deleted documents must keep it | Yes for stored documents. No for deleted ones (their name is lost too). |
| E. Read-step document and result | Partly. `Shown` (document ID, block IDs, extent) is recorded, but only for blocks whose extent rose. New keys and cursors are recorded. Size, part and "more follow" are in prose only. | No. Read steps have no document, no result, and no `returned`. | Optional (same as A) | Partly: `Shown` survives deletion (it holds the document ID); names do not. |

The headline findings:

1. The structured information the frontend re-parses was there all along. It is recorded in the events, or
   resolvable through the same `describe()` call that produces the sentence. It is flattened into prose at
   `_told()` (`src/yada/agent/conversation.py:265-326`) and at `_source()` (`conversation.py:213-232`). A
   structured contract needs **no change to event recording** for A, B, D or E. Only C needs one.
2. The contract decision clashes with ADR 0013. ADR 0013 states that activity "is told in words … never the model's
   reasoning, raw arguments or tool results" (`docs/adr/0013-sessions-and-investigation-lifecycle.md:97-98`).
   Exposing structured arguments and results needs an ADR amendment first.

---

## Background: how a turn's details are produced [V]

- **Persistence.** The `session_events` table stores `(session_id, position, turn, kind, payload JSON,
  created_at)`, append-only (`src/yada/models.py:404-427`). `payload` is `events.to_json(event)`
  (`src/yada/agent/events.py:288-382`). `created_at` is set at append. It is the only timestamp: no event type
  carries its own time.
- **Run snapshots.** `session_runs` stores `(session_id, turn, attempt, started_at, first_event, investigator
  JSON, curator JSON)` (`models.py:430-460`). It has existed since migration `20261205_e2c7a9f4b6d1`; earlier runs
  have no row.
- **Reading.** `SessionService.details` (`src/yada/services/session_service.py:338-361`) reads the timed events
  and runs. It then calls `details()` (`src/yada/agent/details.py:255-298`), which calls
  `conversation_turn()` (`conversation.py:185-200`) for the activity sentences and the sources. The `Evidence`
  object is the toolbox (`session_service.py:579-583`). Its `describe(ref)` resolves an entity **from the database
  now** (`src/yada/agent/toolbox.py:1741-1756`).
- **Serialisation.** `details_out` (`src/yada/api/sessions_view.py:89-176`) produces the API shape.
- **Readable history.** A log this version cannot read (recorded before keys had entities) raises `ValueError`, and
  the API answers 409 (`session_service.py:326-327, 544-548`; ADR 0013:98-99).
  - In the served DB, 15 of 128 sessions are readable. All 113 unreadable ones fail on `KeyError('entity')`. The
    readable sessions date from 2026-11-28 12:29 onward.
  - "Historical" below means those readable sessions. They already use **earlier tool names** (`search_passages`,
    `search_text`, `read_from`, `outline_document`) and **earlier argument names** (`read_section` with `ref`
    instead of `section`: 8 of 35 readable calls).
- **Immutability of IDs.**
  - A document is parsed once: parsing again raises `DocumentAlreadyParsedError`
    (`src/yada/services/document_service.py:136-153`).
  - Units are generated once: `UnitsAlreadyStoredError`
    (`src/yada/repositories/unit_repository.py:33-34`; `unit_service.py:85-89`).
  - Deletion is a hard delete of the record, blocks, units and source (`document_service.py:121-130`).
  - So a key's entity ID resolves to the same content for the whole life of the document, and to nothing after
    deletion. "Processed again" in `details.py:24` is possible only by deleting and re-adding, which gives new
    IDs. **[V for code; A that no out-of-band re-processing tool exists]**

---

## A. Activity events

### 1. Current data flow

- **Step assembly.** `details._steps` (`details.py:422-470`) merges two streams:
  - The conversation's `Activity` items (`conversation._activity`, `conversation.py:242-262`), one for each
    `ToolFinished` paired with its `ToolStarted`, each `Curated`, and each `Retrying`/`ModelFailed`.
  - Steps derived in place: `model` (changes of the analysing triple), `condensing_failed` (`CurationFailed`)
    and `paused` (`TurnPaused`).
- **Tool steps.** The text of a tool step comes from `_told(call, failed, refs, describe)` (`conversation.py:265-326`):
  - It reads the raw arguments `query`, `scope`, `document`, `section`, `start` and `page`.
  - Each key-valued argument is resolved with `refs.get(key)` and then `describe(ref).label`.
  - The result is formatted into one sentence. Every other argument is dropped (`method`, `match`, `stem`,
    `fuzzy`, `order`, `limit`, `part`, `chars`, `mode`, `before`, `to`, `types`).
  - A tool this version does not know becomes `"Used {name}."` with `tool=name`.
- **Placeholder words.** An unresolvable target is rendered as a placeholder that looks like a name:
  "a section", "a document", "something". The frontend regexes (`packages/core/src/domain/analysis.ts:64-96`)
  cannot tell "Read a section." apart from a section named "a section". **[V]**
- **Counts.** `returned` is attached only when `ToolFinished.retrieved` is non-empty (`details.py:429-432`).
  `curation` is attached only to `Curated`. `at` is the `created_at` of the *completing* event.

### 2. Recorded but not exposed [V unless marked]

| Information | Where it is recorded | Notes |
|---|---|---|
| Tool name | `ToolStarted.call.name` (`events.py:118-120`, JSON `events.py:316-317, 482-483`) | Exposed today only for unknown tools (`Step.tool`, `details.py:149-150`). |
| All input arguments, raw | `ToolStarted.call.arguments` (dict) | Includes `query`, `method` (`lexical`/`semantic`), `match`, `stem`, `fuzzy`, `order`, `limit`, `part`, `chars`, `mode`, `before`, `page`, `to`, `types`, note `text`/`title`, and key arguments (`scope`, `document`, `section`, `start`). |
| Target identity (IDs) | Key arguments resolve through `References` (rebuilt by replaying `changes.refs` from `TurnStarted`/`ToolFinished`) to `Ref(key, kind D/H/S, entity document/block/unit, id)` (`src/yada/agent/refs.py:37-50`, JSON `events.py:518-536`). | A key's ID is in the log and never needs the DB. The document ID of an H/S target needs `describe()` (the DB), which fails after deletion. |
| Collection scope | Implicit: the session's collection (`sessions.collection_id`). A search without `scope` is collection-wide. | The collection's membership at the time is not recorded (ADR 0013:153-154). |
| Keys introduced by the call | `ToolFinished.changes.refs` (key, kind, entity, id) | These are the documents, sections and passages the result *named for the first time in the session*. Already-keyed entities are not repeated. |
| FEUs returned for the first time in the turn | `ToolFinished.retrieved` [(document_id, unit_ids)] (`events.py:135-136`) | Only a count of these is exposed (`ReturnedOut`). The IDs themselves are not exposed. |
| Content presented | `ToolFinished.notes` → `Shown(document_id, block_ids, extent)` (`src/yada/investigation.py:92-99`) | Only blocks whose extent *rose* in the session or turn (`src/yada/providers/memory/journal.py:93-100`). Used only in aggregate (`presented`), never per step. |
| Continuation exists | `ToolFinished.changes.cursors` (key, page, cursor) | Recorded only when the cursor value changed (`refs.py:110-115`), so it is not a reliable "more follow" flag. |
| Notes created/updated/deleted | `ToolFinished.notes` → `NoteCreated` / `NoteUpdated` / `NoteDeleted`, with note ID, text, title and sources | The API says only "Made a note." |
| Failure | `ToolFinished.failed` (bool). The message is the start of `content` (`"error: …"`; `toolbox.py:891-911`) | There is no structured category (unknown tool, unknown argument, bad key, `ToolError`, `InvestigationMemoryError`). |
| Event-tool read window | `ToolFinished.read` = `EventRead(event, start, end, mode)` (`events.py:107-116`) | Not exposed. |
| Timestamps | `session_events.created_at` for **both** `ToolStarted` and `ToolFinished` | A tool's duration (finish minus start) is derivable but not exposed. Only the finish time is exposed. |
| Curation | `Curated`: `covers`, `references` (`E#` list), `budget`, `condensed`, sizes, `entries`, `unknown`, `model`, `selection_steps`, both durations, `usage` (`events.py:178-206`) | `references` (which log entries were drawn on), `unknown` and `selection_steps` are not exposed. The two durations are summed. |
| Curation failure | `CurationFailed.reason` (free text; constant `NO_CURATOR`, `src/yada/agent/harness.py:130`), `model`, `selection_steps`, timings, `usage` | The API replaces the reason with a fixed sentence (`details.py:465-467`). |
| Retry, output limit | `Retrying.instruction`. The cut-off response is the preceding `ModelResponded` with `stop` = length, plus its usage and model. | The API says only "A response could not be used". Truncation and unusable-response causes are merged. |
| Retry, unusable response | `ModelFailed.error` (string) | Not exposed. The model is **not** recorded (`events.py:154-159`). |
| Pause | `TurnPaused.outcome` (enum) | Exposed (`PauseOut`, and the `paused` step text). |
| Model change | `ModelResponded.model` (provider, name, revision, context, capabilities, properties, max_output_tokens) | Only the name is exposed on the step (`details.py:455-464`). The previous model is not given. |

### 3. Not recorded at all [V]

- **Result totals and paging.** Examples: "7 FEU(s) in all; part 1: 5 returned (1-5), 5 not returned before …;
  more follow" (`toolbox.py:1010-1014`), the section, block and document counts of listings, and "no more" or
  "nothing on this page". These exist only inside `ToolFinished.content` prose.
- **The full ordered hit list of a search, with scores.** Only first-time-in-turn unit IDs are kept
  (`retrieved`). A search that returned only already-seen FEUs has an empty `retrieved` and no `Shown`.
- **The effective read size.** `chars` is clamped to `ToolLimits.read_chars_max` (`toolbox.py:1446-1448`), but
  the clamped value and the `ToolLimits` in force are not recorded. The run snapshot holds model profiles only.
- **The unsearched documents** of a search (not embedded or not indexed): prose only (`toolbox.py:1015-1017`).
- **A failure category.**
- **The model or provider of a `ModelFailed` response.**
- **A start time for a resumed run's first model call.** This is already acknowledged in ADR 0013:129-135.

### 4. Proposed contract [A]

Keep `text`, `kind`, `failed`, `returned`, `curation`, `model` and `tool` for compatibility. Add these to `StepOut`.
Add the same `action`, `input`, `targets` and `outcome` fields to `ActivityOut` and `UpdateOut.activity`, so that
live progress and details agree. ADR 0013 requires the conversation and the details to reuse one derivation.

```jsonc
StepOut {
  // existing fields unchanged …
  "started_at": "datetime | null",        // ToolStarted.created_at; null for non-tool steps
  "action": {
    "tool": "read_section",               // always the recorded name, known or not
    "known": true,                        // false: a tool this version does not describe
    "category": "search|list|look|navigate|read|note|coverage|event|other"
  } | null,
  "input": {                              // only scalar, non-key arguments, as recorded; no free note text
    "query": "freedom of thought" | null,
    "method": "lexical" | null, "match": "all" | null, "stem": false | null, "fuzzy": false | null,
    "order": "relevance" | null, "page": 75 | null, "part": 1 | null, "before": 0 | null,
    "mode": "text" | null, "to": "next" | null, "types": ["table"] | null
  } | null,
  "targets": [                            // one per key-valued argument, in argument order
    {
      "role": "scope|document|section|start",   // the argument name
      "key": "H3",                               // as the model gave it (null if not a string)
      "resolved": true,                          // false: not a key of this session (the model's error)
      "kind": "document|section|passage" | null,
      "entity": "document|block|unit" | null, "id": "…" | null,   // from the log: never needs the DB
      "available": true | null,                  // false: the entity is no longer stored
      "document_id": "…" | null, "document_name": "…" | null, "document_file_type": "pdf" | null,
      "section_path": [SectionRefOut] | null,    // see B
      "pages": [34] | null                       // 1-based
    }
  ],
  "outcome": {
    "failed": false,
    "error": "…" | null,                  // the recorded "error: …" message, verbatim (the model was shown it)
    "new_keys": {"documents": 1, "sections": 3, "passages": 5},   // from changes.refs
    "returned": {"passages": 5, "documents": 1, "units": [{"document_id": "…", "unit_ids": ["…"]}]} | null,
    "presented": [{"document_id": "…", "complete_blocks": 12, "partial_blocks": 1}] | null,  // from Shown; see E
    "notes": [{"change": "created|updated|deleted", "note_id": "N3"}] | null
  } | null
}
```

Rules:

- **Name every field after its source.** `returned` means "first returned in this turn". `presented` means
  "extent rose". They must not be called "results" or "read".
- **Leave out what is not recorded.** No total, `more_follow` or score is given unless a recording change adds it.
- **Free note text.** I would *not* expose free note text in `input` without an explicit product decision. It is
  model output, close to "reasoning", which ADR 0013 excludes.
- **Unresolved targets.** A target whose key does not resolve gives `resolved: false`, never the word "a section".

### 5. Must recording change? [A]

- **Not for the contract above.** Every field is either in the log or resolvable now.
- **Recommended (optional).** Add a small structured result summary to `ToolFinished`, written by each tool from
  values it already computes: `{total, part, returned, more, unsearched: [document_id]}`. This replaces prose
  parsing of totals and "more follow".
  - It is additive. `from_json` must default it to absent, as was done for `notes`, `retrieved` and `read`
    (`events.py:415-420`).
  - It must not change what the model is shown, so log keys and curation are unaffected.
- **Also worth recording.** The model on `ModelFailed` (today only `error`), and a failure category on failed
  tool results.

### 6. Historical compatibility [V]

- **Raw data that is always available** for readable logs: tool names, raw arguments, key→entity-ID refs,
  `failed`, and both timestamps.
- **`retrieved` and `notes`.** Absent in logs before these were kept. `from_json` defaults them to empty
  (`events.py:415-419`), so the API must give `null` ("not recorded") rather than `0`. Absence is only knowable
  from the raw JSON. Today the defaulting hides the difference, so a `recorded: bool` needs the reader to keep
  "absent" distinct.
- **Earlier tool and argument names.**
  - Names in readable logs: `search_passages`, `search_text`, `read_from`, `outline_document`; `read_section(ref=…)`.
  - The current `_told` gives "Read a section." for `read_section(ref=…)`, which loses the target even though it
    is recorded.
  - A structured projection should give `known: false` with the raw arguments, or a mapping table if the owners
    accept one. A mapping is a reading of earlier vocabulary, not inference, but ADR 0013 says "no legacy
    decoders", so this needs their decision.
- **Deleted documents.**
  - `id` and `entity` stay available from the log.
  - `document_id` is known for a D target, and for an S target that is an FEU only while the unit exists.
  - Name, path and file type are `null`, with `available: false`.
  - Block or unit → document is not resolvable after deletion, except through `Shown` and `retrieved` entries of
    the same call, which carry `document_id`.

### 7. Tests and migration [A]

- **No DB migration.** The projection is derived on request, and the event JSON is unchanged.
- **Tests in `tests/test_turn_details.py` and `tests/test_conversation.py`:**
  - each current tool gives the right `action.tool`, `input`, and `targets` (with IDs);
  - an unknown tool gives `known: false`;
  - a key the model invented gives `resolved: false`, and no placeholder word is used;
  - a deleted document's target gives `available: false` with its ID kept;
  - `started_at` equals the `ToolStarted` time;
  - a failed call gives `error` verbatim;
  - a `retrieved` field missing from the log gives `returned: null`;
  - the progress `UpdateOut.activity` equals the details step for the same position.
- **API schema.** Add a test in `tests/test_api.py` for the new fields. Regenerate `packages/core/openapi.json`
  and `api.generated.ts` (`packages/core/package.json:13`).
- **Frontend.** `stepParts` (`packages/core/src/domain/analysis.ts:41-96`) can then drop its regexes. Keep a
  fallback for the old text only if the API rolls out in stages.

---

## B. Section paths

### 1. Current data flow [V]

- `describe(ref)` builds `Described.label` (`toolbox.py:1741-1808`):
  - **FEU (unit) passage:** `"<document file name> > <h1> > <h2> …"`. The headings come from
    `navigation.locate_unit(unit).sections`, outermost first (`toolbox.py:1794-1808`;
    `src/yada/services/navigation_service.py:64-76, 244-255`).
  - **Block passage:** `"<document file name> > <innermost section heading>"`. **Only the enclosing section, not
    the full path** (`toolbox.py:1777-1792`).
  - **Section (H) target:** the heading alone, with no document (`toolbox.py:1773-1775`).
  - A heading that is not stored becomes the literal `"(heading unavailable)"` (`UNKNOWN_HEADING`,
    `navigation_service.py:34`; `_heading`, `toolbox.py:1736-1739`). An empty heading becomes `"(untitled)"`.
- `conversation._source` (`conversation.py:213-232`) strips the document name prefix and keeps the rest as
  `Source.section` (string). `SourceOut.section` (`src/yada/api/schemas.py:248`) passes it through.
- The frontend splits on `" > "` (`analysis.ts:105-109`).
- **Consequences:**
  - The path depth differs between FEU and block sources.
  - A heading containing `" > "` splits wrongly.
  - Placeholders become fake headings.
  - Section targets in activity sentences carry no document.

### 2. Recorded but not exposed [V]

- The log records only the citation key's entity (unit or block ID).
- The structured path is **available at projection time from the DB**: an ordered `tuple[Block]` with IDs, and
  `heading: str | None` through `section_title()`.
  - For units: `UnitLocation.sections`. The unit also stores `section_ids` (`navigation_service.py:251`).
  - For blocks: `navigation.ancestors(block_id)` filtered to `BlockType.SECTION` (`navigation_service.py:138-145`).
  - `describe()` already holds these and joins them away.
- The document-presented sections (`SectionPresentedOut.heading`, `details.py:479-486`) already use
  `section_title()`, which returns `None` for an unknown heading. Sources should match that.

### 3. Not recorded [V]

The path is not recorded in the log. This is by design: "keys hold only the entity's ID … never copied here"
(`refs.py:1-15`; ADR 0014: headings come from stored data).

### 4. Proposed contract [A]

```jsonc
SectionRefOut { "block_id": "olj6…", "heading": "Introductory" | null, "key": "H1" | null, "pages": [15, 16] | null }
SourceOut {
  // existing fields unchanged, including "section" (deprecated: same headings joined by " > ")
  "section_path": [SectionRefOut] | null   // outermost first; [] = before any heading; null = unavailable
}
```

- Use the full ancestor path for **both** FEU and block sources. This also fixes the block-source inconsistency.
  The legacy `section` string would then change for block sources. Either keep `section` as it was or document the
  change.
- Give `heading: null` instead of the placeholder text. The client words it.
- `key` is the session's H key if one exists (`refs.key_of(RefKind.SECTION, block_id)`). It is useful for linking
  activity targets and sources.
- To build the path, extend `Described` with `sections: tuple[BlockId, ...]` (or `Block`s). Put the label joining
  in a single place, used only by the model-facing tools. The model's prompts keep using `label` unchanged.
- Use the same `section_path` on the activity targets (A).

### 5. Must recording change? [V/A]

No. The DB is the source of truth for headings (ADR 0014), and block IDs are stable for the document's lifetime.

### 6. Historical compatibility [V]

- Available whenever the document is stored, for any readable session, because the path is resolved now from
  immutable blocks.
- `heading` may be `null` for documents whose headings were never stored. Migration `20261204_e8a3c5f1b7d2` added
  heading storage.
- Deleted document: `section_path: null` and `available: false`, as today.

### 7. Tests and migration [A]

- **Tests:**
  - a nested unit source gives the full ordered path with IDs;
  - a block source gives the full ancestor path, not only the innermost section;
  - a heading containing `" > "` stays one element;
  - an unknown heading gives `null`;
  - content before any heading gives `[]`;
  - a deleted document gives `null`.
- **No migration.**

---

## C. Provider identity and model provenance

### 1. Current data flow [V]

- **Configuration.** `ModelProfile.provider: LlmProvider` (`src/yada/model_profile.py:117-123`).
  - Its values are `ollama`, `openai_compatible` and `openai_responses` (`src/yada/settings.py:58-68`).
  - This enum is the **integration mechanism and protocol**. `openai_compatible` covers OpenAI, OpenRouter,
    vLLM and others (`settings.py:63-65`).
  - `display_name` is the **model's** display name, "purely presentation" (`model_profile.py:125-126`). There is
    no provider display name.
  - Only an Ollama profile may have a `curator` table (`model_profile.py:196-199`).
- **Catalogue.** `ModelOut.provider = profile.provider.value` (`src/yada/model_catalogue.py:115-122`;
  `schemas.py:192-200`). The frontend maps it with `PROVIDER_NAMES`: `ollama`→Ollama, `openai_responses`→OpenAI,
  `openai_compatible`→"OpenAI-compatible" (`packages/core/src/domain/models.ts:29-42`).
- **Events, analysing.** `ModelResponded.model` is an `LlmModel`, whose `provider` is "as configured"
  (`src/yada/llm.py:47-65`).
  - Ollama sets `PROVIDER` (`src/yada/providers/llm/ollama.py:179`). The OpenAI clients set `self.provider`
    (`src/yada/providers/llm/openai_compatible.py:322`).
  - `properties` records the `url` for OpenAI clients, and the `owned_by` the API listing returns.
  - In real data, `owned_by` is `"system"` for every OpenAI model, so it is useless for identity.
- **Events, curating.**
  - `Curated.model` and `CurationFailed.model` are a **bare string**, `curator.model` (`events.py:178-221`;
    `harness.py:461-503`).
  - `Curator.model: str` (`src/yada/agent/curation.py:154-157`). `OllamaCurator` stores only the name
    (`curation.py:257-264`). The Ollama URL, digest and provider are never put on the event.
  - The "no curator" path records `model=""` (`harness.py:438`).
- **Projection.**
  - `details._models` builds the curating key as `(CURATING, None, event.model, None)` (`details.py:407-419`).
    Hence `provider: null`, as in the real data (`gemma4:31b`).
  - `configured_curator` **hardcodes** `provider="ollama"` for the run snapshot (`details.py:346-359`).
  - So one `TurnDetailsOut` can say `runs[i].curator.provider = "ollama"` and `models[j] {role: curating,
    provider: null}` about the same curator.
- **Run snapshots.**
  - The investigator snapshot holds the whole profile (minus `curator` and credentials): provider, display_name,
    name, url, revision (`src/yada/run_configuration.py:193-198`).
  - The curator snapshot holds `{source, profile, configuration: CuratorProfile}`: name, url, context, sampling.
    It has **no** provider field (`run_configuration.py:210-216`).
  - In the served DB, all 10 runs have curator `gemma4:31b @ http://localhost:11434/`, and no investigator
    snapshot has a `display_name`.

### 2. Recorded but not exposed [V]

- **Analysing models.** Configuration details for each response: `properties.url` (OpenAI clients only),
  `reasoning_effort`, `context_tokens`, `max_output_tokens`, capabilities and Ollama family/quantisation.
  `ModelUseOut` drops all of them.
  - `url` must **not** be used to infer the provider (the brief forbids it). It could be exposed as
    "endpoint, as configured" only if the owners want it. **[A]**
- **Run snapshots.** The investigator's `display_name` and `url`, and the curator's `url`. Only display_name,
  provider and name are exposed (`ConfiguredModelOut`).
- **Curator provider.** Not recorded as data anywhere.
  - What *is* verifiable is a code invariant: the only `Curator` implementation, at HEAD and at its introduction
    (`cf414f0`, 2026-11-28), is `OllamaCurator`, built only by `curator_for_profile`
    (`src/yada/agent/__init__.py:183-187`). `CuratorProfile` is documented as Ollama-only
    (`model_profile.py:58-60`).
  - So every recorded `Curated`/`CurationFailed` was produced over the Ollama protocol. **[V for the code history
    I inspected (`cf414f0` and HEAD)]**
  - This is a fact about the *protocol*, not about provider identity, and it is not in the record.

### 3. Not recorded at all [V]

- **Provider identity**, as distinct from protocol, for any model: e.g. "OpenRouter" behind `openai_compatible`,
  or an organisation's own Ollama host.
- **The curator's protocol, revision (digest) or endpoint**, in events.
- **The model of a `ModelFailed` response.**

### 4. Proposed contract [A]

**Configuration.** Add an optional `provider_name: str | None` to `ModelProfile`, and to `CuratorProfile` or
inherit it from the profile. It is a display name, independent of `provider` (protocol). It is presentation only:
`execution_configuration` should pop it as it pops `display_name` (`run_configuration.py:201-207`).
Snapshots pick it up automatically through `model_dump`.

**API.**

```jsonc
ModelOut          { …, "provider": "openai_compatible", "provider_name": "OpenRouter" | null }
ConfiguredModelOut{ …, "provider": "…" | null, "provider_name": "…" | null }
ModelUseOut       { …, "provider": "…" | null,          // protocol, as recorded on the event; null if not recorded
                       "provider_name": "…" | null,     // from the run's snapshot, only when the use is attributed to a recorded run
                       "display_name": "…" | null }     // the run snapshot's display name, same rule
```

- **Keep `provider` meaning "protocol as recorded".** Do not fill a curating `provider` from the hardcoded
  invariant silently. Either:
  - **(a)** record it going forward (below) and leave historical curating uses `null`; or
  - **(b)** if the owners accept the invariant as substantiated, add an explicit marker
    `provider_source: "event" | "run_configuration" | "implementation"`, so the client and ADR know it was not read
    from the event.

  I recommend (a) plus (b) only for runs with a snapshot. There, the snapshot is a record of what the run was built
  with, and the builder is Ollama-only.
- **Fix the internal inconsistency.** `configured_curator` should not hardcode `"ollama"` without a recorded
  source. Recording the curator snapshot's provider (below) makes it a recorded fact.
- **Attribution through runs.** Events within a recorded run (`first_event` boundaries, `details._runs`,
  `details.py:301-315`) were produced by that run's configured models, because the agent is built from the
  `ResolvedModels` the snapshot records (`run_configuration.py:42-69`). So `RunOut.models[]` can carry
  `provider_name` and `display_name` from the run's snapshot honestly.
  - The turn-level `models` sums runs. It can carry them when all contributing runs agree, and `null` otherwise.
    Some uses also come from the legacy, unrecorded run, which has no snapshot.

### 5. Must recording change? [V/A]

Yes:

- `Curated` and `CurationFailed` gain `provider` (and ideally `revision`, the Ollama digest, which needs a lookup
  like `OllamaLlm.model()`). The fields are additive, and `from_json` defaults them to `None`.
- `curator_snapshot` gains `"provider": "ollama"`, written from the curator implementation rather than projected.
- `provider_name` is added to profiles. It reaches snapshots automatically.
- Optional: `ModelFailed` gains the model.

### 6. Historical compatibility [V]

- **Analysing:** the protocol is recorded on every `ModelResponded` and is reliable.
- **Provider identity:** **not recoverable** for any historical event. It could only be inferred from model names
  or URLs, which is not allowed.
- **Curating:** historical events carry the name only.
  - Runs before 2026-12-05 have no snapshot at all, and are reported as the single unrecorded run.
  - For runs with a snapshot, the snapshot has the curator name and URL, but no provider field.
  - Honest outputs: `provider: null` from events, or "ollama" only if (b) is adopted with
    `provider_source: "implementation"`.
- **Display names:** run snapshots exist only from 2026-12-05. Earlier: `null`.

### 7. Tests and migration [A]

- **Tests:**
  - profile validation of `provider_name` (empty refused, as `display_name` is);
  - snapshots include it, and `execution_configuration` excludes it;
  - curation events round-trip `provider` and `revision`, and old JSON reads them as `None`;
  - `_models` keeps curating `provider: null` for old events and fills it for new ones;
  - a run with a snapshot gives `provider_name` on its `RunOut.models`;
  - `runs[].curator.provider` and `models[curating].provider` agree;
  - `ModelOut` exposes `provider_name`.
- **Migration:** none needed, because JSON payloads and snapshots are additive. Do not back-fill historical events
  or snapshots, since that would be inference written into the record.
- **Interaction with the "same configuration" check:** `execution_configuration` must exclude `provider_name`.

### ModelLabel consistency (composer vs analysis details) [V]

| Surface | provider | name shown | Notes |
|---|---|---|---|
| Composer `ModelOut` (`schemas.py:192-200`) | profile protocol | `display_name` (profile `display_name`, or the profile file name, `model_catalogue.py:161`) | A curator choice shows the *profile's* display name and protocol. The `CuratorProfile.name` may differ from the profile's `name`, and appears only in `curator.model` (availability). |
| `RunOut.investigator` (`ConfiguredModelOut`) | snapshot protocol | snapshot `display_name` or profile name | Consistent with the composer for the same profile. |
| `RunOut.curator` | **hardcoded "ollama"** | `profile or name`. It does not use the profile's `display_name`, which the curator snapshot excludes. | Can differ from the composer's label for the same choice when the profile sets `display_name`. |
| `ModelUseOut` analysing | event protocol | raw provider model name (`gpt-oss:20b`) | Not the display name, so "Ollama · gpt-oss:20b" here against "Ollama · gpt-oss-20b" in the composer. |
| `ModelUseOut` curating | **null** | raw name | Label shows no provider. |

To make `ModelLabel` consistent, every surface should carry the same pair `(provider_name ?? protocol label,
display_name ?? name)` from the same source (the run snapshot), with the raw `name` kept as the technical identifier.
The curator snapshot should also record the profile's `display_name` (it currently dumps only `CuratorProfile`).

---

## D. Document file types

### 1. Current data flow [V]

- **Where the type lives.** `Document.file_type: FileType` (`pdf|docx|md`, `src/yada/models.py:39-45, 83`). It is
  exposed on `DocumentOut.file_type` (`schemas.py:31-35`), and shown to the model in `list_documents` prose
  (`toolbox.py:928`).
- **Name only on sources.** `Described` for a document carries only `label = Path(document.location).name`
  (`toolbox.py:1770-1771`). `Source.document_name` and `DocumentPresented.name` come from `document_name()`
  (`conversation.py:235-239`), so the type is dropped.
- **Frontend.** `fileTypeFromName` guesses from the extension (`app/src/components/domain/analysisFormat.ts:55-60`).
  The name is the uploaded file name (`models.py:79-81`), so the extension and `file_type` may disagree. **[A]**

### 2. Recorded but not exposed [V]

`file_type` sits in the `documents` row, which `describe()` already loads (`navigation.document(id)`) for every
source and presented document. It costs no extra query.

### 3. Not recorded [V]

- The type is not in the session log in structured form. The log has only prose: `list_documents` content
  "(pdf)", and in older, unreadable logs the collection listing in `TurnStarted.documents`.
- The deletion is a hard delete (`document_service.py:121-130`), so **a deleted document's type, and its name, are
  gone**. `document_name` is already `null` for deleted documents.

### 4. Proposed contract [A]

```jsonc
SourceOut            { …, "document_file_type": "pdf" | "docx" | "md" | null }   // null: unavailable
DocumentPresentedOut { …, "document_file_type": "pdf" | "docx" | "md" | null }
```

- Reuse the `FileType` literal from `DocumentOut`.
- Add `file_type` to `Described` for documents, or have `document_name()` return a small `DocumentIdentity(name,
  file_type)`.

### 5. Must recording change? [A]

- **Not for stored documents.**
- **For deleted documents**, only if the product wants their name and type to outlive them. Then the log needs a
  snapshot when a key is first assigned. That contradicts "keys hold only the ID" (`refs.py:3-8`), so it would be a
  deliberate ADR change: for example, an additive `documents: [{id, name, file_type}]` on the `ToolFinished` that
  first keys a document.
- I do not recommend it without a product decision.

### 6. Historical compatibility [V]

- Every readable session can return the type for documents still stored.
- Deleted documents give `null`, and must not be parsed from prose.

### 7. Tests and migration [A]

- **Tests:**
  - source and presented document carry `file_type` for pdf, docx and md;
  - a deleted document gives `null` for both name and type;
  - a document with a misleading extension shows the stored type.
- **No migration.**

---

## E. Section-reading activity

### 1. Current data flow [V]

**Tool arguments.**

| Tool | Arguments |
|---|---|
| `read_section` | `section` (H or S key), `part`, `chars`, `mode` |
| `read_document` | `start` (D, H or S key), `page`, `before`, `part`, `chars`, `mode` |
| `read_page` | `document` (D key), `page`, `part`, `chars`, `mode` |
| `navigate_document` | `start`, `to`, `limit`, `part` |
| `list_blocks` | `scope` (D or H key), `types`, `limit`, `part` |

Sources: tool specs `toolbox.py:580-720`; the module docstring `toolbox.py:30-49`.

**Sentences.** `_told`:

- `read_section` → `"Read {describe(H).label}."` For an **H** key the label is the heading alone, so there is no
  document. For an **S** key it is "doc > heading".
- `read_document` → "Read {label}". `read_page` → "Read page N of {doc}". `navigate_document` → "Moved through …".
  `list_blocks` → "Looked through …".
- No outcome is attached. These tools never populate `retrieved` (`toolbox.py:1280-1444`), so `returned` stays
  `null` (`details.py:429-432`).

**What the tool knew.** The tool itself resolves the document: `self._document_ref(content.document, refs)`
(`toolbox.py:1301`). It writes `READ [H#] heading ([D#] doc) …, part p; more follow|no more` into `content`.

### 2. Recorded but omitted from the projection [V]

- **Document identity.**
  - **(i)** The target key's `Ref`. For H and S block targets, the document comes only through `describe()`.
  - **(ii)** `Shown.document_id` in the same `ToolFinished.notes`, when the read raised any block's extent.
  - **(iii)** A D key in `changes.refs`, only if the document was keyed for the first time by this call.
- **What was returned.**
  - `Shown` entries: block IDs with extent `complete`/`partial`, from `_examine`, `toolbox.py:1843-1852`.
  - New S and H keys in `changes.refs`.
  - A cursor in `changes.cursors`, set only when more follow and the cursor changed.
- **Real data.** In the served DB's readable sessions, 28 of 35 `read_section` calls and 7 of 7 `read_from` calls
  carry `Shown`. The rest carry none: re-reads, or content already presented.
- **Size.** `chars` (requested), `part` and `mode` are in the arguments.

### 3. Not recorded [V]

- **The complete set of blocks a read returned.** `Shown` excludes blocks whose extent did not rise
  (`journal.py:93-100`). A re-read in the same turn records nothing.
- The number of characters actually returned, and the effective (clamped) size.
- "More follow" or "no more" as data, which the cursor only partly covers.
- "(nothing beyond its heading)" and "(nothing on this page)".
- The section the read landed in when an S key was given: the `reached` text, `toolbox.py:1302` (prose only).
- For `read_page`, the blocks on the page when none rose.

### 4. Proposed contract [A]

This uses the A contract (`targets`, `outcome.presented`). For reads specifically:

- `targets[0]` always has `document_id`, `document_name` and `document_file_type` (D) and `section_path` (B), so
  "Read <section>" always has its document. A historical H target of a deleted document gives
  `available: false` with the block ID.
- Add `outcome.presented` with per-document `complete_blocks` and `partial_blocks` from `Shown`, explicitly titled
  *newly presented (extent rose)*. Add `outcome.continues: true | null`: true when a cursor was recorded, null
  otherwise, never false.
- With the optional `ToolFinished` result summary (A.5): `blocks_returned`, `chars_returned`, `more`.

### 5. Must recording change? [A]

- **Not for document identity.** It is resolvable from the key while the document exists, and from `Shown` even
  after deletion when present.
- **For an honest "what was returned, how much"** (rather than "what rose"): yes. Record
  `returned: {document_id, block_ids, chars, more}` on the read's `ToolFinished`, an additive field that does not
  affect `InvestigationMemory`.

### 6. Historical compatibility [V]

- **Document identity:**
  - any readable log, while the document is stored;
  - after deletion, only for reads that recorded `Shown`;
  - earlier `read_section(ref=…)` calls hold the key under `ref`, so a projection reading only `section` loses it,
    as `_told` does today.
- **Results:** only "newly presented" blocks and the cursor's existence. Never totals, which would be prose
  parsing.

### 7. Tests and migration [A]

- **Tests:**
  - `read_section` with H gives a target with the document;
  - with S gives `section_path` of the reached section;
  - a re-read gives `presented: null` or empty, not a claim that nothing was returned;
  - a deleted document with `Shown` gives `document_id` but no name;
  - `read_page` shows the page in `input`;
  - a legacy `ref` argument is handled per the owners' decision.
- **No migration.**

---

## Cross-cutting notes

- **Same derivation everywhere.** `conversation._activity` feeds the conversation (`TurnOut.activity`), progress
  (`UpdateOut`) and details. The structured fields should be built once there, as the `Activity` dataclass, so that
  all three agree (ADR 0013).
- **ADR amendment needed** to allow structured arguments and results in the API (ADR 0013:97-98). The amendment
  should restate the transparency rules (ADR 0013:108-111): every field is named for what it measures, and
  "not recorded" is `null`, never `0` or a placeholder.
- **Interrupted calls.** A `ToolStarted` without its `ToolFinished` (interrupted) is silently omitted today
  (`conversation.py:255`). A structured contract could list it as `outcome: null` with `started_at`, if wanted.
- **Placeholder words.** Words such as "something", "a document" and "a section" should become `null` fields. The
  client then words them.
