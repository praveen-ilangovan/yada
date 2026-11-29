# ADR 0004: The context management workflow

**Date:** 2026-11-29
**Status:** accepted and implemented in harness-dev. It is the one context management workflow in YADA. It amends
ADR 0002 (the curator: now always used, and its scope the whole history) and supersedes AL-02's equal shares.
Amended the same day: component boundaries (the harness decides when, the reducers how), no protected round, views
validated.

## Context

The agreed workflow: the complete conversation and investigation history is passed unchanged whenever it fits the
context budget; curation runs only when it does not; generic compaction is the fallback if curation fails.

The implementation reduced the history before the fit check (review of 2026-11-29):

- earlier turns reached the model as their question and final answer only, never their investigation;
- only the last three turns were given (`agent_recent_turns`), older ones as a clipped memory (400 characters each,
  6,000 in all);
- each tool result was cut, when recorded, to an equal share of its round's room, and kept cut;
- curation ran only with `agent_context = curation`; otherwise the history was compacted directly.

The fit check therefore measured an input already reduced.

## Decision

```
Session event log
       │
       ▼
Reconstruct complete eligible history
       │
       ▼
Assemble model context
       │
       ▼
Does it fit?
       │
       ├── Yes ──► Investigator
       │
       └── No
            │
            ▼
         Curation
            │
            ├── Success ──► Investigator
            │
            └── Failure
                   │
                   ▼
             Notify user
                   │
                   ▼
             Generic compaction
                   │
                   ├── Fits ──► Investigator
                   │
                   └── Still too large ──► Pause
```

1. **The complete eligible history** is every earlier turn of the session, whole (its question, the model's messages
   with their reasoning and tool calls, the tool results, what the harness told the model, its final answer), then the
   current turn's question and messages. Every tool result is shown whole. Eligible excludes only:
   - a response cut off at the output limit (incomplete; its calls never ran; the model was told it was discarded);
   - a tool call with no recorded result, from its message (a provider needs a result for every call);
   - the curator's records (`Curated`, `CurationFailed`), which are not history.

   An earlier turn whose answer was given with a tool (logs before ADR 0001's amendment) ends with that answer as a
   message. Results recorded in part by earlier versions are shown whole.
2. **Assembled context:** the system message (instructions and environment), the history, then the investigation
   state. Nothing in it depends on the budget.
3. **Fit check:** the assembled context, estimated and calibrated, against the call's prompt budget. If it fits, the
   investigator is given it unchanged.
4. **Curation** (ADR 0002, unchanged in itself) runs only when it does not fit. Its view takes the place of every
   earlier turn and of all the current turn's messages so far, the latest model message and its results included.
   A valid view is recorded (`Curated`) and reused, the messages after it appended as they come, until the context no
   longer fits again.
5. **Curation failure**, including a view the harness rejects, is recorded (`CurationFailed`) and the user is told
   (the CLI's progress line). An agent made without a curator (tests only) fails curation the same way.
6. **Generic compaction** (`compaction`) runs only after a failed curation, over the complete history: results
   replaced by stubs, oldest first across the whole history, the latest round's too, at most `max_stubs` kept (the
   earliest all-stubbed steps left out beyond them), then earlier turns left out, oldest first. It is deterministic
   and not recorded: the same history and budget give the same view.
7. **Pause:** if the compactor makes no view, or the harness rejects it, the turn pauses (`context_limit`),
   resumable.

### Component boundaries

- **The harness decides WHEN.** It rebuilds the history, assembles the context, checks whether it fits, and invokes
  the curator, then the compactor, in that order. It imposes no retention or reduction strategy.
- **The curator and the compactor decide HOW.** Each receives the complete eligible history and the tokens the budget
  leaves beyond the fixed parts: the system message (instructions and environment), the tool definitions, the current
  question and the investigation state. The whole history is in their scope, the latest model message and its
  results included; preferring the latest results is a strategy for them, not a rule of the harness.
- **The harness validates every view** before sending it: within the call's budget, and a conversation providers
  accept (each tool call followed by its result, each result answering a call of the model message before it). An
  invalid view is rejected, never repaired.
- **The event log is the source of truth.** Views are derived from it and never change it; curated views are
  recorded beside it so a resumed run shows the same view without asking the curator again.

**Removed:** the question-and-answer form of earlier turns (`PriorTurn`), `agent_recent_turns`, the memory of
earlier turns and its clipping (`history.conversation`, `MEMORY_CHARS`, `STATEMENT_CHARS`, the prompt's summary
layer), equal shares and results recorded in part (`share`, `results.fit`, `ToolFinished.shown` and `.share`,
`essential_tokens`, the room limit on `read_event`), `agent_context` (`AgentContext`): every agent has a curator;
then the protected latest round (`_latest_round`, `latest_round_start`), `build_context`'s compaction (now the
compactor, `compaction.compact`) and `ContextFullError`.

## Consequences

- A follow-up question sees everything earlier turns did, as long as it fits.
- **A round larger than the context** is no longer a dead end: the curator may reduce it, and if curating fails the
  compactor stubs its results like any others. The turn pauses only when not even the compactor's view fits (the
  fixed parts and the model's messages alone exceed the budget). A model shown stubs of results it just asked for
  may ask for them again; that is the reducers' strategy to address, not the harness's.
- Tool-level bounds are unchanged: each tool's paging limits, and one read holding at most about half the call's
  prompt budget (`tool_limits`), are what one call returns, not a reduction of the history.
- Every overflow now costs a curation (8–13 minutes per curation with gemma4:31b at 32K in the overnight run of
  2026-11-29), including where compaction alone would have fitted.
