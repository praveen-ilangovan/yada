# Tool review 15: submit_answer and submit_selection

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003. The contracts of
ADR 0001 (the answer) and ADR 0002 (curation) are unchanged. **`submit_answer` was removed on 2026-11-29** (ADR 0001,
amendment): the final answer is a reply without tool calls. What follows on it is historical; `submit_selection`
stands.

## Decisions

- **The definition contract:** both tools have a Description, Usage and Returns. Field details are only in the schema.
- **Vocabulary:** "FEU or block keys (S#)" replaces "passage keys"; "events" replaces "entries", in `submit_selection`
  and in the curator's prompts.
- **Errors in the common form, as facts:**
  - a refused answer: `error: the answer was not accepted:` and one line per problem. "Fix these and submit again"
    is gone;
  - another tool called while finalising: `error: lookup is not available while finalising: only submit_answer is
    (it was not run)`;
  - an unknown argument: `submit_answer has no argument 'x'; its arguments are: status, answer, findings`;
  - `submit_selection` without a list: `error: 'events' must be a list of event keys (E#)`.
- **Retrying is explained in Usage:** an answer that is no answer is always refused; one whose citations do not check
  out is refused once, then accepted with its problems recorded; after a refusal the model can correct it,
  investigating further, and submit again. The harness's finalisation message, not a tool result, still asks for a
  submission.
- **Citations are optional in findings** (ADR 0001): the schema requires only `text`, as validation already accepted.
- **`submit_selection`'s `references` is renamed `events`.**
- **Documented, unchanged:** an empty selection selects none; keys that are not of the history's events are left out
  of the selection and recorded (`Curated.unknown`).

## Definitions

### submit_answer

**Description:** Submits your final answer to the turn's question: its status, the answer in prose, and the findings
it rests on, each with the FEUs or blocks (S#) supporting it. An answer is given only with this tool.

**Usage:** when you have investigated enough to answer, or to report that the documents do not answer the question
(`not_found`: findings may record what you checked); a reply without a tool call is not an answer. Until you submit,
you keep all your tools. A submission is checked: one that is no answer is always refused; one whose citations do not
check out is refused once, then accepted with its problems recorded if submitted again unchanged. After a refusal you
can correct it, investigating further if need be, and submit again.

| Name | Type | Required | Description |
|---|---|---|---|
| `status` | string | yes | `answered`, or `not_found` if the documents do not answer the question. |
| `answer` | string | yes | The complete answer in prose: concise; say where sources disagree or are incomplete. |
| `findings` | array | no | Each thing established: `text`, and optionally `citations` (`S#` keys). |

**Returns:** if accepted, nothing: the turn ends with it. If refused, an error listing what did not check out.

### submit_selection (the curator's)

**Description:** Submits the events you selected, by their keys (E#). This ends the selection.

**Usage:** once you have identified every event relevant to the task. Submit only keys of the history's events; an
empty list selects none.

| Name | Type | Required | Description |
|---|---|---|---|
| `events` | array of strings | yes | The selected events' keys (`E#`). |

**Returns:** nothing: the selection ends with it. Keys that are not of the history's events are left out of the
selection, and recorded.

## Previous definitions

- **`submit_answer`:** one paragraph mixing description, usage and fields, in "passage keys". `citations` was required
  in each finding by the schema, though validation accepted it missing. A refusal began `submit_answer: not accepted,
  it did not check out:` and ended "Fix these and submit again; you can still use your tools first."
- **`submit_selection`:** "Submit the references of the selected entries. This ends the selection.", with
  `references`; a non-list was refused with "references must be a list of entry references".
