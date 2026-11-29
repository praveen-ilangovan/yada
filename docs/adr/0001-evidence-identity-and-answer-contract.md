# ADR 0001: Evidence identity and the final answer contract

**Date:** 2026-11-28
**Status:** accepted and implemented (f4b7bfe). Decisions 2 and 6 superseded on 2026-11-29: see the amendment at
the end (the final answer is a reply without tool calls; `submit_answer` and findings are removed).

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

## Amendment (2026-11-29): the final answer is a reply

**Context.** In the overnight run of 2026-11-29, Gemma 4 did not submit in 7 of 10 runs. Its `submit_answer` calls
wrote citation keys unquoted (`citations:[S15]`); Ollama 0.34.3 could not parse them, logged a warning and returned an
empty reply. Its plain-text answers, given before submission was required, cited `[S#]` keys that all resolved. Two
Qwen3.6 submissions with `findings` as a JSON string were refused, then kept with their findings dropped.

**Decisions.** They replace decisions 2 and 6; decisions 1, 3, 4 and 5 stand.

1. **There is no submission tool.** A reply without tool calls that has text and was not cut off is the final answer.
   The finalisation loop (offering only `submit_answer`) is removed.
2. **The harness extracts the citations deterministically:** the `S#` keys written in square brackets or in
   parentheses, alone or grouped (`[S3]`, `[S3, S7]`, `(S3)`, `(S3, S7)`; `【S3】` read the same way), in order of first
   citation. Other keys in a group (`[D2, S3]`) are not citations; nor is a key in running text or a group holding
   other words (`(see S3)`). No model call is made to extract or validate. (Parentheses added on 2026-11-29: Qwen3.6
   wrote `(S1, S141)`, which scorers saw as uncited.)
3. **Validation status is separate from execution status.** The run ends `answered`; the citations are `valid` (all
   resolve), `partially_valid` (some resolve) or `unverifiable` (none resolves, or none is given). A citation
   resolves when its key names an FEU or block shown in the session and its entity can be resolved.
4. **Validation never discards, modifies or suppresses the answer.** The answer is kept exactly as given, with the
   citations, the sources that resolved and the warnings (`TurnFinished`).
5. **Findings and the `answered`/`not_found` distinction are removed** from the final answer. The investigation
   notebook (notes) is unchanged. The memory of earlier turns gives each question, the beginning of its answer and the
   keys it cites.
6. **A reply with neither text nor tool calls cannot be used:** the model is asked once more (an investigation step
   like any other), and if that reply is empty too the turn pauses `model_failed`, resumable.

**Older logs** still read back: a `turn_finished` with findings gives their keys as its citations and its problems as
warnings, validated when read; `finalising`, `corrected` and `final_requested` events are shown as they were sent;
`unsubmitted` pauses resume with every tool.
