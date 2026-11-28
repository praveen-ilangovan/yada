# ADR 0001: Evidence identity and the final answer contract

**Date:** 2026-11-28
**Status:** accepted and implemented (f4b7bfe). Tool review 15 aligned `submit_answer` with ADR 0003, its contract
unchanged.

## Context

In the 256K evaluation of 2026-11-28, six citations could not be resolved in the evaluation package. The
investigator had cited passage keys in its answer prose but not in the answer's separate `citations` list. The
harness accepted this. Only that list was recorded, and the evaluation package resolved passages from that list
alone. A review of the citation and `submit_answer` contracts against the invariant below found further redundant
representations:

- the `citations` list duplicated the keys in the findings and the prose;
- inline citations were parsed by three different rules;
- the reference registry kept copies of source metadata;
- a tool result had two derived identities (`R#` and `E#`).

## Invariant

- Every entity has one canonical identity.
- All components refer to the same entity by the same ID.
- No redundant representations of the same information that require synchronisation or reconciliation.
- Derived information is computed from its authoritative source.

## Decisions

1. **S# aliases are retained.** An `S#` is a session-scoped alias for an FEU or a block. The same entity always
   receives the same alias, whichever tool returned it. Content that overlaps between an FEU and a block is not an
   identity violation.

2. **`submit_answer` takes this structure:**

   ```json
   {
     "status": "answered",
     "answer": "The complete prose answer without inline citations.",
     "findings": [
       {"text": "An established finding.", "citations": ["S1", "S4"]},
       {"text": "Another established finding.", "citations": ["S7"]}
     ]
   }
   ```

   - The global `citations` list is removed.
   - Inline citations are not parsed. The answer prose is neither scanned nor modified. S# keys written in the
     prose are accepted as they are.
   - Findings may be uncited. An answered submission needs no findings or citations when none are needed.

3. **Source metadata is resolved from the underlying entity** (the FEU or block). It is not duplicated in the
   reference registry.

4. **`R#` is removed.** `E#` identifies an event. Fetching that event returns its associated data, including the
   tool result when there is one. No further identity mechanism is introduced.

5. **The evaluation package keeps the original S# identifiers.** It does not renumber them (to `P#`) and does not
   scan or modify the answer prose.

6. **Findings are retained.** Conversation memory, which is built from findings, is unchanged.

## Consequences

- The answer's evidence is exactly its findings' citations. There is nothing to reconcile.
- Consumers of the old fields and their tests are updated as implementation work: the harness, the reference
  registry, the CLI, the session service, the investigator's instructions and the evaluation scripts.

## Day-two concerns

These are not preconditions:

- compatibility with historical sessions, and versioning;
- block stability across document deletion or re-ingestion.
