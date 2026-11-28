# ADR 0002: Context curator (AL-01)

**Date:** 2026-11-27
**Status:** accepted and implemented (uncommitted at the time of writing)

## Context

AL-01 is context exhaustion. The curator is an alternative to compaction. When the investigator's complete input no
longer fits, the curator selects the relevant history from the session's original event log.

## Decisions

1. **Inputs.**
   - The original user question for the turn, unchanged.
   - Tools over the entire session's original event log, including earlier turns. Nothing is pre-filtered,
     truncated or excluded.
   - The token budget.

2. **Curation.**
   - Select the relevant entries.
   - Retrieve them deterministically and losslessly.
   - Return them unchanged if they fit. Condense them only if they do not.
   - The selected references are kept unchanged.

3. **Previous curation outputs are never fed back.** Every curation runs on the original event log.

4. **Harness.**
   - The latest model message and its tool results stay raw.
   - The curated history replaces the conversation history before them.
   - The curated history is reused, with later entries appended, until curation is needed again.

5. **Trigger.** Before each investigator call, check whether the complete input fits.

6. **Budget.**
   - Budget = available input budget − tokens of all input that is not history − safety margin.
   - Margins the harness already reserves are accounted for.
   - No fixed percentages, no separate reservations, and no change to how tool results share the context.

7. **Over budget after condensation:** condense again. Selection is not repeated.

8. **Limits and fallback.**
   - The curator reuses the agent's execution limits (`max_steps`).
   - On failure it falls back to the existing compaction, and the failure is recorded explicitly.

9. **Curator tools:** `list_entries`, `read_entry`, `search_entries` and `submit_selection`.

10. **Investigator access.**
    - The investigator has the same event-log tools (list, read, search) in both compaction and curation modes.
    - It can retrieve any event by its `E#` reference in full.
    - The existing capability is reused: no reference translation, no additional abstractions, no access
      restrictions.

11. **Curation is lossy, and this is accepted.**
    - The budget is a ceiling.
    - Omitting progress or identifiers, or changing order, is not a failure in itself.
    - The value of curation is measured downstream, against compaction.

## Deferred

These are not addressed by this design:

- caching;
- incremental curation;
- the curator's own context limitations;
- performance and latency.
